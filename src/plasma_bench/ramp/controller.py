"""Run synchronous T4 cases with an explicit boundary around the public request."""

from collections import deque
from contextlib import closing
from copy import deepcopy

from plasma_bench.measurement import PROFILES
from plasma_bench.prompts import instructions
from plasma_bench.protocol import strict_json
from plasma_bench.providers import ProviderError

from .environment import RampEnv, validate
from .plan import CHANNELS, HIGH, LOW
from .scoring import summarize


def _payload(case, step, history):
    # Only received signals, known commands and public references can enter a
    # request. Keep the full trajectory, truth, supply state and scores local.
    spec = case.spec()
    return dict(
        task=case.task,
        dt_ms=1,
        pid_z=True,
        step=step,
        max_steps=case.max_steps,
        time_ms=case.start_time_ms + step,
        strategy=case.strategy,
        channels=list(CHANNELS),
        low=list(LOW),
        high=list(HIGH),
        horizon=case.horizon,
        repeat=case.repeat,
        measurement_delay_steps=PROFILES[case.profile].delay,
        noise_std=spec["noise_std"],
        tolerances=spec["tolerances"],
        current_limits_A=spec["current_limits_A"],
        history=list(history),
        future_targets=[case.reference(step + offset) for offset in range(1, 11)],
    )


def _ask(provider, system, payload, journal, index):
    record = dict(decision_index=index, request=payload)
    try:
        reply = provider.complete(system=system, payload=deepcopy(payload))
    except (ProviderError, TimeoutError) as exc:
        journal.append("decisions", **record, error=type(exc).__name__)
        if isinstance(exc, TimeoutError):
            raise ProviderError("model request timed out") from None
        raise
    record.update(raw=reply.text, usage=reply.usage)
    try:
        obj = strict_json(reply.text)
        if not isinstance(obj, dict) or set(obj) != {"volts_V"}:
            raise ValueError("Unexpected response fields")
        block = validate(obj["volts_V"], payload["horizon"])
    except ValueError:
        journal.append("decisions", **record, error="invalid_reply")
        raise ProviderError("invalid_reply") from None
    journal.append("decisions", **record, volts_V=block)
    return block


class Session:
    def __init__(self, cases, journal, factory):
        self.cases, self.journal, self.factory = cases, journal, factory

    def run(self, provider):
        with closing(self.journal):
            for case in self.cases:
                self.journal.start(case)
                self.initial, self.scores, self.decisions = None, [], 0
                status, reason = "interrupted", "interrupted"
                try:
                    with closing(self.factory(case)) as env:
                        self.journal.append("environments", config=env.metadata)
                        status, reason = self._episode(provider, case, env)
                except ProviderError as exc:
                    status, reason = "model_error", str(exc)
                    raise
                except Exception as exc:
                    status, reason = "simulator_error", type(exc).__name__
                    raise
                finally:
                    self.journal.finish(
                        case,
                        status=status,
                        reason=reason,
                        steps=len(self.scores),
                        decisions=self.decisions,
                        **summarize(
                            self.initial, self.scores, case.max_steps, start_time_ms=case.start_time_ms
                        ),
                    )

    def _episode(self, provider, case, env):
        history = deque(maxlen=11)

        def observe(frame, request):
            step = len(self.scores)
            self.journal.append(
                "steps",
                step=step,
                time_ms=case.start_time_ms + step,
                decision_index=self.decisions,
                measured=frame.measured,
                target=frame.target,
                truth=frame.truth,
                score=frame.score,
                request_V=request,
                urec_V=frame.urec,
                sent_to_hfm_V=frame.psm_v,
                delay_ms=frame.delay_ms,
            )
            if not frame.terminal:
                row = dict(
                    measured=frame.measured,
                    target=frame.target,
                    previous_request_V=request if step else [0.0] * 7,
                )
                history.extend([row] * (1 if step else 11))

        frame = env.reset()
        self.initial = frame.score
        observe(frame, None)
        if frame.terminal:
            raise ValueError("Invalid HFM T4 initial state")
        while len(self.scores) < case.max_steps:
            self.decisions += 1
            payload = _payload(case, len(self.scores), history)
            block = _ask(provider, instructions(case), payload, self.journal, self.decisions)
            for row in block:
                for _ in range(case.repeat):
                    frame = env.step(row)
                    self.scores.append(frame.score)
                    observe(frame, row)
                    if frame.terminal:
                        return "physical_failure", frame.terminal
                    if len(self.scores) == case.max_steps:
                        reason = "full_horizon" if case.max_steps == case.full_steps else "planned_cutoff"
                        return "completed", reason


def run_session(cases, journal, provider, *, port):
    Session(cases, journal, lambda case: RampEnv(case, port=port)).run(provider)
