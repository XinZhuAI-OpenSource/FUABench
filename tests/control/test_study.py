"""Public task identities and preflight checks that require no simulator or account."""

import json
import subprocess
import sys
from collections import Counter
from itertools import product
from pathlib import Path

import pytest

from plasma_bench import cli
from plasma_bench.prompts import instructions
from plasma_harness.prompts import render
from plasma_harness.study import CLIENTS, TASKS, build_case, describe, roster, select


def command(*args):
    return cli.execute(cli.parser().parse_args(["control", *args]))


def test_roster_matches_client_study():
    study = describe(roster())
    assert TASKS == ("T1", "T2", "T3", "T4")
    assert study["task_schema"] == "control-v1"
    assert study["by_client"] == {"codex-cli": 360, "deepseek-harness": 216}
    assert study["by_task"] == dict.fromkeys(TASKS, 144)
    assert study["episodes"] == 576 and study["max_decisions"] == 139536
    rows = study["roster"]
    assert study["equilibrium_time_ms"] == {"I1": 300, "I2": 300, "I3": 150, "I4": 150}
    assert all(row["registered"] for row in rows)
    assert len({row["prompt_sha256"] for row in rows}) == 24
    assert len({row["system_sha256"] for row in rows}) == 6
    assert Counter(row["profile"] for row in rows) == {"high": 432, "half": 72, "zero": 72}
    assert Counter(row["seed_set"] for row in rows) == {"seed01": 192, "seed02": 192, "seed03": 192}

    high = [("A1", "high"), ("A2", "high"), ("A3", "high")]
    conditions = [
        ("codex-cli", "0.177.3", ("ultra", "max", "xhigh"), high + [("A1", "half"), ("A1", "zero")]),
        ("deepseek-harness", "0.3.0rc2", ("max", "high", "low"), high),
    ]
    cases = list(product(("T1", "T2", "T3"), ("23372", "21747_lin")))
    cases += [("T4", "21311_150"), ("T4", "21316_150")]
    expected = {
        (client, version, effort, strategy, profile, seed_set, task, shot)
        for client, version, efforts, pairs in conditions
        for effort, (strategy, profile), seed_set, (task, shot) in product(
            efforts, pairs, ("seed01", "seed02", "seed03"), cases
        )
    }
    fields = ("client", "client_version", "effort", "strategy", "profile", "seed_set", "task", "shot")
    assert {tuple(row[key] for key in fields) for row in rows} == expected
    assert len(rows) == len(expected)
    run_fields = ("client", "effort", "strategy", "profile", "task", "shot", "seed")
    assert len({tuple(row[key] for key in run_fields) for row in rows}) == len(rows)


def test_offline_plan_points_to_simulator_contact(monkeypatch):
    monkeypatch.setenv("PATH", "")
    spec = command("plan", "--brief")["simulator"]
    assert set(spec) == {"backend", "image", "access_contact"}
    assert spec["access_contact"] == "yuewang@bza.edu.cn"
    assert spec["image"].startswith("sha256:")


@pytest.mark.parametrize(
    "filters,count",
    [
        ([], 576),
        (["--client", "codex-cli", "--strategy", "A1", "--profile", "high", "--seed-set", "seed01"], 24),
    ],
)
def test_study_dispatch_matches_plan(filters, count, monkeypatch, tmp_path):
    def capture(episodes, directory, *, timeout):
        return [episode.describe() for episode in episodes]

    monkeypatch.setattr("plasma_harness.engine.run", capture)
    plan = command("plan", *filters)
    assert plan["episodes"] == count
    args = ["study", *filters, "--execute", "--output-dir", str(tmp_path / "study"), "--max-episodes"]
    with pytest.raises(ValueError, match=f"cover all {count}"):
        command(*args, str(count - 1))
    assert command(*args, str(count)) == plan["roster"]


