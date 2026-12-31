"""Local score fixtures in the competition predictor's parsed physical units."""

import json
import math

import numpy as np
import pytest

from plasma_bench.hfm.tasks import TASKS, evaluate, summarize, task_spec


def diverted(**extra):
    return dict(
        {
            "Ip": 400000.0,
            "Rmin": 0.29,
            "Rmax": 1.29,
            "R": 0.84,
            "Z": -0.015,
            "kappa": 1.8,
            "I_PF": [0.0] * 12,
        },
        **extra,
    )


def xpt(**extra):
    return diverted(
        **dict(
            {
                "Rmin": 0.29738,
                "Rmax": 1.25455,
                "x_r": [0.70368, 0.62747, 0.62392, 0.70334],
                "x_z": [1.30934, 1.01523, -1.01825, -1.30857],
                "x_fx": [0.25] * 4,
                "FB": 0.25,
                "x_valid": np.ones(4),
            },
            **extra,
        )
    )


def test_catalog_and_public_targets_do_not_mutate_grading():
    assert set(TASKS) == {"T1", "T2", "T3"}
    json.dumps(TASKS, allow_nan=False)
    public = task_spec("T3")
    public["targets"]["x_r"][0] = -1
    assert task_spec("T3")["targets"]["x_r"][0] == 0.70368
    assert all(error == 0 for error in evaluate("T3", xpt())["errors"].values())
    assert task_spec("T2")["targets"] == {"Ip": 400000, "Rmin": 0.29, "Rmax": 1.29, "kappa": 1.8}


def test_t3_distinguishes_topology_from_simultaneous_target_tracking():
    two = evaluate("T3", xpt(x_valid=[0, 1, 1, 0]))
    four = evaluate("T3", xpt(Ip=301000))
    perfect = evaluate("T3", xpt())
    stats = summarize("T3", [two, four, perfect, two, four], planned_steps=5, status="completed", initial=two)
    assert not stats["initial_four_x_valid"]
    assert stats["first_four_x_valid_ms"] == 2
    assert stats["four_x_valid_ms"] == 3
    assert stats["longest_four_x_valid_ms"] == 2
    assert stats["in_band_ms"] == 1 and stats["first_in_band_ms"] == 3
    assert stats["passed"] is None


@pytest.mark.parametrize("key,far", [("Rmin", 0.32), ("Z", 0.1), ("Ip", 300000)])
def test_t1_geometry_requires_radius_z_and_current_together(key, far):
    good = diverted(Rmin=0.28, Rmax=1.30, R=1.0)
    frame = evaluate("T1", good, radial="Rc")
    assert set(frame["errors"]) == {"Rc", "Z", "Ip"}
    assert frame["in_band"]
    assert not evaluate("T1", diverted(**{key: far}), radial="Rc")["in_band"]


def test_axis_and_geometric_centre_are_never_interchanged():
    spec = task_spec("T1")
    assert spec["targets"] == {"R": 0.840, "Z": -0.015, "Ip": 400000}
    assert spec["tolerances"] == {"R": 0.010, "Z": 0.005, "Ip": 15000}
    assert "Rc_definition" not in spec
    assert not evaluate("T1", diverted(R=None))["in_band"]
    assert not evaluate("T1", diverted(R=0.85744))["in_band"]
    assert evaluate("T1", diverted(R=0.85744), radial="Rc")["in_band"]
    frame = evaluate("T1", dict(spec["targets"], I_PF=np.zeros(12)))
    assert frame["in_band"]
    stats = summarize("T1", [frame], planned_steps=1, status="completed", initial=frame)
    assert stats["metrics"]["R"]["mae"] == 0


@pytest.mark.parametrize("shot,expected", [(23372, -0.015), ("21747_lin", -0.005), (21747, -0.005)])
def test_z_targets_follow_equilibrium(shot, expected):
    assert task_spec("T1", shot=shot)["targets"]["Z"] == expected
    assert evaluate("T1", diverted(Z=expected + 0.005), shot=shot)["in_band"]
    assert not evaluate("T1", diverted(Z=expected + 0.005001), shot=shot)["in_band"]


@pytest.mark.parametrize(
    "key,value",
    [
        ("Ip", 385000),
        ("Rmin", 0.31),
        ("Rmax", 1.32),
        ("kappa", 1.88),
    ],
)
def test_t2_uses_inclusive_scalar_boundaries(key, value):
    assert evaluate("T2", diverted(**{key: value}))["in_band"]
    beyond = value + (-0.001 if key == "Ip" else 0.001)
    assert not evaluate("T2", diverted(**{key: beyond}))["in_band"]


