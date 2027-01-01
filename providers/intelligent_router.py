"""Task-category intelligent multi-model router (v0.9.0).

Supports all 12 PRD task categories:
FAST_CHAT, HINGLISH_CHAT, GENERAL_KNOWLEDGE, EDUCATION, REASONING, CODING,
SUMMARIZATION, DOCUMENT_QA, LOCAL_DEVICE_COMMAND, MEMORY, TASK_STATUS, UNSUPPORTED.

Safety:
- Keeps local device commands, telemetry, memory, task status & local doc Q&A strictly LOCAL.
- Selects eligible zero-cost models using capabilities, owner preference, privacy policy,
  recent reliability, cooldown, and observed latency.
- Never switches to paid models or unverified pricing.
- Returns explicit human-readable routing reason for HUD diagnostics.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional

from core.cloud_privacy import PrivacyMode
from providers.model_capability_registry import ModelCapabilityRegistry


class TaskCategory(str, Enum):
    FAST_CHAT = "FAST_CHAT"
    HINGLISH_CHAT = "HINGLISH_CHAT"
    GENERAL_KNOWLEDGE = "GENERAL_KNOWLEDGE"
    EDUCATION = "EDUCATION"
    REASONING = "REASONING"
    CODING = "CODING"
    SUMMARIZATION = "SUMMARIZATION"
    DOCUMENT_QA = "DOCUMENT_QA"
    LOCAL_DEVICE_COMMAND = "LOCAL_DEVICE_COMMAND"
    MEMORY = "MEMORY"
    TASK_STATUS = "TASK_STATUS"
    UNSUPPORTED = "UNSUPPORTED"


LOCAL_ONLY_CATEGORIES = frozenset(
    {
        TaskCategory.LOCAL_DEVICE_COMMAND,
        TaskCategory.MEMORY,
        TaskCategory.TASK_STATUS,
        TaskCategory.DOCUMENT_QA,
    }
)


@dataclass(frozen=True)
class ModelRouteDecision:
    category: TaskCategory
    mode: str  # local | cloud_auto | cloud_manual | blocked
    selected_provider: Optional[str]
    selected_model: Optional[str]
    reason: str
    is_auto: bool = True
    fallback_models: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category.value,
            "mode": self.mode,
            "selected_provider": self.selected_provider,
            "selected_model": self.selected_model,
            "reason": self.reason,
            "is_auto": self.is_auto,
            "fallback_models": list(self.fallback_models),
        }


def classify_task_category(text: str, *, route_category: str = "", has_document: bool = False) -> TaskCategory:
    raw = (text or "").strip()
    low = raw.casefold()
    rc = (route_category or "").upper()

    if has_document or rc == "DOCUMENT":
        return TaskCategory.DOCUMENT_QA
    if rc == "MEMORY":
        return TaskCategory.MEMORY
    if rc == "NATIVE_ACTION":
        return TaskCategory.LOCAL_DEVICE_COMMAND
    if rc == "DEVICE_STATUS":
        return TaskCategory.TASK_STATUS if "task" in low else TaskCategory.LOCAL_DEVICE_COMMAND
    if rc in {"BROWSER", "COMPUTER_USE", "SCHEDULE"}:
        return TaskCategory.UNSUPPORTED

    if any(k in low for k in ("python", "javascript", "typescript", "code", "bug", "error", "function", "list aur tuple", "sql", "api", "html", "css", "git", "loop", "array")):
        return TaskCategory.CODING
    if any(k in low for k in ("study plan", "exam", "chapter", "notes", "padhai", "sikhao", "samjhao", "formula", "ncert", "up board", "class 10")):
        return TaskCategory.EDUCATION
    if any(k in low for k in ("summarize", "summary", "short karo", "chhota karo", "tl;dr", "bullet points")):
        return TaskCategory.SUMMARIZATION
    if any(k in low for k in ("kyu", "kyon", "why ", "compare", "difference", "calculate", "solve", "proof", "logic", "pros and cons")) or re.search(r"\d+\s*[+\-*/×÷]\s*\d+", raw):
        return TaskCategory.REASONING
    if len(raw.split()) <= 5 and any(k in low for k in ("hi", "hello", "hey", "namaste", "kaise ho", "kya haal", "ok", "thanks", "shukriya")):
        return TaskCategory.FAST_CHAT
    if any(k in low for k in ("kya", "hai", "mein", "batao", "karo", "kaise", "mera", "mujhe", "nahi", "aur")):
        return TaskCategory.HINGLISH_CHAT
    if rc in {"CHAT", "CLARIFICATION", "RESEARCH", "UNKNOWN"}:
        return TaskCategory.GENERAL_KNOWLEDGE
    return TaskCategory.GENERAL_KNOWLEDGE


def select_model_for_task(
    *,
    category: TaskCategory,
    privacy_mode: PrivacyMode,
    registry: ModelCapabilityRegistry,
    provider_id: str = "openrouter_cloud",
    configured_default_model: str = "liquid/lfm-3-1.7b:free",
    owner_manual_model: Optional[str] = None,
    cooldown_models: Optional[set[str]] = None,
) -> ModelRouteDecision:
    """Choose local execution or the best eligible zero-cost cloud model with clear reason."""
    if category in LOCAL_ONLY_CATEGORIES:
        return ModelRouteDecision(
            category=category,
            mode="local",
            selected_provider="local_core",
            selected_model=None,
            reason=f"{category.value} stays strictly local (zero cloud call).",
            is_auto=True,
        )

    if category == TaskCategory.UNSUPPORTED:
        return ModelRouteDecision(
            category=category,
            mode="blocked",
            selected_provider=None,
            selected_model=None,
            reason="Tool execution category not wired in live chat (no fake action).",
            is_auto=True,
        )

    if privacy_mode == PrivacyMode.LOCAL_ONLY:
        return ModelRouteDecision(
            category=category,
            mode="blocked",
            selected_provider=None,
            selected_model=None,
            reason="Privacy mode is Local Only — cloud routing blocked.",
            is_auto=True,
        )

    cooled = cooldown_models or set()

    if owner_manual_model:
        rec = registry.get(owner_manual_model)
        if rec and rec.pricing_eligibility != "verified_free":
            return ModelRouteDecision(
                category=category,
                mode="blocked",
                selected_provider=provider_id,
                selected_model=owner_manual_model,
                reason=f"Manual model '{owner_manual_model}' rejected: pricing_eligibility={rec.pricing_eligibility}.",
                is_auto=False,
            )
        if owner_manual_model in cooled:
            return ModelRouteDecision(
                category=category,
                mode="blocked",
                selected_provider=provider_id,
                selected_model=owner_manual_model,
                reason=f"Manual model '{owner_manual_model}' is in rate-limit cooldown.",
                is_auto=False,
            )
        return ModelRouteDecision(
            category=category,
            mode="cloud_manual",
            selected_provider=provider_id,
            selected_model=owner_manual_model,
            reason=f"Owner explicitly selected '{owner_manual_model}' (verified_free).",
            is_auto=False,
        )

    # Automatic routing across strictly verified_free, non-cooled models.
    candidates = [
        r for r in registry.list_all(only_verified_free=True)
        if r["model_id"] not in cooled
    ]
    if not candidates:
        return ModelRouteDecision(
            category=category,
            mode="cloud_auto",
            selected_provider=provider_id,
            selected_model=configured_default_model,
            reason=f"Fallback to owner default '{configured_default_model}' (no uncooled alternatives).",
            is_auto=True,
        )

    cat_key_map = {
        TaskCategory.CODING: "coding",
        TaskCategory.REASONING: "reasoning",
        TaskCategory.EDUCATION: "reasoning",
        TaskCategory.HINGLISH_CHAT: "hinglish",
        TaskCategory.SUMMARIZATION: "summarization",
    }
    wanted_tag = cat_key_map.get(category, "general")

    def _rank(row: dict[str, Any]):
        verified = 0 if row.get("lifecycle_stage") == "live_verified" else 1
        cat_match = 0 if wanted_tag in (row.get("categories") or []) else 1
        score = -(float(row.get("score_100") or 0.0))
        default_bias = 0 if row.get("model_id") == configured_default_model else 1
        rl = int(row.get("rate_limit_hits") or 0)
        lat = float(row.get("observed_latency_ms") or 99999.0)
        return (verified, rl, score, cat_match, default_bias, lat)

    candidates.sort(key=_rank)
    best = candidates[0]
    fallbacks = tuple(c["model_id"] for c in candidates[1:3] if c.get("lifecycle_stage") == "live_verified")
    return ModelRouteDecision(
        category=category,
        mode="cloud_auto",
        selected_provider=provider_id,
        selected_model=best["model_id"],
        reason=(
            f"Auto-routed {category.value} → '{best['model_id']}' "
            f"(stage={best['lifecycle_stage']}, score={best.get('score_100') or 'unscored'}, "
            f"rl_hits={best.get('rate_limit_hits', 0)})."
        ),
        is_auto=True,
        fallback_models=fallbacks,
    )
