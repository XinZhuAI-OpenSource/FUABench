"""Shared competition-v0.3 backend for all four EXL-50U tasks."""

import re

from plasma_bench.containers import _docker

BACKEND = "EXL-50U HFM competition-v0.3"
ACCESS_CONTACT = "yuewang@bza.edu.cn"
DEFAULT_IMAGE = "sha256:afeab2e41bc297b9609fae8c1bd9b331e8ddf72073ea51ccfe7dc094bf3fa934"


def simulator_spec():
    return dict(backend=BACKEND, image=DEFAULT_IMAGE, access_contact=ACCESS_CONTACT)


def runtime_image(image: str) -> str:
    """Resolve the pinned manifest to an immutable local ID without a registry address."""
    if image != DEFAULT_IMAGE:
        return image
    # Depending on the Docker store the local ID is the manifest or the config digest.
    rows = _docker("image", "ls", "--digests", "--no-trunc", "--format", "{{.ID}} {{.Digest}}")
    for row in rows.decode("utf-8", errors="replace").splitlines():
        fields = row.split()
        if len(fields) == 2 and image in fields and re.fullmatch(r"sha256:[0-9a-f]{64}", fields[0]):
            return fields[0]
    raise RuntimeError(
        f"No local image matches {BACKEND}. For simulator access, email {ACCESS_CONTACT}."
    )
