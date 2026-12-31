"""Durable transactional SQLite task & event journal for JARVIS Core.

Implements PRD v1.0 Section 8 & Prompt 02 Part 2/3:
- Configurable application-owned data directory (no hardcoded machine paths).
- Schema versioning (`schema_migrations` table).
- WAL mode + busy_timeout + BEGIN IMMEDIATE atomic transactions.
- Explicit finite-state transition validation.
- Verifier-only COMPLETED gate (LLM/agent self-certification strictly forbidden).
- Atomic queue claim, retry caps, expiration, and sanitized audit events (no secrets/raw prompts).
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from core.contracts import (
    IncomingCommand,
    TargetDevice,
    VerificationEvidence,
)
from core.idempotency import (
    IdempotencyConflictError,
    compute_payload_digest,
    lookup_idempotency,
    store_idempotency,
)
from core.policy_engine import redact_secrets

SCHEMA_VERSION = 1

_DISALLOWED_VERIFIERS = frozenset({"llm", "assistant", "agent", "hermes", "openclaw", "self"})


class DurableTaskState(str, Enum):
    RECEIVED = "received"
    VALIDATING = "validating"
    PLANNING = "planning"
    NEEDS_USER_INPUT = "needs_user_input"
    AWAITING_APPROVAL = "awaiting_approval"
    WAITING_FOR_DEVICE = "waiting_for_device"
    READY = "ready"
    RUNNING = "running"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    UNVERIFIED = "unverified"


TERMINAL_STATES = frozenset(
    {
        DurableTaskState.COMPLETED,
        DurableTaskState.FAILED,
        DurableTaskState.BLOCKED,
        DurableTaskState.CANCELLED,
        DurableTaskState.EXPIRED,
    }
)

ALLOWED_TRANSITIONS: dict[DurableTaskState, frozenset[DurableTaskState]] = {
    DurableTaskState.RECEIVED: frozenset(
        {
            DurableTaskState.VALIDATING,
            DurableTaskState.PLANNING,
            DurableTaskState.READY,
            DurableTaskState.WAITING_FOR_DEVICE,
            DurableTaskState.AWAITING_APPROVAL,
            DurableTaskState.NEEDS_USER_INPUT,
            DurableTaskState.BLOCKED,
            DurableTaskState.FAILED,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
        }
    ),
    DurableTaskState.VALIDATING: frozenset(
        {
            DurableTaskState.PLANNING,
            DurableTaskState.READY,
            DurableTaskState.NEEDS_USER_INPUT,
            DurableTaskState.AWAITING_APPROVAL,
            DurableTaskState.WAITING_FOR_DEVICE,
            DurableTaskState.BLOCKED,
            DurableTaskState.FAILED,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
        }
    ),
    DurableTaskState.PLANNING: frozenset(
        {
            DurableTaskState.READY,
            DurableTaskState.NEEDS_USER_INPUT,
            DurableTaskState.AWAITING_APPROVAL,
            DurableTaskState.WAITING_FOR_DEVICE,
            DurableTaskState.BLOCKED,
            DurableTaskState.FAILED,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
        }
    ),
    DurableTaskState.NEEDS_USER_INPUT: frozenset(
        {
            DurableTaskState.VALIDATING,
            DurableTaskState.PLANNING,
            DurableTaskState.READY,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
        }
    ),
    DurableTaskState.AWAITING_APPROVAL: frozenset(
        {
            DurableTaskState.READY,
            DurableTaskState.BLOCKED,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
        }
    ),
    DurableTaskState.WAITING_FOR_DEVICE: frozenset(
        {
            DurableTaskState.READY,
            DurableTaskState.BLOCKED,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
        }
    ),
    DurableTaskState.READY: frozenset(
        {
            DurableTaskState.RUNNING,
            DurableTaskState.WAITING_FOR_DEVICE,
            DurableTaskState.BLOCKED,
            DurableTaskState.FAILED,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
            DurableTaskState.UNVERIFIED,
        }
    ),
    DurableTaskState.RUNNING: frozenset(
        {
            DurableTaskState.VERIFYING,
            DurableTaskState.READY,  # Allowed ONLY for restart-recovery of read-only tasks
            DurableTaskState.FAILED,
            DurableTaskState.UNVERIFIED,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
            DurableTaskState.WAITING_FOR_DEVICE,
        }
    ),
    DurableTaskState.VERIFYING: frozenset(
        {
            DurableTaskState.COMPLETED,
            DurableTaskState.READY,  # Allowed ONLY for restart-recovery of read-only tasks
            DurableTaskState.UNVERIFIED,
            DurableTaskState.FAILED,
            DurableTaskState.CANCELLED,
        }
    ),
    DurableTaskState.UNVERIFIED: frozenset(
        {
            DurableTaskState.VERIFYING,
            DurableTaskState.READY,
            DurableTaskState.FAILED,
            DurableTaskState.CANCELLED,
            DurableTaskState.EXPIRED,
        }
    ),
    DurableTaskState.COMPLETED: frozenset(),
    DurableTaskState.FAILED: frozenset(),
    DurableTaskState.BLOCKED: frozenset(),
    DurableTaskState.CANCELLED: frozenset(),
    DurableTaskState.EXPIRED: frozenset(),
}


class InvalidStateTransitionError(ValueError):
    """Raised when an illegal task state transition is attempted."""


class JournalVerificationError(RuntimeError):
    """Raised if code attempts COMPLETED without valid independent evidence."""


def resolve_default_data_dir(repo_root: Optional[Path] = None) -> Path:
    """Resolve configurable application-owned runtime data dir (no hardcoded drive letters)."""
    env_dir = os.environ.get("JARVIS_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    base = repo_root or Path(__file__).resolve().parent.parent
    return base / "data"


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()


def _parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _sanitize_summary(text: str, max_len: int = 320) -> str:
    cleaned = redact_secrets((text or "").strip())
    return cleaned[:max_len]


@dataclass
class JournalTask:
    task_id: str
    request_id: str
    idempotency_key: str
    actor_ref: str
    channel: str
    action: str
    target_resource: str
    requested_target: str
    resolved_device_id: Optional[str]
    resolved_session_id: Optional[str]
    state: DurableTaskState
    is_read_only: bool
    has_side_effect: bool
    attempt_count: int
    max_attempts: int
    claimed_by: Optional[str]
    cancel_requested: bool
    expires_at: Optional[str]
    error_code: Optional[str]
    message: str
    evidence_type: Optional[str]
    verified_by: Optional[str]
    evidence_passed: Optional[bool]
    evidence_summary: Optional[str]
    verified_at: Optional[str]
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "request_id": self.request_id,
            "actor_ref": self.actor_ref,
            "channel": self.channel,
            "action": self.action,
            "target_resource": self.target_resource,
            "requested_target": self.requested_target,
            "resolved_device_id": self.resolved_device_id,
            "resolved_session_id": self.resolved_session_id,
            "state": self.state.value,
            "is_read_only": self.is_read_only,
            "has_side_effect": self.has_side_effect,
            "attempt_count": self.attempt_count,
            "max_attempts": self.max_attempts,
            "claimed_by": self.claimed_by,
            "cancel_requested": self.cancel_requested,
            "expires_at": self.expires_at,
            "error_code": self.error_code,
            "message": self.message,
            "evidence": (
                {
                    "evidence_type": self.evidence_type,
                    "verified_by": self.verified_by,
                    "passed": self.evidence_passed,
                    "summary": self.evidence_summary,
                    "verified_at": self.verified_at,
                }
                if self.evidence_type
                else None
            ),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class TaskJournal:
    """Durable SQLite task journal with atomic claims and strict verification gates."""

    def __init__(self, db_path: Path, *, busy_timeout_ms: int = 5000) -> None:
        self.db_path = Path(db_path)
        self.busy_timeout_ms = busy_timeout_ms
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(
            str(self.db_path),
            timeout=max(1.0, self.busy_timeout_ms / 1000.0),
            isolation_level=None,  # Explicit BEGIN IMMEDIATE transactions
        )
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode = WAL;")
        con.execute(f"PRAGMA busy_timeout = {int(self.busy_timeout_ms)};")
        con.execute("PRAGMA foreign_keys = ON;")
        return con

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
                """
            )
            current = con.execute("SELECT MAX(version) FROM schema_migrations;").fetchone()[0]
            if current is None:
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        task_id TEXT PRIMARY KEY,
                        request_id TEXT NOT NULL,
                        idempotency_key TEXT NOT NULL,
                        actor_ref TEXT NOT NULL,
                        channel TEXT NOT NULL,
                        action TEXT NOT NULL,
                        target_resource TEXT NOT NULL DEFAULT '',
                        requested_target TEXT NOT NULL,
                        resolved_device_id TEXT,
                        resolved_session_id TEXT,
                        state TEXT NOT NULL,
                        is_read_only INTEGER NOT NULL DEFAULT 1,
                        has_side_effect INTEGER NOT NULL DEFAULT 0,
                        attempt_count INTEGER NOT NULL DEFAULT 0,
                        max_attempts INTEGER NOT NULL DEFAULT 2,
                        claimed_by TEXT,
                        cancel_requested INTEGER NOT NULL DEFAULT 0,
                        expires_at TEXT,
                        error_code TEXT,
                        message TEXT NOT NULL DEFAULT '',
                        evidence_type TEXT,
                        verified_by TEXT,
                        evidence_passed INTEGER,
                        evidence_summary TEXT,
                        verified_at TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS idempotency_keys (
                        actor_ref TEXT NOT NULL,
                        idempotency_key TEXT NOT NULL,
                        payload_hash TEXT NOT NULL,
                        task_id TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        PRIMARY KEY (actor_ref, idempotency_key),
                        FOREIGN KEY (task_id) REFERENCES tasks(task_id)
                    );
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS task_events (
                        event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        task_id TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        from_state TEXT,
                        to_state TEXT,
                        reason_code TEXT,
                        summary TEXT NOT NULL DEFAULT '',
                        meta_json TEXT NOT NULL DEFAULT '{}',
                        created_at TEXT NOT NULL,
                        FOREIGN KEY (task_id) REFERENCES tasks(task_id)
                    );
                    """
                )
                con.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_tasks_state_created
                    ON tasks (state, created_at);
                    """
                )
                con.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_task_events_task_id
                    ON task_events (task_id, event_id);
                    """
                )
                con.execute(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                    (SCHEMA_VERSION, _utc_iso()),
                )
            elif int(current) > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema version {current} is newer than supported version {SCHEMA_VERSION}."
                )
            con.execute("COMMIT;")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def schema_version(self) -> int:
        con = self._connect()
        try:
            row = con.execute("SELECT MAX(version) FROM schema_migrations;").fetchone()
            return int(row[0] or 0)
        finally:
            con.close()

    def _row_to_task(self, row: sqlite3.Row) -> JournalTask:
        return JournalTask(
            task_id=row["task_id"],
            request_id=row["request_id"],
            idempotency_key=row["idempotency_key"],
            actor_ref=row["actor_ref"],
            channel=row["channel"],
            action=row["action"],
            target_resource=row["target_resource"],
            requested_target=row["requested_target"],
            resolved_device_id=row["resolved_device_id"],
            resolved_session_id=row["resolved_session_id"],
            state=DurableTaskState(row["state"]),
            is_read_only=bool(row["is_read_only"]),
            has_side_effect=bool(row["has_side_effect"]),
            attempt_count=int(row["attempt_count"]),
            max_attempts=int(row["max_attempts"]),
            claimed_by=row["claimed_by"],
            cancel_requested=bool(row["cancel_requested"]),
            expires_at=row["expires_at"],
            error_code=row["error_code"],
            message=row["message"],
            evidence_type=row["evidence_type"],
            verified_by=row["verified_by"],
            evidence_passed=(None if row["evidence_passed"] is None else bool(row["evidence_passed"])),
            evidence_summary=row["evidence_summary"],
            verified_at=row["verified_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _append_event(
        self,
        con: sqlite3.Connection,
        task_id: str,
        event_type: str,
        *,
        from_state: Optional[str] = None,
        to_state: Optional[str] = None,
        reason_code: Optional[str] = None,
        summary: str = "",
        meta: Optional[dict[str, Any]] = None,
        created_at: Optional[str] = None,
    ) -> None:
        safe_meta = json.loads(redact_secrets(json.dumps(meta or {}, ensure_ascii=False)))
        con.execute(
            """
            INSERT INTO task_events (task_id, event_type, from_state, to_state, reason_code, summary, meta_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task_id,
                event_type,
                from_state,
                to_state,
                reason_code,
                _sanitize_summary(summary),
                json.dumps(safe_meta, sort_keys=True, ensure_ascii=False),
                created_at or _utc_iso(),
            ),
        )

    def register_command(
        self,
        cmd: IncomingCommand,
        *,
        is_read_only: bool = True,
        has_side_effect: bool = False,
        max_attempts: int = 2,
        ttl_seconds: int = 3600,
        now: Optional[datetime] = None,
    ) -> tuple[JournalTask, bool]:
        """Atomically register a command with persistent idempotency.

        NOTE: Raw prompt text is NOT stored in the audit journal.
        """
        current = now or datetime.now(timezone.utc)
        now_iso = _utc_iso(current)
        expires_iso = _utc_iso(current + timedelta(seconds=max(1, ttl_seconds)))
        digest = compute_payload_digest(cmd)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            existing_id = lookup_idempotency(
                con,
                cmd.actor.actor_ref,
                cmd.idempotency_key,
                digest,
            )
            if existing_id is not None:
                row = con.execute("SELECT * FROM tasks WHERE task_id = ?;", (existing_id,)).fetchone()
                con.execute("COMMIT;")
                if row is None:
                    raise RuntimeError(f"Idempotency record points to missing task {existing_id}.")
                return self._row_to_task(row), True

            task_id = f"task-{uuid.uuid4().hex[:12]}"
            con.execute(
                """
                INSERT INTO tasks (
                    task_id, request_id, idempotency_key, actor_ref, channel, action,
                    target_resource, requested_target, state, is_read_only, has_side_effect,
                    attempt_count, max_attempts, cancel_requested, expires_at,
                    message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 0, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    cmd.request_id,
                    cmd.idempotency_key,
                    cmd.actor.actor_ref,
                    cmd.actor.channel.value,
                    cmd.action.strip().lower(),
                    _sanitize_summary(cmd.target_resource or "", 240),
                    cmd.requested_target.value,
                    DurableTaskState.RECEIVED.value,
                    int(is_read_only),
                    int(has_side_effect),
                    max(1, int(max_attempts)),
                    expires_iso,
                    "Command received.",
                    now_iso,
                    now_iso,
                ),
            )
            store_idempotency(
                con,
                cmd.actor.actor_ref,
                cmd.idempotency_key,
                digest,
                task_id,
                now_iso,
            )
            self._append_event(
                con,
                task_id,
                "task.received",
                to_state=DurableTaskState.RECEIVED.value,
                reason_code="REGISTERED",
                summary=f"Action {cmd.action.strip().lower()} queued.",
                meta={"channel": cmd.actor.channel.value, "target": cmd.requested_target.value},
                created_at=now_iso,
            )
            row = con.execute("SELECT * FROM tasks WHERE task_id = ?;", (task_id,)).fetchone()
            con.execute("COMMIT;")
            return self._row_to_task(row), False
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def transition(
        self,
        task_id: str,
        to_state: DurableTaskState,
        *,
        reason_code: Optional[str] = None,
        message: str = "",
        error_code: Optional[str] = None,
        resolved_device_id: Optional[str] = None,
        resolved_session_id: Optional[str] = None,
        evidence: Optional[VerificationEvidence] = None,
        now: Optional[datetime] = None,
    ) -> JournalTask:
        """Perform a validated atomic state transition."""
        if to_state == DurableTaskState.COMPLETED:
            if evidence is None:
                raise JournalVerificationError(
                    "Cannot transition to COMPLETED without independent VerificationEvidence."
                )
            if not evidence.passed:
                raise JournalVerificationError("Cannot transition to COMPLETED with passed=False.")
            if evidence.verified_by.strip().lower() in _DISALLOWED_VERIFIERS:
                raise JournalVerificationError(
                    f"Verifier '{evidence.verified_by}' cannot self-certify COMPLETED."
                )

        now_iso = _utc_iso(now)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            row = con.execute("SELECT * FROM tasks WHERE task_id = ?;", (task_id,)).fetchone()
            if row is None:
                raise KeyError(f"Task not found: {task_id}")
            from_state = DurableTaskState(row["state"])
            if from_state != to_state and to_state not in ALLOWED_TRANSITIONS[from_state]:
                raise InvalidStateTransitionError(
                    f"Invalid transition {from_state.value} -> {to_state.value} for {task_id}."
                )
            if (
                to_state == DurableTaskState.READY
                and from_state in {DurableTaskState.RUNNING, DurableTaskState.VERIFYING}
                and (bool(row["has_side_effect"]) or not bool(row["is_read_only"]))
            ):
                raise InvalidStateTransitionError(
                    f"Side-effect task {task_id} cannot automatically return to READY."
                )

            dev_id = resolved_device_id if resolved_device_id is not None else row["resolved_device_id"]
            sess_id = resolved_session_id if resolved_session_id is not None else row["resolved_session_id"]
            safe_msg = _sanitize_summary(message) if message else row["message"]

            if evidence is not None:
                con.execute(
                    """
                    UPDATE tasks
                    SET state = ?, error_code = ?, message = ?,
                        resolved_device_id = ?, resolved_session_id = ?,
                        evidence_type = ?, verified_by = ?, evidence_passed = ?,
                        evidence_summary = ?, verified_at = ?, updated_at = ?
                    WHERE task_id = ?;
                    """,
                    (
                        to_state.value,
                        error_code,
                        safe_msg,
                        dev_id,
                        sess_id,
                        evidence.evidence_type,
                        evidence.verified_by,
                        int(evidence.passed),
                        _sanitize_summary(evidence.summary),
                        _utc_iso(evidence.verified_at),
                        now_iso,
                        task_id,
                    ),
                )
            else:
                con.execute(
                    """
                    UPDATE tasks
                    SET state = ?, error_code = ?, message = ?,
                        resolved_device_id = ?, resolved_session_id = ?,
                        updated_at = ?
                    WHERE task_id = ?;
                    """,
                    (
                        to_state.value,
                        error_code,
                        safe_msg,
                        dev_id,
                        sess_id,
                        now_iso,
                        task_id,
                    ),
                )
            self._append_event(
                con,
                task_id,
                f"state.{to_state.value}",
                from_state=from_state.value,
                to_state=to_state.value,
                reason_code=reason_code or error_code,
                summary=safe_msg,
                meta={"evidence_type": evidence.evidence_type} if evidence else {},
                created_at=now_iso,
            )
            updated = con.execute("SELECT * FROM tasks WHERE task_id = ?;", (task_id,)).fetchone()
            con.execute("COMMIT;")
            return self._row_to_task(updated)
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def claim_next_ready(
        self,
        worker_id: str,
        *,
        device_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> Optional[JournalTask]:
        """Atomically claim one non-expired READY task for execution."""
        current = now or datetime.now(timezone.utc)
        now_iso = _utc_iso(current)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            if device_id:
                row = con.execute(
                    """
                    SELECT * FROM tasks
                    WHERE state = ? AND cancel_requested = 0
                      AND attempt_count < max_attempts
                      AND (resolved_device_id = ? OR resolved_device_id IS NULL)
                    ORDER BY created_at ASC
                    LIMIT 1;
                    """,
                    (DurableTaskState.READY.value, device_id),
                ).fetchone()
            else:
                row = con.execute(
                    """
                    SELECT * FROM tasks
                    WHERE state = ? AND cancel_requested = 0
                      AND attempt_count < max_attempts
                    ORDER BY created_at ASC
                    LIMIT 1;
                    """,
                    (DurableTaskState.READY.value,),
                ).fetchone()

            if row is None:
                con.execute("COMMIT;")
                return None

            exp = _parse_iso(row["expires_at"])
            if exp is not None and exp <= current:
                con.execute(
                    "UPDATE tasks SET state = ?, error_code = ?, message = ?, updated_at = ? WHERE task_id = ?;",
                    (
                        DurableTaskState.EXPIRED.value,
                        "QUEUE_EXPIRED",
                        "Task execution se pehle expire ho gaya.",
                        now_iso,
                        row["task_id"],
                    ),
                )
                self._append_event(
                    con,
                    row["task_id"],
                    "task.expired",
                    from_state=row["state"],
                    to_state=DurableTaskState.EXPIRED.value,
                    reason_code="QUEUE_EXPIRED",
                    summary="Task expired before worker claim.",
                    created_at=now_iso,
                )
                con.execute("COMMIT;")
                return None

            con.execute(
                """
                UPDATE tasks
                SET state = ?, claimed_by = ?, attempt_count = attempt_count + 1,
                    message = ?, updated_at = ?
                WHERE task_id = ? AND state = ?;
                """,
                (
                    DurableTaskState.RUNNING.value,
                    worker_id,
                    f"Claimed by {worker_id}.",
                    now_iso,
                    row["task_id"],
                    DurableTaskState.READY.value,
                ),
            )
            self._append_event(
                con,
                row["task_id"],
                "task.claimed",
                from_state=DurableTaskState.READY.value,
                to_state=DurableTaskState.RUNNING.value,
                reason_code="ATOMIC_CLAIM",
                summary=f"Claimed by {worker_id}.",
                created_at=now_iso,
            )
            claimed = con.execute("SELECT * FROM tasks WHERE task_id = ?;", (row["task_id"],)).fetchone()
            con.execute("COMMIT;")
            return self._row_to_task(claimed)
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def request_cancel(self, task_id: str, *, now: Optional[datetime] = None) -> JournalTask:
        """Immediately mark cancel_requested and transition non-terminal tasks to CANCELLED."""
        now_iso = _utc_iso(now)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            row = con.execute("SELECT * FROM tasks WHERE task_id = ?;", (task_id,)).fetchone()
            if row is None:
                raise KeyError(f"Task not found: {task_id}")
            from_state = DurableTaskState(row["state"])
            if from_state in TERMINAL_STATES:
                con.execute("COMMIT;")
                return self._row_to_task(row)
            con.execute(
                """
                UPDATE tasks
                SET cancel_requested = 1, state = ?, error_code = ?, message = ?, updated_at = ?
                WHERE task_id = ?;
                """,
                (
                    DurableTaskState.CANCELLED.value,
                    "CANCELLED_BY_USER",
                    "User request par task rok diya gaya.",
                    now_iso,
                    task_id,
                ),
            )
            self._append_event(
                con,
                task_id,
                "task.cancelled",
                from_state=from_state.value,
                to_state=DurableTaskState.CANCELLED.value,
                reason_code="CANCELLED_BY_USER",
                summary="Task cancelled by user request.",
                created_at=now_iso,
            )
            updated = con.execute("SELECT * FROM tasks WHERE task_id = ?;", (task_id,)).fetchone()
            con.execute("COMMIT;")
            return self._row_to_task(updated)
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def expire_stale_tasks(self, *, now: Optional[datetime] = None) -> int:
        """Expire non-terminal waiting/ready/approval tasks past expires_at."""
        current = now or datetime.now(timezone.utc)
        now_iso = _utc_iso(current)
        expirable = (
            DurableTaskState.RECEIVED.value,
            DurableTaskState.VALIDATING.value,
            DurableTaskState.PLANNING.value,
            DurableTaskState.NEEDS_USER_INPUT.value,
            DurableTaskState.AWAITING_APPROVAL.value,
            DurableTaskState.WAITING_FOR_DEVICE.value,
            DurableTaskState.READY.value,
        )
        placeholders = ",".join("?" for _ in expirable)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            rows = con.execute(
                f"SELECT task_id, state, expires_at FROM tasks WHERE state IN ({placeholders});",
                expirable,
            ).fetchall()
            count = 0
            for row in rows:
                exp = _parse_iso(row["expires_at"])
                if exp is not None and exp <= current:
                    con.execute(
                        "UPDATE tasks SET state = ?, error_code = ?, message = ?, updated_at = ? WHERE task_id = ?;",
                        (
                            DurableTaskState.EXPIRED.value,
                            "TASK_EXPIRED",
                            "Task TTL expire ho gaya.",
                            now_iso,
                            row["task_id"],
                        ),
                    )
                    self._append_event(
                        con,
                        row["task_id"],
                        "task.expired",
                        from_state=row["state"],
                        to_state=DurableTaskState.EXPIRED.value,
                        reason_code="TASK_EXPIRED",
                        summary="Task expired.",
                        created_at=now_iso,
                    )
                    count += 1
            con.execute("COMMIT;")
            return count
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def get_task(self, task_id: str) -> Optional[JournalTask]:
        con = self._connect()
        try:
            row = con.execute("SELECT * FROM tasks WHERE task_id = ?;", (task_id,)).fetchone()
            return self._row_to_task(row) if row else None
        finally:
            con.close()

    def list_tasks(
        self,
        *,
        actor_ref: Optional[str] = None,
        state: Optional[DurableTaskState] = None,
        limit: int = 50,
    ) -> list[JournalTask]:
        bounded = max(1, min(int(limit), 200))
        clauses = []
        params: list[Any] = []
        if actor_ref:
            clauses.append("actor_ref = ?")
            params.append(actor_ref)
        if state:
            clauses.append("state = ?")
            params.append(state.value)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(bounded)
        con = self._connect()
        try:
            rows = con.execute(
                f"SELECT * FROM tasks {where} ORDER BY created_at DESC LIMIT ?;",
                params,
            ).fetchall()
            return [self._row_to_task(r) for r in rows]
        finally:
            con.close()

    def get_events(self, task_id: str, *, actor_ref: Optional[str] = None) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            if actor_ref is not None:
                owner = con.execute("SELECT actor_ref FROM tasks WHERE task_id = ?;", (task_id,)).fetchone()
                if owner is None or owner["actor_ref"] != actor_ref:
                    return []
            rows = con.execute(
                """
                SELECT event_id, task_id, event_type, from_state, to_state,
                       reason_code, summary, meta_json, created_at
                FROM task_events
                WHERE task_id = ?
                ORDER BY event_id ASC;
                """,
                (task_id,),
            ).fetchall()
            return [
                {
                    "event_id": r["event_id"],
                    "task_id": r["task_id"],
                    "event_type": r["event_type"],
                    "from_state": r["from_state"],
                    "to_state": r["to_state"],
                    "reason_code": r["reason_code"],
                    "summary": r["summary"],
                    "meta": json.loads(r["meta_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        finally:
            con.close()
