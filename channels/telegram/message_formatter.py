"""Safe Telegram message splitting, redaction, and inline menu helpers."""

from __future__ import annotations

from core.policy_engine import redact_secrets

TELEGRAM_MAX_LEN = 4000


def split_telegram_message(text: str, *, max_len: int = TELEGRAM_MAX_LEN) -> list[str]:
    safe = redact_secrets((text or "").strip())
    if not safe:
        return ["(empty response)"]
    if len(safe) <= max_len:
        return [safe]
    chunks: list[str] = []
    remaining = safe
    while remaining:
        if len(remaining) <= max_len:
            chunks.append(remaining)
            break
        cut = remaining.rfind("\n", 0, max_len)
        if cut < max_len // 2:
            cut = max_len
        chunks.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    return chunks


def quick_inline_menu() -> dict:
    return {
        "inline_keyboard": [
            [{"text": "📊 Status", "callback_data": "/status"}, {"text": "💻 Devices", "callback_data": "/devices"}],
            [{"text": "📋 Tasks", "callback_data": "/tasks"}, {"text": "❓ Help", "callback_data": "/help"}],
        ]
    }
