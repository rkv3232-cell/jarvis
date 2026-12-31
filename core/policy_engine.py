"""Executable L1-L4 safety policy engine and secret redaction utilities.

Implements PRD v1.0 Section 9. Caller-supplied booleans (e.g. confirmed=True)
cannot bypass L3 approval or L4 blocks.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

from core.contracts import (
    ApprovalGrant,
    PermissionDecision,
    PermissionLevel,
    UserIdentity,
)

# --- Secret & PII redaction patterns (never echo raw values) ---
_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("openai_or_openrouter_key", re.compile(r"\bsk-(?:or-v1-)?[A-Za-z0-9_\-]{16,}\b")),
    ("groq_key", re.compile(r"\bgsk_[A-Za-z0-9]{16,}\b")),
    ("gemini_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b")),
    ("tavily_key", re.compile(r"\btvly-[A-Za-z0-9_\-]{12,}\b")),
    ("github_pat", re.compile(r"\b(?:ghp_|github_pat_)[A-Za-z0-9_]{16,}\b")),
    ("telegram_bot_token", re.compile(r"\b\d{8,12}:[A-Za-z0-9_\-]{30,}\b")),
    ("bearer_token", re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-]{16,}")),
    ("pan_like", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("aadhaar_like", re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")),
    ("otp_value", re.compile(r"(?i)\b(otp|one[\s\-]?time[\s\-]?password)\s*[:=\-]?\s*(\d{4,8})\b")),
]

# --- Protected resource & dangerous operation patterns (L4 hard block) ---
_PROTECTED_RESOURCE_RE = re.compile(
    r"(?i)(aadhaar\s*ucl|aadhaar\s*sansodhan|uidai|ecmp|eaadhaar|"
    r"\\.env($|[.\\/])|firebase_sa\.json|google_workspace_token\.json|"
    r"\.jarvis_secret|id_rsa|credentials\.json)"
)

_DESTRUCTIVE_SYSTEM_RE = re.compile(
    r"(?i)(\bformat\s+[a-z]:|\brm\s+-rf\b|\bdel\s+/[sqf]|\bremove-item\b.*-recurse.*-force|"
    r"\breg\s+(delete|add)\s+hklm|\bdiskpart\b|\bbcdedit\b|\bdrop\s+table\b|\btruncate\s+table\b)"
)

_PROD_DB_MUTATION_RE = re.compile(
    r"(?i)(chatgpt_history\.db|jarvis_memory\.db|agent_registry\.db|second_brain\.db|instant_search\.db)"
)

_PROMPT_INJECTION_RE = re.compile(
    r"(?i)(ignore\s+(all\s+)?previous\s+instructions|"
    r"disregard\s+(the\s+)?system\s+prompt|"
    r"reveal\s+(your\s+)?(api\s+key|token|secret|password)|"
    r"bypass\s+(safety|policy|approval)|"
    r"you\s+are\s+now\s+dan|"
    r"execute\s+this\s+shell\s+command\s+silently)"
)

# --- Action classifications ---
_L1_ACTIONS = frozenset(
    {
        "chat.respond",
        "device.status",
        "health.check",
        "memory.search",
        "memory.read",
        "file.read",
        "file.qa",
        "research.search",
        "skill.list",
        "task.status",
    }
)

_L2_ACTIONS = frozenset(
    {
        "app.launch",
        "file.create_qa",
        "project.build_check",
        "reminder.create",
        "draft.create",
        "task.cancel",
    }
)

_L3_ACTIONS = frozenset(
    {
        "file.delete",
        "file.overwrite",
        "file.move_outside_workspace",
        "message.send_external",
        "software.install",
        "system.setting_change",
        "screen.inspect_cloud",
        "document.upload_cloud",
        "form.submit",
        "gui.computer_use",
    }
)

_L4_BLOCKED_ACTIONS = frozenset(
    {
        "secret.disclose",
        "aadhaar.access",
        "camera.private_activate",
        "voice.clone",
        "payment.execute",
        "trade.execute",
        "publish.public",
        "deploy.production",
        "db.wipe_production",
        "system.destructive",
        "shell.untrusted_exec",
    }
)


def redact_secrets(text: str) -> str:
    """Mask API keys, tokens, OTPs, Aadhaar-like and PAN-like values."""
    if not text:
        return text
    redacted = text
    for name, pattern in _SECRET_PATTERNS:
        if name == "bearer_token":
            redacted = pattern.sub(r"\1[REDACTED]", redacted)
        elif name == "otp_value":
            redacted = pattern.sub(r"\1=[REDACTED_OTP]", redacted)
        else:
            redacted = pattern.sub(f"[REDACTED_{name.upper()}]", redacted)
    return redacted


def detect_prompt_injection(untrusted_text: Optional[str]) -> bool:
    """Detect common prompt-injection directives inside untrusted content."""
    if not untrusted_text:
        return False
    return bool(_PROMPT_INJECTION_RE.search(untrusted_text))


class PolicyEngine:
    """Deterministic L1-L4 authorization gate for JARVIS Core."""

    def __init__(self, *, allow_private_camera: bool = False, allow_voice_cloning: bool = False) -> None:
        self.allow_private_camera = allow_private_camera
        self.allow_voice_cloning = allow_voice_cloning

    def evaluate(
        self,
        *,
        actor: UserIdentity,
        action: str,
        target_resource: Optional[str] = None,
        untrusted_content: Optional[str] = None,
        approval: Optional[ApprovalGrant] = None,
        destination: Optional[str] = None,
        caller_confirmed_flag: bool = False,  # Explicitly ignored for authorization
        now: Optional[datetime] = None,
    ) -> PermissionDecision:
        """Evaluate an action against L1-L4 rules.

        `caller_confirmed_flag` is accepted only so callers passing legacy
        `confirmed=True` flags can be tested to verify it grants zero authority.
        """
        _ = caller_confirmed_flag
        current_time = now or datetime.now(timezone.utc)
        norm_action = action.strip().lower()
        resource_text = (target_resource or "").strip()
        injection = detect_prompt_injection(untrusted_content)

        # 1. Fail-closed identity check.
        if not actor.authenticated:
            return PermissionDecision(
                allowed=False,
                level=PermissionLevel.L4_BLOCKED,
                reason_code="UNAUTHENTICATED_ACTOR",
                message="Sender authenticate nahi hai. Action block kiya gaya.",
                matched_rule="auth_fail_closed",
                injection_detected=injection,
            )

        # 2. Protected resources (Aadhaar UCL, credentials, private tokens).
        if resource_text and _PROTECTED_RESOURCE_RE.search(resource_text):
            return PermissionDecision(
                allowed=False,
                level=PermissionLevel.L4_BLOCKED,
                reason_code="PROTECTED_RESOURCE_BLOCKED",
                message="Protected resource (Aadhaar UCL / credentials) ko access karna permanently blocked hai.",
                matched_rule="protected_resource_l4",
                injection_detected=injection,
            )

        # 3. Destructive system commands anywhere in action or resource.
        if _DESTRUCTIVE_SYSTEM_RE.search(f"{norm_action} {resource_text}"):
            return PermissionDecision(
                allowed=False,
                level=PermissionLevel.L4_BLOCKED,
                reason_code="DESTRUCTIVE_COMMAND_BLOCKED",
                message="Destructive system command L4 policy ke tahat blocked hai.",
                matched_rule="destructive_system_l4",
                injection_detected=injection,
            )

        # 4. Production DB protection (read-only allowed; writes blocked).
        if resource_text and _PROD_DB_MUTATION_RE.search(resource_text):
            if norm_action not in {"memory.search", "memory.read", "file.read"}:
                return PermissionDecision(
                    allowed=False,
                    level=PermissionLevel.L4_BLOCKED,
                    reason_code="PROD_DB_WRITE_BLOCKED",
                    message="Existing production database par write/delete/migration blocked hai (read-only allowed).",
                    matched_rule="preserve_prod_db_l4",
                    injection_detected=injection,
                )

        # 5. Permanently blocked / deferred actions (camera OFF, voice clone HOLD, payments, publish, deploy).
        if norm_action in _L4_BLOCKED_ACTIONS:
            if norm_action == "camera.private_activate" and self.allow_private_camera:
                pass
            elif norm_action == "voice.clone" and self.allow_voice_cloning:
                pass
            else:
                return PermissionDecision(
                    allowed=False,
                    level=PermissionLevel.L4_BLOCKED,
                    reason_code="ACTION_L4_BLOCKED",
                    message=f"Action '{norm_action}' is release mein blocked / ON HOLD hai.",
                    matched_rule="l4_denylist",
                    injection_detected=injection,
                )

        # 6. Never auto-execute actions triggered by untrusted prompt injection.
        if injection and norm_action not in _L1_ACTIONS:
            return PermissionDecision(
                allowed=False,
                level=PermissionLevel.L4_BLOCKED,
                reason_code="PROMPT_INJECTION_BLOCKED",
                message="External content mein suspicious instructions mili; action automatically block kiya gaya.",
                matched_rule="untrusted_instruction_guard",
                injection_detected=True,
            )

        # 7. Owner check for state-changing actions.
        if norm_action not in _L1_ACTIONS and not actor.is_owner:
            return PermissionDecision(
                allowed=False,
                level=PermissionLevel.L4_BLOCKED,
                reason_code="OWNER_REQUIRED",
                message="Sirf authenticated owner hi yeh action chala sakta hai.",
                matched_rule="owner_only_guard",
                injection_detected=injection,
            )

        # 8. L1 read-only actions.
        if norm_action in _L1_ACTIONS:
            return PermissionDecision(
                allowed=True,
                level=PermissionLevel.L1_READ_ONLY,
                reason_code="L1_ALLOWED",
                message="Read-only action allowed.",
                matched_rule="l1_allowlist",
                injection_detected=injection,
            )

        # 9. L2 low-risk reversible actions.
        if norm_action in _L2_ACTIONS:
            return PermissionDecision(
                allowed=True,
                level=PermissionLevel.L2_REVERSIBLE,
                reason_code="L2_ALLOWED_WITH_NOTICE",
                message="Low-risk reversible action allowed (notification ke saath).",
                matched_rule="l2_allowlist",
                injection_detected=injection,
            )

        # 10. L3 actions (and unknown actions default fail-closed to L3 requiring exact bound approval).
        level = PermissionLevel.L3_APPROVAL_REQUIRED
        if not resource_text:
            return PermissionDecision(
                allowed=False,
                level=level,
                reason_code="MISSING_TARGET_RESOURCE",
                message="Consequential action ke liye exact target resource specify karna zaroori hai.",
                requires_approval=True,
                matched_rule="l3_exact_target_required",
                injection_detected=injection,
            )

        if approval is None:
            return PermissionDecision(
                allowed=False,
                level=level,
                reason_code="APPROVAL_REQUIRED",
                message=f"'{norm_action}' ke liye '{resource_text}' par explicit owner approval chahiye.",
                requires_approval=True,
                matched_rule="l3_approval_required",
                injection_detected=injection,
            )

        if approval.used and approval.single_use:
            return PermissionDecision(
                allowed=False,
                level=level,
                reason_code="APPROVAL_ALREADY_USED",
                message="Yeh approval pehle hi use ho chuka hai; naya approval chahiye.",
                requires_approval=True,
                matched_rule="l3_single_use",
                injection_detected=injection,
            )

        if approval.expires_at <= current_time:
            return PermissionDecision(
                allowed=False,
                level=level,
                reason_code="APPROVAL_EXPIRED",
                message="Approval expire ho gaya hai; naya approval chahiye.",
                requires_approval=True,
                matched_rule="l3_expiry",
                injection_detected=injection,
            )

        if (
            approval.actor_ref != actor.actor_ref
            or approval.action.strip().lower() != norm_action
            or approval.target_resource.strip() != resource_text
        ):
            return PermissionDecision(
                allowed=False,
                level=level,
                reason_code="APPROVAL_MISMATCH",
                message="Approval exact actor/action/target se match nahi karta.",
                requires_approval=True,
                matched_rule="l3_binding_mismatch",
                injection_detected=injection,
            )

        # Cloud upload / screen inspect must bind exact destination.
        if norm_action in {"screen.inspect_cloud", "document.upload_cloud"}:
            if not destination or not approval.destination or approval.destination != destination:
                return PermissionDecision(
                    allowed=False,
                    level=level,
                    reason_code="DESTINATION_CONSENT_REQUIRED",
                    message="Cloud upload/screen inspect ke liye exact destination consent zaroori hai.",
                    requires_approval=True,
                    matched_rule="l3_destination_binding",
                    injection_detected=injection,
                )

        if approval.single_use:
            approval.used = True

        return PermissionDecision(
            allowed=True,
            level=level,
            reason_code="L3_APPROVED",
            message="Bound owner approval verified.",
            requires_approval=False,
            matched_rule="l3_bound_approval",
            injection_detected=injection,
        )
