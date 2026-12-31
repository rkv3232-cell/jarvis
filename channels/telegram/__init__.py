"""Owner-only pluggable Telegram adapter (one receiver architecture, fail-closed)."""

from channels.telegram.adapter import TelegramChannelAdapter
from channels.telegram.authorization import TelegramAuthConfig, authorize_telegram_update
from channels.telegram.command_router import SUPPORTED_COMMANDS, parse_slash_command, render_help_text
from channels.telegram.receiver import TelegramOffsetStore

__all__ = [
    "SUPPORTED_COMMANDS",
    "TelegramAuthConfig",
    "TelegramChannelAdapter",
    "TelegramOffsetStore",
    "authorize_telegram_update",
    "parse_slash_command",
    "render_help_text",
]
