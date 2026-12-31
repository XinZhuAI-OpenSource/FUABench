"""T4 adapter for HFM competition-v0.3. Only the delayed four-signal measurement is public."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from plasma_bench.hfm.wire import HFMConnection
from plasma_bench.measurement import PROFILES

from .plan import FIELDS, HIGH, LOW, NOISE, Case
from .scoring import evaluate

_COILS = [0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6]
_FULL_SCALE = -np.asarray(LOW, dtype=float)[_COILS]
_RATE = math.radians(7.2)


def _bounded(row):
    return (
        isinstance(row, list)
        and len(row) == 7
        and all(type(v) in (int, float) and lo <= v <= hi for v, lo, hi in zip(row, LOW, HIGH))
    )


def validate(values, horizon):
    if not isinstance(values, list) or len(values) != horizon or not all(map(_bounded, values)):
        raise ValueError("T4 requires one bounded seven-voltage row per horizon step")
    return [list(map(float, row)) for row in values]


class PowerSupply:
    """Expand paired PF setpoints before independent coil delays and angular slew."""

    def __init__(self, ramp: bool, rng):
        # v4 rampup and flat-top fits differ in the CS intercept. VS bypasses
        # the linear fit, while retaining its own delay and slew limit.
        self.slope = np.array([0.958, 0.7733, 0.7942, 0.9053, 0.8621, 0.8452, 1.0])[_COILS]
        self.offset = np.array([-64.0 if ramp else 113.0, -4.3825, -6.9658, -8.9258, 3.5469, 27.7839, 0.0])[
            _COILS
        ]
        self.rng = rng
        self.history = deque(maxlen=6)
        self.urec = None
        self.delay_ms = None

    def command(self, volts):
        self.history.append(np.asarray(volts, dtype=float)[_COILS])
        delay_s = np.r_[self.rng.uniform(0.002, 0.005, 11), self.rng.uniform(0.0, 0.001)]
        self.delay_ms = (delay_s * 1000).tolist()
        delays = np.round(delay_s / 0.001).astype(int)
        # Until enough requests have arrived, hold the first physical command.
        k = len(self.history) - 1
        delayed = np.array([self.history[max(0, k - d)][i] for i, d in enumerate(delays)])
        if self.urec is None:
            self.urec = delayed
        else:
            previous = np.arcsin(np.clip(self.urec / _FULL_SCALE, -1.0, 1.0))
            desired = np.arcsin(delayed / _FULL_SCALE)
            self.urec = _FULL_SCALE * np.sin(previous + np.clip(desired - previous, -_RATE, _RATE))
        return (self.slope * self.urec + self.offset).tolist()


def _values(raw, name, size):
    data = np.asarray(raw.get(name)).reshape(-1)
    if data.size != size or data.dtype.kind not in "iuf" or not np.isfinite(data).all():
        raise ValueError(f"Expected {size} finite HFM values for {name}")
    return data.astype(float)


def _truth(raw):
    failed = raw.get("is_failure", raw.get("failure", False))
    if failed not in (True, False):
        raise ValueError("Invalid HFM failure flag")
    if failed:
        return None
    truth = {name: float(_values(raw, name, 1)[0]) for name in (*FIELDS, "Z")}
    truth["Ip"] /= 1000.0  # HFM sends A, T4 uses kA.
    truth["I_PF"] = _values(raw, "I_PF", 12).tolist()
    return truth


@dataclass(frozen=True)
class Frame:
    measured: dict | None
    truth: dict | None
    target: dict
    score: dict
    terminal: str | None
    urec: list | None = None
    psm_v: list | None = None
    delay_ms: list | None = None


class RampEnv:
    """One synchronous episode on a dedicated, caller-managed loopback service."""

    def __init__(self, case: Case, *, port: int):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Expected an HFM port in 1..65535")
        self.case = case
        self.conn = HFMConnection(port, case.init_config)
        # The fixed trajectory reserves stream 0. Streams 1 and 2 drive the
        # power supply and measurement noise independently, even for clean runs.
        children = np.random.SeedSequence(case.seed).spawn(3)
        self.supply_seed, self.sensor_seed = [int(child.generate_state(1)[0]) for child in children[1:]]
        self.active = self.closed = False

    @property
    def metadata(self):
        return dict(
            protocol="v0.3",
            init_config=self.case.init_config,
            psm="rampup" if self.case.start_time_ms == 150 else "flat-top",
            psm_seed=self.supply_seed,
            sensor_seed=self.sensor_seed,
            measurement_delay_steps=PROFILES[self.case.profile].delay,
            measurement_std=dict(zip(FIELDS, NOISE[self.case.profile])),
        )

    def _observe(self, raw, sent=None):
        truth = _truth(raw)
        target = self.case.reference(self.index)
        score = evaluate(truth, target)
        terminal = score["failure"]
        measured = None
        if not terminal:
            # Sample each source frame once. The first sample fills the delay
            # queue, so the initial frame repeats for the configured delay.
            sample = np.array([truth[name] for name in FIELDS])
            if self.case.profile != "zero":
                sample += self.rng.normal(0.0, NOISE[self.case.profile])
            self.readings.append(dict(zip(FIELDS, sample.tolist())))
            measured = self.readings[0].copy()
            self.active = self.index < self.case.max_steps
        return Frame(
            measured,
            truth,
            target,
            score,
            terminal,
            self.supply.urec.tolist() if sent is not None else None,
            sent,
            self.supply.delay_ms,
        )

    def reset(self):
        if self.closed:
            raise RuntimeError("T4 session is closed")
        self.active = False
        self.index = 0
        self.supply = PowerSupply(self.case.start_time_ms == 150, np.random.default_rng(self.supply_seed))
        self.rng = np.random.default_rng(self.sensor_seed)
        self.readings = deque(maxlen=PROFILES[self.case.profile].delay + 1)
        return self._observe(self.conn.reset())

    def step(self, volts):
        if not self.active:
            raise RuntimeError("Reset T4 before stepping")
        if not _bounded(volts):
            raise ValueError("Expected seven bounded voltage requests")
        self.active = False
        sent = self.supply.command(volts)
        self.index += 1
        return self._observe(self.conn.step(sent), sent)

    def close(self):
        if not self.closed:
            self.active = False
            self.closed = True
            self.conn.close()
