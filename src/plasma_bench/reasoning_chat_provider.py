"""Shared Chat Completions contracts, including the gateway's non-streaming default."""

import json
import math
import re

from plasma_bench.providers import (
    Completion,
    Provider,
    ProviderError,
    _chat_provider,
    sse_events,
    token_counts,
)

from . import nonthinking_chat_provider as nonthinking

MODELS = ("gpt-6.3-astra", "deepseek-flash")
EFFORTS = ("low", "high", "max")
DEFAULT_EFFORT = "max"
NONSTREAMING = {"default": "gateway-default-v1", "none": "paired-no-thinking-v1"}
PROTOCOL = "paired-chat-v2"
# A previous max-effort reply used all 8,192 tokens on reasoning alone.
# Keep the same ceiling for both models, without model-specific options.
MAX_TOKENS = 32768
PAIRED_PROVIDER = "benchmark-chat"


def paired_options(effort: str) -> dict:
    """Exactly one wire contract. Gateway acceptance must be checked before a study."""
    if effort not in EFFORTS:
        raise ProviderError("benchmark-chat requires --reasoning-effort low, high or max")
    return {"reasoning_effort": effort, "max_tokens": MAX_TOKENS}


def model_id(value: str) -> str:
    """Model IDs are public labels in reports. Never accept credentials or URLs."""
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._/@:+-]{0,191}", value)
        or "//" in value
        or value.lower().startswith("sk-")
    ):
        raise ValueError("Expected a model ID, not an API URL or key")
    return value


def build_paired(
    *, model: str, effort: str, base_url: str, key_env: str, timeout_s: float, custom: bool = False
) -> Provider:
    if not custom and model not in MODELS:
        raise ProviderError("unsupported benchmark-chat model")
    try:
        model_id(model)
    except ValueError as exc:
        raise ProviderError("invalid benchmark-chat model ID") from exc
    if not math.isfinite(timeout_s) or timeout_s <= 0:
        raise ProviderError("timeout_s must be positive and finite")
    if effort in NONSTREAMING:
        return _chat_provider(
            model=model,
            base_url=base_url,
            key_env=key_env,
            timeout_s=timeout_s,
            request_options=nonthinking.options() if effort == "none" else {},
            response_reader=_default_completion,
        )
    return _chat_provider(
        model=model,
        base_url=base_url,
        key_env=key_env,
        timeout_s=timeout_s,
        request_options=paired_options(effort),
        stream_reader=_completion,
    )


def _identifier(value, secret):
    """Keep only short, public-looking service IDs. Never store headers or URLs."""
    if (
        isinstance(value, str)
        and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/+-]{0,127}", value)
        and "://" not in value
        and "sk-" not in value.lower()
        and not (secret and secret in value)
    ):
        return value
    return None


def _stream_error(error):
    """Convert structured gateway failures to safe reasons without logging the body."""
    if isinstance(error, dict):
        for field in ("code", "type"):
            code = error.get(field)
            if code in ("length", "max_tokens", "max_output_tokens", "output_token_limit"):
                return "model reached the output token limit"
            if code in ("refusal", "content_filter", "content_policy_violation"):
                return "model refused"
            if code in (
                "invalid_api_key",
                "authentication_error",
                "permission_error",
                "insufficient_quota",
                "invalid_request_error",
                "context_length_exceeded",
            ):
                return "model API rejected the request"
        for field in ("status", "status_code", "code"):
            status = str(error.get(field))
            if re.fullmatch(r"[45][0-9]{2}", status):
                return "model request returned HTTP " + status
    return "model stream returned an error"


def _answer(text, usage, secret):
    # Never persist a gateway's verbatim echo of the bearer token in raw logs.
    if secret and (text.strip() == secret or (len(secret) >= 8 and secret in text)):
        raise ProviderError("model response contained credentials")
    return Completion(text, usage)


def _default_completion(packet, *, telemetry=None, secret="") -> Completion:
    usage = token_counts(packet.get("usage"))
    if telemetry is not None:
        telemetry.update(
            usage=usage,
            response_model=_identifier(packet.get("model"), secret),
            system_fingerprint=_identifier(packet.get("system_fingerprint"), secret),
        )
    if packet.get("error"):
        raise ProviderError(_stream_error(packet["error"]))
    (choice,) = packet["choices"]
    reason = choice.get("finish_reason")
    if reason == "length":
        raise ProviderError("model reached the output token limit")
    if reason == "content_filter" or choice.get("message", {}).get("refusal"):
        raise ProviderError("model refused")
    if reason not in (None, "stop"):
        raise ProviderError("model response did not complete")
    text = choice["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise ProviderError("model stream has no completed answer")
    return _answer(text, usage, secret)


def _completion(response, *, telemetry=None, secret="") -> Completion:
    parts = []
    usage = {}
    stopped = False
    rejected = None
    try:
        for name, data in sse_events(response):
            if data == "[DONE]":
                if name == "error":
                    raise ProviderError("model stream returned an error")
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                if name == "error":
                    raise ProviderError("model stream returned an error") from None
                raise
            if name == "error" and not isinstance(chunk, dict):
                raise ProviderError("model stream returned an error")
            # Gateway counters are cumulative. A final usage packet replaces previous
            # values for the same field. Never sum snapshots within a single request.
            usage.update(token_counts(chunk.get("usage")))
            if telemetry is not None:
                telemetry["usage"] = usage
                for source, dest in (
                    ("model", "response_model"),
                    ("system_fingerprint", "system_fingerprint"),
                ):
                    value = _identifier(chunk.get(source), secret)
                    if value:
                        telemetry[dest] = value
            if rejected:
                continue
            # A final usage-only chunk may arrive after finish_reason.
            for choice in chunk.get("choices", []):
                delta = choice.get("delta") or {}
                if delta.get("refusal") or choice.get("finish_reason") == "content_filter":
                    rejected = "model refused"
                    break
                if stopped or choice.get("index", 0) != 0:
                    rejected = "unexpected model output"
                    break
                # Exclude all reasoning deltas from both control actions and logs.
                if delta.get("content"):
                    parts.append(delta["content"])
                reason = choice.get("finish_reason")
                if reason == "length":
                    rejected = "model reached the output token limit"
                    break
                if reason not in (None, "stop"):
                    rejected = "model response did not complete"
                    break
                stopped = reason == "stop"
            if not rejected and (name == "error" or chunk.get("error")):
                raise ProviderError(_stream_error(chunk.get("error") or chunk))
        else:
            raise ProviderError("model stream ended prematurely")
    except Exception:
        # A later stream failure must not turn a known refusal or truncation
        # into a chance to request another action for this same observation.
        if rejected:
            raise ProviderError(rejected) from None
        raise
    if rejected:
        raise ProviderError(rejected)
    text = "".join(parts)
    if not stopped or not text.strip():
        raise ProviderError("model stream has no completed answer")
    return _answer(text, usage, secret)


def build(*, model: str, base_url: str, key_env: str, timeout_s: float) -> Provider:
    """Compatibility entry point uses the same request as a max-effort study."""
    return build_paired(
        model=model, effort=DEFAULT_EFFORT, base_url=base_url, key_env=key_env, timeout_s=timeout_s
    )
