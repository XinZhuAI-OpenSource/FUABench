"""Stateless text transport. No runtime plug-in loading, tools or chat history."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from http.client import IncompleteRead
from ssl import SSLCertVerificationError, SSLEOFError
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


@dataclass(frozen=True)
class Completion:
    text: str
    usage: dict = field(default_factory=dict)


class ProviderError(RuntimeError):
    """A provider error safe to include in an episode record."""


_TOKEN_FIELDS = (
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "input_tokens",
    "output_tokens",
    "cached_tokens",
    "reasoning_tokens",
    "prompt_cache_hit_tokens",
    "prompt_cache_miss_tokens",
)


def token_counts(usage):
    """Allow only nonnegative integer counters, including nested detail fields."""
    if not isinstance(usage, dict):
        return {}
    counts = {k: usage[k] for k in _TOKEN_FIELDS if type(usage.get(k)) is int and usage[k] >= 0}
    for detail, key in (
        ("completion_tokens_details", "reasoning_tokens"),
        ("output_tokens_details", "reasoning_tokens"),
        ("prompt_tokens_details", "cached_tokens"),
        ("input_tokens_details", "cached_tokens"),
    ):
        nested = usage.get(detail)
        if isinstance(nested, dict) and type(nested.get(key)) is int and nested[key] >= 0:
            counts.setdefault(key, nested[key])
    return counts


class Provider:
    def __init__(self, request: Callable[..., Completion], *, records_stream=False):
        self._request = request
        self._records_stream = records_stream

    def complete(self, *, system: str, payload: dict, telemetry: dict | None = None) -> Completion:
        try:
            # Telemetry stays local, even for a stream that fails after reporting usage.
            options = {"telemetry": telemetry} if self._records_stream else {}
            result = self._request(system=system, payload=payload, **options)
            if not isinstance(result, Completion) or not isinstance(result.text, str):
                raise TypeError
            return Completion(result.text, token_counts(result.usage))
        except TimeoutError:
            raise TimeoutError("model request timed out") from None
        except HTTPError as exc:
            exc.close()
            raise ProviderError(f"model request returned HTTP {int(exc.code)}") from None
        except URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise TimeoutError("model request timed out") from None
            if isinstance(exc.reason, SSLCertVerificationError):
                raise ProviderError("model certificate verification failed") from None
            raise ProviderError("model connection failed") from None
        except (ConnectionError, IncompleteRead, SSLEOFError):
            raise ProviderError("model connection failed") from None
        except ProviderError:
            raise
        except Exception:
            # Error bodies and exception messages can include authorization data.
            raise ProviderError("model request failed or response was malformed") from None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def sse_events(response):
    """Read SSE data records, including comments and multiline data fields."""
    name, data = "", []
    for raw in response:
        line = raw.decode("utf-8").rstrip("\r\n")
        if not line:
            if data:
                yield name, "\n".join(data)
            name, data = "", []
            continue
        field, _, value = line.partition(":")
        if value.startswith(" "):
            value = value[1:]
        if field == "event":
            name = value
        elif field == "data":
            data.append(value)
    if data:
        yield name, "\n".join(data)


def _chat_provider(
    *,
    model: str,
    base_url: str,
    key_env: str,
    timeout_s: float,
    request_options: dict | None = None,
    response_reader: Callable[..., Completion] | None = None,
    stream_reader: Callable[..., Completion] | None = None,
) -> Provider:
    try:
        root = urlsplit(base_url)
        if (
            root.scheme not in {"http", "https"}
            or not root.hostname
            or root.username is not None
            or root.fragment
        ):
            raise ValueError
        root.port  # Triggers validation of a supplied port.
        url = root._replace(path=root.path.rstrip("/") + "/chat/completions").geturl()
    except ValueError:
        raise ProviderError("invalid model API root") from None
    if not model.strip():
        raise ProviderError("model name is required")
    headers = {"Content-Type": "application/json"}
    key = ""
    if stream_reader is not None:
        headers["Accept"] = "text/event-stream"
    if key_env:
        key = os.environ.get(key_env, "").strip()
        if not key:
            raise ProviderError("model API key is missing")
        headers["Authorization"] = f"Bearer {key}"
    opener = build_opener(_NoRedirect())

    def request(*, system: str, payload: dict, telemetry=None) -> Completion:
        prompt = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        body = {
            **(request_options or {}),
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        if stream_reader is not None:
            body.update(stream=True, stream_options={"include_usage": True})
        req = Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), headers=headers)
        with opener.open(req, timeout=timeout_s) as response:
            if stream_reader is not None:
                return stream_reader(response, telemetry=telemetry, secret=key)
            data = json.load(response)
            if response_reader is not None:
                return response_reader(data, telemetry=telemetry, secret=key)
        return Completion(data["choices"][0]["message"]["content"], data.get("usage", {}))

    return Provider(request, records_stream=stream_reader is not None or response_reader is not None)
