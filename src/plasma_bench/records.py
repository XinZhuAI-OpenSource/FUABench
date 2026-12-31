"""Shared metadata for offline exports and local runs."""

import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def runtime_digest():
    """Cover both tracks and the launchers, including uncommitted source edits."""
    root = Path(__file__).resolve().parents[2]
    digest = sha256()
    for directory in ("src", "scripts"):
        for file in sorted((root / directory).rglob("*.py")):
            digest.update(file.relative_to(root).as_posix().encode())
            digest.update(file.read_bytes())
    return digest.hexdigest()
