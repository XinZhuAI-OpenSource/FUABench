"""Integrity checks for the distributed prediction panels and control instructions."""

import hashlib
import json
from pathlib import Path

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
        == "375293eaadce46956bd1a022ba04f443cec022ef3e4f81e4f20e364fd4f23058"
    )
