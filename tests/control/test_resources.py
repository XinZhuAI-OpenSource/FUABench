"""Offline checks for resource limits, ownership and host estimates."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from plasma_bench.hfm import service
from plasma_harness import resources

CID = "a" * 64
IMAGE = "sha256:" + "c" * 64


@pytest.mark.parametrize(
    "local_id,digest",
    [(service.DEFAULT_IMAGE, "<none>"), (IMAGE, service.DEFAULT_IMAGE)],
)
def test_resolve_local_simulator_by_id_or_manifest(monkeypatch, local_id, digest):
    listing = f"{IMAGE} <none>\n{local_id} {digest}\n".encode()
    docker = Mock(return_value=listing)
    monkeypatch.setattr(service, "_docker", docker)
    assert service.runtime_image(service.DEFAULT_IMAGE) == local_id
    docker.assert_called_once_with(
        "image", "ls", "--digests", "--no-trunc", "--format", "{{.ID}} {{.Digest}}"
    )


def test_missing_simulator_gives_contact_without_launching(monkeypatch, tmp_path):
    listing = f"{IMAGE} <none>\n--invalid {service.DEFAULT_IMAGE}\n".encode()
    docker = Mock(return_value=listing)
    monkeypatch.setattr(service, "_docker", docker)
    monkeypatch.setattr(resources, "_docker", docker)
    with pytest.raises(RuntimeError, match=r"yuewang@bza\.edu\.cn"):
        with resources.isolated_service(service.DEFAULT_IMAGE, directory=tmp_path):
            pytest.fail("Missing simulator must not start a container")
    assert docker.call_count == 1 and docker.call_args.args[:2] == ("image", "ls")


def _docker(monkeypatch, endpoint=b"127.0.0.1:40123", cid=CID, removed=False, run_timeout=90):
    def fake(command, **opts):
        assert command[0] == "docker" and "PLASMA_API_KEY" not in opts["env"]
        if command[1] == "run":
            assert opts["timeout"] == run_timeout
            data = ("notice\n" + cid if cid else "").encode()
        elif command[1] == "port":
            assert command[2:] == [CID, "5558/tcp"]
            data = endpoint
        else:
            assert command == ["docker", "rm", "-f", CID] and opts["timeout"] == 30
            if removed:
                return SimpleNamespace(returncode=1, stdout=b"No such container")
            data = b""
        return SimpleNamespace(returncode=0, stdout=data)

    monkeypatch.setenv("PLASMA_API_KEY", "must-stay-private")
    run = Mock(side_effect=fake)
    monkeypatch.setattr(resources.subprocess, "run", run)
    monkeypatch.setattr(resources, "capacity", lambda: dict(cpu_ids=[2, 7]))
    return run


@pytest.mark.parametrize("config", [{}, {"cpus": 3, "memory_gib": 8}, {"cpu_id": 7}])
def test_limits_and_cleanup(tmp_path, monkeypatch, config):
    run = _docker(monkeypatch, removed=bool(config))
    with pytest.raises(KeyboardInterrupt):
        with resources.isolated_service(IMAGE, directory=tmp_path, **config) as port:
            assert port == 40123
            raise KeyboardInterrupt
    assert run.call_count == 3
    args = run.call_args_list[0].args[0]
    assert args[-1] == IMAGE and "127.0.0.1::5558" in args
    assert {
        "--pull=never",
        "--rm",
        "--detach",
        "MATLAB_SOCKET_TIMEOUT=86400",
        "MATLAB_IDLE_TIMEOUT=86400",
        "MKL_NUM_THREADS=1",
        "OMP_NUM_THREADS=1",
        "OPENBLAS_NUM_THREADS=1",
        "NUMEXPR_NUM_THREADS=1",
    } <= set(args)
    assert not {"--env-file", "--volume", "--mount", "--network"} & set(args)
    cpus, memory = config.get("cpus", 1), config.get("memory_gib", 6)
    assert args[args.index("--cpus") + 1] == str(cpus)
    assert args[args.index("--memory") + 1] == f"{memory}g"
    if "cpu_id" in config:
        assert args[args.index("--cpuset-cpus") + 1] == "7"
    else:
        assert "--cpuset-cpus" not in args
    assert json.loads((tmp_path / "simulator.json").read_text()) == dict(
        container_id=CID, image=IMAGE, port=40123, cpus=cpus, cpu_id=config.get("cpu_id"), memory_gib=memory
    )


@pytest.mark.parametrize(
    "opts",
    [
        {"cpus": 0},
        {"cpus": 1.2},
        {"memory_gib": True},
        {"cpu_id": 1},
        {"cpu_id": 7, "cpus": 2},
        {"image": "--host"},
    ],
)
def test_refuse_invalid_settings_before_launch(tmp_path, monkeypatch, opts):
    run = _docker(monkeypatch)
    with (
        pytest.raises(ValueError),
        resources.isolated_service(directory=tmp_path, **{"image": IMAGE, **opts}),
    ):
        pass
    run.assert_not_called()


@pytest.mark.parametrize(
    "endpoint", [b"0.0.0.0:5558", b"127.0.0.1:0", b"127.0.0.1:65536", b"127.0.0.1:5558\n127.0.0.1:5559"]
)
def test_remove_only_owned_container_if_binding_invalid(tmp_path, monkeypatch, endpoint):
    run = _docker(monkeypatch, endpoint=endpoint)
    with pytest.raises(RuntimeError), resources.isolated_service(IMAGE, directory=tmp_path):
        pass
    assert run.call_count == 3 and not (tmp_path / "simulator.json").exists()


def test_unknown_container_never_removed(tmp_path, monkeypatch):
    run = _docker(monkeypatch, cid="foreign")
    with pytest.raises(RuntimeError), resources.isolated_service(IMAGE, directory=tmp_path):
        pass
    assert run.call_count == 1


def test_cgroup_and_affinity(tmp_path, monkeypatch):
    proc, group = tmp_path / "proc", tmp_path / "cgroup"
    monkeypatch.setattr(resources, "_PROC", proc)
    monkeypatch.setattr(resources, "_CGROUP", group)
    monkeypatch.setattr(resources.os, "sched_getaffinity", lambda _: {7, 2, 5}, raising=False)
    (proc / "self").mkdir(parents=True)
    (proc / "self/cgroup").write_text("0::/parent/child\n")
    (proc / "meminfo").write_text(f"MemTotal:   {32 << 20} kB\nMemAvailable:   {20 << 20} kB\n")
    parent = group / "parent"
    child = parent / "child"
    child.mkdir(parents=True)
    (parent / "memory.max").write_text(str(12 << 30))
    (parent / "memory.current").write_text(str(9 << 30))
    (parent / "cpu.max").write_text("150000 100000")
    (child / "memory.max").write_text("max")
    (child / "cpu.max").write_text("200000 100000")
    assert resources.capacity() == dict(cpu_ids=[2, 5, 7], total_gib=32, available_gib=3, cpu_quota=1.5)
    (parent / "memory.current").write_text(str(13 << 30))
    assert resources.capacity()["available_gib"] == 0
    (parent / "memory.current").unlink()
    assert resources.capacity()["available_gib"] is None


def test_missing_capacity_not_overstated(tmp_path, monkeypatch):
    monkeypatch.setattr(resources, "_PROC", tmp_path)
    monkeypatch.setattr(resources.os, "sched_getaffinity", Mock(side_effect=OSError), raising=False)
    assert resources.capacity() == dict(cpu_ids=[], total_gib=None, available_gib=None, cpu_quota=None)