@pytest.mark.parametrize("group,slot,bound", [("primary", 1, 0.03), ("secondary", 3, 0.05)])
def test_xpt_rms_distance_and_parsed_flux(group, slot, bound):
    obs = xpt()
    # One X point lies farther than the tolerance but the upper/lower RMS is exact.
    obs["x_r"][slot] += bound * 0.6 * math.sqrt(2)
    obs["x_z"][slot] -= bound * 0.8 * math.sqrt(2)
    obs["x_fx"][slot] -= 0.0002 * math.sqrt(2)
    frame = evaluate("T3", obs)
    assert frame["in_band"]
    assert frame["errors"][group + "_position"] == pytest.approx(bound)
    assert frame["errors"][group + "_flux"] == pytest.approx(0.0002)
    obs["x_fx"][slot] -= 0.00001
    assert not evaluate("T3", obs)["in_band"]
    obs["x_fx"][slot] = obs["FB"]
    obs["x_r"][slot] += 0.00001
    assert not evaluate("T3", obs)["in_band"]


@pytest.mark.parametrize("slot", range(4))
def test_xpt_missing_slot_cannot_succeed_or_bias_valid_error_statistics(slot):
    obs = xpt()
    obs["x_valid"][slot] = 0
    missing = evaluate("T3", obs)
    good = evaluate("T3", xpt())
    assert not missing["in_band"]
    group = "primary" if slot in (1, 2) else "secondary"
    assert missing["errors"][group + "_position"] is None
    assert missing["errors"][group + "_flux"] is None
    stats = summarize("T3", [missing, good], planned_steps=2, status="completed", initial=missing)
    assert stats["in_band_fraction"] == 0.5
    assert stats["metrics"][group + "_position"]["valid_steps"] == 1
    assert stats["metrics"][group + "_flux"]["in_band_fraction"] == 0.5
    assert stats["first_in_band_ms"] == 2 and not stats["initial_in_band"]


@pytest.mark.parametrize(
    "key,bad",
    [
        ("FB", None),
        ("x_fx", [np.nan] * 4),
        ("x_valid", [1, 1]),
        ("x_r", [None] * 4),
        ("x_z", [float("inf")] * 4),
        ("Ip", float("nan")),
        ("Rmin", False),
    ],
)
def test_missing_metrics_never_pass_and_are_json_serializable(key, bad):
    frame = evaluate("T3", xpt(**{key: bad}))
    assert not frame["in_band"]
    stats = summarize("T3", [frame], planned_steps=400, status="physical_failure", initial=frame)
    assert not stats["passed"]
    json.dumps([frame, stats], allow_nan=False)


@pytest.mark.parametrize("slot", range(12))
def test_every_coil_checked_even_at_reset(slot):
    limits = [30000] + [12000] * 10 + [4000]
    good = evaluate("T2", diverted(I_PF=limits))
    assert good["current_ok"]
    limits[slot] *= -1
    limits[slot] -= 1
    over = evaluate("T2", diverted(I_PF=limits))
    assert over["in_band"] and not over["current_ok"]
    assert over["current_violations"] == [list(task_spec("T2")["current_limits_A"])[slot]]
    for first, steps, expected in [(over, [good] * 400, 0), (good, [good] * 399 + [over], 400)]:
        stats = summarize("T2", steps, planned_steps=400, status="completed", initial=first)
        assert stats["first_current_violation_ms"] == expected
        assert not stats["passed"] and not stats["current_ok"]


@pytest.mark.parametrize("task,required", [("T1", 300), ("T2", 300), ("T3", 151)])
def test_full_horizon_threshold_is_cumulative_and_reset_is_excluded(task, required):
    obs = xpt() if task == "T3" else diverted()
    good = evaluate(task, obs)
    bad = evaluate(task, dict(obs, Rmin=0.7, R=0.70))
    steps = [good] * 50 + [bad] * (400 - required) + [good] * (required - 50)
    stats = summarize(task, steps, planned_steps=400, status="completed", initial=good)
    assert stats["passed"] and stats["in_band_ms"] == required
    assert stats["longest_in_band_ms"] == required - 50
    assert stats["in_band_fraction"] == required / 400
    steps[0] = bad
    assert not summarize(task, steps, planned_steps=400, status="completed", initial=good)["passed"]


def test_incomplete_or_interrupted_trajectories_do_not_pass():
    good = evaluate("T2", diverted())
    for n, planned, reason, expected in [
        (399, 399, "completed", None),
        (350, 400, "physical_failure", False),
        (400, 400, "model_error", False),
        (399, 400, "completed", False),
    ]:
        stats = summarize("T2", [good] * n, planned_steps=planned, status=reason, initial=good)
        assert stats["passed"] is expected
        assert stats["in_band_fraction"] == n / planned
    stats = summarize("T2", [], planned_steps=400, status="simulator_error", initial=None)
    assert not stats["passed"] and stats["current_ok"] is None
    assert stats["in_band_ms"] == 0 and stats["first_in_band_ms"] is None
    with pytest.raises(ValueError):
        summarize("T2", [good] * 2, planned_steps=1, status="completed", initial=good)
    with pytest.raises(ValueError):
        summarize("T3", [good], planned_steps=1, status="completed", initial=good)
