"""Synthetic fixtures are confined to this test module."""

import io
import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pytest

from plasma_bench import cli
from plasma_bench.fusion.cases import SYSTEM, build, encode
from plasma_bench.fusion.metrics import aggregate, decode, matches
from plasma_bench.providers import Completion, Provider

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "fusion.yaml"


def invoke(*flags):
    return cli.execute(cli.parser().parse_args(list(map(str, flags))))


def test_prediction_quick_start_matches_suite():
    flags = ("--config", CONFIG.with_name("fusion-smoke.yaml"), "--brief")
    plan = invoke("prediction", *flags)
    assert plan["mode"] == "plan_only"
    assert plan["cases"] == plan["max_requests"] == 10
    assert plan == invoke("suite", *flags)


@pytest.fixture
def edge(tmp_path):
    def write(name, rows):
        (tmp_path / (name + ".jsonl")).write_text("".join(encode(r) + "\n" for r in rows), encoding="utf8")

    signals = {
        "ms": [0],
        "detail": {k: [0] for k in "rmu"},
        "overview": {k: [0] for k in ("r", "m", "u", "ip", "ne")},
    }
    ids = [{"id": str(i), "task": t} for i in (0, 1) for t in ("E06", "E07")]
    write("questions", [dict(r, prompt="forbidden", signals=signals) for r in ids])
    write(
        "answers",
        [
            dict(
                r,
                shot=12345,
                target={"mode": "LH"[int(r["id"])]}
                if r["task"] == "E06"
                else {"peaks_ms": [0] if r["id"] == "1" else []},
            )
            for r in ids
        ],
    )
    return ["suite", "--config", CONFIG, "--tasks", "E06", "E07", "--edge-dir", tmp_path]


def test_config_gate_and_schema_isolation(tmp_path):
    other = tmp_path / "other.yaml"
    other.write_text("task_schema: control-v1\ntasks: [T1]\n")
    with pytest.raises(SystemExit):
        invoke("suite", "--config", other, "--brief")
    for extra in ["execute: true", "output_dir: nope", "base_url: nowhere", "tasks: [T2]", "tasks: [E06]"]:
        config = tmp_path / "bad.yaml"
        config.write_text("task_schema: fusion-v1\ntasks: [E06]\n" + extra)
        with pytest.raises(SystemExit):
            invoke("suite", "--config", config)
    assert invoke("suite", "--config", CONFIG, "--tasks", "E07", "--data-dir", tmp_path)["pending"] == ["E07"]


def test_pairing_resume_and_budget(tmp_path, edge, monkeypatch):
    root = tmp_path / "study"
    seen = []

    def answer(system, payload):
        seen.append(encode([system, payload]))
        assert all(s not in seen[-1] for s in ("12345", "forbidden", "target", "reserve", "shot"))
        return Completion('{"mode":"L"}' if payload["task"] == "E06" else '{"peaks_ms":[0.1]}')

    monkeypatch.setattr(cli, "_provider", lambda args: Provider(answer))
    flags = edge + ["--output-dir", root, "--execute", "--base-url", "https://example.org/v1"]
    assert invoke(*edge, "--brief")["max_requests"] == 8
    with pytest.raises(ValueError, match="cover"):
        invoke(*flags, "--max-requests", 7)
    assert not seen
    flags.extend(["--max-requests", 8])
    report = invoke(*flags)
    assert len(seen) == 8 and seen[::2] == seen[1::2]
    assert report["attempts"] == report["status"]["valid"] == 8
    assert all(p["valid_pairs"] == 2 and p["delta_a_minus_b"] == 0 for p in report["paired"])
    assert report == invoke("report", root) == invoke(*flags, "--resume")
    assert len(seen) == 8
    with pytest.raises(ValueError, match="changed"):
        invoke(*flags, "--resume", "--points", 9)
    assert len(seen) == 8


