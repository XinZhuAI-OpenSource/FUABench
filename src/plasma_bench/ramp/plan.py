"""Fixed EXL-50U T4 cases, in kA, m and milliseconds from shot start."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from math import ceil

import numpy as np

from plasma_bench.hfm.service import BACKEND
from plasma_bench.measurement import PROFILES
from plasma_bench.protocol import STRATEGIES

CHANNELS = ("CS", "PF1-2", "PF3-4", "PF5-6", "PF7-8", "PF9-10", "VS")
LOW = (-1500, -231, -173, -173, -348, -348, -80)
HIGH = (500, 231, 173, 173, 348, 348, 80)
LIMITS_A = {"CS": 45_000, **{f"PF{i}": 14_000 for i in range(1, 11)}, "VS": 4_000}
FIELDS = ("Ip", "Rmin", "Rmax", "kappa")
GOOD = (5.0, 0.002, 0.004, 0.02)
BAD = (50.0, 0.020, 0.040, 0.15)
NOISE = {
    name: tuple(std * profile.scale for std in (10.0, 0.01, 0.01, 0.03)) for name, profile in PROFILES.items()
}

# signeo, bp, q0.
_INITIAL = {
    "21311_150": (7_700_000, 0.15, 2.64),
    "21316_150": (7_200_000, 0.04, 2.62),
}
SHOTS = tuple(_INITIAL)

# Absolute time in milliseconds. Rmax reaches its final value at 320 ms.
_RAMP = {
    "Ip": ((150, 320), (270, 475), (300, 500)),
    "Rmin": ((150, 0.27), (200, 0.27), (300, 0.29)),
    "Rmax": ((150, 1.13), (320, 1.26)),
    "kappa": ((150, 1.60), (200, 1.60), (240, 1.85), (300, 1.85)),
}


@dataclass(frozen=True)
class Case:
    shot: str
    seed: int
    strategy: str
    max_steps: int | None = None
    profile: str = "high"

    task = "T4"
    pid_z = True

    def __post_init__(self):
        if self.shot not in SHOTS or self.strategy not in STRATEGIES or self.profile not in NOISE:
            raise ValueError("Unknown T4 shot, strategy or noise profile")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("T4 seed must be an unsigned 32 bit integer")
        if self.max_steps is None:
            object.__setattr__(self, "max_steps", self.full_steps)
        if type(self.max_steps) is not int or not 1 <= self.max_steps <= self.full_steps:
            raise ValueError(f"T4 steps must be in 1..{self.full_steps} for {self.shot}")

    @property
    def start_time_ms(self):
        return int(self.shot.split("_")[1])

    @property
    def full_steps(self):
        return 500 - self.start_time_ms

    @property
    def track(self):
        return "ramp"

    @property
    def case_id(self):
        return f"T4-{self.track}-{self.shot}-{self.profile}-{self.seed}-{self.strategy}"

    @property
    def horizon(self):
        return STRATEGIES[self.strategy][0]

    @property
    def repeat(self):
        return STRATEGIES[self.strategy][1]

    @property
    def init_config(self):
        folder = "TOK_EXL50U/XL50U_fge/Data/FGE_INI"
        signeo, bp, q0 = _INITIAL[self.shot]
        return dict(
            L_addr=f"{folder}/ini_L_v4.1.mat",
            LX_addr=f"{folder}/ini_{self.shot}_v4.mat",
            z_target=-0.015,
            use_pid_z=True,
            Lp_scale=1,
            output_shape=True,
            use_linear=True,
            signeo=signeo,
            bp=bp,
            q0=q0,
        )

    @property
    def waypoints(self):
        return _RAMP

    def reference(self, step: int) -> dict:
        time_ms = self.start_time_ms + max(0, step)
        return {k: float(np.interp(time_ms, *zip(*points))) for k, points in self.waypoints.items()}

    def spec(self):
        return dict(
            task=self.task,
            full_steps=self.full_steps,
            units=dict(Ip="kA", Rmin="m", Rmax="m", kappa="1"),
            waypoints_ms=self.waypoints.copy(),
            tolerances=dict(zip(FIELDS, GOOD)),
            current_limits_A=LIMITS_A.copy(),
            noise_std=dict(zip(FIELDS, NOISE[self.profile])),
        )

    def describe(self):
        return dict(
            task=self.task,
            case_id=self.case_id,
            shot=self.shot,
            seed=self.seed,
            track=self.track,
            radial=None,
            profile=self.profile,
            strategy=self.strategy,
            measurement_delay_steps=PROFILES[self.profile].delay,
            start_time_ms=self.start_time_ms,
            dt_ms=1,
            pid_z=True,
            max_steps=self.max_steps,
            horizon=self.horizon,
            repeat=self.repeat,
            spec=self.spec(),
            max_decisions=ceil(self.max_steps / (self.horizon * self.repeat)),
        )


def cases_for(shots, seeds, strategies, steps=None, *, noise="high"):
    cases = [
        Case(shot, seed, strategy, steps, noise) for shot, seed, strategy in product(shots, seeds, strategies)
    ]
    if not cases or len({case.case_id for case in cases}) != len(cases):
        raise ValueError("Expected at least one T4 case and no duplicates")
    return cases


def describe(cases):
    entries = [case.describe() for case in cases]
    return dict(
        benchmark="control-v1",
        backend=BACKEND,
        clock="synchronous",
        channels=list(CHANNELS),
        low=list(LOW),
        high=list(HIGH),
        case_count=len(entries),
        cases=entries,
        max_decisions=sum(c["max_decisions"] for c in entries),
    )
