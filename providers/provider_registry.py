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
from providers.free_tier_policy import UsageBudgetGuard, evaluate_model_eligibility
from providers.provider_health import ProviderCircuitTracker
from providers.secret_store import ProviderSecretStore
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
        budget: Optional[UsageBudgetGuard] = None,
        secret_store: Optional[ProviderSecretStore] = None,
        env_getter: Callable[[str], Optional[str]] = os.environ.get,
    ) -> None:
        self.paid_usage_enabled = paid_usage_enabled
        self.tracker = tracker or ProviderCircuitTracker()
        self.usage = usage or UsageTracker()
        self.budget = budget or UsageBudgetGuard()
        self.secret_store = secret_store
        self._env_getter = env_getter
        if providers is None:
            providers = [
                GroqProvider(api_key=self._resolve_key("groq_cloud", "GROQ_API_KEY"), default_model=self._resolve_model("groq_cloud", "GROQ_MODEL")),
                OpenRouterProvider(api_key=self._resolve_key("openrouter_cloud", "OPENROUTER_API_KEY"), default_model=self._resolve_model("openrouter_cloud", "OPENROUTER_MODEL")),
                GeminiProvider(api_key=self._resolve_key("gemini_cloud", "GEMINI_API_KEY"), default_model=self._resolve_model("gemini_cloud", "GEMINI_MODEL")),
            ]
        self._providers: dict[str, BaseCloudProvider] = {p.provider_id: p for p in providers}

    def _resolve_key(self, provider_id: str, env_name: str) -> Optional[str]:
        if self.secret_store is not None:
            stored = self.secret_store.get_key(provider_id)
            if stored:
                return stored
        return self._env_getter(env_name)

    def _resolve_model(self, provider_id: str, env_name: str) -> Optional[str]:
        if self.secret_store is not None:
            meta = self.secret_store.read_meta().get(provider_id) or {}
            m = str(meta.get("model") or "").strip()
            if m:
                return m
        return self._env_getter(env_name)

    def reload_from_store(self) -> None:
        if self.secret_store is None:
            return
        meta_map = self.secret_store.read_meta()
        for pid, p in self._providers.items():
            caps = p.capabilities()
            if caps.source_kind != "live_cloud":
                continue
            stored_key = self.secret_store.get_key(pid)
            env_key = self._env_getter(caps.api_key_env)
            effective_key = stored_key if stored_key else (env_key or "")
            m = str((meta_map.get(pid) or {}).get("model") or "").strip() or (self._env_getter(caps.model_env) or "")
            p.set_credentials(api_key=effective_key, default_model=m)

    def get_provider(self, provider_id: str) -> Optional[BaseCloudProvider]:
        return self._providers.get(provider_id)

    def ordered_route(self, preferred_order: Optional[list[str]] = None) -> list[str]:
        if self.secret_store is None:
            return list(preferred_order or self._providers.keys())
        meta = self.secret_store.read_meta()
        enabled_pids = [pid for pid in self._providers if bool((meta.get(pid) or {}).get("enabled", True))]
        enabled_pids.sort(key=lambda pid: int((meta.get(pid) or {}).get("priority", 99)))
        if preferred_order:
            for pid in preferred_order:
                if pid not in enabled_pids and pid in self._providers and bool((meta.get(pid) or {}).get("enabled", True)):
                    enabled_pids.append(pid)
        return enabled_pids

    def list_capabilities(self, *, now: Optional[datetime] = None) -> list[dict[str, Any]]:
        out = []
        meta_map = self.secret_store.read_meta() if self.secret_store else {}
        for pid, p in self._providers.items():
            caps = p.capabilities()
            m = meta_map.get(pid) or {}
            src = getattr(p, "source_kind", caps.source_kind)
            out.append(
                {
                    "provider_id": pid,
                    "display_name": m.get("display_name", pid),
                    "configured": p.is_configured(),
                    "key_source": ("dpapi_vault" if (self.secret_store and self.secret_store.has_key(pid)) else ("env" if p.is_configured() else "missing")),
                    "model_configured": bool(p._default_model),
                    "model": p._default_model or "",
                    "enabled": bool(m.get("enabled", True)),
                    "priority": int(m.get("priority", 99)),
                    "free_tier_only": bool(m.get("free_tier_only", True)),
                    "model_eligibility": str(m.get("model_eligibility") or ("verified_free" if caps.free_tier_configured else "unknown")),
                    "streaming": caps.streaming,
                    "model_discovery": caps.model_discovery,
                    "vision": caps.vision,
                    "free_tier": caps.free_tier_configured,
                    "source_kind": src,
                    "context_window": m.get("context_window") or caps.context_window,
                    "last_success_at": m.get("last_success_at"),
                    "last_latency_ms": m.get("last_latency_ms"),
                    "last_error_code": m.get("last_error_code"),
                    "api_key_env": caps.api_key_env,
                    "model_env": caps.model_env,
                    "health": self.tracker.snapshot(pid, now=now),
                }
            )
        out.sort(key=lambda r: int(r.get("priority", 99)))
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
        attempted_error: Optional[ProviderError] = None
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
            meta_entry = (self.secret_store.read_meta().get(pid) or {}) if self.secret_store else {}
            if self.secret_store is not None and not bool(meta_entry.get("enabled", True)):
                last_error = ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, f"{pid}: disabled by owner.", provider_id=pid)
                continue
            free_only = bool(meta_entry.get("free_tier_only", True))
            elig = str(meta_entry.get("model_eligibility") or ("verified_free" if provider.free_tier else "unknown"))
            elig_ok, elig_code, elig_msg = evaluate_model_eligibility(
                eligibility=elig,
                free_tier_only=free_only,
                paid_usage_enabled=self.paid_usage_enabled,
            )
            if not elig_ok:
                err_code = ProviderErrorCode.PRICING_UNVERIFIED if elig_code == "PRICING_UNVERIFIED" else ProviderErrorCode.PAID_USAGE_DISABLED
                last_error = ProviderError(err_code, f"{pid}: {elig_msg}", provider_id=pid)
                continue
            bud_ok, bud_msg = self.budget.can_consume(estimated_tokens=request.max_tokens)
            if not bud_ok:
                raise ProviderError(ProviderErrorCode.BUDGET_EXHAUSTED, f"{pid}: {bud_msg}", provider_id=pid)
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
                self.budget.record(requests=1, tokens=max(0, resp.usage.total_tokens or request.max_tokens))
                return resp
            except ProviderError as exc:
                if exc.code == ProviderErrorCode.CANCELLED:
                    raise
                self.tracker.record_failure(pid, exc.code.value, now=now, retry_after_sec=exc.retry_after_sec)
                last_error = exc
                if attempted_error is None:
                    attempted_error = exc
                if request.contains_private_context and not allow_fallback_on_private:
                    raise

        raise attempted_error or last_error or ProviderError(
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
        attempted_error: Optional[ProviderError] = None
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
            disable_reasoning=request.disable_reasoning,
            prefer_buffered=request.prefer_buffered,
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
            meta_entry = (self.secret_store.read_meta().get(pid) or {}) if self.secret_store else {}
            if self.secret_store is not None and not bool(meta_entry.get("enabled", True)):
                last_error = ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, f"{pid}: disabled by owner.", provider_id=pid)
                continue
            free_only = bool(meta_entry.get("free_tier_only", True))
            elig = str(meta_entry.get("model_eligibility") or ("verified_free" if provider.free_tier else "unknown"))
            elig_ok, elig_code, elig_msg = evaluate_model_eligibility(
                eligibility=elig,
                free_tier_only=free_only,
                paid_usage_enabled=self.paid_usage_enabled,
            )
            if not elig_ok:
                err_code = ProviderErrorCode.PRICING_UNVERIFIED if elig_code == "PRICING_UNVERIFIED" else ProviderErrorCode.PAID_USAGE_DISABLED
                last_error = ProviderError(err_code, f"{pid}: {elig_msg}", provider_id=pid)
                continue
            bud_ok, bud_msg = self.budget.can_consume(estimated_tokens=req.max_tokens)
            if not bud_ok:
                yield ("error", ProviderError(ProviderErrorCode.BUDGET_EXHAUSTED, f"{pid}: {bud_msg}", provider_id=pid).to_dict())
                return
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
            src_kind = getattr(provider, "source_kind", caps.source_kind)
            try:
                model_id = provider.resolve_model(req.model)
            except ProviderError as exc:
                self.tracker.record_failure(pid, exc.code.value, now=now, retry_after_sec=exc.retry_after_sec)
                last_error = exc
                continue

            use_buffered = (not caps.streaming) or bool(getattr(request, "prefer_buffered", False))
            yield (
                "meta",
                {
                    "provider_id": pid,
                    "model": model_id,
                    "streaming": (not use_buffered),
                    "buffered": use_buffered,
                    "delivery_mode": ("buffered" if use_buffered else "incremental"),
                    "source_kind": src_kind,
                },
            )

            emitted_any = False
            total_chars = 0
            try:
                if not use_buffered:
                    try:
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
                    except ProviderError as st_exc:
                        # Honest single buffered fallback ONLY when zero visible chunks were emitted
                        # and the upstream error was EMPTY_RESPONSE (never retry mid-stream!).
                        if (not emitted_any) and st_exc.code == ProviderErrorCode.EMPTY_RESPONSE and req.disable_reasoning:
                            resp = await provider.generate(req)
                            ttft_ms = round((_time.perf_counter() - t0) * 1000.0, 2)
                            emitted_any = True
                            total_chars = len(resp.text)
                            yield ("delta", {"text": resp.text, "buffered": True, "delivery_mode": "buffered_fallback"})
                        else:
                            raise
                else:
                    # Explicit buffered delivery (e.g. reasoning.mandatory=False models run faster & cleaner non-stream!)
                    resp = await provider.generate(req)
                    ttft_ms = round((_time.perf_counter() - t0) * 1000.0, 2)
                    emitted_any = True
                    total_chars = len(resp.text)
                    yield ("delta", {"text": resp.text, "buffered": True, "delivery_mode": "buffered"})

                if not emitted_any:
                    raise ProviderError(
                        ProviderErrorCode.EMPTY_RESPONSE,
                        f"{pid}: empty stream returned.",
                        provider_id=pid,
                    )

                self.tracker.record_success(pid, now=now)
                self.budget.record(requests=1, tokens=max(0, total_chars // 4))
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
                self.tracker.record_failure(pid, exc.code.value, now=now, retry_after_sec=exc.retry_after_sec)
                last_error = exc
                if attempted_error is None:
                    attempted_error = exc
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

        final_err = attempted_error or last_error or ProviderError(
            ProviderErrorCode.PROVIDER_UNAVAILABLE,
            "Koi bhi authorized cloud provider available nahi hai.",
            provider_id="none",
        )
        yield ("error", final_err.to_dict())

    async def aclose(self) -> None:
        for p in self._providers.values():
            await p.aclose()
