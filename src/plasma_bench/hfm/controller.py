"""Synchronous, measured-only HFM loop for terminal decisions."""

from __future__ import annotations

from copy import deepcopy

from plasma_bench.measurement import PROFILES
from plasma_bench.prompts import instructions
from plasma_bench.protocol import strict_json
from plasma_bench.providers import ProviderError

from .client import CHANNELS, HIGH, LOW
from .tasks import evaluate, summarize

_FIELDS = (
    "Ip",
    "Rmin",
    "Rmax",
    "Z",
    "kappa",
    "I_PF",
    "lcfs_r",
    "lcfs_z",
    "x_r",
    "x_z",
    "x_fx",
    "x_valid",
    "FB",
)


def quantities(observation: dict):
    """Use the two vertical LCFS rays, at 90 and 270 degrees. Preserve the sensor delay."""
    data = {k: deepcopy(observation[k]) for k in _FIELDS}
    data["R"] = (data["lcfs_r"][2] + data["lcfs_r"][6]) / 2
    data["Rc"] = (data["Rmin"] + data["Rmax"]) / 2
    return data


def validate(values, horizon):
    if not isinstance(values, list) or len(values) != horizon:
        raise ValueError("Expected horizon rows")
    for row in values:
        if not isinstance(row, list) or len(row) != len(CHANNELS):
            raise ValueError("Expected one 7-vector per row")
        if any(type(v) not in (int, float) or not lo <= v <= hi for v, lo, hi in zip(row, LOW, HIGH)):
            raise ValueError("Invalid voltage")
    return [[float(v) for v in row] for row in values]


class Session:
    """Single writer. Only submit() advances time."""

    def __init__(self, cases, journal, factory):
        self.cases, self.journal, self.factory = cases, journal, factory
        self.index = -1
        self.status = "new"
        self.env = None
        self.error = None

    def advance(self):
        if self.status not in ("new", "episode_end"):
            raise RuntimeError("Cannot reset an active case")
        self.index += 1
        case = self.case = self.cases[self.index]
        self.status = "running"
        self.history = []
        self.system = instructions(case)
        self.scores = []
        self.initial = None
        self.decisions = 0
        self.journal.start(case)
        try:
            self.env = self.factory(case)
            self.journal.append("environments", config=self.env.metadata)
            frame = self.env.reset()
            if not frame.terminal:
                self.initial = self._observe(frame, [0.0] * 7, 0)
        except Exception as exc:
            self._fault("reset", exc)
            return
        if frame.terminal:
            self._end("simulator_error", "failed_reset")
            return
        self.status = "ready"

    def _observe(self, frame, request, step):
        measured = quantities(frame.measured)
        truth = quantities(frame.truth)
        score = evaluate(self.case.task, truth, shot=self.case.shot, radial=self.case.radial)
        self.journal.append(
            "steps",
            step=step,
            time_ms=step,
            decision_index=self.decisions,
            measured=measured,
            truth=truth,
            score=score,
            request_V=request if step else None,
            urec_V=frame.urec,
            sent_to_hfm_V=frame.psm_v,
        )
        self.history.append(dict(measured=measured, previous_request_V=request.copy()))
        return score

    def payload(self):
        case = self.case
        return {
            "task": case.task,
            "spec": case.spec(),
            "pid_z": case.pid_z,
            "dt_ms": 1,
            "measurement_delay_steps": PROFILES[case.profile].delay,
            "channels": list(CHANNELS),
            "low": list(LOW),
            "high": list(HIGH),
            "step": len(self.scores),
            "max_steps": case.max_steps,
            "horizon": case.horizon,
            "repeat": case.repeat,
            "strategy": case.strategy,
            "history": deepcopy(self.history[-16:]),
        }

    def _decision(self, **details):
        self.decisions += 1
        self.journal.append("decisions", decision_index=self.decisions, request=self.payload(), **details)

    def ask(self, provider):
        if self.status != "ready":
            raise RuntimeError("Not ready")
        try:
            reply = provider.complete(system=self.system, payload=self.payload())
        except (TimeoutError, ProviderError) as exc:
            self._decision(error=str(exc))
            self._end("model_error", str(exc))
            return
        try:
            obj = strict_json(reply.text)
            if not isinstance(obj, dict) or set(obj) != {"volts_V"}:
                raise ValueError("Unexpected response fields")
            block = validate(obj["volts_V"], self.case.horizon)
        except ValueError:
            self._decision(raw=reply.text, usage=reply.usage, error="invalid_reply")
            self._end("model_error", "invalid_reply")
            return
        self.submit(block, raw=reply.text, usage=reply.usage)

    def submit(self, values, **details):
        if self.status != "ready":
            raise RuntimeError("Not ready")
        block = validate(values, self.case.horizon)
        self.status = "running"
        self._decision(volts_V=block, **details)
        for row in block:
            for _ in range(self.case.repeat):
                try:
                    frame = self.env.step(row)
                    if not frame.terminal:
                        self.scores.append(self._observe(frame, row, len(self.scores) + 1))
                except Exception as exc:
                    self._fault("step", exc)
                    return
                if frame.terminal:
                    self._end(frame.terminal, frame.terminal)
                    return
                if len(self.scores) == self.case.max_steps:
                    self._end("completed", "full_horizon" if len(self.scores) == 400 else "planned_cutoff")
                    return
        self.status = "ready"

    def _fault(self, phase, exc):
        self.error = exc
        self._end("simulator_error", f"{phase}_{type(exc).__name__}")

    def _end(self, status, reason):
        score = summarize(
            self.case.task,
            self.scores,
            planned_steps=self.case.max_steps,
            status=status,
            initial=self.initial,
        )
        self.journal.finish(
            self.case, status=status, reason=reason, steps=len(self.scores), decisions=self.decisions, **score
        )
        if status in ("model_error", "simulator_error", "interrupted"):
            self.status = "error"
        else:
            self.status = "finished" if self.index + 1 == len(self.cases) else "episode_end"

        if self.status != "episode_end":
            self.journal.close()
        if self.env is not None:
            env, self.env = self.env, None
            env.close()

    def close(self):
        if self.journal.active:
            self._end("interrupted", "interrupted")
        if not self.journal.closed:
            self.journal.close()
