"""Local HFM container ownership and conservative host capacity estimates."""

import os
import re
import subprocess
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from plasma_bench.containers import _docker, _docker_env
from plasma_bench.hfm.service import runtime_image
from plasma_bench.records import write_json

_PROC = Path("/proc")
_CGROUP = Path("/sys/fs/cgroup")
_ENV = (
    "MATLAB_SOCKET_TIMEOUT=86400",
    "MATLAB_IDLE_TIMEOUT=86400",
    "OMP_NUM_THREADS=1",
    "MKL_NUM_THREADS=1",
    "OPENBLAS_NUM_THREADS=1",
    "NUMEXPR_NUM_THREADS=1",
)


def _read(path):
    try:
        return path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return ""


def _groups():
    # A leaf may be unlimited while its parent constrains the whole slice.
    for line in _read(_PROC / "self/cgroup").splitlines():
        if line.startswith("0::/"):
            relative = Path(line[4:].lstrip("/"))
            if ".." not in relative.parts:
                for path in (relative, *relative.parents):
                    yield _CGROUP / path
            break


def capacity():
    """Return affinity, CPU quota and a memory snapshot, without reserving resources."""
    try:
        cpu_ids = sorted(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cpu_ids = []
    mem = {
        name: int(kib) * 1024
        for name, kib in re.findall(
            r"^(MemTotal|MemAvailable):\s+(\d+)\s+kB$", _read(_PROC / "meminfo"), re.M
        )
    }
    available = mem.get("MemAvailable")
    quotas = []
    for group in _groups():
        cpu = _read(group / "cpu.max").split()
        if len(cpu) == 2 and all(v.isdigit() and int(v) > 0 for v in cpu):
            quotas.append(int(cpu[0]) / int(cpu[1]))
        limit = _read(group / "memory.max")
        if limit.isdigit() and available is not None:
            current = _read(group / "memory.current")
            available = min(available, max(0, int(limit) - int(current))) if current.isdigit() else None
    return dict(
        cpu_ids=cpu_ids,
        cpu_quota=min(quotas, default=None),
        total_gib=mem["MemTotal"] / 2**30 if "MemTotal" in mem else None,
        available_gib=available / 2**30 if available is not None else None,
    )


@contextmanager
def isolated_service(
    image: str, *, cpus: int = 1, memory_gib: int = 6, cpu_id: int | None = None, directory: Path
):
    """Bind one private HFM service. A CPU quota alone does not pin a logical CPU."""
    if not isinstance(image, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/@-]*", image):
        raise ValueError("Invalid local Docker image")
    if any(type(v) is not int or v < 1 for v in (cpus, memory_gib)):
        raise ValueError("CPU count and memory in GiB must be positive integers")
    command = [
        "run",
        "--detach",
        "--pull=never",
        "--rm",
        "--name",
        "plasma-bench-harness-" + uuid4().hex,
        "--cpus",
        str(cpus),
        "--memory",
        f"{memory_gib}g",
        "--publish",
        "127.0.0.1::5558",
    ]
    if cpu_id is not None:
        if type(cpu_id) is not int or cpus != 1 or cpu_id not in capacity()["cpu_ids"]:
            raise ValueError("Pinning requires one CPU and an available logical CPU ID")
        command.extend(["--cpuset-cpus", str(cpu_id)])
    for setting in _ENV:
        command.extend(["--env", setting])
    # Restrict cleanup to a full container ID returned by this invocation.
    output = _docker(*command, runtime_image(image), timeout=90).strip().splitlines()
    if not output or not re.fullmatch(rb"[0-9a-f]{64}", output[-1]):
        raise RuntimeError("Docker did not return a container ID")
    container = output[-1].decode("ascii")
    try:
        endpoint = _docker("port", container, "5558/tcp").strip()
        match = re.fullmatch(rb"127\.0\.0\.1:(\d{1,5})", endpoint)
        if not match or not 1 <= int(match[1]) <= 65535:
            raise RuntimeError("Expected one simulator endpoint on 127.0.0.1")
        port = int(match[1])
        write_json(
            directory / "simulator.json",
            dict(
                container_id=container,
                image=image,
                port=port,
                cpus=cpus,
                cpu_id=cpu_id,
                memory_gib=memory_gib,
            ),
        )
        yield port
    finally:
        # HFM may have already returned EXIT and Docker --rm may have removed it.
        result = subprocess.run(
            ["docker", "rm", "-f", container],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=30,
            env=_docker_env(),
        )
        if result.returncode and b"No such container" not in result.stdout:
            raise RuntimeError("Could not remove the owned HFM container")
