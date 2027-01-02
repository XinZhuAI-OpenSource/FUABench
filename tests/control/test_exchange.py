"""End-to-end tests of the literal command boundary using synthetic measurements."""

import json
import secrets
import subprocess
import sys
from contextlib import contextmanager, nullcontext
from threading import Thread
from types import SimpleNamespace

import pytest

from plasma_bench.hfm import client as static
from plasma_bench.ramp import environment as ramp
from plasma_harness import clients, engine
from plasma_harness.bridge import read_request
from plasma_harness.clients.common import workspace
from plasma_harness.report import report
from plasma_harness.study import Episode, build_case


class Wire:
    def __init__(self, port, init_config):
        self.i = 0

    def reset(self):
        return dict(
            Ip=400_000 + self.i,
            Z=-0.015,
            Rmin=0.29,
            Rmax=1.29,
            kappa=1.8,
            I_PF=[0.0] * 12,
            FB=0.0,
            nX=0,
            rB=[0.84] * 32,
            zB=[0.0] * 32,
            is_failure=False,
            evaluator_only="sentinel",
        )

    def step(self, values):
        self.i += 1
        return self.reset()

    def close(self):
        pass


@pytest.fixture
def isolated(monkeypatch):
    monkeypatch.setattr(engine, "isolated_service", lambda *args, **kwargs: nullcontext(5558))
    monkeypatch.setattr(static, "HFMConnection", Wire)
    monkeypatch.setattr(ramp, "HFMConnection", Wire)
    monkeypatch.setattr(clients, "doctor", lambda *args, **kwargs: None)


def invoke(folder, *args, failed=False):
    proc = subprocess.run(
        [sys.executable, "-I", "control.py", *args], cwd=folder, capture_output=True, text=True, timeout=10
    )
    if failed:
        assert proc.returncode and "conflict" in proc.stderr
        return None
    assert proc.returncode == 0, proc.stderr
    assert not any(key in proc.stdout for key in ["sentinel", '"truth"', '"score"', '"reward"', '"seed"'])
    return json.loads(proc.stdout)


def fixture_client(monkeypatch, interact):
    """Use the real read-only control.py in a temporary directory. No model process."""

    @contextmanager
    def start(episode, session_id, directory):
        with workspace() as agent:
            errors = []

            def worker():
                try:
                    interact(agent)
                except BaseException as exc:
                    errors.append(exc)

            thread = Thread(target=worker)
            thread.start()
            yield SimpleNamespace(
                exchange=agent / "exchange",
                failure=lambda: "test_error" if errors else None,
                wait_for_exit=lambda: thread.join(10),
            )
            thread.join(10)
            meta = dict(
                session_id=session_id,
                client=episode.client,
                version=episode.describe()["client_version"],
                error=None,
                requests=0,
                exit_code=0,
                final_timeout=False,
            )
            (directory / "client.json").write_text(json.dumps(meta))
            assert not thread.is_alive()
            if errors:
                raise errors[0]

    monkeypatch.setattr(clients, "launch", start)


