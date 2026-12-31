"""Local request accounting. Only the original controller input reaches the API."""

import json
import re
import time
from datetime import datetime, timezone
from hashlib import sha256

from .providers import Provider, ProviderError, token_counts

_TRANSIENT = {
    "model request timed out",
    "model connection failed",
    "model stream returned an error",
    "model stream ended prematurely",
    "model request interrupted before STEP",
}
_PERMANENT = {
    "model refused",
    "model reached the output token limit",
    "unexpected model output",
    "model response did not complete",
    "model stream has no completed answer",
    "model API rejected the request",
    "model certificate verification failed",
}
_HTTP = re.compile(r"model request returned HTTP ([1-5][0-9]{2})")


def is_retryable(reason: str) -> bool:
    """Allow only known transient errors, including those in pre-retry journals."""
    if not isinstance(reason, str):
        return False
    if reason in _TRANSIENT:
        return True
    match = _HTTP.fullmatch(reason)
    return bool(match and (match[1] in ("408", "425", "429") or match[1].startswith("5")))


def _safe_reason(exc):
    if isinstance(exc, TimeoutError):
        return "model request timed out"
    reason = str(exc)
    if reason in _TRANSIENT or reason in _PERMANENT or _HTTP.fullmatch(reason):
        return reason
    return "model request failed or response was malformed"


class Metered:
    def __init__(self, client, directory, *, api_retries=0, before_attempt=None):
        if type(api_retries) is not int or not 0 <= api_retries <= 10:
            raise ValueError("Expected 0 to 10 API retries per decision")
        self.client = client
        self.path = directory / "requests.jsonl"
        self.api_retries = api_retries
        self.before_attempt = before_attempt
        self.attempts = self.decisions = self._used_attempts = 0

    def start_after(self, *, attempts: int, decisions: int, used_attempts: int = 0):
        """Continue a validated prefix, counting any failed calls on its pending frame."""
        if self.attempts or self.decisions:
            raise RuntimeError("Meter already in use")
        if (
            any(type(n) is not int or n < 0 for n in (attempts, decisions, used_attempts))
            or used_attempts > self.api_retries
            or not decisions <= attempts - used_attempts <= decisions * (1 + self.api_retries)
        ):
            raise ValueError("Invalid request or decision counts for recovery")
        self.attempts, self.decisions, self._used_attempts = attempts, decisions, used_attempts

    def complete(self, *, system, payload):
        raw = json.dumps([system, payload], ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        fingerprint = sha256(raw.encode()).hexdigest()
        decision = self.decisions + 1
        for retry in range(self._used_attempts, self.api_retries + 1):
            if retry:
                time.sleep(min(2**retry, 30))
                # Use the frozen observation even if a caller mutated the original.
                system, payload = json.loads(raw)
            if self.before_attempt is not None:
                self.before_attempt()
            self.decisions, self._used_attempts = decision, 0
            self.attempts += 1
            row = {
                "attempt": self.attempts,
                "input_sha256": fingerprint,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "response_model": None,
                "system_fingerprint": None,
                "transport_completed": False,
                "usage": {},
            }
            if self.api_retries:
                row.update(decision_index=decision, retry_index=retry, retryable=False)
            options = {"telemetry": row} if isinstance(self.client, Provider) else {}
            start = time.monotonic()
            try:
                reply = self.client.complete(system=system, payload=payload, **options)
                row.update(usage=token_counts(reply.usage), transport_completed=True)
                return reply
            except (TimeoutError, ProviderError) as exc:
                if not self.api_retries:
                    raise
                reason = _safe_reason(exc)
                row.update(error=reason, retryable=is_retryable(reason))
                if not row["retryable"] or retry == self.api_retries:
                    error = TimeoutError if isinstance(exc, TimeoutError) else ProviderError
                    raise error(reason) from None
            finally:
                if self.api_retries and not row["transport_completed"]:
                    row.setdefault("error", "request interrupted")
                row["elapsed_ms"] = round((time.monotonic() - start) * 1000, 3)
                row["finished_at"] = datetime.now(timezone.utc).isoformat()
                with self.path.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(row, allow_nan=False) + "\n")
