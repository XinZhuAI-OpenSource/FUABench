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
        == "5f21f976591446bf0a858d0b0e628d4d0711c419c43c7ce8d340de92225a61e1"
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
