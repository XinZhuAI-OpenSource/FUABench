"""Shared competition-v0.3 backend for all four EXL-50U tasks."""

from plasma_bench.containers import _docker

BACKEND = "EXL-50U HFM competition-v0.3"
REPOSITORY = "crpi-q4qg69o2szruzmaa.cn-beijing.personal.cr.aliyuncs.com/enn_smart/hfm-server"
DEFAULT_IMAGE = "sha256:afeab2e41bc297b9609fae8c1bd9b331e8ddf72073ea51ccfe7dc094bf3fa934"
PUBLIC_IMAGE = f"{REPOSITORY}@{DEFAULT_IMAGE}"


def simulator_spec():
    return dict(backend=BACKEND, image=DEFAULT_IMAGE, reference=PUBLIC_IMAGE)


def runtime_image(image: str) -> str:
    """Prefer the pinned repository reference on Docker stores whose image ID
    is the config digest. Keep existing mirror installs addressed by ID working.
    Docker image inspect only reads local metadata.
    """
    if image != DEFAULT_IMAGE:
        return image
    try:
        _docker("image", "inspect", PUBLIC_IMAGE, "--format", "{{.Id}}")
    except RuntimeError:
        return DEFAULT_IMAGE
    return PUBLIC_IMAGE
