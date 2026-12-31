"""Opt-in Telegram long-polling runner with exclusive lock & real persisted lifecycle status."""

from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from channels.telegram.adapter import TelegramChannelAdapter
from channels.telegram.client import TelegramAPIError, TelegramBotClient, sleep_retry_after
from channels.telegram.status_store import ReceiverLifecycleState, TelegramStatusStore


class ReceiverLockError(RuntimeError):
    """Raised when another Telegram polling receiver already holds the lock."""


class ReceiverLock:
    """Atomic exclusive lock file preventing duplicate local Telegram polling receivers."""

    def __init__(self, lock_path: Path) -> None:
        self.lock_path = Path(lock_path)
        self._acquired = False

    def acquire(self) -> None:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="ascii") as fh:
                fh.write(str(os.getpid()))
            self._acquired = True
        except FileExistsError as exc:
            raise ReceiverLockError(
                f"Duplicate Telegram receiver blocked (lock exists: {self.lock_path.name})."
            ) from exc

    def release(self) -> None:
        if self._acquired:
            try:
                self.lock_path.unlink(missing_ok=True)
            except Exception:
                pass
            self._acquired = False


class TelegramPollingRunner:
    """Safe, opt-in long-polling runner reporting truthful live status to TelegramStatusStore."""

    def __init__(
        self,
        *,
        client: TelegramBotClient,
        adapter: TelegramChannelAdapter,
        lock_path: Path,
        status_store: Optional[TelegramStatusStore] = None,
        poll_timeout_sec: int = 20,
    ) -> None:
        self.client = client
        self.adapter = adapter
        self.lock = ReceiverLock(lock_path)
        self.status_store = status_store or adapter.status_store
        self.poll_timeout_sec = poll_timeout_sec
        self.polling_active = False
        self.last_error_code: Optional[str] = None
        self.updates_processed: int = 0

    def _report(
        self,
        state: ReceiverLifecycleState,
        *,
        poll_ok_at: Optional[datetime] = None,
        error_code: Optional[str] = None,
    ) -> None:
        if self.status_store is not None:
            self.status_store.update(
                state=state,
                last_successful_poll_at=poll_ok_at,
                last_error_code=error_code,
                updates_processed=self.updates_processed,
            )

    async def process_batch_once(self, *, stop_event: Optional[asyncio.Event] = None) -> int:
        """Fetch one batch of updates using persisted offset and report real poll health."""
        offset = self.adapter.offsets.get_last_offset()
        try:
            updates = await self.client.get_updates(offset=offset, timeout=self.poll_timeout_sec)
        except TelegramAPIError as exc:
            self.last_error_code = exc.code
            if exc.code == "HTTP_ERROR" and exc.status_code == 409:
                self._report(ReceiverLifecycleState.CONFLICTED, error_code="POLLING_CONFLICT_409")
            elif exc.code == "NETWORK_ERROR" or exc.code == "TIMEOUT":
                self._report(ReceiverLifecycleState.DISCONNECTED, error_code=exc.code)
            else:
                self._report(ReceiverLifecycleState.FAILED, error_code=exc.code)
            if exc.code == "RATE_LIMITED" and stop_event is not None:
                await sleep_retry_after(exc.retry_after, stop_event)
            return 0

        self.last_error_code = None
        poll_ok_at = datetime.now(timezone.utc)
        self._report(ReceiverLifecycleState.POLLING, poll_ok_at=poll_ok_at, error_code=None)
        handled = 0
        for upd in updates:
            cb = upd.get("callback_query")
            if cb:
                cb_id = str(cb.get("id", ""))
                cb_msg = cb.get("message") or {}
                synth_update = {
                    "update_id": upd.get("update_id"),
                    "message": {
                        "from": cb.get("from") or {},
                        "chat": cb_msg.get("chat") or {},
                        "text": str(cb.get("data") or ""),
                        "date": cb_msg.get("date"),
                    },
                }
                res = await self.adapter.handle_update(synth_update)
                if cb_id:
                    await self.client.answer_callback_query(cb_id, text="OK" if res.get("ok") else "Blocked")
                chat_id = (cb_msg.get("chat") or {}).get("id")
                if chat_id is not None:
                    for text_chunk in res.get("messages", []):
                        await self.client.send_message(chat_id, text_chunk, reply_markup=res.get("reply_markup"))
                handled += 1
                self.updates_processed += 1
                continue

            msg = upd.get("message") or upd.get("edited_message") or {}
            doc_bytes: Optional[bytes] = None
            doc_name: Optional[str] = None
            doc_meta = msg.get("document")
            if isinstance(doc_meta, dict) and doc_meta.get("file_id"):
                try:
                    file_info = await self.client.get_file(str(doc_meta["file_id"]))
                    fp = str(file_info.get("file_path", ""))
                    if fp:
                        doc_bytes = await self.client.download_file_bytes(fp)
                        doc_name = str(doc_meta.get("file_name") or "attachment.txt")
                except TelegramAPIError as exc:
                    self.last_error_code = exc.code

            res = await self.adapter.handle_update(upd, document_bytes=doc_bytes, document_name=doc_name)
            chat_id = (msg.get("chat") or {}).get("id")
            if chat_id is not None and not res.get("duplicate"):
                for text_chunk in res.get("messages", []):
                    await self.client.send_message(chat_id, text_chunk, reply_markup=res.get("reply_markup"))
            handled += 1
            self.updates_processed += 1

        self._report(ReceiverLifecycleState.POLLING, poll_ok_at=poll_ok_at, error_code=self.last_error_code)
        return handled

    async def run_forever(self, stop_event: asyncio.Event) -> None:
        """Acquire exclusive lock, verify no webhook, transition through real lifecycle states."""
        self.lock.acquire()
        self._report(ReceiverLifecycleState.STARTING)
        try:
            wh = await self.client.get_webhook_info()
            if wh.get("url"):
                self.last_error_code = "WEBHOOK_ACTIVE_CONFLICT"
                self._report(ReceiverLifecycleState.CONFLICTED, error_code="WEBHOOK_ACTIVE_CONFLICT")
                raise RuntimeError("Existing Telegram webhook active — refusing competing polling receiver.")
            await self.client.get_me()
            self._report(ReceiverLifecycleState.CONNECTED)
            self.polling_active = True
            self._report(ReceiverLifecycleState.POLLING)
            while not stop_event.is_set():
                await self.process_batch_once(stop_event=stop_event)
                if not stop_event.is_set():
                    try:
                        await asyncio.wait_for(stop_event.wait(), timeout=0.05)
                    except asyncio.TimeoutError:
                        pass
            self._report(ReceiverLifecycleState.DISCONNECTED)
        except TelegramAPIError as exc:
            self.last_error_code = exc.code
            self._report(ReceiverLifecycleState.FAILED, error_code=exc.code)
            raise
        finally:
            self.polling_active = False
            self.lock.release()

    def diagnostics(self) -> dict[str, Any]:
        return {
            "polling_active": self.polling_active,
            "last_offset": self.adapter.offsets.get_last_offset(),
            "updates_processed": self.updates_processed,
            "last_error_code": self.last_error_code,
        }
