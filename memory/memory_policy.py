"""Memory policy, redaction, scope validation, and bounded context limits."""

from __future__ import annotations

from core.policy_engine import redact_secrets

DEFAULT_MAX_CONTEXT_CHARS = 3000
DEFAULT_MAX_RESULTS = 5
MAX_RESULTS_LIMIT = 20
DEFAULT_RETENTION_DAYS = 180


def sanitize_memory_text(text: str, *, max_chars: int = 2000) -> str:
    """Redact secrets/PII and bound text size before storing or returning memory."""
    cleaned = redact_secrets((text or "").strip())
    return cleaned[:max_chars]


def validate_scope(scope: str) -> str:
    s = (scope or "").strip()
    if not s or len(s) > 128:
        raise ValueError("Memory scope must be non-empty (<=128 chars).")
    return s


def bound_limit(limit: int) -> int:
    return max(1, min(int(limit), MAX_RESULTS_LIMIT))
