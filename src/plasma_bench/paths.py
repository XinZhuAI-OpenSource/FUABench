"""Locate bundled data independently of the invoking checkout or working directory."""

import subprocess
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
# Keep run paths relative to the checkout even if a script is started elsewhere.
SOURCE = (
    PACKAGE.parents[1]
    if PACKAGE.parent.name == "src" and (PACKAGE.parents[1] / "pyproject.toml").is_file()
    else None
)


def artifacts() -> Path:
    return (SOURCE or Path.cwd()) / "artifacts"


def git_commit(directory: Path | None = SOURCE) -> str | None:
    if directory is None or not (directory / ".git").exists():
        return None
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=directory,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None
