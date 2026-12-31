"""T4 truth-only tracking quality and physical safety checks."""

from __future__ import annotations

import math
from statistics import fmean

import numpy as np

from .plan import BAD, FIELDS, GOOD, LIMITS_A


def _quality(error, good, bad):
    z = np.log(19.0) * (np.asarray(error) - good) / (np.asarray(bad) - good)
    return np.minimum(1.0, 2.0 * np.exp(-np.logaddexp(0.0, z)))


def evaluate(truth: dict | None, target: dict) -> dict:
    """A failed STEP receives exactly -5, even if HFM provided no valid state."""
    if truth is None:
        return dict(failure="hfm_failure", current_ok=None, in_band=False, reward=-5.0)
    utilization = float(np.max(np.abs(truth["I_PF"]) / list(LIMITS_A.values())))
    return evaluate_with_utilization(truth, target, utilization)


def evaluate_with_utilization(truth: dict, target: dict, utilization: float) -> dict:
    """Score validated signals and the peak absolute coil current to limit ratio."""
    if not math.isfinite(utilization) or utilization < 0:
        raise ValueError("Invalid peak current utilization")
    if utilization > 1:
        return dict(
            failure="coil_current_limit",
            current_ok=False,
            in_band=False,
            reward=-5.0,
            current_utilization=utilization,
        )
    errors = {k: abs(truth[k] - target[k]) for k in FIELDS}
    within = {k: errors[k] <= limit + 1e-14 for k, limit in zip(FIELDS, GOOD)}
    ip, rmin, rmax, kappa = _quality(list(errors.values()), GOOD, BAD)
    geometry = float(-np.logaddexp(np.log(0.5) - 2 * rmin, np.log(0.5) - 2 * rmax) / 2)
    tracking = float(0.60 * geometry + 0.20 * ip + 0.20 * kappa)
    coil_cost = float(1.0 - _quality(utilization, 0.85, 0.98))
    # Only strictly bounded requests are accepted, so out-of-bounds cost is zero.
    return dict(
        failure=None,
        errors=errors,
        within=within,
        in_band=all(within.values()),
        current_ok=True,
        current_utilization=utilization,
        coil_cost=coil_cost,
        geometry_quality=geometry,
        tracking_quality=tracking,
        reward=0.01 * (tracking - 0.1 * coil_cost),
    )


def _phase_scores(scores, start_time_ms, planned_steps):
    """Partition STEP end times. A 300 ms reset starts on the final Rmax."""
    intervals = (("ramp", 150, 300), ("transition", 300, 320), ("flat_top", 320, 500))
    if start_time_ms == 300:
        intervals = (("flat_top", 300, 500),)
    phases = {}
    for name, begin, end in intervals:
        end = min(end, start_time_ms + planned_steps)
        if end <= begin:
            break
        rows = scores[begin - start_time_ms : end - start_time_ms]
        hits = sum(s["in_band"] for s in rows)
        phases[name] = dict(
            first_ms=begin + 1,
            last_ms=end,
            planned_steps=end - begin,
            steps=len(rows),
            in_band_ms=hits,
            in_band_fraction=hits / (end - begin),
        )
    return phases


def summarize(initial, scores, planned_steps, *, start_time_ms=150):
    """Exclude RESET from tracking. A failed or missing frame cannot earn time in band."""
    valid = [s for s in scores if not s["failure"]]
    metrics = {}
    for key in FIELDS:
        values = [s["errors"][key] for s in valid]
        metrics[key] = dict(
            valid_steps=len(values),
            mae=fmean(values) if values else None,
            rmse=math.hypot(*values) / math.sqrt(len(values)) if values else None,
            max_error=max(values, default=None),
            in_band_fraction=sum(s["within"][key] for s in valid) / planned_steps,
        )
    flags = [s["current_ok"] for s in [initial, *scores] if s is not None]
    current_ok = False if False in flags else (True if flags and None not in flags else None)
    hits = sum(s["in_band"] for s in valid)
    # The task defines no pass threshold. Report the grouped reward and the time
    # spent meeting all four "good" tracking thresholds on the planned horizon.
    return dict(
        passed=None,
        current_ok=current_ok,
        current_violation_frames=flags.count(False),
        in_band_ms=hits,
        in_band_fraction=hits / planned_steps,
        metrics=metrics,
        phases=_phase_scores(scores, start_time_ms, planned_steps),
        mean_tracking_quality=fmean(s["tracking_quality"] for s in valid) if valid else None,
        cumulative_reward=math.fsum(s["reward"] for s in scores),
    )
