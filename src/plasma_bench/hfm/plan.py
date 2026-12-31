"""Fixed-target control cases and decision budgets for T1 through T3."""

from dataclasses import asdict, dataclass
from math import ceil

from plasma_bench.measurement import PROFILES
from plasma_bench.protocol import STRATEGIES

from .client import CHANNELS, HIGH, LOW
from .service import BACKEND
from .tasks import TASKS, task_spec

SHOTS = ("23372", "21747_lin")
Z_TASKS = ("T1",)
VERSION = "control-v1"


@dataclass(frozen=True)
class Case:
    task: str
    shot: str
    seed: int
    strategy: str
    track: str
    radial: str
    max_steps: int
    profile: str = "high"

    def __post_init__(self):
        if self.task not in TASKS or self.shot not in SHOTS or self.strategy not in STRATEGIES:
            raise ValueError("Unknown HFM task, shot or strategy")
        if self.track != ("external-z" if self.task in Z_TASKS else "competition"):
            raise ValueError("Only T1 requires external Z control")
        if self.profile not in PROFILES:
            raise ValueError("Unknown measurement profile")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("seed must be an unsigned 32 bit integer")
        if type(self.max_steps) is not int or not 1 <= self.max_steps <= 400:
            raise ValueError("HFM steps must be in [1, 400]")
        if self.radial != "R":
            raise ValueError("Use the magnetic-axis radius R")

    @property
    def pid_z(self):
        return self.track == "competition"

    @property
    def horizon(self):
        return STRATEGIES[self.strategy][0]

    @property
    def repeat(self):
        return STRATEGIES[self.strategy][1]

    @property
    def case_id(self):
        return (
            f"{self.task}-{self.track}-{self.radial}-{self.shot}-{self.seed}-{self.strategy}-{self.profile}"
        )

    def spec(self):
        return task_spec(self.task, shot=self.shot, radial=self.radial)

    def describe(self):
        return dict(
            asdict(self),
            case_id=self.case_id,
            spec=self.spec(),
            dt_ms=1,
            measurement_delay_steps=PROFILES[self.profile].delay,
            pid_z=self.pid_z,
            horizon=self.horizon,
            repeat=self.repeat,
            max_decisions=ceil(self.max_steps / (self.horizon * self.repeat)),
        )


def describe(cases):
    return {
        "benchmark": VERSION,
        "backend": BACKEND,
        "clock": "synchronous",
        "channels": list(CHANNELS),
        "low": list(LOW),
        "high": list(HIGH),
        "case_count": len(cases),
        "cases": [c.describe() for c in cases],
        "max_decisions": sum(ceil(c.max_steps / (c.horizon * c.repeat)) for c in cases),
    }
