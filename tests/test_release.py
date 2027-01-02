"""Integrity checks for the distributed prediction panels and control instructions."""

import csv
import hashlib
import json
from pathlib import Path

from plasma_bench.fusion import TASKS
from plasma_harness.study import describe, roster

ROOT = Path(__file__).resolve().parents[1]


def test_data_digest_inventory():
    data = ROOT / "data" / "fusion-v7"
    entries = (data / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    digests = {name: digest for digest, name in (row.split("  ", 1) for row in entries)}
    assert len(digests) == len(entries) == 51
    assert set(digests) == {
        p.relative_to(data).as_posix() for p in data.rglob("*") if p.suffix in {".json", ".jsonl"}
    }
    for name, expected in digests.items():
        assert hashlib.sha256((data / name).read_bytes()).hexdigest() == expected, name


def test_control_protocol_fingerprint():
    # Pin only the published study design and its messages. Machine state is excluded.
    encoded = json.dumps(describe(roster())["roster"], sort_keys=True, separators=(",", ":"))
    assert (
        hashlib.sha256(encoded.encode()).hexdigest()
        == "f8009df5b7eac3c22df04a434e83ccb10c819852e5ad14f373a79189788eccb6"
    )


def test_prediction_table_matches_frozen_tasks():
    core = ROOT / "data" / "fusion-v7" / "panels" / "core" / "summary.json"
    counts = {k: v["n"] for k, v in json.loads(core.read_text())["tasks"].items()}
    assert tuple(counts) == TASKS and sum(counts.values()) == 1595
    with (ROOT / "docs" / "prediction-results.csv").open(encoding="utf-8", newline="") as data:
        rows = list(csv.DictReader(data))
    settings = {row["setting"] for row in rows}
    assert len(settings) == 7 and len(rows) == 70
    assert {(r["task"], r["setting"]) for r in rows} == {(t, s) for t in TASKS for s in settings}
    for row in rows:
        assert int(row["questions"]) == counts[row["task"]]
        assert 0 <= float(row["score_0_100"]) <= 100
        assert 0 <= float(row["coverage_fraction"]) <= 1


def test_track_ii_tables_share_the_same_questions_and_scores():
    """Check the overlap between the extended P0 and supervised comparisons."""

    def read(name):
        with (ROOT / "docs" / name).open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    p0 = {
        (r["task"], r["setting"].replace("GPT-6.3 ", "GPT ").lower()): r
        for r in read("prediction-results.csv")
    }
    rows = read("track2-scores.csv")
    scores = {(r["task"], r["configuration"]): r for r in rows}
    llms = {"GPT Ultra", "GPT Max", "GPT xhigh", "DeepSeek low", "DeepSeek high", "DeepSeek max"}
    trained = {"Linear", "LightGBM", "MLP"}
    assert len(rows) == len(scores) == 90
    assert scores.keys() == {(task, model) for task in TASKS for model in llms | trained}
    counts = {t: int(p0[t, "gpt max"]["questions"]) for t in TASKS}
    for (task, model), row in scores.items():
        assert int(row["questions"]) == counts[task]
        assert 0 <= float(row["score"]) <= 100
        if model in llms:
            reference = p0[task, model.lower()]
            assert abs(float(row["score"]) - float(reference["score_0_100"])) < 1e-7
            assert int(row["valid_answers"]) == round(float(reference["coverage_fraction"]) * counts[task])
        else:
            assert int(row["valid_answers"]) == counts[task]

    curves = read("track2-learning.csv")
    assert len(curves) == 180
    for task in TASKS:
        sizes = set()
        for method in trained:
            series = sorted(
                (r for r in curves if r["task"] == task and r["method"] == method),
                key=lambda r: int(r["budget_index"]),
            )
            assert [int(r["budget_index"]) for r in series] == list(range(1, 7))
            sizes.add(tuple(float(r["mean_training_groups"]) for r in series))
            assert all(0 <= float(r["score"]) <= 100 for r in series)
            assert all(r["seeds"] == "3" and float(r["score_sd"]) >= 0 for r in series[:-1])
            assert series[-1]["seeds"] == "1" and series[-1]["score_sd"] == ""
            assert abs(float(series[-1]["score"]) - float(scores[task, method]["score"])) < 0.001
        assert len(sizes) == 1
        schedule = sizes.pop()
        assert tuple(sorted(set(schedule))) == schedule
