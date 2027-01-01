"""Async Groq cloud provider client (official OpenAI-compatible REST schema)."""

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

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


def _extract_text_content(raw_content: Any) -> str:
    """Normalize string or OpenAI-compatible text-block list content safely."""
    if raw_content is None:
        return ""
    if isinstance(raw_content, str):
        return raw_content
    if isinstance(raw_content, list):
        parts: list[str] = []
        for item in raw_content:
            if isinstance(item, dict) and item.get("type") in (None, "text") and item.get("text"):
                parts.append(str(item["text"]))
            elif isinstance(item, str):
                parts.append(item)
        return "".join(parts)
    return str(raw_content)


def _parse_retry_after(resp: httpx.Response) -> Optional[float]:
    raw = (resp.headers.get("retry-after") or "").strip()
    if not raw:
        return None
    try:
        val = float(raw)
        return max(1.0, min(val, 300.0))
    except ValueError:
        return None


class GroqProvider(BaseCloudProvider):
    provider_id = "groq_cloud"
    api_key_env = "GROQ_API_KEY"
    model_env = "GROQ_MODEL"

    def __init__(self, *, base_url: str = GROQ_BASE_URL, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id=self.provider_id,
            streaming=True,
            model_discovery=True,
            vision=False,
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
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def _build_payload(self, request: ProviderRequest, *, stream: bool) -> dict[str, Any]:
        msgs: list[dict[str, str]] = []
        if request.system_prompt:
            msgs.append({"role": "system", "content": request.system_prompt})
        msgs.extend(request.messages)
        payload: dict[str, Any] = {
            "model": self.resolve_model(request.model),
            "messages": msgs,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": stream,
        }
        return payload

    async def discover_models_raw(self, *, timeout_sec: float = 10.0) -> list[dict[str, Any]]:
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
            err = classify_http_status(self.provider_id, resp.status_code, error_status=err_st, error_reasons=reasons)
            err.retry_after_sec = _parse_retry_after(resp)
            raise err
        try:
            data = resp.json()
            return [item for item in data.get("data", []) if isinstance(item, dict) and "id" in item]
        except Exception as exc:
            raise ProviderError(ProviderErrorCode.MALFORMED_RESPONSE, f"{self.provider_id}: malformed models response.", provider_id=self.provider_id) from exc

    async def discover_models(self, *, timeout_sec: float = 10.0) -> list[str]:
        rows = await self.discover_models_raw(timeout_sec=timeout_sec)
        return [str(item["id"]) for item in rows]

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        if request.cancel_event and request.cancel_event.is_set():
            raise ProviderError(ProviderErrorCode.CANCELLED, "Request cancelled before dispatch.", provider_id=self.provider_id)
        headers = self._headers()
        payload = self._build_payload(request, stream=False)
        client = self._get_client(request.timeout_sec)
        t0 = time.perf_counter()

        last_err: Optional[ProviderError] = None
        for attempt in range(self.max_retries + 1):
            if request.cancel_event and request.cancel_event.is_set():
                raise ProviderError(ProviderErrorCode.CANCELLED, "Request cancelled.", provider_id=self.provider_id)
            try:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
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
                err.retry_after_sec = _parse_retry_after(resp)
                if err.retryable and err.code != ProviderErrorCode.RATE_LIMITED and attempt < self.max_retries:
                    continue
                raise err

            try:
                body = resp.json()
                if isinstance(body, dict) and isinstance(body.get("error"), dict):
                    raw_code = body["error"].get("code")
                    if raw_code == 429:
                        raise ProviderError(ProviderErrorCode.RATE_LIMITED, f"{self.provider_id}: rate limited (inline HTTP 429).", provider_id=self.provider_id, retryable=True, status_code=429)
                    raise ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, f"{self.provider_id}: upstream inline error.", provider_id=self.provider_id, retryable=False)
                choice = body["choices"][0]
                msg_obj = choice.get("message") or {}
                text = _extract_text_content(msg_obj.get("content")).strip()
                reasoning_present = bool(msg_obj.get("reasoning") or msg_obj.get("reasoning_content"))
                finish_reason = choice.get("finish_reason")
                usage_raw = body.get("usage") or {}
                comp_details = usage_raw.get("completion_tokens_details") or {}
                reasoning_tokens = int(comp_details.get("reasoning_tokens") or 0)
                usage = TokenUsage(
                    prompt_tokens=int(usage_raw.get("prompt_tokens", 0)),
                    completion_tokens=int(usage_raw.get("completion_tokens", 0)),
                    total_tokens=int(usage_raw.get("total_tokens", 0)),
                )
            except ProviderError:
                raise
            except Exception as exc:
                raise ProviderError(ProviderErrorCode.MALFORMED_RESPONSE, f"{self.provider_id}: malformed JSON payload.", provider_id=self.provider_id) from exc

            if not text:
                if finish_reason == "length" and (reasoning_tokens > 0 or reasoning_present):
                    raise ProviderError(
                        ProviderErrorCode.EMPTY_RESPONSE,
                        f"{self.provider_id}: reasoning tokens ({reasoning_tokens}) exhausted max_tokens={request.max_tokens} (finish_reason=length).",
                        provider_id=self.provider_id,
                        retryable=False,
                    )
                if finish_reason == "length":
                    raise ProviderError(
                        ProviderErrorCode.EMPTY_RESPONSE,
                        f"{self.provider_id}: output budget exhausted before visible text (finish_reason=length, max_tokens={request.max_tokens}).",
                        provider_id=self.provider_id,
                        retryable=False,
                    )
                raise ProviderError(ProviderErrorCode.EMPTY_RESPONSE, f"{self.provider_id}: empty completion returned.", provider_id=self.provider_id)

            return ProviderResponse(
                provider_id=self.provider_id,
                model=payload["model"],
                text=text,
                usage=usage,
                finish_reason=finish_reason,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )
        raise last_err or ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, f"{self.provider_id}: failed.", provider_id=self.provider_id)

    async def stream_generate(self, request: ProviderRequest) -> AsyncIterator[str]:
        headers = self._headers()
        payload = self._build_payload(request, stream=True)
        client = self._get_client(request.timeout_sec)
        saw_reasoning = False
        last_finish: Optional[str] = None
        emitted_any = False
        try:
            async with client.stream("POST", f"{self.base_url}/chat/completions", headers=headers, json=payload, timeout=request.timeout_sec) as resp:
                if resp.status_code != 200:
                    err_st, reasons = extract_sanitized_error_meta(resp)
                    err = classify_http_status(self.provider_id, resp.status_code, error_status=err_st, error_reasons=reasons)
                    err.retry_after_sec = _parse_retry_after(resp)
                    raise err
                async for line in resp.aiter_lines():
                    if request.cancel_event and request.cancel_event.is_set():
                        raise ProviderError(ProviderErrorCode.CANCELLED, "Stream cancelled by user.", provider_id=self.provider_id)
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        if isinstance(chunk, dict) and isinstance(chunk.get("error"), dict):
                            raw_code = chunk["error"].get("code")
                            if raw_code == 429:
                                raise ProviderError(ProviderErrorCode.RATE_LIMITED, f"{self.provider_id}: stream rate limited (inline 429).", provider_id=self.provider_id, retryable=True, status_code=429)
                            raise ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, f"{self.provider_id}: inline stream error.", provider_id=self.provider_id, retryable=False)
                        ch0 = chunk["choices"][0]
                        if ch0.get("finish_reason"):
                            last_finish = str(ch0["finish_reason"])
                        delta_obj = ch0.get("delta") or {}
                        if delta_obj.get("reasoning") or delta_obj.get("reasoning_content"):
                            saw_reasoning = True
                        delta = _extract_text_content(delta_obj.get("content"))
                        if delta:
                            emitted_any = True
                            yield delta
                    except ProviderError:
                        raise
                    except Exception as exc:
                        raise ProviderError(ProviderErrorCode.MALFORMED_RESPONSE, f"{self.provider_id}: malformed stream chunk.", provider_id=self.provider_id) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError(ProviderErrorCode.CONNECTION_TIMEOUT, f"{self.provider_id}: stream timeout.", provider_id=self.provider_id, retryable=True) from exc
        except httpx.RequestError as exc:
            raise ProviderError(ProviderErrorCode.NETWORK_ERROR, f"{self.provider_id}: stream network error.", provider_id=self.provider_id, retryable=True) from exc

        if not emitted_any and last_finish == "length" and saw_reasoning:
            raise ProviderError(
                ProviderErrorCode.EMPTY_RESPONSE,
                f"{self.provider_id}: reasoning consumed max_tokens={request.max_tokens} during stream (finish_reason=length).",
                provider_id=self.provider_id,
                retryable=False,
            )
