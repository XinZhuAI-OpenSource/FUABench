"""Decision schedules, JSON decoding and metadata redaction shared by the controllers."""

import json
import math
import re
from pathlib import Path

# Number of rows returned per decision, then number of steps held per row.
STRATEGIES = {"A1": (1, 1), "A2": (4, 1), "A3": (1, 4)}


def strict_json(text: str) -> object:
    """Reject ambiguous duplicate keys, NaN, infinities and overflow."""

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("duplicate field")
        return result

    def finite(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("non-finite number")
        return number

    try:
        return json.loads(text, object_pairs_hook=unique, parse_constant=finite, parse_float=finite)
    except RecursionError:
        raise ValueError("excessive JSON depth") from None


_SECRET = re.compile(
    r"(?:authorization|cookie|apikey|accesskey(?:id)?|password|secret(?:key)?|"
    r"accesstoken|refreshtoken|authtoken|credentials|privatekey)$"
)
_BEARER = re.compile(r"(?i)\b(bearer|basic)\s+[\w.~+/=-]+")
_URL_SECRET = re.compile(r"(?i)(https?://)[^/\s?#]*@|([?&](?:api[_-]?key|token|sig|access_token)=)[^&\s]+")


def clean_metadata(value):
    """Keep request bodies and usage counts, never transport credentials."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            name = re.sub(r"[^a-z0-9]", "", str(key).lower())
            hidden = name == "token" or _SECRET.search(name)
            result[str(key)] = "[redacted]" if hidden else clean_metadata(item)
        return result
    if isinstance(value, (tuple, list)):
        return [clean_metadata(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, str):
        text = _BEARER.sub(r"\1 [redacted]", value)
        return _URL_SECRET.sub(lambda m: (m[1] or m[2]) + "[redacted]" + ("@" if m[1] else ""), text)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value
