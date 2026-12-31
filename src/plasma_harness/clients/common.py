"""Private per-episode workspaces and bounded process shutdown."""

import os
import re
import shlex
import shutil
import signal
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def workspace():
    with TemporaryDirectory(prefix="fuabench-") as tmp:
        agent = Path(tmp) / "agent"
        (agent / "exchange").mkdir(parents=True, mode=0o700)
        shutil.copyfile(Path(__file__).resolve().parents[1] / "control.py", agent / "control.py")
        (agent / "control.py").chmod(0o400)
        yield agent


class Process:
    """An external harness owns the entire conversation and all action choices."""

    def __init__(self, proc, agent):
        self.proc = proc
        self.exchange = agent / "exchange"
        self.error = None
        self.final_timeout = False

    def failure(self):
        return self.error or ("client_exit" if self.proc.poll() is not None else None)

    def wait_for_exit(self):
        try:
            self.proc.wait(timeout=150)
        except subprocess.TimeoutExpired:
            self.final_timeout = True

    def close(self):
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=12)
            except ProcessLookupError:
                self.proc.wait()
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait()
        if self.proc.stdin:
            self.proc.stdin.close()


def literal_command(name, args):
    """Only observe and one literal submit, leaving action validation to the evaluator."""
    if name != "bash" or not isinstance(args, dict) or set(args) != {"command"}:
        return None
    value = args["command"]
    if not isinstance(value, str) or len(value) > 65536:
        return None
    if not re.fullmatch(
        r"""[ \t]*python3[ \t]+-I[ \t]+control\.py[ \t]+(?:observe|submit[ \t]+(?:[a-f0-9]{32}|'[a-f0-9]{32}'|"[a-f0-9]{32}")[ \t]+'[^'\x00\r\n]*')[ \t]*\n?""",
        value,
    ):
        return None
    return shlex.split(value)[3]
