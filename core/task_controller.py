"""Authoritative task lifecycle, idempotency, target routing, and verification gate.

Implements PRD v1.0 Section 4 & Section 8:
- Single authoritative controller for task states.
- Duplicate request idempotency (same key + same payload returns existing record;
  same key + mutated payload raises IdempotencyConflictError).
- Offline target never silently falls back to a different device.
- Only independent VerificationEvidence(passed=True) can authorize COMPLETED.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from core.contracts import (
    DeviceIdentity,
    IncomingCommand,
    TargetDevice,
    TaskState,
    ToolResult,
    VerificationEvidence,
)


class IdempotencyConflictError(ValueError):
    """Raised when an idempotency key is reused with a different payload."""


class VerificationRequiredError(RuntimeError):
    """Raised if code attempts COMPLETED without valid independent evidence."""


# External LLM / agent names are forbidden from self-certifying completion.
_DISALLOWED_VERIFIERS = frozenset({"llm", "assistant", "agent", "hermes", "openclaw", "self"})


def _payload_digest(cmd: IncomingCommand) -> str:
    payload = {
        "actor_ref": cmd.actor.actor_ref,
        "channel": cmd.actor.channel.value,
        "action": cmd.action.strip().lower(),
        "text": cmd.text.strip(),
        "requested_target": cmd.requested_target.value,
        "target_resource": cmd.target_resource or "",
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass
class TaskRecord:
    task_id: str
    request_id: str
    idempotency_key: str
    payload_hash: str
    requested_target: TargetDevice
    resolved_device_id: Optional[str] = None
    state: TaskState = TaskState.RECEIVED
    cancel_requested: bool = False
    evidence: Optional[VerificationEvidence] = None
    error_code: Optional[str] = None
    message: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class TaskController:
    """In-memory foundation task controller (persistent SQLite journal comes in Phase 2)."""

    def __init__(self) -> None:
        self._tasks: dict[str, TaskRecord] = {}
        self._by_idempotency: dict[str, str] = {}
        self._seq = 0

    def register_command(self, cmd: IncomingCommand) -> tuple[TaskRecord, bool]:
        """Register a command with strict idempotency.

        Returns `(task_record, is_duplicate)`.
        """
        digest = _payload_digest(cmd)
        existing_id = self._by_idempotency.get(cmd.idempotency_key)
        if existing_id is not None:
            existing = self._tasks[existing_id]
            if existing.payload_hash != digest:
                raise IdempotencyConflictError(
                    f"Idempotency key '{cmd.idempotency_key}' already used with a different payload."
                )
            return existing, True

        self._seq += 1
        task_id = f"task-{self._seq:06d}"
        record = TaskRecord(
            task_id=task_id,
            request_id=cmd.request_id,
            idempotency_key=cmd.idempotency_key,
            payload_hash=digest,
            requested_target=cmd.requested_target,
            state=TaskState.RECEIVED,
        )
        self._tasks[task_id] = record
        self._by_idempotency[cmd.idempotency_key] = task_id
        return record, False

    def resolve_target(
        self,
        task_id: str,
        requested_target: TargetDevice,
        devices: list[DeviceIdentity],
        source_role: TargetDevice = TargetDevice.LAPTOP,
    ) -> TaskRecord:
        """Resolve exact target device without silent cross-device fallback."""
        rec = self._tasks[task_id]
        desired_role = source_role if requested_target == TargetDevice.AUTO else requested_target

        matches = [d for d in devices if d.role == desired_role]
        if not matches:
            rec.state = TaskState.BLOCKED
            rec.error_code = "TARGET_NOT_REGISTERED"
            rec.message = f"Target '{desired_role.value}' registered nahi hai. Silent fallback blocked."
            rec.updated_at = datetime.now(timezone.utc)
            return rec

        if len(matches) > 1:
            rec.state = TaskState.NEEDS_INPUT
            rec.error_code = "AMBIGUOUS_TARGET"
            rec.message = f"Multiple '{desired_role.value}' devices mile; exact selection chahiye."
            rec.updated_at = datetime.now(timezone.utc)
            return rec

        device = matches[0]
        if not device.online:
            rec.state = TaskState.WAITING_FOR_DEVICE
            rec.error_code = "TARGET_OFFLINE"
            rec.message = f"{device.display_name} offline hai. Doosre device par silent run nahi hoga."
            rec.updated_at = datetime.now(timezone.utc)
            return rec

        rec.resolved_device_id = device.device_id
        rec.state = TaskState.READY
        rec.error_code = None
        rec.message = f"Target resolved: {device.display_name}"
        rec.updated_at = datetime.now(timezone.utc)
        return rec

    def cancel_task(self, task_id: str) -> TaskRecord:
        """Immediately mark cancel_requested and transition active tasks to CANCELLED."""
        rec = self._tasks[task_id]
        rec.cancel_requested = True
        if rec.state not in {TaskState.COMPLETED, TaskState.FAILED}:
            rec.state = TaskState.CANCELLED
            rec.error_code = "CANCELLED_BY_USER"
            rec.message = "User request par task rok diya gaya."
        rec.updated_at = datetime.now(timezone.utc)
        return rec

    def record_tool_outcome_and_verify(
        self,
        task_id: str,
        tool_result: ToolResult,
        evidence: Optional[VerificationEvidence],
    ) -> TaskRecord:
        """Finalize task honestly.

        Only an independent VerificationEvidence(passed=True) allows COMPLETED.
        A successful ToolResult (e.g., ok=True or HTTP 200) without evidence becomes UNVERIFIED.
        """
        rec = self._tasks[task_id]
        if rec.cancel_requested:
            rec.state = TaskState.CANCELLED
            rec.updated_at = datetime.now(timezone.utc)
            return rec

        if not tool_result.ok:
            rec.state = TaskState.FAILED
            rec.error_code = tool_result.error.code if tool_result.error else "TOOL_FAILED"
            rec.message = tool_result.error.message if tool_result.error else "Tool execution fail hua."
            rec.updated_at = datetime.now(timezone.utc)
            return rec

        if evidence is None:
            rec.state = TaskState.UNVERIFIED
            rec.error_code = "MISSING_EVIDENCE"
            rec.message = "Tool reply aaya, par independent verification evidence missing hai."
            rec.updated_at = datetime.now(timezone.utc)
            return rec

        if evidence.verified_by.strip().lower() in _DISALLOWED_VERIFIERS:
            raise VerificationRequiredError(
                f"Verifier '{evidence.verified_by}' cannot self-certify COMPLETED state."
            )

        rec.evidence = evidence
        if evidence.passed:
            rec.state = TaskState.COMPLETED
            rec.error_code = None
            rec.message = evidence.summary
        else:
            rec.state = TaskState.UNVERIFIED
            rec.error_code = "VERIFICATION_FAILED"
            rec.message = evidence.summary
        rec.updated_at = datetime.now(timezone.utc)
        return rec

    def get(self, task_id: str) -> Optional[TaskRecord]:
        return self._tasks.get(task_id)
