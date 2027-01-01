"""Provider health tracking, rate-limit cooldown, and circuit breaker."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class _ProviderState:
    consecutive_failures: int = 0
    cooldown_until: Optional[datetime] = None
    circuit: CircuitState = CircuitState.CLOSED
    last_error_code: Optional[str] = None
    last_success_at: Optional[datetime] = None


class ProviderCircuitTracker:
    """Tracks cooldowns and opens circuit after repeated failures."""

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        cooldown_sec: float = 60.0,
        rate_limit_cooldown_sec: float = 90.0,
    ) -> None:
        self.failure_threshold = max(1, failure_threshold)
        self.cooldown_sec = cooldown_sec
        self.rate_limit_cooldown_sec = rate_limit_cooldown_sec
        self._states: dict[str, _ProviderState] = {}

    def _state(self, provider_id: str) -> _ProviderState:
        if provider_id not in self._states:
            self._states[provider_id] = _ProviderState()
        return self._states[provider_id]

    def can_call(self, provider_id: str, *, now: Optional[datetime] = None) -> tuple[bool, str]:
        current = now or datetime.now(timezone.utc)
        st = self._state(provider_id)
        if st.cooldown_until is not None and current < st.cooldown_until:
            return False, "COOLDOWN_ACTIVE"
        if st.circuit == CircuitState.OPEN and (st.cooldown_until is None or current >= st.cooldown_until):
            st.circuit = CircuitState.HALF_OPEN
        return True, "OK"

    def record_success(self, provider_id: str, *, now: Optional[datetime] = None) -> None:
        current = now or datetime.now(timezone.utc)
        st = self._state(provider_id)
        st.consecutive_failures = 0
        st.cooldown_until = None
        st.circuit = CircuitState.CLOSED
        st.last_error_code = None
        st.last_success_at = current

    def record_failure(
        self,
        provider_id: str,
        error_code: str,
        *,
        now: Optional[datetime] = None,
        retry_after_sec: Optional[float] = None,
    ) -> None:
        current = now or datetime.now(timezone.utc)
        st = self._state(provider_id)
        st.consecutive_failures += 1
        st.last_error_code = error_code
        if error_code == "RATE_LIMITED":
            wait_s = max(self.rate_limit_cooldown_sec, float(retry_after_sec)) if retry_after_sec else self.rate_limit_cooldown_sec
            st.cooldown_until = current + timedelta(seconds=min(wait_s, 300.0))
        if st.consecutive_failures >= self.failure_threshold or st.circuit == CircuitState.HALF_OPEN:
            st.circuit = CircuitState.OPEN
            st.cooldown_until = current + timedelta(seconds=self.cooldown_sec)
        elif error_code == "QUOTA_EXHAUSTED":
            st.circuit = CircuitState.OPEN
            st.cooldown_until = current + timedelta(seconds=self.cooldown_sec * 5)

    def snapshot(self, provider_id: str, *, now: Optional[datetime] = None) -> dict:
        current = now or datetime.now(timezone.utc)
        st = self._state(provider_id)
        cooldown_active = st.cooldown_until is not None and current < st.cooldown_until
        return {
            "circuit": st.circuit.value,
            "consecutive_failures": st.consecutive_failures,
            "cooldown_active": cooldown_active,
            "last_error_code": st.last_error_code,
            "last_success_at": st.last_success_at.isoformat() if st.last_success_at else None,
        }
