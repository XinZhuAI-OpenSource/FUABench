"""Offline tests. The competition checkout is optional; TCP and Docker are never used."""

from __future__ import annotations

import json
import math
from unittest.mock import Mock

import numpy as np
import pytest

from plasma_bench.hfm.client import CHANNELS, HFM, HIGH, LOW, Frame


def test_voltage_schema():
    assert CHANNELS == ("CS", "PS1-2", "PS3-4", "PS5-6", "PS7-8", "PS9-10", "VS")
    assert LOW == (-1499, -230, -172, -172, -348, -348, -270)
    assert HIGH == (100, 230, 172, 172, 348, 348, 270)


@pytest.mark.parametrize(
    "options",
    [
        {"task": "unknown"},
        {"task": "T4"},
        {"port": 0},
        {"shot": "not_a_shot"},
        {"max_steps": 0},
        {"pid_z": 1},
        {"seed": -1},
        {"seed": 2**32},
    ],
)
def test_invalid_before_contact(options):
    params = dict(port=2272, shot="23372", seed=1, max_steps=3)
    with pytest.raises(ValueError):
        HFM(**{**params, **options})


def _raw(step=0):
    return {
        "Ip": 400000.0 + step,
        "Z": -0.015 + step / 1e3,
        "Rmin": 0.29,
        "Rmax": 1.29,
        "kappa": 1.8,
        "I_PF": [float(step)] * 12,
        "FB": 2 * math.pi,
        "nX": 4,
        "rX": [0.63, 0.62, 0.71, 0.72, 0.0, 0.0],
        "zX": [-1.0, 1.0, 1.3, -1.3, 0.0, 0.0],
        "FX": [2 * math.pi * v for v in (1.0, 2.0, 3.0, 4.0, 0.0, 0.0)],
        "rB": [0.8 if i in (8, 24) else i for i in range(32)],
        "R": 0.8,
        "zB": list(range(32)),
        "is_failure": False,
    }


@pytest.fixture
def make_env(monkeypatch):
    sessions = []

    def build(**kwargs):
        params = dict(port=2272, shot="23372", seed=107, max_steps=12)
        env = HFM(**{**params, **kwargs})
        sessions.append(env)
        engine = env._engine
        monkeypatch.setattr(engine, "reset", Mock(side_effect=_raw))
        wire = Mock(side_effect=lambda action: _raw(wire.call_count))
        monkeypatch.setattr(engine, "step", wire)
        return env, wire

    yield build
    for env in sessions:
        env.close()


@pytest.mark.parametrize(
    "task,shot,z,pid",
    [
        ("T1", "23372", -0.015, True),
        ("T1", "21747_lin", -0.005, False),
        ("T1", "23372", -0.015, False),
        ("T1", "21747_lin", -0.005, True),
        ("T2", "23372", -0.015, True),
        ("T2", "21747_lin", -0.005, True),
        ("T3", "23372", -0.015, True),
        ("T3", "21747_lin", -0.005, True),
    ],
)
def test_official_configuration_and_parser(make_env, task, shot, z, pid):
    env, wire = make_env(task=task, shot=shot, pid_z=pid)
    info = env.metadata
    assert info["z_target"] == z
    assert info["fge_init_config"]["use_pid_z"] is pid
    assert info["project"] == ("hfm_xpt_control" if task == "T3" else "hfm_control")
    assert info["measurement_operators"][1]["params"]["delay_steps"] == 6
    assert info["fge_init_config"]["LX_addr"].endswith(f"ini_{shot[:5]}_300_v4.mat")
    assert info["fge_init_config"]["Lp_scale"] == (0.7 if shot == "23372" else 1.0)
    assert env._engine.init_config == info["fge_init_config"]
    info["fge_init_config"].clear()
    assert env.metadata["fge_init_config"]
    frame = env.reset()
    assert frame.urec is None and frame.psm_v is None
    assert frame.truth["x_valid"] == [1, 1, 1, 1]
    assert frame.truth["x_r"] == [0.71, 0.62, 0.63, 0.72]
    assert frame.truth["x_fx"] == pytest.approx([3.0, 2.0, 1.0, 4.0])
    assert frame.truth["FB"] == pytest.approx(1.0)
    assert frame.truth["lcfs_r"] == [0.0, 4.0, 0.8, 12.0, 16.0, 20.0, 0.8, 28.0]
    assert "R" not in frame.measured and "R" not in frame.truth
    json.dumps(frame.measured, allow_nan=False)
    assert not wire.called


def test_measurement_delay_and_noise_are_applied_at_reset_and_step(make_env):
    env, wire = make_env()
    state = np.random.get_state()
    reset = env.reset()
    np.testing.assert_array_equal(np.random.get_state()[1], state[1])
    assert reset.truth["Ip"] == 400000.0
    assert reset.measured["Ip"] == pytest.approx(np.random.RandomState(107).normal(400000.0, 6000.0))
    assert reset.measured["Z"] == reset.truth["Z"]
    assert reset.measured["FB"] != reset.truth["FB"]
    for i in range(1, 7):
        f = env.step([0.0] * 7)
        assert f.measured == reset.measured
        assert f.truth["Ip"] == 400000 + i
    next_measured = env.step([0.0] * 7).measured
    assert next_measured["Z"] == _raw(1)["Z"]
    assert next_measured["I_PF"] == [1.0] * 12
    assert env.reset() == reset
    wire.reset_mock()
    for i in range(7):
        np.random.random(37)
        obs = env.step([0.0] * 7)
    assert obs.measured == next_measured


def test_seven_requests_expand_to_twelve_and_slew_before_psm(make_env):
    env, wire = make_env(max_steps=2)
    env.reset()
    for bad in ([0.0] * 6, [False] * 7, [101.0] + [0.0] * 6, [float("nan")] * 7):
        with pytest.raises(ValueError):
            env.step(bad)
    assert not wire.called
    first = env.step([-50, 10, 20, 30, 40, 50, 270])
    assert first.urec == pytest.approx([-50, 10, 10, 20, 20, 30, 30, 40, 40, 50, 50, 80])
    assert first.psm_v == wire.call_args.args[0].tolist()
    assert first.psm_v[0] == pytest.approx(0.958 * -50 + 113)
    assert first.psm_v[-1] == pytest.approx(80)
    second = env.step([0.0] * 6 + [-270])
    assert second.psm_v[-1] == pytest.approx(80 * math.cos(math.radians(7.2)))
    with pytest.raises(RuntimeError):
        env.step([0.0] * 7)
    assert wire.call_count == 2
    env.reset()
    assert env.step([0.0] * 6 + [-270]).urec[-1] == pytest.approx(-80.0)
    env.close()
    with pytest.raises(RuntimeError):
        env.reset()


@pytest.mark.parametrize(
    "response,reason",
    [
        (ConnectionError("lost STEP"), "simulator_error"),
        ({"is_failure": True}, "physical_failure"),
        ({"Ip": 400000.0}, "simulator_error"),
        (dict(_raw(), R=0.801), "simulator_error"),
        ({k: v for k, v in _raw().items() if k != "rB"}, "simulator_error"),
    ],
)
def test_terminal_step_never_replays_or_duplicates_previous_state(make_env, response, reason):
    env, wire = make_env()
    env.reset()
    wire.side_effect = [response]
    assert env.step([0.0] * 7) == Frame(None, None, terminal=reason)
    with pytest.raises(RuntimeError):
        env.step([0.0] * 7)
    assert wire.call_count == 1
