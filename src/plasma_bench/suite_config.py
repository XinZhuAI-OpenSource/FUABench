"""Translate a shareable experiment selection to the existing suite options."""

from pathlib import Path

import yaml


def _root(path):
    try:
        root = yaml.compose(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    except (yaml.YAMLError, UnicodeError, RecursionError) as exc:
        raise ValueError("Invalid experiment YAML") from exc
    if not isinstance(root, yaml.MappingNode) or not root.value:
        raise ValueError("Expected a non-empty experiment mapping")
    return root


def options(path: Path, *, schema, lists, singles) -> list[str]:
    """Read scalars as text and let the prediction parser validate their types.

    Never load Python objects or take authorization, output paths, external
    endpoints, credentials or execute/resume flags from a shared document.
    """
    root = _root(path)
    seen = set()
    flags = []
    for name, node in root.value:
        if not isinstance(name, yaml.ScalarNode) or name.value not in lists | singles | {"task_schema"}:
            raise ValueError("Unknown experiment field. Check the suite configuration guide.")
        key = name.value
        if key in seen:
            raise ValueError(f"Duplicate experiment field: {key}")
        seen.add(key)
        if key == "task_schema":
            if not isinstance(node, yaml.ScalarNode) or node.value != schema:
                raise ValueError(f"Unknown task_schema. See docs/prediction.md for {schema}.")
            continue
        if key in lists:
            if not isinstance(node, yaml.SequenceNode) or not node.value:
                raise ValueError(f"{key} requires a non-empty list")
            values = node.value
        else:
            values = [node]
        flags.append("--" + key.replace("_", "-"))
        for value in values:
            if (
                not isinstance(value, yaml.ScalarNode)
                or not value.value.strip()
                or value.value.startswith("-")
                or value.value != value.value.strip()
            ):
                raise ValueError(f"Invalid value for {key}")
            flags.append(value.value)
    if not flags:
        raise ValueError("Missing experiment selections")
    if "task_schema" not in seen:
        raise ValueError(f"Check the task IDs in docs/prediction.md, then set task_schema: {schema}")
    return flags
