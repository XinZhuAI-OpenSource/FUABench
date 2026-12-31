#!/usr/bin/env python3
"""Run from this benchmark checkout without installing it first."""

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from plasma_bench.cli import entrypoint

    raise SystemExit(entrypoint())
