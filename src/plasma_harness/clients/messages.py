"""Host-side, credentialed Messages transport for the isolated DeepSeek runtime."""

from __future__ import annotations

import json
import os
import re
import time
from threading import Event
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from plasma_bench.providers import _NoRedirect, sse_events
from plasma_bench.records import now

from ..study import CLIENTS
from .common import literal_command

MODEL = CLIENTS["deepseek-harness"].model
REQUESTED_VERSION = "DeepSeek-V4.1-Flash-1214"
MAX_TOKENS = 393216
NETWORK_TIMEOUT = 600
MAX_BUFFER_BYTES = 128 * 1024 * 1024
MESSAGES = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def endpoint():
    """Require an explicit HTTPS Messages API root, including the version component."""
    base = os.getenv("DEEPSEEK_BASE_URL", "").rstrip("/")
    parts = urlsplit(base)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.query
        or parts.fragment
        or not parts.path.endswith("/v1")
    ):
        raise ValueError("Set DEEPSEEK_BASE_URL to an HTTPS Messages root ending in /v1")
    if not os.getenv("DEEPSEEK_API_KEY"):
        raise ValueError("Set DEEPSEEK_API_KEY on the evaluator host")
    return base + "/messages"


def authorized(route, token, body, *, timeout):
    if route != "/messages":
        raise ValueError("Invalid DeepSeek API route")
    request = Request(
        endpoint(),
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "Authorization": "Bearer " + token,
            "anthropic-version": "2023-06-01",
        },
    )
    return build_opener(_NoRedirect()).open(request, timeout=timeout)


def _append(path, data):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n")


