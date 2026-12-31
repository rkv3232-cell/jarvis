"""Unified cloud provider registry enforcing free-first, circuit breaker & privacy."""

from __future__ import annotations

import asyncio
import os
from datetime import datetime
from typing import Any, AsyncIterator, Callable, Optional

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

    async def stream_with_route(
        self,
        provider_order: list[str],
        request: ProviderRequest,
        *,
        allow_fallback_on_private: bool = False,
        now: Optional[datetime] = None,
    ) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        """Yield genuine incremental events: ('meta', ...), ('delta', ...), ('error', ...), ('cancelled', ...), ('done', ...)."""
        import time as _time

        t0 = _time.perf_counter()
        ttft_ms: Optional[float] = None
        last_error: Optional[ProviderError] = None
        # Bound context length safely so oversized histories never blow provider token windows
        trimmed_msgs = list(request.messages[-10:])
        req = ProviderRequest(
            messages=trimmed_msgs,
            system_prompt=request.system_prompt,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            timeout_sec=request.timeout_sec,
            contains_private_context=request.contains_private_context,
            cancel_event=request.cancel_event,
        )

        for idx, pid in enumerate(provider_order):
            provider = self._providers.get(pid)
            if provider is None:
                continue
            if req.contains_private_context and idx > 0 and not allow_fallback_on_private:
                err = ProviderError(
                    ProviderErrorCode.PRIVACY_REROUTE_BLOCKED,
                    "Private context ko silently doosre provider par forward nahi kiya jata.",
                    provider_id=pid,
                )
                yield ("error", err.to_dict())
                return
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

            if req.cancel_event and req.cancel_event.is_set():
                yield ("cancelled", {"provider_id": pid, "reason": "cancelled_before_start"})
                return

            caps = provider.capabilities()
            try:
                model_id = provider.resolve_model(req.model)
            except ProviderError as exc:
                self.tracker.record_failure(pid, exc.code.value, now=now)
                last_error = exc
                continue

            yield (
                "meta",
                {
                    "provider_id": pid,
                    "model": model_id,
                    "streaming": bool(caps.streaming),
                    "buffered": (not caps.streaming),
                },
            )

            emitted_any = False
            total_chars = 0
            try:
                if caps.streaming:
                    async for delta in provider.stream_generate(req):
                        if req.cancel_event and req.cancel_event.is_set():
                            yield (
                                "cancelled",
                                {
                                    "provider_id": pid,
                                    "partial_chars": total_chars,
                                    "ttft_ms": ttft_ms,
                                },
                            )
                            return
                        if ttft_ms is None:
                            ttft_ms = round((_time.perf_counter() - t0) * 1000.0, 2)
                        emitted_any = True
                        total_chars += len(delta)
                        yield ("delta", {"text": delta})
                else:
                    # Explicit buffered fallback labeling for non-streaming providers
                    resp = await provider.generate(req)
                    ttft_ms = round((_time.perf_counter() - t0) * 1000.0, 2)
                    emitted_any = True
                    total_chars = len(resp.text)
                    yield ("delta", {"text": resp.text, "buffered": True})

                if not emitted_any:
                    raise ProviderError(
                        ProviderErrorCode.EMPTY_RESPONSE,
                        f"{pid}: empty stream returned.",
                        provider_id=pid,
                    )

                self.tracker.record_success(pid, now=now)
                yield (
                    "done",
                    {
                        "ok": True,
                        "provider_id": pid,
                        "model": model_id,
                        "ttft_ms": ttft_ms,
                        "total_ms": round((_time.perf_counter() - t0) * 1000.0, 2),
                        "chars": total_chars,
                    },
                )
                return
            except ProviderError as exc:
                if exc.code == ProviderErrorCode.CANCELLED:
                    yield ("cancelled", {"provider_id": pid, "partial_chars": total_chars, "ttft_ms": ttft_ms})
                    return
                self.tracker.record_failure(pid, exc.code.value, now=now)
                last_error = exc
                if emitted_any:
                    # Mid-stream failure: never restart silently on another provider and duplicate text!
                    yield ("error", {**exc.to_dict(), "mid_stream": True, "partial_chars": total_chars})
                    return
                if req.contains_private_context and not allow_fallback_on_private:
                    yield ("error", exc.to_dict())
                    return
                # Small bounded backoff before trying next provider on transient failure
                if exc.retryable:
                    await asyncio.sleep(0.05)

        final_err = last_error or ProviderError(
            ProviderErrorCode.PROVIDER_UNAVAILABLE,
            "Koi bhi authorized cloud provider available nahi hai.",
            provider_id="none",
        )
        yield ("error", final_err.to_dict())

    async def aclose(self) -> None:
        for p in self._providers.values():
            await p.aclose()