@pytest.mark.parametrize(
    "task,fields,steps,pid",
    [
        ("T1", ["R", "Z", "Ip"], 400, False),
        ("T2", ["Ip", "Rmin", "Rmax", "kappa"], 400, True),
        (
            "T3",
            [
                "Ip",
                "Rmin",
                "Rmax",
                "primary_position",
                "primary_flux",
                "secondary_position",
                "secondary_flux",
            ],
            400,
            True,
        ),
        ("T4", ["Ip", "Rmin", "Rmax", "kappa"], 350, True),
    ],
)
def test_task_semantics(task, fields, steps, pid):
    case = build_case(task)
    assert case.max_steps == steps and case.pid_z is pid
    assert list(case.spec()["tolerances"]) == fields
    assert case.spec()["units"]["Ip"] == ("kA" if task == "T4" else "A")
    assert render(case).startswith(f"Run {task} on EXL-50U shot {case.shot}, A1, up to {steps} steps.")
    assert ("four valid X-points" in render(case)) == (task == "T3")
    assert ("internal Z PID is disabled" in render(case)) == (task == "T1")
    assert ("future_targets" in instructions(case)) == (task == "T4")


@pytest.mark.parametrize(
    "profile,delay,word",
    [
        ("high", 6, "six-step delay"),
        ("half", 3, "three-step delay"),
        ("zero", 0, "no added noise or measurement delay"),
    ],
)
@pytest.mark.parametrize("task", TASKS)
def test_profile_contract(task, profile, delay, word):
    case = build_case(task, profile=profile)
    assert case.describe()["measurement_delay_steps"] == delay
    assert word in instructions(case)


def test_plan_and_preview_do_not_make_output_or_require_clients(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", "")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    single = ["run", "--client", "codex-cli", "--task", "T3", "--shot", "21747_lin"]
    row = command(*single)["roster"][0]
    assert row["seed_set"] == "seed01" and row["seed"] == 20201 and row["registered"] is True
    assert row["effort"] == "ultra"
    assert command(*single, "--seed-set", "seed02")["roster"][0]["seed"] == 20202
    assert command("plan", "--client", "deepseek-harness", "--task", "T4", "--brief")["episodes"] == 54
    args = [
        "study",
        "--task",
        "T2",
        "--client",
        "deepseek-harness",
        "--strategy",
        "A3",
        "--effort",
        "high",
        "--seed-set",
        "seed01",
    ]
    assert command(*args)["episodes"] == 2
    with pytest.raises(ValueError, match="cover"):
        command(*args, "--execute", "--max-episodes", "1", "--output-dir", str(tmp_path / "study"))
    assert not (tmp_path / "study").exists()
    with pytest.raises(ValueError):
        command("run", "--client", "codex-cli", "--task", "T2", "--effort", "low")
    with pytest.raises(ValueError):
        select(client="deepseek-harness", profile="half")
    with pytest.raises(ValueError):
        build_case("T3", "21311_150")
    with pytest.raises(ValueError):
        build_case("T4", steps=351)
    with pytest.raises(ValueError):
        build_case("unknown")


def test_control_entry_points_work_outside_checkout(tmp_path):
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    args = ["plan", "--brief", "--task", "T1", "--strategy", "A3"]
    primary = [sys.executable, "-I", str(scripts / "plasma_bench.py"), "control"]
    short = [sys.executable, "-I", str(scripts / "plasma_harness.py")]
    plans = [json.loads(subprocess.check_output(cmd + args, cwd=tmp_path)) for cmd in [primary, short]]
    assert plans[0] == plans[1] and plans[0]["episodes"] == 36
    assert set(plans[0]["by_client"]) == set(CLIENTS)


@pytest.mark.parametrize(
    "task,initial,shot,base",
    [("T1", "I1", "21747_lin", 20200), ("T3", "I2", "23372", 20100),
     ("T4", "I3", "21311_150", 30100), ("T4", "I4", "21316_150", 30200)],
)
def test_equilibrium_and_paired_seeds(task, initial, shot, base):
    for i, name in enumerate(("seed01", "seed02", "seed03"), 1):
        args = ("plan", "--task", task, "--seed-set", name)
        rows = command(*args, "--equilibrium", initial)["roster"]
        assert {r["equilibrium_time_ms"] for r in rows} == {150 if initial in ("I3", "I4") else 300}
        assert rows == command(*args, "--shot", shot)["roster"]
        assert {(r["initial_equilibrium"], r["shot"], r["seed_set"], r["seed"]) for r in rows} == {
            (initial, shot, name, base + i)
        }


def test_paper_equilibrium_must_match_task():
    with pytest.raises(ValueError):
        command("plan", "--task", "T4", "--equilibrium", "I1")
    with pytest.raises(ValueError):
        command("prompt", "--task", "T3", "--equilibrium", "I3")
    assert command("plan", "--seed-set", "seed0", "--brief")["by_seed_set"] == {"seed01": 192}