@pytest.mark.parametrize(
    "task,strategy,profile",
    [
        ("T1", "A1", "high"),
        ("T2", "A2", "half"),
        ("T3", "A3", "zero"),
        ("T4", "A2", "high"),
    ],
)
def test_read_submit_and_recompute(tmp_path, isolated, monkeypatch, task, strategy, profile):
    case = build_case(task, strategy=strategy, steps=5, profile=profile)

    def interact(agent):
        state = invoke(agent, "observe")
        assert state == invoke(agent, "observe")
        assert state["step"] == 0 and state["task"] == task
        stale = "0" * 32
        for step in range(0, 5, case.horizon * case.repeat):
            assert state["status"] == "ready" and state["step"] == step
            public = state["payload"]
            assert public["measurement_delay_steps"] == {"high": 6, "half": 3, "zero": 0}[profile]
            assert public["task"] == task and public["pid_z"] == (task != "T1")
            if task == "T4":
                assert len(public["history"]) == 11 and len(public["future_targets"]) == 10
            else:
                assert len(public["history"]) == step + 1
            text = json.dumps({"volts_V": [[i] * 7 for i in range(case.horizon)]})
            invoke(agent, "submit", stale, text, failed=True)
            assert state == invoke(agent, "observe")
            stale = state["revision"]
            state = invoke(agent, "submit", stale, text)
        assert state["status"] == "finished" and state["step"] == 5
        assert "revision" not in state and "payload" not in state

    fixture_client(monkeypatch, interact)
    study = tmp_path / "trial"
    episode = Episode(
        "codex-cli",
        "ultra",
        "seed02",
        build_case(task, steps=5, strategy=strategy, seed_set="seed02", profile=profile),
    )
    engine.run([episode], study, timeout=12)
    summary = report([study])
    assert summary["by_kind"] == {"short": 1} and summary["included"] == 0
    assert summary["episodes"][0]["decisions"] == (5 if strategy == "A1" else 2)
    with pytest.raises(ValueError, match="Duplicate"):
        report([study, study])
    (path,) = study.rglob("steps.jsonl")
    # Legacy journals identify the same disturbance by shot and numerical seed.
    # Reject any mismatch between these inputs and the reported label.
    manifest = path.with_name("manifest.json")
    original = manifest.read_text()
    old = json.loads(original)
    timestamp = 150 if task == "T4" else 300
    assert summary["episodes"][0]["equilibrium_time_ms"] == timestamp
    assert old.pop("equilibrium_time_ms") == timestamp
    manifest.write_text(json.dumps({**old, "equilibrium_time_ms": timestamp + 1}))
    with pytest.raises(ValueError, match="equilibrium time"):
        report([study])
    manifest.write_text(json.dumps(old))
    assert report([study])["episodes"] == summary["episodes"]
    assert old.pop("initial_equilibrium") == ("I3" if task == "T4" else "I2")
    old["seed_set"] = "seed2"
    manifest.write_text(json.dumps(old))
    assert report([study])["episodes"] == summary["episodes"]
    old["seed_set"] = "seed3"
    manifest.write_text(json.dumps(old))
    with pytest.raises(ValueError, match="settings changed"):
        report([study])
    manifest.write_text(original)
    frames = list(map(json.loads, path.read_text().splitlines()))
    frames[1]["truth"]["Ip"] += 500
    path.write_text("".join(json.dumps(f) + "\n" for f in frames))
    with pytest.raises(ValueError, match="truth"):
        report([study])


@pytest.mark.parametrize("task", ["T1", "T4"])
def test_bad_action_ends_without_advancing(tmp_path, isolated, monkeypatch, task):
    def interact(agent):
        state = invoke(agent, "observe")
        end = invoke(agent, "submit", state["revision"], '{"volts_V":[[true]]}')
        assert end["step"] == 0 and end["reason"] == "invalid_reply"

    fixture_client(monkeypatch, interact)
    path = tmp_path / "trial"
    engine.run([Episode("deepseek-harness", "max", "seed01", build_case(task))], path, timeout=10)
    (row,) = report([path])["episodes"]
    assert row["status"] == "model_error" and row["in_band_fraction"] == 0.0


def test_symlink_and_nonliteral_exchange_are_rejected(tmp_path):
    name = tmp_path / (secrets.token_hex(12) + ".request")
    source = tmp_path / "source"
    source.write_text('["observe"]')
    name.symlink_to(source)
    with pytest.raises(OSError):
        read_request(name)
    name.unlink()
    name.write_text('["observe","unexpected"]')
    with pytest.raises(ValueError):
        read_request(name)


@pytest.mark.parametrize("task", ["T2", "T4"])
def test_cutoff_keeps_planned_denominator_and_never_creates_a_submission(
    task, tmp_path, isolated, monkeypatch
):
    @contextmanager
    def start(episode, session_id, directory):
        request = dict(
            model="deepseek-flash",
            effort="max",
            request_index=1,
            error="token_limit",
            stop_reason="max_tokens",
            finished=False,
            usage={"input_tokens": 27},
        )
        (directory / "api-usage.jsonl").write_text(json.dumps(request) + "\n")
        yield SimpleNamespace(failure=lambda: "token_limit", cutoff_index=lambda: 1)
        meta = dict(
            session_id=session_id,
            client=episode.client,
            version=episode.describe()["client_version"],
            requests=1,
            error="token_limit",
            exit_code=1,
            final_timeout=False,
        )
        (directory / "client.json").write_text(json.dumps(meta))

    monkeypatch.setattr(clients, "launch", start)
    path = tmp_path / "cutoff"
    engine.run([Episode("deepseek-harness", "max", "seed01", build_case(task))], path, timeout=10)
    data = report([path])
    assert data["included"] == 1
    (record,) = data["episodes"]
    assert record["reason"] == "token_limit" and record["submissions"] == record["steps"] == 0
    assert record["max_steps"] == (350 if task == "T4" else 400)
    assert record["in_band_fraction"] == 0.0 and record["usage"] == {"input_tokens": 27}
    (evidence,) = path.rglob("api-usage.jsonl")
    evidence.write_text("{}\n")
    with pytest.raises(ValueError, match="Unconfirmed"):
        report([path])
