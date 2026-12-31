"""Select a client and check its environment without calling a model."""

import subprocess

from ..prompts import render
from ..study import CLIENTS


def _adapter(client):
    if client == "codex-cli":
        from . import codex as adapter
    elif client == "deepseek-harness":
        from . import deepseek as adapter
    else:
        raise ValueError("Unsupported controller client")
    return adapter


def doctor(client, effort, *, require_access=False):
    if client not in CLIENTS or effort not in CLIENTS[client].efforts:
        raise ValueError("Select a supported client and reasoning effort")
    try:
        _adapter(client).preflight(effort, require_access=require_access)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Client startup timed out") from None
    return dict(client=client, version=CLIENTS[client].version, effort=effort, sandbox="verified")


def launch(episode, session_id, directory):
    return _adapter(episode.client).session(episode, session_id, directory, render(episode.case))
