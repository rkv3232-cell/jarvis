"""Unified cloud provider registry enforcing free-first, circuit breaker & privacy."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Callable, Optional

from providers.base import (
    BaseCloudProvider,
    ProviderError,
    ProviderErrorCode,
    ProviderRequest,
    ProviderResponse,
)
from providers.gemini_provider import GeminiProvider
from providers.groq_provider import GroqProvider
from providers.openrouter_provider import OpenRouterProvider
from providers.provider_health import ProviderCircuitTracker
from providers.usage_tracker import UsageTracker


class ProviderRegistry:
    """Manages async cloud providers without printing secrets or silently rerouting private context."""

    def __init__(
        self,
        *,
        providers: Optional[list[BaseCloudProvider]] = None,
        paid_usage_enabled: bool = False,
        tracker: Optional[ProviderCircuitTracker] = None,
        usage: Optional[UsageTracker] = None,
        env_getter: Callable[[str], Optional[str]] = os.environ.get,
    ) -> None:
        self.paid_usage_enabled = paid_usage_enabled
        self.tracker = tracker or ProviderCircuitTracker()
        self.usage = usage or UsageTracker()
        if providers is None:
            providers = [
                GroqProvider(api_key=env_getter("GROQ_API_KEY"), default_model=env_getter("GROQ_MODEL")),
                OpenRouterProvider(api_key=env_getter("OPENROUTER_API_KEY"), default_model=env_getter("OPENROUTER_MODEL")),
                GeminiProvider(api_key=env_getter("GEMINI_API_KEY"), default_model=env_getter("GEMINI_MODEL")),
            ]
        self._providers: dict[str, BaseCloudProvider] = {p.provider_id: p for p in providers}

    def list_capabilities(self, *, now: Optional[datetime] = None) -> list[dict[str, Any]]:
        out = []
        for pid, p in self._providers.items():
            caps = p.capabilities()
            out.append(
                {
                    "provider_id": pid,
                    "configured": p.is_configured(),
                    "model_configured": bool(p._default_model),
                    "streaming": caps.streaming,
                    "model_discovery": caps.model_discovery,
                    "vision": caps.vision,
                    "free_tier": caps.free_tier_configured,
                    "api_key_env": caps.api_key_env,
                    "model_env": caps.model_env,
                    "health": self.tracker.snapshot(pid, now=now),
                }
            )
        return out

    async def generate_with_route(
        self,
        provider_order: list[str],
        request: ProviderRequest,
        *,
        allow_fallback_on_private: bool = False,
        now: Optional[datetime] = None,
    ) -> ProviderResponse:
        """Dispatch request across eligible providers respecting cooldown & privacy rules."""
        last_error: Optional[ProviderError] = None
        for idx, pid in enumerate(provider_order):
            provider = self._providers.get(pid)
            if provider is None:
                continue
            if request.contains_private_context and idx > 0 and not allow_fallback_on_private:
                raise ProviderError(
                    ProviderErrorCode.PRIVACY_REROUTE_BLOCKED,
                    "Private context ko silently doosre provider par forward nahi kiya jata.",
                    provider_id=pid,
                )
            if not provider.free_tier and not self.paid_usage_enabled:
                last_error = ProviderError(
                    ProviderErrorCode.PAID_USAGE_DISABLED,
                    f"{pid}: paid usage disabled by default.",
                    provider_id=pid,
                )
                continue
            if not provider.is_configured():
                last_error = ProviderError(
                    ProviderErrorCode.MISSING_CREDENTIALS,
                    f"{pid}: credentials missing.",
                    provider_id=pid,
                )
                continue
            can_call, reason = self.tracker.can_call(pid, now=now)
            if not can_call:
                last_error = ProviderError(
                    ProviderErrorCode.RATE_LIMITED,
                    f"{pid}: skipped ({reason}).",
                    provider_id=pid,
                    retryable=True,
                )
                continue

            try:
                resp = await provider.generate(request)
                self.tracker.record_success(pid, now=now)
                self.usage.record(pid, resp.usage)
                return resp
            except ProviderError as exc:
                if exc.code == ProviderErrorCode.CANCELLED:
                    raise
                self.tracker.record_failure(pid, exc.code.value, now=now)
                last_error = exc
                if request.contains_private_context and not allow_fallback_on_private:
                    raise

        raise last_error or ProviderError(
            ProviderErrorCode.PROVIDER_UNAVAILABLE,
            "Koi bhi authorized cloud provider available nahi hai.",
            provider_id="none",
        )

    async def aclose(self) -> None:
        for p in self._providers.values():
            await p.aclose()
