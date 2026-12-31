"""T4 contract checks with synthetic HFM packets and an offline text provider."""

import json
import math

import pytest

from plasma_bench.hfm.journal import Journal
from plasma_bench.providers import Completion, Provider, ProviderError
from plasma_bench.ramp import SHOTS, Case, RampEnv, cases_for, describe, environment, run_session
from plasma_bench.ramp.plan import FIELDS, HIGH, LOW
from plasma_bench.ramp.scoring import evaluate


def packet(i=0):
    return dict(
        Ip=320000 + i * 1000,
        Rmin=0.27,
        Rmax=1.13,
        kappa=1.6,
        Z=-0.015,
        is_failure=0,
        I_PF=[4500] * 11 + [1200],
        private_extra="never sent",
    )


@pytest.fixture
def wire(monkeypatch):
    class Connection:
        instances = []
        response = staticmethod(packet)

        def __init__(self, port, init):
            assert port == 5558
            self.init = init
            self.sent, self.closed = [], False
            self.instances.append(self)

        def reset(self):
            self.sent.clear()
            return self.response(0)

        def step(self, volts):
            self.sent.append(volts)
            return self.response(len(self.sent))

        def close(self):
            self.closed = True

    monkeypatch.setattr(environment, "HFMConnection", Connection)
    return Connection


def test_profiles_and_absolute_time():
    cases = cases_for(SHOTS, [107], ["A2"])
    assert [case.max_steps for case in cases] == [350, 350]
    assert [case.track for case in cases] == ["ramp", "ramp"]
    assert describe(cases)["max_decisions"] == 2 * 88
    assert [tuple(c.init_config[k] for k in ("signeo", "bp", "q0")) for c in cases] == [
        (7.7e6, 0.15, 2.64),
        (7.2e6, 0.04, 2.62),
    ]
    final = dict(Ip=500.0, Rmin=0.29, Rmax=1.26, kappa=1.85)
    for c in cases:
        assert c.init_config["use_pid_z"] is True and c.init_config["z_target"] == -0.015
        assert c.init_config["LX_addr"].endswith(f"/ini_{c.shot}_v4.mat")
        assert c.reference(c.max_steps) == c.reference(c.max_steps + 10) == final
        assert c.reference(0) == dict(Ip=320.0, Rmin=0.27, Rmax=1.13, kappa=1.6)
        assert c.reference(50)["Rmin"] == 0.27 and c.reference(90)["kappa"] == 1.85
        assert c.reference(120)["Ip"] == 475.0
        assert c.reference(150) == dict(final, Rmax=pytest.approx(1.13 + 0.13 * 150 / 170))
        assert c.reference(170) == final


@pytest.mark.parametrize(
    "kwargs",
    [
        {"shot": "20440_300"},
        {"seed": -1},
        {"seed": True},
        {"profile": "unknown"},
        {"strategy": "bad"},
        {"max_steps": 0},
        {"max_steps": 351},
        {"max_steps": 1.0},
    ],
)
def test_invalid_conditions_rejected(kwargs):
    with pytest.raises(ValueError):
        Case(**dict(dict(shot="21316_150", seed=0, strategy="A1"), **kwargs))


def test_psm_and_sensor_clock(wire):
    noisy, clean = [RampEnv(Case("21311_150", 123, "A1", profile=p), port=5558) for p in ("high", "zero")]
    init = noisy.reset()
    clean.reset()
    assert list(init.measured.values()) == pytest.approx(
        [312.10450189579433, 0.2845272920067474, 1.139126274687617, 1.5814384819848546]
    )
    assert init.psm_v is None and init.urec is None and not noisy.conn.sent
    for step in range(1, 9):
        row = list(LOW if step == 1 else HIGH)
        a, b = noisy.step(row), clean.step(row)
        assert a.psm_v == b.psm_v == noisy.conn.sent[-1]
        assert a.delay_ms == b.delay_ms
        assert a.score == b.score
        assert a.truth["Ip"] == 320 + step
        assert b.measured["Ip"] == 320 + step
        assert (a.measured == init.measured) is (step <= 6)
        if step == 1:
            assert a.psm_v == pytest.approx(
                [
                    -1501.0,
                    *[-183.0148] * 2,
                    *[-144.3624] * 2,
                    *[-165.5427] * 2,
                    *[-296.4639] * 2,
                    *[-266.3457] * 2,
                    -80.0,
                ]
            )
        if step == 4:
            assert a.urec[1] == pytest.approx(-231 * math.cos(math.radians(7.2)))
            assert a.urec[2] == -231
            assert a.psm_v[-1] == a.urec[-1] == pytest.approx(-77.4866528902905)
    assert noisy.reset().measured == init.measured


