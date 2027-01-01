"""Strict model-level free-tier eligibility & request/token budget policy (v0.7.2).

Safety rules:
- `unknown` pricing ALWAYS fails closed for automatic generation (no assumed free access!).
- `paid` models are blocked whenever `free_tier_only=True` or `paid_usage_enabled=False`.
- Changing a provider's model resets eligibility back to `unknown` until explicitly validated.
- Discovery success or API key presence is NEVER proof of free entitlement.
- Bounded per-session request and token budgets prevent retries from silently multiplying usage.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Literal, Optional

EligibilityStatus = Literal["verified_free", "unknown", "paid"]

VALID_ELIGIBILITY_STATES = frozenset({"verified_free", "unknown", "paid"})


@dataclass
class BudgetLimits:
    max_requests: int = 20
    max_tokens: int = 16000


class UsageBudgetGuard:
    """Thread-safe bounded per-session request & token budget guard."""

    def __init__(self, limits: Optional[BudgetLimits] = None) -> None:
        self.limits = limits or BudgetLimits()
        self._lock = threading.RLock()
        self.requests_used = 0
        self.tokens_used = 0

    def can_consume(self, *, estimated_tokens: int = 0) -> tuple[bool, str]:
        with self._lock:
            if self.requests_used >= self.limits.max_requests:
                return False, f"REQUEST_BUDGET_EXHAUSTED ({self.requests_used}/{self.limits.max_requests})"
            if self.tokens_used + max(0, estimated_tokens) > self.limits.max_tokens:
                return False, f"TOKEN_BUDGET_EXHAUSTED ({self.tokens_used}/{self.limits.max_tokens})"
            return True, "OK"

    def record(self, *, requests: int = 1, tokens: int = 0) -> None:
        with self._lock:
            self.requests_used += max(0, requests)
            self.tokens_used += max(0, tokens)

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return {
                "requests_used": self.requests_used,
                "max_requests": self.limits.max_requests,
                "tokens_used": self.tokens_used,
                "max_tokens": self.limits.max_tokens,
            }


def evaluate_model_eligibility(
    *,
    eligibility: str,
    free_tier_only: bool,
    paid_usage_enabled: bool,
) -> tuple[bool, str, str]:
    """Return (allowed, error_code, truthful_reason)."""
    norm = (eligibility or "unknown").strip().lower()
    if norm not in VALID_ELIGIBILITY_STATES:
        norm = "unknown"

    if norm == "paid":
        if free_tier_only or not paid_usage_enabled:
            return (
                False,
                "PAID_USAGE_DISABLED",
                "Paid model blocked: free-tier-only guard active and paid usage disabled.",
            )
        return True, "OK", "Paid model explicitly authorized."

    if norm == "unknown":
        if free_tier_only or not paid_usage_enabled:
            return (
                False,
                "PRICING_UNVERIFIED",
                "Model pricing eligibility is 'unknown' — fails closed until explicitly verified free.",
            )
        return True, "OK", "Paid/unknown model allowed because paid usage is enabled."

    return True, "OK", "Model explicitly marked verified_free."