def test_invalid_one_attempt_and_export(edge, tmp_path, monkeypatch):
    out = tmp_path / "export"
    invoke(*edge, "--export-dir", out)
    assert "target" not in (out / "questions.jsonl").read_text()
    assert "target" in (out / "private-answers.jsonl").read_text()
    monkeypatch.setattr(
        cli, "_provider", lambda args: Provider(lambda **kw: Completion('{"mode":"L","mode":"H"}'))
    )
    r = invoke(
        *edge,
        "--models",
        "dummy",
        "--api-retries",
        2,
        "--execute",
        "--base-url",
        "https://example.org",
        "--output-dir",
        tmp_path / "trial",
        "--max-requests",
        12,
    )
    assert r["attempts"] == r["status"]["invalid"] == 4


def test_matching_and_undefined():
    assert matches([0, 0.15], [0.1]) == pytest.approx((1, 0.05))
    assert matches([0, 0.3], [0.2, 0.31])[0] == 2
    for peaks in ("[5]", "[true]", "[0,0]", "[0,-1]", "[NaN]"):
        with pytest.raises(ValueError):
            decode('{"peaks_ms":' + peaks + "}", {"task": "E07", "query": {"peaks_ms": "times"}})
    assert aggregate("S01", [], {})["score"] is None


def test_times_masks_and_scales(tmp_path):
    r = {"task": "E05", "file": "pair.npz", "variant": "gap", "shot": 12, "cut_ms": 100}
    fields = ["flux", "te", "psi"]
    meta = tmp_path / "metadata"
    meta.mkdir()
    (meta / "12.json").write_text(json.dumps({k: {"unit": "Wb", "axes": ["time_s"]} for k in fields}))
    np.savez(meta / "12.npz")
    data = {}
    for k in fields:
        for prefix, v in [
            ("x", [1, np.nan]),
            ("y", [1, 9]),
            ("tx", [0.098, 0.099]),
            ("ty", [0.098, 0.099]),
            ("mask", [False, True]),
        ]:
            data[prefix + "__" + k] = v
    np.savez(tmp_path / r["file"], **data)
    p, y = build(tmp_path, r, 4)
    assert p["query"]["psi"]["indices"] == [[1]] and p["query"]["psi"]["ms"] == [-1]
    assert y == {k: [9] for k in fields}
    rows = [{"group": 12, "target": y, "prediction": {k: [7] for k in fields}}]
    assert aggregate("E05", rows, {})["score"] is None
    assert aggregate("E05", rows, dict.fromkeys(fields, 4))["score"] == 0.5
    data["x__psi"] = [1, 9]
    np.savez(tmp_path / r["file"], **data)
    with pytest.raises(ValueError, match="Unmasked"):
        build(tmp_path, r, 4)


def test_risk_and_complex():
    p = {
        "task": "E01",
        "query": {"risk": {"indices": [[0], [1], [2], [3]], "complex": False}, "ttd_ms": "number"},
    }
    with pytest.raises(ValueError):
        decode('{"risk":[0,1,0,1],"ttd_ms":2}', p)
    assert (
        aggregate(
            "E01",
            [
                {
                    "target": {"risk": [v] * 4, "ttd_ms": None},
                    "prediction": {"risk": [0.5] * 4, "ttd_ms": 50},
                }
                for v in (0, 1)
            ],
            {},
        )["score"]
        == 0.5
    )
    assert aggregate(
        "S02", [{"target": {"deltaB_T": [[0, 1]]}, "group": "eq", "prediction": {"deltaB_T": [[1, 0]]}}], {}
    )["score"] == pytest.approx(2**0.5)


def _write_frozen_pack(root, task, question_rows, private_rows, *, assets=None):
    for name in ("questions", "private"):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "questions" / f"{task}.jsonl").write_text(
        "".join(encode(r) + "\n" for r in question_rows), encoding="utf-8"
    )
    (root / "private" / f"{task}.jsonl").write_text(
        "".join(encode(r) + "\n" for r in private_rows), encoding="utf-8"
    )
    for rel, raw in (assets or {}).items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)


