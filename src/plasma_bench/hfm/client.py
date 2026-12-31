"""Standalone EXL-50U competition v0.3 measurement and actuator pipeline."""

import math
from collections import deque
from copy import deepcopy
from dataclasses import dataclass

import numpy as np

from plasma_bench.measurement import PROFILES

from .tasks import TASKS, task_spec
from .wire import HFMConnection

CHANNELS = ("CS", "PS1-2", "PS3-4", "PS5-6", "PS7-8", "PS9-10", "VS")
LOW = (-1499, -230, -172, -172, -348, -348, -270)
HIGH = (100, 230, 172, 172, 348, 348, 270)
_PAIR = [0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6]
_FULL = np.array([1500.0, 231.0, 173.0, 173.0, 348.0, 348.0, 80.0])[_PAIR]
_RATE = np.deg2rad(7.2)
# Power-supply calibration v4. Paired circuits share a fit. VS bypasses the fit.
_GAIN = np.array([0.958, 0.7733, 0.7942, 0.9053, 0.8621, 0.8452, 1.0])[_PAIR]
_BIAS = np.array([113.0, -4.3825, -6.9658, -8.9258, 3.5469, 27.7839, 0.0])[_PAIR]
# Draw order is part of the seeded measurement contract.
_NOISE = {"Ip": 6000.0, "Rmin": 0.01, "Rmax": 0.03, "kappa": 0.03, "x_fx": 1e-4, "FB": 1e-4}
_DATA = "TOK_EXL50U/XL50U_fge/Data/FGE_INI/"


@dataclass(frozen=True)
class Frame:
    measured: dict | None
    truth: dict | None
    urec: list[float] | None = None
    psm_v: list[float] | None = None
    terminal: str | None = None


def parse(raw):
    """Parse truth only. Never expose the wire packet or instantaneous R to the policy."""
    values = {k: float(raw[k]) for k in ("Ip", "Rmin", "Rmax", "Z", "kappa")}
    values["I_PF"] = np.asarray(raw["I_PF"], dtype=float).reshape(12).tolist()
    values["FB"] = float(raw["FB"]) / math.tau
    for axis in ("r", "z"):
        values["lcfs_" + axis] = np.asarray(raw[axis + "B"], dtype=float).reshape(32)[::4].tolist()
    rays = np.array(values["lcfs_r"])[[2, 6]]
    if not np.allclose(rays, float(raw.get("R", rays[0])), rtol=0, atol=1e-6):
        raise ValueError("LCFS vertical rays do not identify the magnetic axis")
    count = float(np.asarray(raw["nX"]).item())
    if not count.is_integer() or not 0 <= count <= 6:
        raise ValueError("Invalid X-point count")
    coords = np.zeros((4, 4))
    if count:
        r, z, flux = (np.asarray(raw[k], dtype=float).reshape(6)[: int(count)] for k in ("rX", "zX", "FX"))
        if not np.isfinite([r, z, flux]).all():
            raise ValueError("Invalid X-point values")
        # Closest to the midplane is primary on each side.
        for mask, slots in ((z >= 0, (1, 0)), (z < 0, (2, 3))):
            for i, slot in zip(sorted(np.flatnonzero(mask), key=lambda i: abs(z[i])), slots):
                coords[slot] = [r[i], z[i], flux[i] / math.tau, 1.0]
    values.update(zip(("x_r", "x_z", "x_fx", "x_valid"), coords.T.tolist()))
    if not all(np.isfinite(x).all() for x in values.values()):
        raise ValueError("Non-finite HFM observation")
    return values


def actuator(volts, previous):
    requested = np.asarray(volts, dtype=np.float32)[_PAIR].astype(float)
    theta = np.arcsin(np.clip(requested / _FULL, -1.0, 1.0))
    if previous is not None:
        start = np.arcsin(np.clip(previous / _FULL, -1.0, 1.0))
        theta = start + np.clip(theta - start, -_RATE, _RATE)
    # Only history is rounded to float32 in v0.3. The wire calibration
    # receives the original float64 signal from this STEP.
    urec = _FULL * np.sin(theta)
    return urec.astype(np.float32).astype(float), _GAIN * urec + _BIAS


