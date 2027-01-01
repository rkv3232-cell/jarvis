"""Explicit privacy-aware cloud context policy shared across streaming & non-streaming paths (v0.9.0).

Guarantees:
- Three explicit owner modes: `local_only`, `cloud_chat`, `private_session`.
- Cloud availability NEVER silently overrides an owner-disabled (`local_only`) preference.
- Never auto-transmits personal memory, document contents, screenshots, system telemetry,
  private-session turns, secrets, or unrelated conversation history to cloud providers.
- Private-session requests stay strictly local unless `explicit_outbound_approval=True` for
  that single request, and ALWAYS set `contains_private_context=True` to block silent fallback.
- Exposes a sanitized `OutboundContextAudit` describing exactly what is sent & excluded.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class PrivacyMode(str, Enum):
    LOCAL_ONLY = "local_only"
    CLOUD_CHAT = "cloud_chat"
    PRIVATE_SESSION = "private_session"


class ContextSensitivity(str, Enum):
    CURRENT_TURN_USER = "current_turn_user"
    CONVERSATION_HISTORY = "conversation_history"
    MEMORY_DATA = "memory_data"
    DOCUMENT_CONTENT = "document_content"
    SYSTEM_TELEMETRY = "system_telemetry"
    PRIVATE_SESSION = "private_session"
    SECRET_OR_PII = "secret_or_pii"


# Provenance values permitted to be included when owner explicitly allows same-session context.
# Notice: memory_*, verified_tool, device_registry, task_journal, document_*, private_* are EXCLUDED!
_CLOUD_SAFE_PROVENANCES = frozenset(
    {
        "current_request_cloud",
        "model_generated",
    }
)

# High-confidence secret/PII patterns that must NEVER leave the machine automatically.
_SENSITIVE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("api_key", re.compile(r"(AIza[0-9A-Za-z_-]{30,}|gsk_[0-9A-Za-z]{20,}|sk-or-v1-[0-9a-fA-F]{20,}|sk-[0-9A-Za-z_-]{20,}|ghp_[0-9A-Za-z]{20,})")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("telegram_token", re.compile(r"\b\d{9,10}:[A-Za-z0-9_-]{35}\b")),
    ("otp_code", re.compile(r"(?i)\b(?:otp|one[- ]time password|verification code)\s*(?:is|hai|:|=)?\s*\d{4,8}\b")),
    ("password_literal", re.compile(r"(?i)\b(?:password|passwd|pwd|api[_ ]?key|secret[_ ]?token)\s*(?:is|hai|:|=)\s*\S{4,}")),
    ("aadhaar_like", re.compile(r"\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b")),
)


def classify_message_sensitivity(
    content: str,
    *,
    provenance: str = "",
    is_private_session: bool = False,
    has_document: bool = False,
) -> list[ContextSensitivity]:
    """Classify a message's origin and sensitivity tags."""
    tags: list[ContextSensitivity] = []
    if is_private_session:
        tags.append(ContextSensitivity.PRIVATE_SESSION)
    if has_document or provenance.startswith("document"):
        tags.append(ContextSensitivity.DOCUMENT_CONTENT)
    if provenance.startswith("memory") or provenance in {"user_fact", "preference"}:
        tags.append(ContextSensitivity.MEMORY_DATA)
    if provenance in {"verified_tool", "device_registry", "task_journal", "task_controller"}:
        tags.append(ContextSensitivity.SYSTEM_TELEMETRY)
    for _name, pat in _SENSITIVE_PATTERNS:
        if pat.search(content or ""):
            tags.append(ContextSensitivity.SECRET_OR_PII)
            break
    if not tags:
        tags.append(ContextSensitivity.CURRENT_TURN_USER)
    return tags


def detect_sensitive_tokens(text: str) -> list[str]:
    """Return ONLY matched category names (never echoes raw sensitive text!)."""
    hits: list[str] = []
    for name, pat in _SENSITIVE_PATTERNS:
        if pat.search(text or ""):
            hits.append(name)
    return hits


