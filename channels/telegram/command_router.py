"""Deterministic Telegram slash command parser & dynamic /help (fixes historical B05)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

SUPPORTED_COMMANDS: dict[str, str] = {
    "/start": "JARVIS intro aur active status",
    "/help": "Sirf supported commands ki live list",
    "/status": "Current mode, device target aur core status",
    "/health": "Liveness & readiness check",
    "/devices": "Registered devices aur online/stale state",
    "/pc": "Default Telegram target RAJ PC set karo",
    "/laptop": "Default Telegram target Laptop set karo",
    "/auto": "Default Telegram target AUTO set karo",
    "/tasks": "Recent/pending tasks dikhao",
    "/cancel": "Task cancel karo (`/cancel task-...`)",
    "/memory": "Scoped preferences / search (`/memory query`)",
    "/skills": "All 10 skills aur runtime-ready count",
    "/providers": "Cloud provider config status (no secrets)",
    "/version": "Current JARVIS Core version",
    "/stop": "Emergency stop — running tasks cancel flag",
}


@dataclass(frozen=True)
class ParsedCommand:
    is_slash: bool
    command: str
    args: str
    supported: bool


def parse_slash_command(text: str) -> Optional[ParsedCommand]:
    """Parse `/cmd@BotName args...` cleanly before any chat/AI fallback."""
    stripped = (text or "").strip()
    if not stripped.startswith("/"):
        return None
    parts = stripped.split(None, 1)
    head = parts[0].split("@", 1)[0].casefold()
    args = parts[1].strip() if len(parts) > 1 else ""
    return ParsedCommand(
        is_slash=True,
        command=head,
        args=args,
        supported=(head in SUPPORTED_COMMANDS),
    )


def render_help_text() -> str:
    """Dynamically list ONLY actually supported commands."""
    lines = ["Sir, yeh supported Telegram commands hain:"]
    for cmd, desc in SUPPORTED_COMMANDS.items():
        lines.append(f"• {cmd} — {desc}")
    return "\n".join(lines)
