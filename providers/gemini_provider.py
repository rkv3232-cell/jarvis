"""Async Gemini REST API provider client (x-goog-api-key header, never in URL)."""

from __future__ import annotations

import json
import time
from typing import Any, AsyncIterator, Optional

import httpx

from providers.base import (
    BaseCloudProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ProviderRequest,
    ProviderResponse,
    TokenUsage,
    classify_http_status,
    extract_sanitized_error_meta,
)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(BaseCloudProvider):
    provider_id = "gemini_cloud"
    api_key_env = "GEMINI_API_KEY"
    model_env = "GEMINI_MODEL"

    def __init__(self, *, base_url: str = GEMINI_BASE_URL, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id=self.provider_id,
            streaming=True,
            model_discovery=True,
            vision=True,
            free_tier_configured=self.free_tier,
            api_key_env=self.api_key_env,
            model_env=self.model_env,
        )

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            raise ProviderError(
                ProviderErrorCode.MISSING_CREDENTIALS,
                f"{self.provider_id}: {self.api_key_env} configured nahi hai.",
                provider_id=self.provider_id,
            )
        return {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }

    def _build_payload(self, request: ProviderRequest) -> dict[str, Any]:
        contents: list[dict[str, Any]] = []
        for m in request.messages:
            role = "model" if m.get("role") == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": str(m.get("content", ""))}]})
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
            },
        }
        if request.system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": request.system_prompt}]}
        return payload

    async def discover_models(self, *, timeout_sec: float = 10.0) -> list[str]:
        headers = self._headers()
        client = self._get_client(timeout_sec)
        try:
            resp = await client.get(f"{self.base_url}/models", headers=headers, timeout=timeout_sec)
        except httpx.TimeoutException as exc:
            raise ProviderError(ProviderErrorCode.CONNECTION_TIMEOUT, f"{self.provider_id}: model discovery timeout.", provider_id=self.provider_id, retryable=True) from exc
        except httpx.RequestError as exc:
            raise ProviderError(ProviderErrorCode.NETWORK_ERROR, f"{self.provider_id}: network error during model discovery.", provider_id=self.provider_id, retryable=True) from exc
        if resp.status_code != 200:
            err_st, reasons = extract_sanitized_error_meta(resp)
            raise classify_http_status(self.provider_id, resp.status_code, error_status=err_st, error_reasons=reasons)
        try:
            data = resp.json()
            out = []
            for item in data.get("models", []):
                name = str(item.get("name", ""))
                if name.startswith("models/"):
                    name = name[7:]
                if name:
                    out.append(name)
            return out
        except Exception as exc:
            raise ProviderError(ProviderErrorCode.MALFORMED_RESPONSE, f"{self.provider_id}: malformed models response.", provider_id=self.provider_id) from exc

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        if request.cancel_event and request.cancel_event.is_set():
            raise ProviderError(ProviderErrorCode.CANCELLED, "Request cancelled before dispatch.", provider_id=self.provider_id)
        model = self.resolve_model(request.model)
        headers = self._headers()
        payload = self._build_payload(request)
        client = self._get_client(request.timeout_sec)
        t0 = time.perf_counter()

        last_err: Optional[ProviderError] = None
        for attempt in range(self.max_retries + 1):
            if request.cancel_event and request.cancel_event.is_set():
                raise ProviderError(ProviderErrorCode.CANCELLED, "Request cancelled.", provider_id=self.provider_id)
            try:
                resp = await client.post(
                    f"{self.base_url}/models/{model}:generateContent",
                    headers=headers,
                    json=payload,
                    timeout=request.timeout_sec,
                )
            except httpx.TimeoutException as exc:
                last_err = ProviderError(ProviderErrorCode.CONNECTION_TIMEOUT, f"{self.provider_id}: timeout.", provider_id=self.provider_id, retryable=True)
                if attempt < self.max_retries:
                    continue
                raise last_err from exc
            except httpx.RequestError as exc:
                last_err = ProviderError(ProviderErrorCode.NETWORK_ERROR, f"{self.provider_id}: network error.", provider_id=self.provider_id, retryable=True)
                if attempt < self.max_retries:
                    continue
                raise last_err from exc

            if resp.status_code != 200:
                err_st, reasons = extract_sanitized_error_meta(resp)
                err = classify_http_status(self.provider_id, resp.status_code, error_status=err_st, error_reasons=reasons)
                if err.retryable and err.code != ProviderErrorCode.RATE_LIMITED and attempt < self.max_retries:
                    continue
                raise err

            try:
                body = resp.json()
                cands = body.get("candidates") or []
                parts = cands[0]["content"]["parts"]
                text = "".join(str(p.get("text", "")) for p in parts).strip()
                finish_reason = cands[0].get("finishReason")
                um = body.get("usageMetadata") or {}
                usage = TokenUsage(
                    prompt_tokens=int(um.get("promptTokenCount", 0)),
                    completion_tokens=int(um.get("candidatesTokenCount", 0)),
                    total_tokens=int(um.get("totalTokenCount", 0)),
                )
            except Exception as exc:
                raise ProviderError(ProviderErrorCode.MALFORMED_RESPONSE, f"{self.provider_id}: malformed Gemini payload.", provider_id=self.provider_id) from exc

            if not text:
                raise ProviderError(ProviderErrorCode.EMPTY_RESPONSE, f"{self.provider_id}: empty response returned.", provider_id=self.provider_id)

            return ProviderResponse(
                provider_id=self.provider_id,
                model=model,
                text=text,
                usage=usage,
                finish_reason=finish_reason,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )
        raise last_err or ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, f"{self.provider_id}: failed.", provider_id=self.provider_id)

    async def stream_generate(self, request: ProviderRequest) -> AsyncIterator[str]:
        model = self.resolve_model(request.model)
        headers = self._headers()
        payload = self._build_payload(request)
        client = self._get_client(request.timeout_sec)
        try:
            async with client.stream(
                "POST",
                f"{self.base_url}/models/{model}:streamGenerateContent?alt=sse",
                headers=headers,
                json=payload,
                timeout=request.timeout_sec,
            ) as resp:
                if resp.status_code != 200:
                    err_st, reasons = extract_sanitized_error_meta(resp)
                    raise classify_http_status(self.provider_id, resp.status_code, error_status=err_st, error_reasons=reasons)
                async for line in resp.aiter_lines():
                    if request.cancel_event and request.cancel_event.is_set():
                        raise ProviderError(ProviderErrorCode.CANCELLED, "Stream cancelled by user.", provider_id=self.provider_id)
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw:
                        continue
                    try:
                        chunk = json.loads(raw)
                        parts = chunk["candidates"][0]["content"]["parts"]
                        text = "".join(str(p.get("text", "")) for p in parts)
                        if text:
                            yield text
                    except Exception as exc:
                        raise ProviderError(ProviderErrorCode.MALFORMED_RESPONSE, f"{self.provider_id}: malformed SSE chunk.", provider_id=self.provider_id) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError(ProviderErrorCode.CONNECTION_TIMEOUT, f"{self.provider_id}: stream timeout.", provider_id=self.provider_id, retryable=True) from exc