@dataclass
class OutboundContextDecision:
    allowed: bool
    privacy_mode: PrivacyMode
    contains_private_context: bool
    block_code: Optional[str] = None
    block_reason: str = ""
    outbound_messages: list[dict[str, str]] = field(default_factory=list)
    included_sources: list[str] = field(default_factory=list)
    excluded_sources: list[str] = field(default_factory=list)
    excluded_count: int = 0
    sensitive_flags: list[str] = field(default_factory=list)
    target_provider: Optional[str] = None
    target_model: Optional[str] = None

    def to_audit_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "privacy_mode": self.privacy_mode.value,
            "contains_private_context": self.contains_private_context,
            "block_code": self.block_code,
            "block_reason": self.block_reason,
            "sent_message_count": len(self.outbound_messages),
            "included_sources": self.included_sources,
            "excluded_sources": sorted(set(self.excluded_sources)),
            "excluded_count": self.excluded_count,
            "sensitive_flags": self.sensitive_flags,
            "target_provider": self.target_provider,
            "target_model": self.target_model,
        }


def resolve_privacy_mode(
    privacy_mode: Optional[str],
    *,
    allow_cloud_chat: bool = False,
) -> PrivacyMode:
    """Resolve effective PrivacyMode strictly without silently promoting local_only to cloud."""
    raw = (privacy_mode or "").strip().lower()
    if raw == PrivacyMode.PRIVATE_SESSION.value:
        return PrivacyMode.PRIVATE_SESSION
    if raw == PrivacyMode.LOCAL_ONLY.value:
        return PrivacyMode.LOCAL_ONLY
    if raw == PrivacyMode.CLOUD_CHAT.value:
        # Must ALSO have explicit opt-in enabled; never silently enable when False.
        return PrivacyMode.CLOUD_CHAT if allow_cloud_chat else PrivacyMode.LOCAL_ONLY
    return PrivacyMode.CLOUD_CHAT if allow_cloud_chat else PrivacyMode.LOCAL_ONLY


