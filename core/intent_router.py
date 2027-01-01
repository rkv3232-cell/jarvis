"""Multilingual intent router covering all 13 PRD routing categories."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from core.orchestrator import classify_deterministic_intent


class RouteCategory(str, Enum):
    CHAT = "CHAT"
    NATIVE_ACTION = "NATIVE_ACTION"
    DEVICE_STATUS = "DEVICE_STATUS"
    MEMORY = "MEMORY"
    DOCUMENT = "DOCUMENT"
    RESEARCH = "RESEARCH"
    CODING = "CODING"
    BROWSER = "BROWSER"
    SCHEDULE = "SCHEDULE"
    COMPUTER_USE = "COMPUTER_USE"
    MULTI_STEP = "MULTI_STEP"
    CLARIFICATION = "CLARIFICATION"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class IntentRoute:
    category: RouteCategory
    reason: str
    single_word_requested: bool = False
    is_short_summary: bool = False
    is_correction: bool = False
    is_stop_request: bool = False
    is_memory_save: bool = False
    is_memory_recall: bool = False
    is_follow_up_close: bool = False
    is_follow_up_repeat: bool = False
    is_follow_up_cancel_last: bool = False
    is_previous_utterance: bool = False
    is_name_recall: bool = False
    is_last_task_status: bool = False
    is_pc_truth_check: bool = False
    is_shorten_last: bool = False


def route_user_message(text: str, *, has_document: bool = False) -> IntentRoute:
    raw = (text or "").strip()
    low = raw.casefold()

    single_word = bool(re.search(r"(?i)(sirf\s+ek\s+word|one\s+word\s+only|ek\s+shabd\s+mein)", raw))
    short_summary = bool(re.search(r"(?i)(short\s+summary|sankshipt|chhota\s+summary)", raw))
    is_correction = bool(re.search(r"(?i)^(nahi|no|wait)[,\s]", raw))
    is_stop = low in {"stop", "ruko", "band karo", "cancel"}

    if has_document or any(k in low for k in ("is document", "is file ko", "this document", "this file", "samjhao")):
        if has_document or "document" in low or "file" in low:
            return IntentRoute(
                category=RouteCategory.DOCUMENT,
                reason="document_understanding",
                single_word_requested=single_word,
                is_short_summary=short_summary,
            )

    if re.search(r"(?i)(mera\s+naam\s+kya|apna\s+naam\s+kya|what\s+is\s+my\s+name)", raw):
        return IntentRoute(
            category=RouteCategory.MEMORY,
            reason="name_recall",
            single_word_requested=single_word,
            is_name_recall=True,
        )

    if (
        re.search(r"(?i)(?:mera\s+naam|my\s+name\s+is)\s+[A-Za-z\u0900-\u097F][A-Za-z0-9_\u0900-\u097F]{1,40}\b", raw)
        and not re.search(r"(?i)(kya|what|\?)", raw)
    ):
        return IntentRoute(
            category=RouteCategory.MEMORY,
            reason="explicit_name_save",
            single_word_requested=single_word,
            is_memory_save=True,
        )

    if any(k in low for k in ("previous task", "pichhle task ka status", "last task status", "pichhla task kya", "last task kya tha", "mera last task")):
        return IntentRoute(
            category=RouteCategory.DEVICE_STATUS,
            reason="last_task_status",
            single_word_requested=single_word,
            is_last_task_status=True,
        )

    if re.search(r"(?i)(pc\s+offline|pc\s+online|raj\s+pc\s+online|is\s+pc\s+online|mera\s+pc\s+online)", raw):
        return IntentRoute(
            category=RouteCategory.DEVICE_STATUS,
            reason="pc_truth_check",
            single_word_requested=single_word,
            is_pc_truth_check=True,
        )

    if re.search(r"(?i)(isko\s+aur\s+short|isko\s+short|short\s+mein|in\s+short|aur\s+short\s+karo|make\s+it\s+shorter|pichhle\s+answer\s+ko\s+short|short\s+karo)", raw):
        return IntentRoute(
            category=RouteCategory.CHAT,
            reason="shorten_last_reply",
            single_word_requested=single_word,
            is_short_summary=True,
            is_shorten_last=True,
        )

    if any(k in low for k in ("yaad rakhna", "remember that", "save memory", "note kar lo", "yaad rakho")):
        return IntentRoute(
            category=RouteCategory.MEMORY,
            reason="explicit_memory_save",
            single_word_requested=single_word,
            is_memory_save=True,
        )

    if any(k in low for k in ("maine abhi kya bola", "what did i just say", "pichhla message", "last message")):
        return IntentRoute(
            category=RouteCategory.CHAT,
            reason="previous_utterance_recall",
            single_word_requested=single_word,
            is_previous_utterance=True,
        )

    if any(k in low for k in ("language preference", "meri preference", "last verified commit", "pichhle session", "yaad hai", "what is my")):
        return IntentRoute(
            category=RouteCategory.MEMORY,
            reason="memory_recall",
            single_word_requested=single_word,
            is_memory_recall=True,
        )

    if re.search(r"(?i)(ab\s+ise\s+band\s+karo|close\s+it|ise\s+band\s+karo)", raw):
        return IntentRoute(
            category=RouteCategory.NATIVE_ACTION,
            reason="followup_close_recent_app",
            is_follow_up_close=True,
            is_correction=is_correction,
        )

    if re.search(r"(?i)(wahi\s+kaam\s+dobara|repeat\s+that|phir\s+se\s+karo)", raw):
        return IntentRoute(
            category=RouteCategory.MULTI_STEP,
            reason="followup_repeat_last_task",
            is_follow_up_repeat=True,
        )

    if re.search(r"(?i)(pichhla\s+task\s+cancel|cancel\s+last\s+task)", raw):
        return IntentRoute(
            category=RouteCategory.NATIVE_ACTION,
            reason="followup_cancel_last_task",
            is_follow_up_cancel_last=True,
        )

    det = classify_deterministic_intent(raw)
    if det is not None:
        cat = RouteCategory.DEVICE_STATUS if det.intent.startswith(("system.", "device.", "task.list")) else RouteCategory.NATIVE_ACTION
        return IntentRoute(
            category=cat,
            reason=f"deterministic:{det.intent}",
            single_word_requested=single_word,
            is_correction=is_correction,
        )

    if any(k in low for k in ("tum kya kar sakte ho", "kya kya kar sakte", "kya-kya kar sakte", "what can you do", "help", "capabilities")):
        return IntentRoute(category=RouteCategory.CHAT, reason="capabilities_chat", single_word_requested=single_word)

    if any(k in low for k in ("uske bare mein", "detail mein batao", "tell me more", "explain further")):
        return IntentRoute(category=RouteCategory.CLARIFICATION, reason="followup_detail_request", single_word_requested=single_word)

    if any(k in low for k in ("research", "search web", "google", "latest news", "find online")):
        return IntentRoute(category=RouteCategory.RESEARCH, reason="research_request", single_word_requested=single_word)

    if any(k in low for k in ("code", "bug", "pytest", "build check", "git status", "refactor")):
        return IntentRoute(category=RouteCategory.CODING, reason="coding_request", single_word_requested=single_word)

    if any(k in low for k in ("browser", "website open", "chrome", "webpage")):
        return IntentRoute(category=RouteCategory.BROWSER, reason="browser_request", single_word_requested=single_word)

    if any(k in low for k in ("remind", "reminder", "schedule", "subah", "kal baje", "alarm")):
        return IntentRoute(category=RouteCategory.SCHEDULE, reason="schedule_request", single_word_requested=single_word)

    if any(k in low for k in ("click", "screenshot", "screen dekho", "type on screen", "mouse")):
        return IntentRoute(category=RouteCategory.COMPUTER_USE, reason="computer_use_request", single_word_requested=single_word)

    if is_stop:
        return IntentRoute(category=RouteCategory.NATIVE_ACTION, reason="stop_request", is_stop_request=True)

    if any(k in low for k in ("hi", "hello", "hey", "namaste", "kaise ho", "how are you", "jarvis")):
        return IntentRoute(category=RouteCategory.CHAT, reason="general_chat", single_word_requested=single_word)

    return IntentRoute(category=RouteCategory.UNKNOWN, reason="unmatched_intent", single_word_requested=single_word, is_correction=is_correction)