def test_quality_and_limits():
    goal = Case("21316_150", 1, "A1").reference(350)
    exact = dict(goal, I_PF=[0] * 12)
    score = evaluate(exact, goal)
    assert score["reward"] == 0.01 and score["in_band"]
    assert evaluate(dict(exact, Ip=550.0), goal)["tracking_quality"] == pytest.approx(0.82)
    assert evaluate(dict(exact, I_PF=[44100] + [0] * 11), goal)["reward"] == pytest.approx(0.0091)
    score = evaluate(dict(exact, Rmax=1.30), goal)
    assert score["geometry_quality"] == pytest.approx(-0.5 * math.log((math.exp(-2) + math.exp(-0.2)) / 2))
    assert score["tracking_quality"] == pytest.approx(0.4 + 0.6 * score["geometry_quality"])
    limits = [45000, *[14000] * 10, 4000]
    assert evaluate(dict(exact, I_PF=limits), goal)["current_ok"]
    for k in range(12):
        currents = limits.copy()
        currents[k] = -currents[k] - 1
        score = evaluate(dict(exact, I_PF=currents), goal)
        assert not score["current_ok"] and not score["in_band"] and score["reward"] == -5.0


def records(journal, name):
    return [json.loads(line) for line in (journal.path / (name + ".jsonl")).read_text().splitlines()]


def zeros(*, system, payload):
    return Completion(json.dumps({"volts_V": [[0] * 7] * payload["horizon"]}))


@pytest.mark.parametrize("strategy,count", [("A1", 9), ("A2", 3), ("A3", 3)])
def test_requests_receive_only_public_data(tmp_path, wire, strategy, count):
    cases = cases_for(["21311_150"], [17], [strategy], 9, noise="zero")
    journal = Journal(tmp_path, dict(plan=describe(cases)))
    seen = []

    def decide(*, system, payload):
        seen.append(json.loads(json.dumps(payload)))
        assert all(k not in system for k in ("522", "policy", "checkpoint", "expert"))
        return Completion(json.dumps({"volts_V": [[i + 1] * 7 for i in range(payload["horizon"])]}))

    run_session(cases, journal, Provider(decide), port=5558)
    assert journal.closed and journal.cases[0]["steps"] == 9 and journal.cases[0]["passed"] is None
    assert len(seen) == journal.cases[0]["decisions"] == count
    assert [v["request"] for v in records(journal, "decisions")] == seen
    assert len(wire.instances[0].sent) == 9 and wire.instances[0].closed
    assert seen[0]["history"] == [seen[0]["history"][0]] * 11
    assert seen[0]["history"][0]["previous_request_V"] == [0.0] * 7
    assert seen[-1]["step"] == 8 and seen[-1]["history"][-1]["measured"]["Ip"] == 328.0
    assert seen[-1]["history"][-1]["previous_request_V"] == [4.0 if strategy == "A2" else 1.0] * 7
    for request in seen:
        assert len(request["history"]) == 11
        assert request["future_targets"] == [cases[0].reference(request["step"] + i) for i in range(1, 11)]
        for row in request["history"]:
            assert set(row) == {"measured", "target", "previous_request_V"}
            assert set(row["measured"]) == set(row["target"]) == set(FIELDS)
        assert not any(
            k in json.dumps(request)
            for k in ("I_PF", "truth", "score", "reward", "never sent", "seed", "psm", "522", "checkpoint")
        )
    steps = records(journal, "steps")
    assert len(steps) == 10 and steps[0]["time_ms"] == 150 and steps[-1]["time_ms"] == 159
    assert steps[-1]["truth"]["Ip"] == 329 and steps[-1]["truth"]["I_PF"][-1] == 1200
    assert journal.cases[0]["cumulative_reward"] == pytest.approx(
        sum(s["score"]["reward"] for s in steps[1:])
    )


@pytest.mark.parametrize(
    "reply",
    [
        {"volts_V": [[True] * 7]},
        {"volts_V": [[0] * 6]},
        {"volts_V": [[501] + [0] * 6]},
        {"volts_V": [[0] * 6 + [81]]},
        {"volts_V": [[0] * 7], "extra": 1},
        {"volts_V": [[math.nan] * 7]},
    ],
)
def test_invalid_decisions_are_never_applied(tmp_path, wire, reply):
    cases = cases_for(SHOTS[:2], [0], ["A1"])
    journal = Journal(tmp_path, dict(plan=describe(cases)))
    with pytest.raises(ProviderError):
        run_session(cases, journal, Provider(lambda **kw: Completion(json.dumps(reply))), port=5558)
    assert journal.closed and journal.cases[0]["status"] == "model_error"
    assert len(wire.instances) == 1 and wire.instances[0].closed and not wire.instances[0].sent


