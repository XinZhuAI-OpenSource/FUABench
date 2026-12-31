"""Run a fresh Codex CLI session with native filesystem and network isolation."""

import json
import os
import shlex
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path
from threading import Thread

from plasma_bench.providers import token_counts
from plasma_bench.records import write_json

from ..prompts import digest
from ..study import CLIENTS
from .common import Process, literal_command, workspace

SETTINGS = CLIENTS["codex-cli"]


def _binary():
    path = shutil.which("codex")
    if not path:
        raise RuntimeError("Install the pinned Codex CLI and make codex available on PATH")
    return path


def _permissions(agent):
    binary = Path(_binary()).resolve()
    package = binary.parents[1] if binary.name == "codex.js" else binary
    roots = [":minimal", "/etc/ld.so.cache", str(package), "/usr", "/bin", "/lib", "/lib64", str(agent)]
    # npm may hoist the native helper next to the JS package in local installs.
    # Give the sandbox access only to the corresponding platform packages.
    if binary.name == "codex.js":
        for sibling in ("codex-linux-x64", "codex-linux-arm64"):
            native = package.parent / sibling
            if native.is_dir():
                roots.append(str(native))
    policy = {root: "read" for root in roots}
    policy[str(agent / "exchange")] = "write"
    mapping = ",".join(json.dumps(k) + "=" + json.dumps(v) for k, v in policy.items())
    return [
        "-c",
        "permissions.fua.filesystem={" + mapping + "}",
        "-c",
        "permissions.fua.network.enabled=false",
    ]


def command(agent, effort):
    return [
        _binary(),
        "exec",
        "--ignore-user-config",
        "--ephemeral",
        "--skip-git-repo-check",
        "--json",
        "--color",
        "never",
        "-m",
        SETTINGS.model,
        "-c",
        f'model_reasoning_effort="{effort}"',
        "-c",
        'default_permissions="fua"',
        *_permissions(agent),
        "-c",
        'approval_policy="never"',
        "-c",
        'web_search="disabled"',
        "-c",
        'shell_environment_policy.inherit="core"',
        "--disable",
        "multi_agent",
        "--disable",
        "apps",
        "--disable",
        "plugins",
        "--disable",
        "hooks",
        "--disable",
        "memories",
        "-",
    ]


def _env():
    keep = (
        "HOME",
        "PATH",
        "LANG",
        "TERM",
        "TMPDIR",
        "CODEX_HOME",
        "OPENAI_API_KEY",
        "HTTPS_PROXY",
        "HTTP_PROXY",
        "NO_PROXY",
        "SSL_CERT_FILE",
    )
    return {key: os.environ[key] for key in keep if key in os.environ}


def preflight(effort, *, require_access):
    binary = _binary()
    result = subprocess.run([binary, "--version"], text=True, capture_output=True, timeout=20, env=_env())
    if result.returncode or result.stdout.strip() != f"codex-cli {SETTINGS.version}":
        raise RuntimeError(f"Expected codex-cli {SETTINGS.version}")
    if require_access:
        login = subprocess.run([binary, "login", "status"], capture_output=True, timeout=25, env=_env())
        if login.returncode:
            raise RuntimeError("Sign in with codex login before a control run")
    with workspace() as agent:
        sentinel = agent.parent / "evaluator"
        sentinel.touch()
        check = (
            "from pathlib import Path\n"
            "assert Path('control.py').is_file()\n"
            "assert not Path('../evaluator').exists()\n"
            "Path('exchange/probe').touch()\n"
            "try:\n Path('outside-probe').touch()\n"
            "except OSError:\n pass\n"
            "else:\n raise RuntimeError('Workspace must be read-only')"
        )
        args = [
            binary,
            "sandbox",
            "--permission-profile",
            "fua",
            *_permissions(agent),
            "--",
            "python3",
            "-I",
            "-c",
            check,
        ]
        result = subprocess.run(args, cwd=agent, capture_output=True, timeout=30, env=_env())
        if result.returncode or not (agent / "exchange/probe").is_file():
            raise RuntimeError(
                "Codex sandbox validation failed. Check Linux namespace support and CLI version"
            )


def command_label(line):
    try:
        parts = shlex.split(line)
        if len(parts) == 3 and Path(parts[0]).name in {"bash", "sh", "zsh"} and parts[1] in {"-lc", "-c"}:
            line = parts[2]
        return literal_command("bash", {"command": line})
    except (ValueError, TypeError):
        return None


class CodexProcess(Process):
    def __init__(self, proc, agent):
        super().__init__(proc, agent)
        self.commands = []
        self.usage = {}
        self.thread = Thread(target=self._drain, daemon=True)
        self.thread.start()

    def _drain(self):
        """Record only event types, command hashes, return status and usage counters."""
        try:
            for line in self.proc.stdout:
                event = json.loads(line)
                item = event.get("item") or {}
                if event.get("type") == "turn.completed":
                    usage = event.get("usage") or {}
                    self.usage = token_counts(usage)
                    for name in ("cached_input_tokens", "reasoning_output_tokens"):
                        if type(usage.get(name)) is int and usage[name] >= 0:
                            self.usage[name] = usage[name]
                if event.get("type") == "turn.failed":
                    self.error = "turn_failed"
                if event.get("type") != "item.started":
                    continue
                if item.get("type") == "command_execution":
                    cmd = item.get("command", "")
                    op = command_label(cmd)
                    self.commands.append(dict(operation=op, sha256=digest(cmd)))
                    if not op:
                        self.error = "unexpected_tool_command"
                if item.get("type") in {"web_search", "mcp_tool_call", "file_change", "collab_tool_call"}:
                    self.error = "unexpected_tool"
        except (ValueError, TypeError, AttributeError, OSError):
            self.error = "invalid_client_event"


@contextmanager
def session(episode, session_id, directory, prompt):
    with workspace() as agent:
        proc = subprocess.Popen(
            command(agent, episode.effort),
            cwd=agent,
            env=_env(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        client = CodexProcess(proc, agent)
        try:
            proc.stdin.write(prompt.encode("utf-8"))
            proc.stdin.close()
            yield client
        finally:
            client.close()
            client.thread.join(timeout=5)
            proc.stdout.close()
            write_json(
                directory / "client.json",
                dict(
                    client=episode.client,
                    version=SETTINGS.version,
                    session_id=session_id,
                    commands=client.commands,
                    usage=client.usage,
                    error=client.error,
                    final_timeout=client.final_timeout,
                    exit_code=proc.returncode,
                ),
            )
