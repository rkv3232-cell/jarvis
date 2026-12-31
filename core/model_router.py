"""Cloud-first model routing config loader and provider health manager.

Enforces PRD v1.0 Section 1 & Section 10:
- NO local LLM, local vision, local OCR, local embedding, or local voice models in v1.0.
- Free-first routing preference; paid usage disabled by default.
- Never prints or logs secret values (only env variable names).
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.contracts import ProviderHealth, StructuredError

_DISALLOWED_LOCAL_MODES = frozenset({"local", "ollama", "vllm", "llamacpp", "onnx", "whisper_local"})


class ProviderConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    mode: str = Field(..., min_length=1)
    api_key_env: Optional[str] = None
    model_env: Optional[str] = None
    enabled: bool = True
    free_tier: bool = True
    requires_explicit_consent: bool = False
    timeout_sec: float = Field(default=15.0, gt=0.0, le=120.0)
    max_retries: int = Field(default=1, ge=0, le=3)
    cooldown_sec: float = Field(default=60.0, ge=1.0, le=3600.0)
    capabilities: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_no_local_models(self) -> "ProviderConfig":
        if self.enabled and self.mode.strip().lower() in _DISALLOWED_LOCAL_MODES:
            raise ValueError(
                f"Provider '{self.id}' uses disallowed local model mode '{self.mode}' in v1.0."
            )
        return self


class BudgetPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paid_usage_enabled: bool = False
    monthly_limit_usd: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def validate_paid_budget(self) -> "BudgetPolicy":
        if self.paid_usage_enabled and self.monthly_limit_usd <= 0.0:
            raise ValueError("paid_usage_enabled=True requires monthly_limit_usd > 0.")
        return self


class ModelRoutingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0")
    no_local_models: bool = True
    free_first: bool = True
    budget: BudgetPolicy = Field(default_factory=BudgetPolicy)
    routes: dict[str, list[str]] = Field(default_factory=dict)
    providers: list[ProviderConfig] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self) -> "ModelRoutingConfig":
        if not self.no_local_models:
            raise ValueError("PRD v1.0 requires no_local_models=True.")
        ids = {p.id for p in self.providers}
        for route_name, chain in self.routes.items():
            for pid in chain:
                if pid not in ids:
                    raise ValueError(f"Route '{route_name}' references unknown provider '{pid}'.")
        return self


def load_routing_config(path: Path) -> ModelRoutingConfig:
    """Load and validate a YAML model routing config."""
    if not path.exists():
        raise FileNotFoundError(f"Routing config not found: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Routing config YAML must be a mapping object.")
    return ModelRoutingConfig.model_validate(raw)


class ModelRouter:
    """Provider selection with cooldown, free-first enforcement, and zero secret exposure."""

    def __init__(
        self,
        config: ModelRoutingConfig,
        *,
        env_getter: Callable[[str], Optional[str]] = os.environ.get,
    ) -> None:
        self.config = config
        self._env_getter = env_getter
        self._providers = {p.id: p for p in config.providers}
        self._health: dict[str, ProviderHealth] = {
            p.id: ProviderHealth(provider_id=p.id) for p in config.providers
        }

    def _is_secret_configured(self, provider: ProviderConfig) -> bool:
        if provider.mode == "deterministic_code":
            return True
        if provider.mode == "local_sqlite":
            return True
        if not provider.api_key_env:
            return False
        return bool((self._env_getter(provider.api_key_env) or "").strip())

    def record_failure(
        self,
        provider_id: str,
        error_code: str,
        *,
        now: Optional[datetime] = None,
    ) -> ProviderHealth:
        """Record failure and activate cooldown window."""
        current = now or datetime.now(timezone.utc)
        provider = self._providers[provider_id]
        state = self._health[provider_id]
        state.consecutive_failures += 1
        state.last_error_code = error_code
        state.available = False
        state.cooldown_until = current + timedelta(seconds=provider.cooldown_sec)
        return state

    def record_success(self, provider_id: str) -> ProviderHealth:
        state = self._health[provider_id]
        state.consecutive_failures = 0
        state.last_error_code = None
        state.cooldown_until = None
        state.available = True
        return state

    def get_health(self, provider_id: str, *, now: Optional[datetime] = None) -> ProviderHealth:
        current = now or datetime.now(timezone.utc)
        provider = self._providers[provider_id]
        state = self._health[provider_id]
        state.configured = self._is_secret_configured(provider)
        in_cooldown = state.cooldown_until is not None and state.cooldown_until > current
        paid_blocked = (not provider.free_tier) and (not self.config.budget.paid_usage_enabled)
        state.available = provider.enabled and state.configured and not in_cooldown and not paid_blocked
        return state

    def select_provider(
        self,
        route_name: str,
        *,
        explicit_consent_granted: bool = False,
        now: Optional[datetime] = None,
    ) -> tuple[Optional[ProviderConfig], Optional[StructuredError]]:
        """Return first healthy eligible provider for a route, or honest error."""
        chain = self.config.routes.get(route_name)
        if not chain:
            return None, StructuredError(
                code="ROUTE_NOT_FOUND",
                message=f"Routing rule '{route_name}' configured nahi hai.",
            )

        reasons: dict[str, str] = {}
        for pid in chain:
            provider = self._providers[pid]
            if not provider.enabled:
                reasons[pid] = "disabled"
                continue
            if (not provider.free_tier) and (not self.config.budget.paid_usage_enabled):
                reasons[pid] = "paid_usage_disabled"
                continue
            if provider.requires_explicit_consent and not explicit_consent_granted:
                reasons[pid] = "explicit_consent_required"
                continue
            health = self.get_health(pid, now=now)
            if not health.configured:
                reasons[pid] = "missing_api_key_env"
                continue
            if health.cooldown_until is not None and health.cooldown_until > (now or datetime.now(timezone.utc)):
                reasons[pid] = "cooldown_active"
                continue
            return provider, None

        return None, StructuredError(
            code="PROVIDER_UNAVAILABLE",
            message=f"Route '{route_name}' ke liye koi cloud/local provider available nahi hai.",
            retryable=any(r == "cooldown_active" for r in reasons.values()),
            details={"route": route_name, "candidates": reasons},
        )

    def summarize_health(self, *, now: Optional[datetime] = None) -> dict[str, dict[str, Any]]:
        """Return redacted health summary suitable for /health or diagnostics."""
        summary: dict[str, dict[str, Any]] = {}
        for pid, provider in self._providers.items():
            h = self.get_health(pid, now=now)
            summary[pid] = {
                "mode": provider.mode,
                "enabled": provider.enabled,
                "configured": h.configured,
                "available": h.available,
                "free_tier": provider.free_tier,
                "last_error_code": h.last_error_code,
                "cooldown_active": h.cooldown_until is not None
                and h.cooldown_until > (now or datetime.now(timezone.utc)),
            }
        return summary
