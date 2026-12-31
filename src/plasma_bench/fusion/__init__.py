"""Independent, one-decision physics prediction track."""

import os
from pathlib import Path

from .. import reasoning_chat_provider as paired
from ..paths import SOURCE
from ..protocol import strict_json

SCHEMA = "fusion-v1"
CONFIG = {
    "schema": SCHEMA,
    "lists": {"tasks", "seeds", "models", "efforts"},
    "singles": {"points", "limit_per_task", "replicates", "timeout_s", "api_retries"},
}
TASKS = ("E01", "E02", "E03", "E04", "E05", "E06", "E07", "S02", "S03", "S04")


def is_study(path):
    data = strict_json(path.read_text(encoding="utf-8"))
    return isinstance(data, dict) and data.get("task_schema") == SCHEMA


def register(commands):
    p = commands.add_parser(
        "prediction",
        aliases=["suite"],
        allow_abbrev=False,
        help="Run single-turn physics prediction tasks (fusion-v1)",
    )
    p.add_argument("--config", type=Path, action="append")
    p.add_argument("--tasks", nargs="+", choices=TASKS, default=TASKS)
    p.add_argument("--models", nargs="+", default=paired.MODELS)
    p.add_argument(
        "--efforts",
        nargs="+",
        choices=(*paired.EFFORTS, *paired.NONSTREAMING),
        default=[paired.DEFAULT_EFFORT],
    )
    p.add_argument("--seeds", nargs="+", type=int, default=[107])
    p.add_argument("--replicates", type=int, default=1)
    p.add_argument("--points", type=int, default=8)
    p.add_argument("--limit-per-task", type=int)
    p.add_argument("--timeout-s", type=float, default=180)
    p.add_argument("--api-retries", type=int, default=0)
    p.add_argument("--data-dir", type=Path, default=(SOURCE or Path.cwd()) / "data" / "fusion-v7")
    p.add_argument(
        "--panel",
        choices=("core", "pilot", "ablation", "matched", "full"),
        default="core",
        help="Frozen package panel (default: core)",
    )
    p.add_argument("--edge-dir", type=Path, help="Confirmed TEEM edge_labels export")
    p.add_argument("--scales", type=Path, help="Training RMS by field for E02-E05")
    p.add_argument("--brief", action="store_true")
    p.add_argument("--execute", action="store_true")
    p.add_argument("--max-requests", type=int)
    p.add_argument("--output-dir", type=Path)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--base-url", default=os.getenv("PLASMA_BASE_URL"))
    p.add_argument("--key-env", default="PLASMA_API_KEY")
    p.add_argument("--export-dir", type=Path, help="Offline blind questions and private answer keys")