@pytest.mark.parametrize("terminal", [{"is_failure": 1}, dict(packet(), I_PF=[14001] * 12)])
def test_physical_failure_is_not_reused_or_scaled(tmp_path, wire, terminal):
    wire.response = staticmethod(lambda i: terminal if i == 2 else packet(i))
    cases = cases_for(SHOTS[:2], [0], ["A2"], 5)
    journal = Journal(tmp_path, dict(plan=describe(cases)))
    run_session(cases, journal, Provider(zeros), port=5558)
    assert len(journal.cases) == 2
    for result in journal.cases:
        assert result["status"] == "physical_failure" and result["steps"] == 2
        assert result["cumulative_reward"] == pytest.approx(-4.99)
        assert result["current_ok"] is (None if terminal.get("is_failure") else False)
        assert result["in_band_fraction"] == 0.2 and result["metrics"]["Ip"]["valid_steps"] == 1
    assert records(journal, "steps")[2]["measured"] is None


@pytest.mark.parametrize("broken", [dict(packet(), I_PF=[0] * 11), dict(packet(), Ip=float("nan")), {}])
def test_bad_transport_is_not_a_physical_terminal(tmp_path, wire, broken):
    wire.response = staticmethod(lambda i: broken if i else packet())
    cases = cases_for(SHOTS[:1], [0], ["A3"], 4)
    journal = Journal(tmp_path, dict(plan=describe(cases)))
    with pytest.raises(ValueError):
        run_session(cases, journal, Provider(zeros), port=5558)
    assert len(wire.instances[0].sent) == 1 and wire.instances[0].closed
    assert journal.cases[0]["status"] == "simulator_error"
    assert journal.cases[0]["steps"] == journal.cases[0]["cumulative_reward"] == 0


@pytest.mark.parametrize("shot", list(SHOTS))
def test_full_episode_to_500_ms(tmp_path, wire, shot):
    case = Case(shot, 22, "A3")

    def follow(step):
        target = case.reference(step)
        return dict(packet(), **target) | {"Ip": target["Ip"] * 1000}

    wire.response = staticmethod(follow)
    journal = Journal(tmp_path, dict(plan=describe([case])))
    run_session([case], journal, Provider(zeros), port=5558)
    (result,) = journal.cases
    assert result["reason"] == "full_horizon"
    assert result["in_band_ms"] == result["steps"] == 500 - case.start_time_ms
    lengths = {"ramp": 150, "transition": 20, "flat_top": 180}
    assert {name: row["in_band_ms"] for name, row in result["phases"].items()} == lengths
    assert result["cumulative_reward"] == pytest.approx(0.01 * case.full_steps)
    assert result["mean_tracking_quality"] == 1.0 and result["current_ok"]
    assert result["decisions"] == math.ceil(case.full_steps / 4)
    assert records(journal, "steps")[-1]["time_ms"] == 500


def test_lost_steps_use_planned_phase_denominators():
    from plasma_bench.ramp.scoring import summarize

    goal = Case("21311_150", 1, "A1").reference(1)
    score = evaluate(dict(goal, I_PF=[0] * 12), goal)
    phases = summarize(score, [score] * 151 + [evaluate(None, goal)], 350)["phases"]
    assert phases["ramp"]["in_band_fraction"] == 1
    assert phases["transition"]["in_band_fraction"] == 1 / 20
    assert phases["flat_top"]["in_band_fraction"] == 0
    assert phases["flat_top"]["first_ms"] == 321
    short = summarize(score, [score] * 3, 3)["phases"]
    assert list(short) == ["ramp"] and short["ramp"]["last_ms"] == 153


def test_wire_initialization_and_failed_step_no_replay(monkeypatch):
    from io import BytesIO
    from unittest.mock import Mock

    sock = Mock()
    # Missing response after STEP means its effect is uncertain.
    sock.makefile.return_value = BytesIO(("INIT_OK\n" + json.dumps(packet()) + "\n").encode())
    connect = Mock(return_value=sock)
    monkeypatch.setattr("socket.create_connection", connect)
    case = Case("21311_150", 7, "A1")
    env = RampEnv(case, port=5558)
    env.reset()
    with pytest.raises(ConnectionError):
        env.step([0] * 7)
    with pytest.raises(RuntimeError):
        env.step([0] * 7)
    env.close()
    connect.assert_called_once()
    assert connect.call_args.args[0] == ("127.0.0.1", 5558)
    commands = b"".join(c.args[0] for c in sock.sendall.call_args_list).decode().splitlines()
    assert commands == ["INIT", commands[1], "RESET", "STEP", commands[4], "EXIT"]
    assert json.loads(commands[1]) == case.init_config
    assert list(map(float, commands[4].split())) == [
        -64.0,
        *[-4.3825] * 2,
        *[-6.9658] * 2,
        *[-8.9258] * 2,
        *[3.5469] * 2,
        *[27.7839] * 2,
        0.0,
    ]
    sock.close.assert_called_once()
