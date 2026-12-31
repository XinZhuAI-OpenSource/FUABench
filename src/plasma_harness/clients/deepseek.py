"""Host for a network-isolated DeepSeek Harness SDK and its Messages relay."""

import json
import os
import shutil
import socketserver
import subprocess
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler
from importlib.metadata import distributions
from pathlib import Path

from plasma_bench.records import write_json

from ..study import CLIENTS
from .common import Process, workspace
from .messages import MAX_TOKENS, Messages, endpoint

SETTINGS = CLIENTS["deepseek-harness"]
HERE = Path(__file__).resolve().parent


def installation():
    path = os.getenv("FUABENCH_DSH_DIR")
    if not path:
        raise RuntimeError("Set FUABENCH_DSH_DIR to the dedicated DeepSeek Harness installation")
    sdk = Path(path).resolve()
    packages = {dist.name.lower().replace("_", "-"): dist.version for dist in distributions(path=[str(sdk)])}
    for name in ("deepseek-harness-sdk", "deepseek-harness-runtime-bin"):
        if packages.get(name) != SETTINGS.version:
            raise RuntimeError(f"Expected {name} {SETTINGS.version} in FUABENCH_DSH_DIR")
    if not (sdk / "bin/dsh").is_file():
        raise RuntimeError("The DeepSeek Harness installation is missing bin/dsh")
    if not shutil.which("bwrap"):
        raise RuntimeError("Install bubblewrap and make bwrap available on PATH")
    return sdk


class LocalGateway(socketserver.UnixStreamServer):
    def handle_error(self, request, client_address):
        self.failure.set()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.connection.settimeout(660)
        size = int(self.headers.get("Content-Length", "0"))
        if self.path != "/v1/messages" or not 0 < size <= 16 * 1024 * 1024:
            self.server.failure.set()
            return self.send_error(400)
        packet = json.loads(self.rfile.read(size))
        self.send_response_only(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            compact = self.headers.get("x-deepseek-harness-compact") == "1"
            self.server.forward(packet, self.wfile.write, compaction=compact)
        except Exception:
            self.server.failure.set()
            try:
                self.wfile.write(b'event: error\ndata: {"error":{"type":"relay_error"}}\n\ndata: [DONE]\n\n')
            except OSError:
                pass


def command(agent, relay):
    sdk = installation()
    args = [
        shutil.which("bwrap"),
        "--die-with-parent",
        "--new-session",
        "--unshare-all",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--tmpfs",
        "/tmp",
    ]
    for directory in (
        "/usr/bin",
        "/usr/lib",
        "/usr/lib64",
        "/etc/ld.so.cache",
        "/etc/passwd",
        "/etc/group",
        "/usr/share/zoneinfo",
        "/usr/share/terminfo",
    ):
        if Path(directory).exists():
            args += ["--ro-bind", directory, directory]
    for alias in ("bin", "lib", "lib64"):
        args += ["--symlink", "usr/" + alias, "/" + alias]
    for source, dest in (
        (sdk, "/opt/dsh"),
        (HERE / "dsh_runner.py", "/opt/runner.py"),
        (relay, "/run/fua"),
        (agent, "/work"),
    ):
        args += ["--ro-bind", str(source), dest]
    args += ["--bind", str(agent / "exchange"), "/work/exchange"]
    for name, value in {
        "HOME": "/tmp/home",
        "TMPDIR": "/tmp",
        "SHELL": "/bin/bash",
        "PATH": "/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "USER": "agent",
    }.items():
        args += ["--setenv", name, value]
    return args + ["--chdir", "/work", "/usr/bin/python3", "-IB", "/opt/runner.py"]


class HarnessProcess(Process):
    def __init__(self, proc, agent, server):
        super().__init__(proc, agent)
        self.server = server

    def cutoff_index(self):
        return len(self.server.forward.calls)

    def failure(self):
        if reason := getattr(self.server.forward, "error", None):
            return reason
        if self.server.failure.is_set():
            return "relay_failed"
        return super().failure()


@contextmanager
def _start(forward, effort, prompt="", session_id=""):
    with workspace() as agent:
        relay = agent.parent / "relay"
        relay.mkdir(mode=0o700)
        with LocalGateway(str(relay / "gateway.sock"), Handler) as server:
            server.forward = forward
            server.failure = threading.Event()
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
            thread.start()
            try:
                proc = subprocess.Popen(
                    command(agent, relay),
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                    env={"PATH": "/usr/bin:/bin"},
                )
                client = HarnessProcess(proc, agent, server)
                try:
                    spec = dict(
                        prompt=prompt,
                        model=SETTINGS.model,
                        session_id=session_id,
                        effort=effort,
                        max_tokens=MAX_TOKENS,
                    )
                    proc.stdin.write(json.dumps(spec).encode())
                    proc.stdin.close()
                    yield client
                finally:
                    client.close()
                    proc.stdout.close()
            finally:
                server.shutdown()
                thread.join(timeout=2)


def preflight(effort, *, require_access):
    def deny(*args, **kwargs):
        raise RuntimeError("No requests permitted during setup")

    if require_access:
        endpoint()
    with _start(deny, effort) as client:
        client.proc.wait(timeout=75)
        if (
            client.proc.returncode
            or client.server.failure.is_set()
            or client.proc.stdout.read().strip() != b'{"event": "initialized"}'
        ):
            raise RuntimeError(
                "DeepSeek Harness initialization failed. Check the SDK, system Python and bubblewrap"
            )


@contextmanager
def session(episode, session_id, directory, prompt):
    relay = Messages(directory, os.environ["DEEPSEEK_API_KEY"], episode.effort)
    with _start(relay, episode.effort, prompt, session_id) as client:
        try:
            yield client
        finally:
            relay.cancel.set()
            client.close()
            write_json(
                directory / "client.json",
                dict(
                    client=episode.client,
                    session_id=session_id,
                    version=SETTINGS.version,
                    max_tokens=MAX_TOKENS,
                    requests=len(relay.calls),
                    commands=relay.commands,
                    error=relay.error,
                    final_timeout=client.final_timeout,
                    exit_code=client.proc.returncode,
                ),
            )