class Messages:
    """Private relay. No request, response body, thought, header, or raw error is logged."""

    def __init__(self, folder, token, effort, request=authorized):
        if effort not in CLIENTS["deepseek-harness"].efforts:
            raise ValueError("Unsupported reasoning effort")
        self.folder = folder
        self.token = token
        self.effort = effort
        self.max_tokens = MAX_TOKENS
        self.request = request
        self.cancel = Event()
        self.calls = []
        self.commands = self.unexpected = 0
        self.error = None
        self.rejection = None

    def __call__(self, data, write, *, compaction=False):
        if self.error or self.cancel.is_set():
            raise RuntimeError("Relay closed")
        purpose = "compaction" if compaction else "agent"
        output, thinking = data.get("output_config"), data.get("thinking")
        checks = {
            "model": data.get("model") == MODEL,
            "stream": data.get("stream") is True,
            "output_config.effort": isinstance(output, dict) and output.get("effort") == self.effort,
            "thinking.type": isinstance(thinking, dict) and thinking.get("type") == "enabled",
            "max_tokens": type(data.get("max_tokens")) is int and 0 < data["max_tokens"] <= self.max_tokens,
        }
        if fields := [k for k, ok in checks.items() if not ok]:
            # A local rejection is not a billable request. Record names only.
            self.rejection = dict(purpose=purpose, fields=fields)
            self.error = "dsh_request_config_mismatch"
            raise ValueError(self.error)
        # Only the model protocol leaves the machine. Drop DSH plugin inventory.
        body = {
            k: v
            for k, v in data.items()
            if k
            in (
                "model",
                "stream",
                "messages",
                "max_tokens",
                "thinking",
                "output_config",
                "system",
                "tools",
                "tool_choice",
                "stop_sequences",
                "temperature",
                "top_p",
                "top_k",
            )
        }
        wire = json.dumps(body, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
        # Publish a cutoff only after the final usage row is on disk. The local
        # gateway serves one request at a time and rejects all further calls.
        if not self._attempt(wire, write, purpose, body["max_tokens"]):
            self.error = "token_limit"
            raise RuntimeError(self.error)

    def _attempt(self, wire, write, purpose, max_tokens):
        """False only for an explicit max_tokens stop from the gateway."""
        started = time.monotonic()
        usage = {}
        entry = dict(
            request_index=len(self.calls) + 1,
            started_at=now(),
            effort=self.effort,
            purpose=purpose,
            first_request_index=len(self.calls) + 1,
            retry_index=0,
            model=MODEL,
            max_tokens=max_tokens,
            usage=usage,
            finished=False,
        )
        try:
            with self.request("/messages", self.token, wire, timeout=NETWORK_TIMEOUT) as response:
                if response.status != 200 or response.headers.get_content_type() != "text/event-stream":
                    raise ValueError("Bad gateway stream")
                tools = {}
                # Buffer the whole candidate in memory so that an abandoned
                # message_start, thought or command can never enter SDK history.
                pending = bytearray()
                heartbeat = started
                seen_start = False
                closed_tools = []
                for event, raw in sse_events(response):
                    if self.cancel.is_set() or self.token in raw:
                        raise ValueError("Interrupted or unsafe response")
                    if raw == "[DONE]":
                        break
                    packet = json.loads(raw)
                    kind = packet.get("type")
                    if kind == "error" or event == "error":
                        raise ValueError("Gateway event error")
                    if not re.fullmatch(r"[a-z_]{1,64}", kind) or event not in ("", kind):
                        raise ValueError("Bad gateway event")
                    if not seen_start and kind not in ("message_start", "ping"):
                        raise ValueError("Missing message start")
                    payload = packet["message"] if kind == "message_start" else packet
                    if kind == "message_start":
                        if seen_start:
                            raise ValueError("Duplicate message start")
                        seen_start = True
                        model = payload.get("model")
                        if model and model.lower() not in (MODEL, REQUESTED_VERSION.lower()):
                            self.error = "unexpected_response_model"
                            raise ValueError(self.error)
                        entry["response_model"] = model
                    counters = payload.get("usage") or {}
                    for k in MESSAGES:
                        if type(counters.get(k)) is int and counters[k] >= 0:
                            usage[k] = counters[k]
                    detail = counters.get("output_tokens_details") or {}
                    if type(detail.get("reasoning_tokens")) is int and detail["reasoning_tokens"] >= 0:
                        usage["reasoning_tokens"] = detail["reasoning_tokens"]
                    idx = packet.get("index")
                    if kind == "content_block_start":
                        block = packet["content_block"]
                        if block.get("type") == "tool_use":
                            tools[idx] = [block.get("name"), block.get("input"), ""]
                        elif block.get("type") not in ("text", "thinking", "redacted_thinking"):
                            self.error = "unexpected_content_block"
                            raise ValueError(self.error)
                    if kind == "content_block_delta" and idx in tools:
                        tools[idx][2] += packet["delta"].get("partial_json", "")
                    if kind == "message_delta":
                        reason = packet["delta"].get("stop_reason")
                        if reason not in (None, "end_turn", "tool_use", "stop_sequence", "max_tokens"):
                            self.error = "gateway_stop"
                            raise ValueError(self.error)
                        if reason is not None:
                            if "stop_reason" in entry:
                                raise ValueError("Duplicate stop reason")
                            entry["stop_reason"] = reason
                        if reason == "max_tokens":
                            entry["error"] = "token_limit"
                            return False
                    frame = (
                        "event: "
                        + kind
                        + "\ndata: "
                        + json.dumps(packet, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
                        + "\n\n"
                    ).encode()
                    if len(pending) + len(frame) > MAX_BUFFER_BYTES:
                        raise ValueError("Gateway response too large")
                    pending.extend(frame)
                    if time.monotonic() - heartbeat >= 20:
                        write(b": keepalive\n\n")
                        heartbeat = time.monotonic()
                    if kind == "content_block_stop" and idx in tools:
                        closed_tools.append(tools.pop(idx))
                    if kind == "message_stop":
                        if tools or not entry.get("stop_reason") or self.cancel.is_set():
                            raise ValueError("Incomplete command")
                        # A cutoff can split tool JSON even if the block was closed.
                        # Only parse and release commands from complete responses.
                        for name, initial, args in closed_tools:
                            if len(args) > 65536:
                                raise ValueError("Tool input too large")
                            op = literal_command(name, json.loads(args) if args else initial)
                            if purpose == "compaction" or not op or entry.get("command"):
                                self.unexpected += 1
                                self.error = "unexpected_tool_command"
                                raise ValueError(self.error)
                            entry["command"] = op
                        write(bytes(pending))
                        self.commands += len(closed_tools)
                        entry["finished"] = True
                        return True
                raise ValueError("Gateway stream interrupted")
        except Exception as exc:
            # Only expose status codes and internal classifications.
            status = exc.code if isinstance(exc, HTTPError) else None
            if self.cancel.is_set():
                self.error = "operator_stop"
            self.error = self.error or (f"http_{status}" if status else "gateway_stream_error")
            entry["error"] = self.error
            raise RuntimeError(self.error) from None
        finally:
            entry["elapsed_ms"] = round((time.monotonic() - started) * 1000)
            self.calls.append(entry)
            _append(self.folder / "api-usage.jsonl", entry)
