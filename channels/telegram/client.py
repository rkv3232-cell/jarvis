"""Real asynchronous Telegram Bot API HTTP client (sanitized errors — never leaks tokens/URLs)."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import httpx


class TelegramAPIError(RuntimeError):
    """Sanitized Telegram API error containing ZERO raw bot tokens or URLs."""

    def __init__(self, code: str, message: str, *, retry_after: Optional[float] = None, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_after = retry_after
        self.status_code = status_code


class TelegramBotClient:
    """Pooled async HTTP client for Telegram Bot API (supports custom base_url for local mock testing)."""

    def __init__(
        self,
        bot_token: str,
        *,
        api_base_url: str = "https://api.telegram.org",
        transport: Optional[httpx.AsyncBaseTransport] = None,
        timeout_sec: float = 35.0,
    ) -> None:
        self._token = (bot_token or "").strip()
        self.api_base_url = api_base_url.rstrip("/")
        self._transport = transport
        self.timeout_sec = timeout_sec
        self._client: Optional[httpx.AsyncClient] = None

    def is_configured(self) -> bool:
        return bool(self._token)

    def _endpoint(self, method: str) -> str:
        if not self._token:
            raise TelegramAPIError("MISSING_TOKEN", "TELEGRAM_BOT_TOKEN configured nahi hai.")
        return f"{self.api_base_url}/bot{self._token}/{method}"

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                transport=self._transport,
                timeout=httpx.Timeout(self.timeout_sec),
                limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()

    async def _call(self, method: str, payload: Optional[dict[str, Any]] = None, *, timeout_sec: Optional[float] = None) -> Any:
        url = self._endpoint(method)
        client = self._get_client()
        try:
            resp = await client.post(url, json=payload or {}, timeout=timeout_sec or self.timeout_sec)
        except httpx.TimeoutException as exc:
            raise TelegramAPIError("TIMEOUT", f"Telegram API '{method}' timed out.") from exc
        except httpx.RequestError as exc:
            # Never pass exc string (could contain request URL with token!)
            raise TelegramAPIError("NETWORK_ERROR", f"Telegram API '{method}' network error ({type(exc).__name__}).") from None

        if resp.status_code == 429:
            retry_after = None
            try:
                body = resp.json()
                retry_after = float((body.get("parameters") or {}).get("retry_after", 1.0))
            except Exception:
                retry_after = 1.0
            raise TelegramAPIError("RATE_LIMITED", f"Telegram rate limited (retry_after={retry_after}s).", retry_after=retry_after, status_code=429)

        if resp.status_code in (401, 403):
            raise TelegramAPIError("UNAUTHORIZED", f"Telegram auth rejected (HTTP {resp.status_code}).", status_code=resp.status_code)

        if resp.status_code != 200:
            raise TelegramAPIError("HTTP_ERROR", f"Telegram '{method}' returned HTTP {resp.status_code}.", status_code=resp.status_code)

        try:
            body = resp.json()
        except Exception as exc:
            raise TelegramAPIError("MALFORMED_RESPONSE", f"Telegram '{method}' returned invalid JSON.") from exc

        if not body.get("ok"):
            retry_after = (body.get("parameters") or {}).get("retry_after")
            raise TelegramAPIError(
                "API_REJECTED",
                f"Telegram '{method}' rejected (error_code={body.get('error_code')}).",
                retry_after=(float(retry_after) if retry_after is not None else None),
            )
        return body.get("result")

    async def get_me(self) -> dict[str, Any]:
        res = await self._call("getMe", timeout_sec=10.0)
        return dict(res or {})

    async def get_webhook_info(self) -> dict[str, Any]:
        res = await self._call("getWebhookInfo", timeout_sec=10.0)
        return dict(res or {})

    async def get_updates(self, *, offset: int = 0, timeout: int = 20, limit: int = 20) -> list[dict[str, Any]]:
        res = await self._call(
            "getUpdates",
            {"offset": int(offset), "timeout": int(timeout), "limit": int(limit)},
            timeout_sec=float(timeout) + 10.0,
        )
        return list(res or [])

    async def send_message(
        self,
        chat_id: str | int,
        text: str,
        *,
        reply_markup: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"chat_id": chat_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        res = await self._call("sendMessage", payload, timeout_sec=15.0)
        return dict(res or {})

    async def edit_message_text(self, chat_id: str | int, message_id: int, text: str) -> dict[str, Any]:
        res = await self._call(
            "editMessageText",
            {"chat_id": chat_id, "message_id": int(message_id), "text": text},
            timeout_sec=15.0,
        )
        return dict(res or {})

    async def answer_callback_query(self, callback_query_id: str, text: str = "") -> bool:
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text[:180]
        res = await self._call("answerCallbackQuery", payload, timeout_sec=10.0)
        return bool(res)

    async def get_file(self, file_id: str) -> dict[str, Any]:
        res = await self._call("getFile", {"file_id": file_id}, timeout_sec=15.0)
        return dict(res or {})

    async def download_file_bytes(self, file_path: str, *, max_bytes: int = 5 * 1024 * 1024) -> bytes:
        if not self._token:
            raise TelegramAPIError("MISSING_TOKEN", "TELEGRAM_BOT_TOKEN configured nahi hai.")
        safe_path = (file_path or "").lstrip("/")
        if ".." in safe_path.split("/"):
            raise TelegramAPIError("INVALID_FILE_PATH", "Unsafe Telegram file path blocked.")
        url = f"{self.api_base_url}/file/bot{self._token}/{safe_path}"
        client = self._get_client()
        try:
            async with client.stream("GET", url, timeout=20.0) as resp:
                if resp.status_code != 200:
                    raise TelegramAPIError("FILE_DOWNLOAD_FAILED", f"File download HTTP {resp.status_code}.", status_code=resp.status_code)
                buf = bytearray()
                async for chunk in resp.aiter_bytes():
                    buf.extend(chunk)
                    if len(buf) > max_bytes:
                        raise TelegramAPIError("FILE_TOO_LARGE", "Downloaded file exceeds safety size cap.")
                return bytes(buf)
        except TelegramAPIError:
            raise
        except Exception as exc:
            raise TelegramAPIError("NETWORK_ERROR", f"File download error ({type(exc).__name__}).") from None


async def sleep_retry_after(seconds: Optional[float], stop_event: asyncio.Event) -> None:
    """Bounded sleep honoring stop_event during Telegram 429 retry_after."""
    delay = max(0.1, min(float(seconds or 1.0), 30.0))
    try:
        await asyncio.wait_for(stop_event.wait(), timeout=delay)
    except asyncio.TimeoutError:
        pass
