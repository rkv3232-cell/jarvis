"""Shared typed contracts for JARVIS Core (PRD v1.0 Section 4 & 8).

JARVIS Core is the single authoritative controller. External agents/adapters
may propose plans or return tool outputs, but cannot approve their own actions
or directly authorize the COMPLETED state.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class PermissionLevel(str, Enum):
    """L1-L4 policy levels defined in PRD v1.0 Section 9."""

    L1_READ_ONLY = "L1"
    L2_REVERSIBLE = "L2"
    L3_APPROVAL_REQUIRED = "L3"
    L4_BLOCKED = "L4"


class TaskState(str, Enum):
    """Product-level lifecycle states defined in PRD v1.0 Section 8."""

    RECEIVED = "received"
    AUTHENTICATED = "authenticated"
    PLANNED = "planned"
    POLICY_CHECK = "policy_check"
    BLOCKED = "blocked"
    NEEDS_INPUT = "needs_input"
    AWAITING_APPROVAL = "awaiting_approval"
    WAITING_FOR_DEVICE = "waiting_for_device"
    READY = "ready"
    RUNNING = "running"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    UNVERIFIED = "unverified"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TargetDevice(str, Enum):
    """Supported target selector values."""

    AUTO = "AUTO"
    PC = "PC"
    LAPTOP = "LAPTOP"
    MOBILE = "MOBILE"


class ChannelType(str, Enum):
    """Supported command source channels."""

    DESKTOP_HUD = "desktop_hud"
    TELEGRAM = "telegram"
    CLI = "cli"
    VOICE_PTT = "voice_ptt"
    INTERNAL_SCHEDULER = "internal_scheduler"


class UserIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_ref: str = Field(..., min_length=1, description="Scoped owner/actor ID (no raw PII).")
    channel: ChannelType
    authenticated: bool = False
    is_owner: bool = False
    chat_ref: Optional[str] = None


class DeviceIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(..., min_length=1)
    role: TargetDevice
    display_name: str = Field(..., min_length=1)
    capabilities: list[str] = Field(default_factory=list)
    online: bool = False
    interactive_session: bool = False
    session_id: Optional[str] = None
    last_heartbeat: Optional[datetime] = None


class IncomingCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(..., min_length=1)
    idempotency_key: str = Field(..., min_length=1)
    actor: UserIdentity
    text: str = Field(..., min_length=1)
    requested_target: TargetDevice = TargetDevice.AUTO
    action: str = Field(default="chat.respond", min_length=1)
    target_resource: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    received_at: datetime = Field(default_factory=utc_now)


class IntentClassification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: str = Field(..., min_length=1)
    route: str = Field(..., min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    requires_device: bool = False
    target_hint: Optional[TargetDevice] = None
    ambiguity_reason: Optional[str] = None


class PlanStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_id: str = Field(..., min_length=1)
    action: str = Field(..., min_length=1)
    target_resource: Optional[str] = None
    description: str = Field(..., min_length=1)
    reversible: bool = True
    requires_evidence: bool = True


class ExecutionPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_id: str = Field(..., min_length=1)
    intent: IntentClassification
    resolved_device_id: Optional[str] = None
    steps: list[PlanStep] = Field(default_factory=list)
    proposed_by: str = Field(default="jarvis-core", min_length=1)


class ApprovalGrant(BaseModel):
    """Explicit owner approval bound to one exact action, target, and expiry.

    A bare boolean like `confirmed=True` from a caller is never sufficient.
    """

    model_config = ConfigDict(extra="forbid")

    approval_id: str = Field(..., min_length=1)
    actor_ref: str = Field(..., min_length=1)
    action: str = Field(..., min_length=1)
    target_resource: str = Field(..., min_length=1)
    expires_at: datetime
    destination: Optional[str] = None
    single_use: bool = True
    used: bool = False


class PermissionDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowed: bool
    level: PermissionLevel
    reason_code: str
    message: str
    requires_approval: bool = False
    matched_rule: Optional[str] = None
    injection_detected: bool = False


class StructuredError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    retryable: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_name: str = Field(..., min_length=1)
    ok: bool
    output: Any = None
    error: Optional[StructuredError] = None
    duration_ms: float = Field(default=0.0, ge=0.0)
    raw_status_code: Optional[int] = None


class VerificationEvidence(BaseModel):
    """Independent postcondition proof required before COMPLETED state."""

    model_config = ConfigDict(extra="forbid")

    evidence_type: str = Field(
        ...,
        min_length=1,
        description="e.g., process_window, file_sha256, exit_code, sqlite_readback",
    )
    verified_by: str = Field(
        ...,
        min_length=1,
        description="Independent verifier component (must not be the LLM proposing completion).",
    )
    passed: bool
    summary: str = Field(..., min_length=1)
    verified_at: datetime = Field(default_factory=utc_now)
    details: dict[str, Any] = Field(default_factory=dict)


class ProviderHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_id: str = Field(..., min_length=1)
    configured: bool = False
    available: bool = False
    cooldown_until: Optional[datetime] = None
    consecutive_failures: int = Field(default=0, ge=0)
    last_error_code: Optional[str] = None
