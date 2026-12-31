"""Fail-closed owner allowlist authorization for Telegram updates."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class TelegramAuthConfig:
    owner_user_ids: frozenset[str]
    owner_chat_ids: frozenset[str]

    @classmethod
    def from_env(cls) -> "TelegramAuthConfig":
        raw_chat = os.environ.get("TELEGRAM_OWNER_CHAT_ID", "").strip()
        raw_user = os.environ.get("TELEGRAM_OWNER_USER_ID", "").strip() or raw_chat
        chats = frozenset(x.strip() for x in raw_chat.split(",") if x.strip())
        users = frozenset(x.strip() for x in raw_user.split(",") if x.strip())
        return cls(owner_user_ids=users, owner_chat_ids=chats)

    def is_configured(self) -> bool:
        return bool(self.owner_user_ids and self.owner_chat_ids)


def authorize_telegram_update(
    update: dict[str, Any],
    auth: TelegramAuthConfig,
) -> tuple[bool, str, Optional[str]]:
    """Verify both sender user_id and chat_id belong to owner allowlist.

    Returns `(allowed, reason_code, actor_ref)`.
    """
    if not auth.is_configured():
        return False, "OWNER_ALLOWLIST_MISSING", None

    msg = update.get("message") or update.get("edited_message") or {}
    sender = msg.get("from") or {}
    chat = msg.get("chat") or {}
    user_id = str(sender.get("id", "")).strip()
    chat_id = str(chat.get("id", "")).strip()

    if not user_id or not chat_id:
        return False, "MISSING_SENDER_OR_CHAT", None
    if user_id not in auth.owner_user_ids:
        return False, "UNKNOWN_SENDER_REJECTED", None
    if chat_id not in auth.owner_chat_ids:
        return False, "UNAUTHORIZED_CHAT_REJECTED", None
    return True, "OK", f"tg-owner-{user_id}"
