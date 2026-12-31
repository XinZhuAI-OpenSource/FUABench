"""Run local Docker commands with a minimal environment."""

import os
import subprocess


def _docker_env():
    # Keep model credentials out of the Docker client process too.
    keys = (
        "PATH",
        "HOME",
        "LANG",
        "XDG_RUNTIME_DIR",
        "XDG_CONFIG_HOME",
        "SSH_AUTH_SOCK",
        "DOCKER_CONFIG",
        "DOCKER_HOST",
        "DOCKER_CONTEXT",
        "DOCKER_CERT_PATH",
        "DOCKER_TLS_VERIFY",
    )
    return {k: os.environ[k] for k in keys if k in os.environ}


def _docker(*args, timeout=20):
    # No shell, host mounts, inherited container credentials or automatic pulls.
    try:
        result = subprocess.run(
            ["docker", *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            env=_docker_env(),
        )
    except FileNotFoundError:
        raise RuntimeError("Install the Docker CLI") from None
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Docker {args[0]} timed out") from None
    if result.returncode:
        raise RuntimeError(f"Docker {args[0]} failed. Check Docker access and the local simulator image.")
    return result.stdout