def test_frozen_pack_contract_and_attachment(tmp_path):
    mesh_bytes = b'{"nodes":[[0,0],[1,0]]}'
    mesh_sha = sha256(mesh_bytes).hexdigest()
    q_s03 = {
        "id": "S03-1",
        "system": SYSTEM,
        "payload": {
            "schema": "fusion-v7",
            "task": "S03",
            "query": {
                "psi": {
                    "shape": [3, 2, 8],
                    "indices": [[i, j, k] for i in range(3) for j in range(2) for k in range(8)],
                    "complex": False,
                },
                "u": {
                    "shape": [3, 2, 8],
                    "indices": [[i, j, k] for i in range(3) for j in range(2) for k in range(8)],
                    "complex": False,
                },
                "energy": {
                    "shape": [12, 2],
                    "indices": [[i, j] for i in range(12) for j in range(2)],
                    "complex": False,
                },
                "gamma_s_inv": "number",
            },
            "attachment": {"path": "assets/tear_circ_199.json", "sha256": mesh_sha},
        },
    }
    a_s03 = {
        "id": "S03-1",
        "group": "tear_circ_199",
        "target": {"psi": [1.0] * 48, "u": [2.0] * 48, "energy": [3.0] * 24, "gamma_s_inv": 100.0},
    }
    pack = tmp_path / "pack"
    _write_frozen_pack(pack, "S03", [q_s03], [a_s03], assets={"assets/tear_circ_199.json": mesh_bytes})
    out = tmp_path / "export"
    plan = invoke(
        "suite",
        "--config",
        CONFIG,
        "--tasks",
        "S03",
        "--data-dir",
        pack,
        "--panel",
        "full",
        "--export-dir",
        out,
    )
    assert plan["panel"] == "full" and plan["cases"] == 1 and plan["pending"] == []
    exported = json.loads((out / "questions.jsonl").read_text(encoding="utf-8"))
    payload = exported["payload"]
    assert "attachment" not in payload and payload["static_mesh"] == {"nodes": [[0, 0], [1, 0]]}
    decoded = decode(encode(a_s03["target"]), payload)
    score = aggregate(
        "S03", [{"group": "tear_circ_199", "target": a_s03["target"], "prediction": decoded}], {}
    )
    assert score["score"] == 0.0 and score["gamma_mae_s_inv"] == 0.0

    # Tampered attachment SHA256 must fail.
    (pack / "assets" / "tear_circ_199.json").write_bytes(b'{"nodes":[]}')
    with pytest.raises(ValueError, match="SHA256"):
        invoke("suite", "--config", CONFIG, "--tasks", "S03", "--data-dir", pack, "--panel", "full")

    # Forbidden top-level payload key must fail.
    bad_key_pack = tmp_path / "bad_key"
    q_bad = {
        "id": "E07-1",
        "system": SYSTEM,
        "payload": {"task": "E07", "shot": 1, "query": {"has_elm": [0, 1]}},
    }
    a_bad = {"id": "E07-1", "group": 1, "target": {"has_elm": 1}}
    _write_frozen_pack(bad_key_pack, "E07", [q_bad], [a_bad])
    with pytest.raises(ValueError, match="contract"):
        invoke("suite", "--config", CONFIG, "--tasks", "E07", "--data-dir", bad_key_pack, "--panel", "full")

    # Mismatched system prompt must fail.
    bad_sys_pack = tmp_path / "bad_sys"
    q_sys = {"id": "E07-1", "system": "old prompt", "payload": {"task": "E07", "query": {"has_elm": [0, 1]}}}
    _write_frozen_pack(bad_sys_pack, "E07", [q_sys], [a_bad])
    with pytest.raises(ValueError, match="contract"):
        invoke("suite", "--config", CONFIG, "--tasks", "E07", "--data-dir", bad_sys_pack, "--panel", "full")