def build_outbound_cloud_context(
    *,
    current_text: str,
    prior_messages: list[dict[str, Any]],
    privacy_mode: PrivacyMode,
    include_safe_history: bool = False,
    max_history_messages: int = 4,
    explicit_outbound_approval: bool = False,
    has_document: bool = False,
    target_provider: Optional[str] = None,
    target_model: Optional[str] = None,
) -> OutboundContextDecision:
    """Shared context gate for BOTH `/api/chat` and `/api/chat/stream`.

    Enforces least-privilege egress:
    - `local_only`: blocks immediately (CLOUD_DISABLED_LOCAL_ONLY).
    - `private_session`: blocks unless `explicit_outbound_approval=True`; even then sends ONLY
      the current prompt (zero history!) with `contains_private_context=True` to block fallback.
    - Attached documents: excluded unless explicitly approved.
    - Secrets / OTP / Aadhaar-like / password literals: ALWAYS blocked before network egress.
    - Prior messages: excluded by default (`include_safe_history=False`). Even when enabled,
      ONLY clean `model_generated`/`current_request_cloud` turns without sensitive flags pass.
    """
    sensitive_hits = detect_sensitive_tokens(current_text)
    if sensitive_hits:
        return OutboundContextDecision(
            allowed=False,
            privacy_mode=privacy_mode,
            contains_private_context=True,
            block_code="SENSITIVE_CONTENT_BLOCKED",
            block_reason=f"Outbound cloud request blocked: sensitive content detected ({', '.join(sensitive_hits)}).",
            sensitive_flags=sensitive_hits,
            target_provider=target_provider,
            target_model=target_model,
        )

    if privacy_mode == PrivacyMode.LOCAL_ONLY:
        return OutboundContextDecision(
            allowed=False,
            privacy_mode=privacy_mode,
            contains_private_context=False,
            block_code="CLOUD_DISABLED_LOCAL_ONLY",
            block_reason="Privacy mode 'Local Only' active hai — cloud provider ko koi data nahi bheja gaya.",
            excluded_count=len(prior_messages),
            excluded_sources=["conversation_history"] if prior_messages else [],
            target_provider=target_provider,
            target_model=target_model,
        )

    if has_document and not explicit_outbound_approval:
        return OutboundContextDecision(
            allowed=False,
            privacy_mode=privacy_mode,
            contains_private_context=True,
            block_code="DOCUMENT_EGRESS_APPROVAL_REQUIRED",
            block_reason="Document content cloud ko automatically nahi bheja jata. Local Document Q&A ya explicit approval use karein.",
            excluded_sources=["document_content"],
            target_provider=target_provider,
            target_model=target_model,
        )

    if privacy_mode == PrivacyMode.PRIVATE_SESSION and not explicit_outbound_approval:
        return OutboundContextDecision(
            allowed=False,
            privacy_mode=privacy_mode,
            contains_private_context=True,
            block_code="PRIVATE_SESSION_LOCAL_ONLY",
            block_reason="Private Session content local hi rahega — cloud bhejne ke liye explicit one-shot approval chahiye.",
            excluded_count=len(prior_messages),
            excluded_sources=["private_session"],
            target_provider=target_provider,
            target_model=target_model,
        )

    is_private_approved = privacy_mode == PrivacyMode.PRIVATE_SESSION and explicit_outbound_approval
    outbound: list[dict[str, str]] = []
    included_sources: list[str] = ["current_turn_user"]
    excluded_sources: list[str] = []
    excluded_count = 0

    if is_private_approved:
        # Never attach history on an approved single-turn private request.
        if prior_messages:
            excluded_count = len(prior_messages)
            excluded_sources.append("private_session_history")
    elif not include_safe_history:
        # Strict default: do NOT blindly ship prior history to third-party cloud providers!
        if prior_messages:
            excluded_count = len(prior_messages)
            excluded_sources.append("conversation_history")
    else:
        safe_candidates: list[dict[str, str]] = []
        for m in prior_messages:
            content = str(m.get("content") or "").strip()
            if not content:
                continue
            prov = str(m.get("provenance") or "")
            # Drop the copy of current turn if already appended to store
            if m.get("role") == "user" and content == current_text.strip() and prov == "current_request":
                continue
            tags = classify_message_sensitivity(content, provenance=prov)
            if prov not in _CLOUD_SAFE_PROVENANCES or any(
                t in {
                    ContextSensitivity.MEMORY_DATA,
                    ContextSensitivity.DOCUMENT_CONTENT,
                    ContextSensitivity.SYSTEM_TELEMETRY,
                    ContextSensitivity.PRIVATE_SESSION,
                    ContextSensitivity.SECRET_OR_PII,
                }
                for t in tags
            ):
                excluded_count += 1
                for t in tags:
                    excluded_sources.append(t.value)
                continue
            safe_candidates.append({"role": "assistant" if m.get("role") == "assistant" else "user", "content": content})
        if safe_candidates:
            outbound.extend(safe_candidates[-max(0, min(max_history_messages, 6)):])
            included_sources.append("safe_same_session_history")
            dropped_by_cap = max(0, len(safe_candidates) - max(0, min(max_history_messages, 6)))
            excluded_count += dropped_by_cap

    outbound.append({"role": "user", "content": current_text.strip()})

    return OutboundContextDecision(
        allowed=True,
        privacy_mode=privacy_mode,
        contains_private_context=is_private_approved,
        outbound_messages=outbound,
        included_sources=included_sources,
        excluded_sources=excluded_sources,
        excluded_count=excluded_count,
        target_provider=target_provider,
        target_model=target_model,
    )
