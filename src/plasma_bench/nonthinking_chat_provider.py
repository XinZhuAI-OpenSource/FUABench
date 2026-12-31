"""Chat provider with explicit thinking controls and a fixed output budget."""

from plasma_bench.providers import Provider, _chat_provider

MAX_TOKENS = 512


def options():
    return {"thinking": {"type": "disabled"}, "reasoning_effort": "none", "max_tokens": MAX_TOKENS}


def build(*, model: str, base_url: str, key_env: str, timeout_s: float) -> Provider:
    """Select with plasma_bench.nonthinking_chat_provider:build."""
    return _chat_provider(
        model=model,
        base_url=base_url,
        key_env=key_env,
        timeout_s=timeout_s,
        request_options=options(),
    )