def test_v7_metrics_compat():
    # E07 binary has_elm
    p_e07 = {"task": "E07", "query": {"has_elm": [0, 1]}}
    assert decode('{"has_elm":1}', p_e07) == {"has_elm": 1}
    with pytest.raises(ValueError):
        decode('{"has_elm":2}', p_e07)
    res_e07 = aggregate(
        "E07",
        [
            {"group": 1, "target": {"has_elm": 0}, "prediction": {"has_elm": 0}},
            {"group": 2, "target": {"has_elm": 1}, "prediction": {"has_elm": 1}},
        ],
        {},
    )
    assert res_e07["metric"] == "macro_f1" and res_e07["score"] == 1.0

    # S01 without mechanism
    p_s01 = {
        "task": "S01",
        "query": {"unstable": [0, 1], "deltaW": "number", "mode": {"indices": [[0], [1]], "complex": True}},
    }
    pred_s01 = decode('{"unstable":1,"deltaW":-0.5,"mode":[[1,0],[0,0]]}', p_s01)
    res_s01 = aggregate(
        "S01",
        [
            {
                "group": "a",
                "target": {"unstable": 0, "deltaW": 0.5, "mode": [[1, 0], [0, 0]]},
                "prediction": {"unstable": 0, "deltaW": 0.5, "mode": [[1, 0], [0, 0]]},
            },
            {
                "group": "b",
                "target": {"unstable": 1, "deltaW": -0.5, "mode": [[1, 0], [0, 0]]},
                "prediction": pred_s01,
            },
        ],
        {},
    )
    assert res_s01["score"] == 1.0 and "mechanism_accuracy" not in res_s01

    # E02 / E03 without psi
    fields_e02 = [
        "lcfs_r",
        "lcfs_z",
        "magnetic_axis_r",
        "magnetic_axis_z",
        "elongation",
        "triangularity_lower",
        "triangularity_upper",
        "minor_radius",
    ]
    y_e02 = {k: [1.0] for k in fields_e02}
    p_e02 = {k: [3.0] for k in fields_e02}
    scales = dict.fromkeys(fields_e02 + ["ip"], 2.0)
    assert aggregate("E02", [{"group": 1, "target": y_e02, "prediction": p_e02}], scales)["score"] == 1.0
    assert aggregate("E02", [{"group": 1, "target": y_e02, "prediction": p_e02}], {})["score"] is None
    y_e03 = dict(y_e02, ip=[1.0])
    p_e03 = dict(p_e02, ip=[3.0])
    assert aggregate("E03", [{"group": 1, "target": y_e03, "prediction": p_e03}], scales)["score"] == 1.0
    assert aggregate("E02", [], {})["score"] is None

    # S03 with 3-frame psi/u (48 values) and 12-frame energy (24 values)
    y_s03 = {"psi": [1.0] * 48, "u": [2.0] * 48, "energy": [3.0] * 24, "gamma_s_inv": 50.0}
    res_s03 = aggregate("S03", [{"group": "eq", "target": y_s03, "prediction": y_s03}], {})
    assert res_s03["score"] == 0.0 and res_s03["gamma_mae_s_inv"] == 0.0


def test_real_pilot_when_available():
    smoke = invoke("suite", "--config", CONFIG.parent / "fusion-smoke.yaml", "--brief")
    assert smoke["pending"] == [] and smoke["panel"] == "core"
    assert len(smoke["cases_by_task"]) == smoke["cases"] == 10
    core = invoke("suite", "--config", CONFIG, "--brief")
    assert core["pending"] == [] and core["panel"] == "core"
    assert core["cases"] == 1595 and core["max_requests"] == 3190
    full_root = CONFIG.parents[2] / "FusionBench-v7"
    if full_root.exists():
        full = invoke("suite", "--config", CONFIG, "--data-dir", full_root, "--panel", "full", "--brief")
        assert full["pending"] == [] and full["panel"] == "full"
        assert full["cases"] == 11741 and full["max_requests"] == 23482


def test_gateway_contract(edge, tmp_path, monkeypatch):
    from plasma_bench import providers

    opener = Mock()
    monkeypatch.setattr(providers, "build_opener", lambda *args: opener)
    monkeypatch.setenv("PLASMA_API_KEY", "benchmark-test-placeholder")
    message = {"role": "assistant", "content": '{"mode":"H"}'}
    packet = {"model": "dummy", "choices": [{"index": 0, "message": message, "finish_reason": "stop"}]}
    opener.open.return_value = io.BytesIO(encode(packet).encode())
    result = invoke(
        *edge,
        "--tasks",
        "E06",
        "--limit-per-task",
        1,
        "--models",
        "dummy",
        "--efforts",
        "default",
        "--base-url",
        "https://example.org/v1",
        "--execute",
        "--output-dir",
        tmp_path / "study",
        "--max-requests",
        1,
    )
    assert result["status"] == {"valid": 1}
    wire = json.loads(opener.open.call_args.args[0].data)
    assert [m["role"] for m in wire["messages"]] == ["system", "user"]
    assert set(json.loads(wire["messages"][1]["content"])) == {
        "schema",
        "task",
        "instruction",
        "query",
        "ms",
        "units",
        "detail",
        "overview",
    }


