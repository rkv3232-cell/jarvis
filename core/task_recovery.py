"""Crash / restart recovery logic for the durable SQLite task journal.

Recovery rules (Prompt 02 Part 2):
- COMPLETED stays COMPLETED.
- CANCELLED stays CANCELLED.
- Interrupted read-only tasks may safely return to READY if within max_attempts & unexpired.
- Interrupted side-effect tasks NEVER auto-repeat -> transition to UNVERIFIED for reconciliation.
- Expired awaiting-approval or waiting tasks transition to EXPIRED (never reused).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from core.task_journal import DurableTaskState, TaskJournal


@dataclass
class RecoveryReport:
    resumed_read_only: list[str] = field(default_factory=list)
    marked_unverified_side_effects: list[str] = field(default_factory=list)
    marked_failed_max_attempts: list[str] = field(default_factory=list)
    expired_count: int = 0


def recover_after_restart(
    journal: TaskJournal,
    *,
    now: Optional[datetime] = None,
) -> RecoveryReport:
    """Reconcile interrupted tasks after a process restart."""
    current = now or datetime.now(timezone.utc)
    report = RecoveryReport()

    # 1. Expire stale waiting / approval / queued tasks first.
    report.expired_count = journal.expire_stale_tasks(now=current)

    # 2. Inspect tasks left in RUNNING or VERIFYING across restart.
    running_tasks = journal.list_tasks(state=DurableTaskState.RUNNING, limit=200)
    verifying_tasks = journal.list_tasks(state=DurableTaskState.VERIFYING, limit=200)

    for task in running_tasks + verifying_tasks:
        if task.cancel_requested:
            journal.request_cancel(task.task_id, now=current)
            continue

        if task.has_side_effect or not task.is_read_only:
            journal.transition(
                task.task_id,
                DurableTaskState.UNVERIFIED,
                reason_code="RESTART_RECONCILE_REQUIRED",
                error_code="RESTART_INTERRUPTED_SIDE_EFFECT",
                message="Restart ke dauran side-effect task beech mein ruka; automatic repeat blocked, manual/state reconciliation chahiye.",
                now=current,
            )
            report.marked_unverified_side_effects.append(task.task_id)
        elif task.attempt_count < task.max_attempts:
            journal.transition(
                task.task_id,
                DurableTaskState.READY,
                reason_code="RESTART_RESUME_READ_ONLY",
                message="Read-only task restart ke baad safely READY par wapas rakha gaya.",
                now=current,
            )
            report.resumed_read_only.append(task.task_id)
        else:
            journal.transition(
                task.task_id,
                DurableTaskState.FAILED,
                reason_code="MAX_ATTEMPTS_EXCEEDED",
                error_code="MAX_ATTEMPTS_EXCEEDED",
                message="Restart recovery par max attempts poori ho chuki thin.",
                now=current,
            )
            report.marked_failed_max_attempts.append(task.task_id)

    return report
