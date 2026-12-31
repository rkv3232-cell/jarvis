"""Honest Telegram progress & verified final result formatting."""

from __future__ import annotations

from typing import Optional


def format_task_result_message(
    *,
    task_id: Optional[str],
    state: Optional[str],
    reply: str,
) -> str:
    if not task_id:
        return reply
    return f"[{task_id} | {state or 'unknown'}]\n{reply}"
