"""Ground-truth scoring for the 1 ms EXL-50U HFM tasks.

T1 scores the magnetic-axis radius R. The midpoint Rc is a derived observation.
T2 uses fixed divertor targets. T3 uses the original X-point precision.
The parsed x_fx and FB already include division by 2*pi and use Wb/rad.
"""

from __future__ import annotations

import math
from numbers import Real
from statistics import fmean

import numpy as np

_FULL_STEPS = 400
_Z_TARGETS = {"23372": -0.015, "21747_lin": -0.005}
_CURRENT_LIMITS = {"CS": 30_000, **{f"PF{i}": 12_000 for i in range(1, 11)}, "VS": 4_000}
# target, max absolute error, unit
_SCALARS = {
    "Rc": (0.790, 0.010, "m"),
    "R": (0.840, 0.010, "m"),
    "Z": (_Z_TARGETS["23372"], 0.005, "m"),
    "Ip": (400_000.0, 15_000.0, "A"),
    "Rmin": (0.29, 0.02, "m"),
    "Rmax": (1.29, 0.03, "m"),
    "kappa": (1.8, 0.08, "1"),
}
_X_PAIRS = {"primary": (1, 2), "secondary": (0, 3)}


_DEFINITIONS = {
    "T1": ("Magnetic-axis radius, vertical position and plasma current", ("R", "Z", "Ip")),
    "T2": ("Divertor configuration maintenance", ("Ip", "Rmin", "Rmax", "kappa")),
    "T3": ("XPT transition and maintenance", ("Ip", "Rmin", "Rmax")),
}


def task_spec(task: str, *, shot: str | int = "23372", radial: str = "R") -> dict:
    """Public static targets only. Never derive targets from a hidden reset frame."""
    shot = "21747_lin" if str(shot) == "21747" else str(shot)
    if task not in _DEFINITIONS or shot not in _Z_TARGETS or radial not in ("R", "Rc"):
        raise ValueError("Unknown HFM task, shot or radial coordinate")
    name, scalars = _DEFINITIONS[task]
    if radial == "Rc":
        name = name.replace("Magnetic-axis radius", "Radial midpoint")
        scalars = tuple("Rc" if k == "R" else k for k in scalars)
    targets = {k: _SCALARS[k][0] for k in scalars}
    tolerances = {k: _SCALARS[k][1] for k in scalars}
    units = {k: _SCALARS[k][2] for k in scalars}
    spec = {
        "task": task,
        "name": name,
        "targets": targets,
        "tolerances": tolerances,
        "units": units,
        "current_limits_A": dict(_CURRENT_LIMITS),
        "full_steps": _FULL_STEPS,
        "min_in_band_steps": 151 if task == "T3" else 300,
    }
    if "Rc" in targets:
        spec["Rc_definition"] = "Rc = (Rmin + Rmax) / 2 is the radial midpoint of the LCFS."
    if "R" in targets:
        spec["R_definition"] = "R = (lcfs_r[2] + lcfs_r[6]) / 2 is the magnetic-axis major radius."
    if "Z" in targets:
        targets["Z"] = _Z_TARGETS[shot]
        spec["Z_control"] = "The internal Z PID is disabled. Stabilize Z using VS."
    if task == "T3":
        targets.update(
            {
                "Rmin": 0.29738,
                "Rmax": 1.25455,
                "x_r": [0.70368, 0.62747, 0.62392, 0.70334],
                "x_z": [1.30934, 1.01523, -1.01825, -1.30857],
                "x_fx-FB": [0.0] * 4,
            }
        )
        units.update({"x_r": "m", "x_z": "m", "x_fx-FB": "Wb/rad"})
        for kind in _X_PAIRS:
            tolerances[kind + "_position"] = 0.03 if kind == "primary" else 0.05
            tolerances[kind + "_flux"] = 2e-4
            units[kind + "_position"] = "m"
            units[kind + "_flux"] = "Wb/rad"
        spec["X_definition"] = (
            "All four X-points must be valid, ordered upper secondary, upper primary, "
            "lower primary, lower secondary. For each primary or secondary pair, take "
            "the RMS of the two position distances and the RMS of the two x_fx-FB differences."
        )
    return spec


TASKS = {task: task_spec(task) for task in _DEFINITIONS}


def _number(value) -> float | None:
    if isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    return None


def _array(obs: dict, key: str, size: int) -> list:
    value = obs.get(key)
    if isinstance(value, np.ndarray):
        value = value.tolist()
    if isinstance(value, (tuple, list)) and len(value) == size:
        return [_number(x) for x in value]
    return [None] * size