def test_pilot_roundtrip(tmp_path):
    out = tmp_path / "blind"
    plan = invoke("suite", "--config", CONFIG, "--panel", "pilot", "--brief", "--export-dir", out)
    assert plan["pending"] == [] and plan["panel"] == "pilot"
    assert plan["cases"] == 100 and plan["max_requests"] == 200
    by_task = {}
    with (
        (out / "questions.jsonl").open(encoding="utf-8") as questions,
        (out / "private-answers.jsonl").open(encoding="utf-8") as answers,
    ):
        for q, a in zip(questions, answers, strict=True):
            public, private = json.loads(q), json.loads(a)
            assert public["index"] == private["index"]
            assert public["system"] == SYSTEM
            p, y = public["payload"], private["target"]
            assert not {"shot", "family", "target", "file", "mask", "cut_ms"} & p.keys()
            if p["task"] == "S03":
                assert "attachment" not in p and "static_mesh" in p
            z = {
                k: [0 if x is None else x for x in v] if isinstance(v, list) else 50 if v is None else v
                for k, v in y.items()
            }
            if p["task"] == "E01":
                z["risk"] = np.maximum.accumulate(z["risk"]).tolist()
            row = {"group": private["case"]["group"], "target": y, "prediction": decode(encode(z), p)}
            by_task.setdefault(p["task"], []).append(row)
    for task, rows in by_task.items():
        assert len(rows) == plan["cases_by_task"][task] == 10
        scores = aggregate(task, rows, {})
        if task in ("E01", "E06", "E07", "S01"):
            assert scores["score"] == 1
        else:
            assert scores["rmse"] and not any(scores["rmse"].values())


def test_submission_round_trip_with_bundled_scorer(tmp_path, monkeypatch):
    """A saved pilot arm should be readable by the independent calibrated grader."""
    import subprocess
    import sys

    def answer(system, payload):
        assert "panel_id" not in payload and "target" not in payload
        return Completion('{"mode":"L"}')

    monkeypatch.setattr(cli, "_provider", lambda args: Provider(answer))
    study = tmp_path / "study"
    flags = [
        "prediction",
        "--config",
        CONFIG,
        "--tasks",
        "E06",
        "--panel",
        "pilot",
        "--execute",
        "--max-requests",
        20,
        "--base-url",
        "https://example.org/v1",
        "--output-dir",
        study,
    ]
    assert invoke(*flags)["status"] == {"valid": 20}
    output = tmp_path / "answers.jsonl"
    with pytest.raises(ValueError, match="Choose one"):
        invoke("submission", study, "--output", output)
    counts = invoke("submission", study, "--model", "deepseek-flash", "--output", output)
    assert counts == {"panel": "pilot", "cases": 10, "exported": 10, "missing": 0}
    scorer = CONFIG.parents[1] / "data" / "fusion-v7" / "score.py"
    data = subprocess.check_output(
        [sys.executable, str(scorer), str(output), "--panel", "pilot", "--tasks", "E06"],
        cwd=tmp_path,
        text=True,
    )
    (result,) = json.loads(data)["E06"]["models"]
    assert result["n"] == 10 and result["coverage"] == 1.0 and not result["invalid"]
    with pytest.raises(FileExistsError):
        invoke("submission", study, "--model", "deepseek-flash", "--output", output)


@pytest.mark.parametrize("panel,tasks,size", [("ablation", ["E03", "E04"], 20), ("matched", ["S01"], 74)])
def test_special_panels(panel, tasks, size):
    plan = invoke("prediction", "--config", CONFIG, "--tasks", *tasks, "--panel", panel, "--brief")
    assert plan["cases"] == size and not plan["pending"]
    assert plan["max_requests"] == 2 * size
