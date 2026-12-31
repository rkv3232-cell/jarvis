"""SOUL.md-aligned response formatter (concise Hinglish/Hindi/English + exact format guard)."""

from __future__ import annotations

import re

from core.policy_engine import redact_secrets


def format_response(
    text: str,
    *,
    single_word: bool = False,
    short_summary: bool = False,
    max_chars: int = 2000,
) -> str:
    cleaned = redact_secrets((text or "").strip())
    if not cleaned:
        return "Sir, koi response generate nahi hua."
    if single_word:
        tokens = re.findall(r"[\w\u0900-\u097F]+", cleaned)
        return tokens[0] if tokens else cleaned.split()[0]
    if short_summary and len(cleaned) > 280:
        return cleaned[:277].rstrip() + "..."
    if len(cleaned) > max_chars:
        return cleaned[: max_chars - 3].rstrip() + "..."
    return cleaned