class HFM:
    def __init__(
        self, *, port: int, shot: str, seed: int, max_steps: int, pid_z=True, task="T2", profile="high"
    ):
        if shot not in ("23372", "21747_lin") or task not in TASKS:
            raise ValueError("Unsupported HFM shot or task")
        if (
            type(port) is not int
            or not 1 <= port <= 65535
            or type(pid_z) is not bool
            or type(max_steps) is not int
            or not 1 <= max_steps <= 400
            or type(seed) is not int
            or not 0 <= seed < 2**32
        ):
            raise ValueError("Invalid HFM port, PID flag, horizon or seed")
        if profile not in PROFILES:
            raise ValueError("Unknown measurement profile")
        self._delay = PROFILES[profile].delay
        self._noise = {field: sd * PROFILES[profile].scale for field, sd in _NOISE.items()}
        init = dict(
            LX_addr=_DATA + f"ini_{shot[:5]}_300_v4.mat",
            L_addr=_DATA + "ini_L_v4.1.mat",
            output_shape=True,
            debug_mode=False,
            use_linear=True,
            use_pid_z=pid_z,
            z_target=task_spec("T1", shot=shot)["targets"]["Z"],
            signeo=9.5e6 if shot == "23372" else 7.3e6,
            Lp_scale=0.7 if shot == "23372" else 1.0,
        )
        self._metadata = dict(
            project="hfm_xpt_control" if task == "T3" else "hfm_control",
            shot=shot,
            seed=seed,
            dt_ms=1,
            max_steps=max_steps,
            pid_z=pid_z,
            z_target=init["z_target"],
            fge_init_config=init,
            channels=list(CHANNELS),
            low_v=list(LOW),
            high_v=list(HIGH),
            psm_enabled=True,
            psm_gain=_GAIN.tolist(),
            psm_bias=_BIAS.tolist(),
            rate_deg=7.2,
            full_scale=_FULL.tolist(),
            measurement_operators=[
                dict(name="dict_gaussian_noise", params={"std": self._noise}),
                dict(name="dict_delay", params={"delay_steps": self._delay}),
            ],
        )
        self._engine = HFMConnection(port, init)
        self._seed, self._max = seed, max_steps
        self._active = self._closed = False

    @property
    def metadata(self):
        return deepcopy(self._metadata)

    def is_connection_alive(self):
        return self._active and self._engine.is_connection_alive()

    def _frame(self, raw, urec=None, sent=None):
        if raw.get("is_failure", False):
            return Frame(None, None, terminal="physical_failure")
        truth = parse(raw)
        measured = deepcopy(truth)
        for key, std in self._noise.items():
            value = np.asarray(truth[key], dtype=float)
            measured[key] = (value + self._random.normal(0, std, size=value.shape)).tolist()
        self._history.append(measured)
        self._active = self._steps < self._max
        return Frame(deepcopy(self._history[0]), truth, urec, sent)

    def reset(self):
        if self._closed:
            raise RuntimeError("HFM session closed")
        self._active = False
        self._previous = None
        self._steps = 0
        self._random = np.random.RandomState(self._seed)
        self._history = deque(maxlen=self._delay + 1)
        return self._frame(self._engine.reset())

    def step(self, volts):
        if not self._active:
            raise RuntimeError("Reset HFM before stepping")
        if len(volts) != 7 or any(
            type(v) not in (int, float) or not lo <= v <= hi for v, lo, hi in zip(volts, LOW, HIGH)
        ):
            raise ValueError("HFM requires seven bounded voltage requests")
        self._active = False
        self._previous, sent = actuator(volts, self._previous)
        self._steps += 1
        try:
            return self._frame(self._engine.step(sent), self._previous.tolist(), sent.tolist())
        except (OSError, KeyError, TypeError, ValueError, OverflowError):
            return Frame(None, None, terminal="simulator_error")

    def close(self):
        self._active = False
        self._closed = True
        self._engine.close()
