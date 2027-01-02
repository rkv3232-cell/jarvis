"""Typed contracts for JARVIS Computer-Use actions, evidence, and workflows (v1.0.0-rc3)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


class ActionTier(str, Enum):
    NATIVE = "NATIVE"
    UIA = "UIA"
    BROWSER = "BROWSER"
    SCREEN = "SCREEN"
    WORKFLOW = "WORKFLOW"
    EXTERNAL_BOUNDARY = "EXTERNAL_BOUNDARY"


class ActionStepState(str, Enum):
    PLANNED = "planned"
    AWAITING_APPROVAL = "awaiting_approval"
    RUNNING = "running"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"
    CANCELLED = "cancelled"
    UNVERIFIED = "unverified"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class ActionEvidenceRecord:
    task_id: str
    device_id: str
    target_window: str
    attempt: int
    evidence_type: str
    verified_by: str
    passed: bool
    summary: str
    timestamp: str = field(default_factory=utc_now_iso)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "device_id": self.device_id,
            "target_window": self.target_window,
            "attempt": self.attempt,
            "evidence_type": self.evidence_type,
            "verified_by": self.verified_by,
            "passed": self.passed,
            "summary": self.summary,
            "timestamp": self.timestamp,
            "details": self.details,
        }


@dataclass
class WorkflowStepResult:
    step_name: str
    state: ActionStepState
    latency_ms: float
    summary: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_name": self.step_name,
            "state": self.state.value,
            "latency_ms": round(self.latency_ms, 2),
            "summary": self.summary,
            "details": self.details,
        }


@dataclass
class WorkflowReport:
    workflow_id: str
    task_id: str
    device_id: str
    tier: ActionTier
    state: ActionStepState
    steps: list[WorkflowStepResult]
    evidence: ActionEvidenceRecord
    total_ms: float
    verification_ms: float
    cancelled: bool = False
    error_code: Optional[str] = None
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "task_id": self.task_id,
            "device_id": self.device_id,
            "tier": self.tier.value,
            "state": self.state.value,
            "steps": [s.to_dict() for s in self.steps],
            "evidence": self.evidence.to_dict(),
            "total_ms": round(self.total_ms, 2),
            "verification_ms": round(self.verification_ms, 2),
            "cancelled": self.cancelled,
            "error_code": self.error_code,
            "message": self.message,
        }
