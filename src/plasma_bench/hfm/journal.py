"""Separate public decision inputs from evaluator-only step data."""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from plasma_bench.protocol import clean_metadata


def encode(data):
    return json.dumps(data, allow_nan=False, ensure_ascii=False) + "\n"


def new_directory(root: Path):
    root.mkdir(exist_ok=True, parents=True)
    prefix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-")
    return Path(tempfile.mkdtemp(prefix=prefix, dir=root))


class Journal:
    def __init__(self, root: Path, manifest: dict):
        self.path = new_directory(root)
        self.planned = [c["case_id"] for c in manifest["plan"]["cases"]]
        self.closed = False
        self.active = None
        self.cases = []
        meta = dict(manifest, run_id=self.path.name, started_at=datetime.now(timezone.utc).isoformat())
        (self.path / "manifest.json").write_text(encode(clean_metadata(meta)), encoding="utf-8")
        self.publish()

    def publish(self):
        finished = {c["case_id"] for c in self.cases}
        pending = [x for x in self.planned if x != self.active and x not in finished]
        summary = {
            "run_id": self.path.name,
            "closed": self.closed,
            "active_case": self.active,
            "planned_cases": len(self.planned),
            "unstarted_cases": pending,
            "matrix_complete": not pending
            and self.active is None
            and all(c["status"] in ("completed", "physical_failure") for c in self.cases),
            "cases": self.cases,
        }
        tmp = self.path / "summary.json.tmp"
        tmp.write_text(encode(summary), encoding="utf-8")
        tmp.replace(self.path / "summary.json")

    def start(self, case):
        if self.closed or self.active or self.planned[len(self.cases)] != case.case_id:
            raise RuntimeError("Unexpected case order")
        self.active = case.case_id
        self.publish()

    def append(self, name, **fields):
        if not self.active or self.closed:
            raise RuntimeError("No active case")
        if name == "decisions":
            fields = clean_metadata(fields)
        with (self.path / (name + ".jsonl")).open("a", encoding="utf-8") as stream:
            stream.write(encode(dict(fields, case_id=self.active)))

    def finish(self, case, **fields):
        result = dict(case.describe(), **fields)
        self.append("cases", **result)
        self.cases.append(result)
        self.active = None
        self.publish()

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.publish()