def _x_errors(obs: dict, targets: dict) -> dict:
    """The competition predictor assigns the four slots. Never rematch a missing X."""
    r, z, fx, valid = (_array(obs, k, 4) for k in ("x_r", "x_z", "x_fx", "x_valid"))
    fb = _number(obs.get("FB"))
    errors = {}
    for kind, pair in _X_PAIRS.items():
        position = flux = None
        if all(valid[i] == 1 for i in pair):
            if all(r[i] is not None and z[i] is not None for i in pair):
                distances = [math.hypot(r[i] - targets["x_r"][i], z[i] - targets["x_z"][i]) for i in pair]
                position = _number(math.hypot(*distances) / math.sqrt(2))
            if fb is not None and all(fx[i] is not None for i in pair):
                flux = _number(math.hypot(*(fx[i] - fb for i in pair)) / math.sqrt(2))
        errors[kind + "_position"] = position
        errors[kind + "_flux"] = flux
    return errors


def evaluate(
    task: str,
    observation: dict,
    *,
    shot: str | int = "23372",
    radial: str = "R",
) -> dict:
    """Evaluate one parsed truth frame. Keep the tracking and current gates separate."""
    spec = task_spec(task, shot=shot, radial=radial)
    targets = spec["targets"]
    errors = {}
    for key in targets:
        if key not in _SCALARS:
            continue
        if key == "Rc":
            lo = _number(observation.get("Rmin"))
            hi = _number(observation.get("Rmax"))
            value = (lo + hi) / 2 if lo is not None and hi is not None else None
        else:
            value = _number(observation.get(key))
        errors[key] = _number(abs(value - targets[key])) if value is not None else None
    if task == "T3":
        errors.update(_x_errors(observation, targets))

    # Allow only subtraction roundoff on an inclusive decimal boundary.
    within = {
        key: errors[key] is not None and errors[key] <= limit + 1e-14
        for key, limit in spec["tolerances"].items()
    }
    currents = _array(observation, "I_PF", 12)
    violations = [
        name
        for (name, limit), value in zip(_CURRENT_LIMITS.items(), currents)
        if value is None or abs(value) > limit
    ]
    failure = bool(observation.get("failure", False))
    result = {
        "task": task,
        "shot": str(shot),
        "radial": radial,
        "errors": errors,
        "within": within,
        "in_band": all(within.values()) and not failure,
        "failure": failure,
        "current_ok": not violations,
        "current_violations": violations,
    }
    if task == "T3":
        result["four_x_valid"] = not failure and _array(observation, "x_valid", 4) == [1] * 4
    return result


def _timing(frames, key):
    hits = run = longest = 0
    first = None
    for step, frame in enumerate(frames, start=1):
        if frame[key]:
            first = first or step
            hits += 1
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    return hits, first, longest


def summarize(
    task: str,
    frames: list[dict],
    *,
    planned_steps: int,
    status: str,
    initial: dict | None,
) -> dict:
    """Score STEP frames against the planned horizon. RESET only checks initial conditions."""
    if type(planned_steps) is not int or not 1 <= planned_steps <= _FULL_STEPS:
        raise ValueError("Expected 1 to 400 planned steps")
    if len(frames) > planned_steps:
        raise ValueError("More STEP frames than planned")
    if initial is None:
        if frames:
            raise ValueError("Cannot score steps without a RESET frame")
        trajectory = []
        spec = task_spec(task)
    else:
        trajectory = [initial, *frames]
        shot, radial = initial["shot"], initial["radial"]
        if any((f["task"], f["shot"], f["radial"]) != (task, shot, radial) for f in trajectory):
            raise ValueError("Inconsistent task, shot or radial coordinate")
        spec = task_spec(task, shot=shot, radial=radial)
    hits, first, longest = _timing(frames, "in_band")
    failed = any(f["failure"] for f in trajectory)
    violations = [i for i, f in enumerate(trajectory) if not f["current_ok"]]
    passed = None
    if planned_steps == _FULL_STEPS:
        passed = (
            status == "completed"
            and len(frames) == _FULL_STEPS
            and not violations
            and not failed
            and hits >= spec["min_in_band_steps"]
        )

    metrics = {}
    for key in spec["tolerances"]:
        values = [f["errors"][key] for f in frames if f["errors"][key] is not None]
        metrics[key] = {
            "valid_steps": len(values),
            "mae": fmean(values) if values else None,
            "rmse": math.hypot(*values) / math.sqrt(len(values)) if values else None,
            "max_error": max(values, default=None),
            "in_band_fraction": sum(f["within"][key] for f in frames) / planned_steps,
        }
    result = {
        "passed": passed,
        "initial_in_band": initial["in_band"] if initial else None,
        "in_band_fraction": hits / planned_steps,
        "in_band_ms": hits,
        "first_in_band_ms": first,
        "longest_in_band_ms": longest,
        "current_ok": not violations if initial else None,
        "current_violation_frames": len(violations),
        "first_current_violation_ms": violations[0] if violations else None,
        "metrics": metrics,
    }
    if task == "T3":
        # Topology alone does not imply correct position, flux or plasma current.
        count, first_x, longest_x = _timing(frames, "four_x_valid")
        result.update(
            initial_four_x_valid=initial["four_x_valid"] if initial else None,
            four_x_valid_ms=count,
            first_four_x_valid_ms=first_x,
            longest_four_x_valid_ms=longest_x,
        )
    return result
