"""Shared async cloud provider contracts and error taxonomy.

Never logs or echoes API keys or raw authorization headers.
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Optional

import httpx


import re


class ProviderErrorCode(str, Enum):
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    MISSING_CREDENTIALS = "MISSING_CREDENTIALS"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    NETWORK_ERROR = "NETWORK_ERROR"
    QUOTA_EXHAUSTED = "QUOTA_EXHAUSTED"
    RATE_LIMITED = "RATE_LIMITED"
    CONNECTION_TIMEOUT = "CONNECTION_TIMEOUT"
    MALFORMED_RESPONSE = "MALFORMED_RESPONSE"
    EMPTY_RESPONSE = "EMPTY_RESPONSE"
    CANCELLED = "CANCELLED"
    PRICING_UNVERIFIED = "PRICING_UNVERIFIED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    PAID_USAGE_DISABLED = "PAID_USAGE_DISABLED"
    PRIVACY_REROUTE_BLOCKED = "PRIVACY_REROUTE_BLOCKED"
    BAD_REQUEST = "BAD_REQUEST"


class ProviderError(RuntimeError):
    """Structured sanitized error raised by cloud provider clients."""

    def __init__(
        self,
        code: ProviderErrorCode,
        message: str,
        *,
        provider_id: str,
        retryable: bool = False,
        status_code: Optional[int] = None,
        retry_after_sec: Optional[float] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.provider_id = provider_id
        self.retryable = retryable
        self.status_code = status_code
        self.retry_after_sec = retry_after_sec

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "code": self.code.value,
            "provider_id": self.provider_id,
            "message": self.message,
            "retryable": self.retryable,
            "status_code": self.status_code,
        }
        if self.retry_after_sec is not None:
            out["retry_after_sec"] = self.retry_after_sec
        return out


@dataclass(frozen=True)
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass(frozen=True)
class ProviderCapabilities:
    provider_id: str
    streaming: bool
    model_discovery: bool
    vision: bool
    free_tier_configured: bool
    api_key_env: str
    model_env: str
    source_kind: str = "live_cloud"  # 'live_cloud' | 'qa_fixture' | 'mocked'
    context_window: Optional[int] = None


@dataclass
class ProviderRequest:
    messages: list[dict[str, str]]
    system_prompt: Optional[str] = None
    model: Optional[str] = None
    temperature: float = 0.2
    max_tokens: int = 512
    timeout_sec: float = 15.0
    contains_private_context: bool = False
    disable_reasoning: bool = False
    prefer_buffered: bool = False
    cancel_event: Optional[asyncio.Event] = None


@dataclass
class ProviderResponse:
    provider_id: str
    model: str
    text: str
    usage: TokenUsage = field(default_factory=TokenUsage)
    finish_reason: Optional[str] = None
    latency_ms: float = 0.0
    provenance: str = "model_generated"


_SAFE_ENUM_RE = re.compile(r"^[A-Z0-9_]{2,64}$")


def extract_sanitized_error_meta(resp: httpx.Response) -> tuple[Optional[str], list[str]]:
    """Extract ONLY strict uppercase enum status/reason tokens from JSON error payloads.

    NEVER returns raw upstream messages, URLs, headers, or echoed credentials.
    """
    err_status: Optional[str] = None
    reasons: list[str] = []
    try:
        if "json" not in (resp.headers.get("content-type") or "").lower():
            return None, []
        data = resp.json()
        err = data.get("error") if isinstance(data, dict) else None
        if not isinstance(err, dict):
            return None, []
        raw_status = str(err.get("status") or "").strip().upper()
        if _SAFE_ENUM_RE.match(raw_status):
            err_status = raw_status
        details = err.get("details")
        if isinstance(details, list):
            for item in details[:8]:
                if isinstance(item, dict):
                    raw_reason = str(item.get("reason") or "").strip().upper()
                    if _SAFE_ENUM_RE.match(raw_reason):
                        reasons.append(raw_reason)
    except Exception:
        return None, []
    return err_status, reasons


def classify_http_status(
    provider_id: str,
    status_code: int,
    *,
    error_status: Optional[str] = None,
    error_reasons: Optional[list[str]] = None,
) -> ProviderError:
    """Map HTTP status codes + sanitized enum metadata without leaking raw response bodies/keys."""
    reasons = set(error_reasons or [])
    err_st = (error_status or "").upper()

    # Google Gemini API returns HTTP 400 with details[].reason == 'API_KEY_INVALID' for bad keys
    if status_code in (401, 403) or (
        status_code == 400
        and bool(
            reasons
            & {
                "API_KEY_INVALID",
                "API_KEY_EXPIRED",
                "API_KEY_HTTP_REFERRER_BLOCKED",
                "API_KEY_IP_ADDRESS_BLOCKED",
                "API_KEY_SERVICE_BLOCKED",
            }
        )
    ):
        reason_tag = f" ({sorted(reasons)[0]})" if reasons else (f" ({err_st})" if err_st else "")
        return ProviderError(
            ProviderErrorCode.INVALID_CREDENTIALS,
            f"{provider_id}: invalid or unauthorized credentials (HTTP {status_code}){reason_tag}.",
            provider_id=provider_id,
            retryable=False,
            status_code=status_code,
        )
    if status_code == 402 or err_st == "RESOURCE_EXHAUSTED":
        return ProviderError(
            ProviderErrorCode.QUOTA_EXHAUSTED,
            f"{provider_id}: quota/credits exhausted (HTTP {status_code}).",
            provider_id=provider_id,
            retryable=False,
            status_code=status_code,
        )
    if status_code == 404 or err_st == "NOT_FOUND" or "MODEL_NOT_FOUND" in reasons:
        return ProviderError(
            ProviderErrorCode.MODEL_UNAVAILABLE,
            f"{provider_id}: requested model/endpoint unavailable (HTTP {status_code}).",
            provider_id=provider_id,
            retryable=False,
            status_code=status_code,
        )
    if status_code == 429:
        return ProviderError(
            ProviderErrorCode.RATE_LIMITED,
            f"{provider_id}: rate limited (HTTP 429).",
            provider_id=provider_id,
            retryable=True,
            status_code=status_code,
        )
    if status_code == 400:
        tag = f" ({err_st})" if err_st else ""
        return ProviderError(
            ProviderErrorCode.BAD_REQUEST,
            f"{provider_id}: unsupported request configuration (HTTP 400){tag}.",
            provider_id=provider_id,
            retryable=False,
            status_code=status_code,
        )
    return ProviderError(
        ProviderErrorCode.PROVIDER_UNAVAILABLE,
        f"{provider_id}: upstream unavailable (HTTP {status_code}).",
        provider_id=provider_id,
        retryable=(status_code >= 500),
        status_code=status_code,
    )


class BaseCloudProvider(ABC):
    """Base async provider client with connection pooling via reusable httpx.AsyncClient."""

    provider_id: str
    api_key_env: str
    model_env: str
    source_kind: str = "live_cloud"

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        default_model: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        timeout_sec: float = 15.0,
        max_retries: int = 1,
        free_tier: bool = False,
        source_kind: str = "live_cloud",
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._default_model = (default_model or "").strip()
        self._transport = transport
        self.timeout_sec = timeout_sec
        self.max_retries = max(0, min(int(max_retries), 3))
        self.free_tier = free_tier
        self.source_kind = source_kind
        self._client: Optional[httpx.AsyncClient] = None

    def set_credentials(self, *, api_key: Optional[str] = None, default_model: Optional[str] = None) -> None:
        if api_key is not None:
            self._api_key = api_key.strip()
        if default_model is not None:
            self._default_model = default_model.strip()

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def resolve_model(self, request_model: Optional[str] = None) -> str:
        model = (request_model or self._default_model or "").strip()
        if not model:
            raise ProviderError(
                ProviderErrorCode.MODEL_UNAVAILABLE,
                f"{self.provider_id}: model ID configured nahi hai ({self.model_env} set karein ya discover_models() chalayein).",
                provider_id=self.provider_id,
            )
        return model

    def _get_client(self, timeout_sec: float) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                transport=self._transport,
                timeout=httpx.Timeout(timeout_sec),
                limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()

    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        ...

    @abstractmethod
    async def discover_models(self, *, timeout_sec: float = 10.0) -> list[str]:
        ...

    @abstractmethod
    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        ...

    @abstractmethod
    async def stream_generate(self, request: ProviderRequest) -> AsyncIterator[str]:
        ...
