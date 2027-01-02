"""Speech-friendly formatter stripping Markdown, emojis, URLs, code, tables & secrets before TTS."""

from __future__ import annotations

import re

from core.cloud_privacy import detect_sensitive_tokens

_CODE_BLOCK_RE = re.compile(r"```[\s\S]*?```")
_INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
_URL_RE = re.compile(r"https?://\S+")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_TABLE_LINE_RE = re.compile(r"^\s*\|.*\|\s*$", re.MULTILINE)
_HEADING_RE = re.compile(r"^\s*#{1,6}\s*", re.MULTILINE)
_BULLET_RE = re.compile(r"^\s*[-*•]\s+", re.MULTILINE)
_BOLD_ITALIC_RE = re.compile(r"(\*\*|__|\*|_|~~)")
_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E6-\U0001F1FF"
    "\u200d\ufe0f"
    "]+",
    flags=re.UNICODE,
)
_TECH_ABBR = (
    (re.compile(r"\bRAM\b"), "ram"),
    (re.compile(r"\bCPU\b"), "C P U"),
    (re.compile(r"\bGPU\b"), "G P U"),
    (re.compile(r"\bAPI\b"), "A P I"),
    (re.compile(r"\bURL\b"), "U R L"),
    (re.compile(r"\bJSON\b"), "jay-son"),
    (re.compile(r"\bSQL\b"), "sequel"),
    (re.compile(r"\bTTS\b"), "T T S"),
    (re.compile(r"\bSTT\b"), "S T T"),
    (re.compile(r"\bHTTP\b"), "H T T P"),
    (re.compile(r"\bPDF\b"), "P D F"),
    (re.compile(r"\bUI\b"), "U I"),
    (re.compile(r"\bFPS\b"), "F P S"),
    (re.compile(r"\bWi-?Fi\b", re.IGNORECASE), "why-fye"),
    (re.compile(r"\bGB\b"), "G B"),
    (re.compile(r"\bMB\b"), "M B"),
    (re.compile(r"\bKB\b"), "K B"),
    (re.compile(r"\bms\b"), "milliseconds"),
    (re.compile(r"(\d{4})-(\d{2})-(\d{2})"), r"\3 slash \2 slash \1"),
    (re.compile(r"\b(\d{1,2}):(\d{2})\b"), r"\1 \2"),
    (re.compile(r"(\d+(?:\.\d+)?)%"), r"\1 percent"),
)


def format_for_speech(
    raw_text: str,
    *,
    short_summary: bool = False,
    max_chars: int = 360,
) -> tuple[str, bool]:
    """Convert rich chat Markdown into clean natural spoken Hinglish.

    Returns (spoken_text, redacted_sensitive).
    - Redacts API keys, OTPs, passwords, Aadhaar-like numbers so secrets are NEVER spoken aloud!
    """
    text = (raw_text or "").strip()
    if not text:
        return "", False

    redacted = False
    if detect_sensitive_tokens(text):
        redacted = True
        return "Sensitive data detected. Security ke liye is response ko bolkar nahi padha jayega; chat screen par dekhein.", True

    # Replace fenced code blocks with concise spoken notice
    text = _CODE_BLOCK_RE.sub(" Code example chat screen par diya hai. ", text)

    # Replace Markdown tables
    table_hits = _TABLE_LINE_RE.findall(text)
    if len(table_hits) >= 2:
        text = _TABLE_LINE_RE.sub("", text)
        text += " Table chat screen par diya hai."

    text = _MD_LINK_RE.sub(r"\1", text)
    text = _URL_RE.sub(" link chat mein hai ", text)
    text = _INLINE_CODE_RE.sub(r"\1", text)
    text = _HEADING_RE.sub("", text)
    text = _BULLET_RE.sub("", text)
    text = _BOLD_ITALIC_RE.sub("", text)
    text = _EMOJI_RE.sub("", text)

    # Expand technical abbreviations & percentages for clearer Windows/English TTS pronunciation
    for pat, repl in _TECH_ABBR:
        text = pat.sub(repl, text)

    # Normalize whitespace & newlines into natural pauses
    text = re.sub(r"[\r\n]+", ". ", text)
    text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"\.\s*\.", ".", text).strip()

    if short_summary and len(text) > 160:
        first_sent = re.split(r"(?<=[.!?])\s+", text)[0].strip()
        text = first_sent[:160].rstrip(" ,;:") + ("" if first_sent.endswith((".", "!", "?")) else ".")

    if len(text) > max_chars:
        cut = text[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:")
        text = f"{cut}. Baaki detail chat screen par hai."

    return text, redacted
