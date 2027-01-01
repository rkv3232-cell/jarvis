"""Strict trusted-verifier registry & evidence-binding policy (v0.7.2).

Fixes the weak `verified_by not in {"llm", ...}` check:
- `VERIFIED_COMPLETE` requires `verified_by` to be an exact registered trusted verifier ID.
- Evidence must pass (`passed is True`), match task state (`completed`), match optional
  bound `task_id` and `target_device`, and NOT be stale (`verified_at < task.created_at`).
- Ordinary chat, document retrieval, failed, cancelled, blocked, or missing-evidence
  results can NEVER authorize `VERIFIED_COMPLETE`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

TRUSTED_VERIFIERS = frozenset(
    {
        "windows_uia_controller",
        "native_windows_verifier",
        "native_windows_file_verifier",
        "playwright_adapter",
        "remote_response_validator",
        "device_registry_verifier",
        "task_journal_verifier",
        "system_doctor_handler",
        "qa_diagnostic_runner",
        "coding_assistant_handler",
    }
)


def _parse_dt(raw: Optional[str]) -> Optional[datetime]:
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def validate_completion_evidence(
    task: Optional[dict[str, Any]],
    *,
    expected_task_id: Optional[str] = None,
    expected_device_id: Optional[str] = None,
    extra_trusted_verifiers: Optional[frozenset[str]] = None,
) -> tuple[bool, str]:
    """Validate whether a task dictionary holds genuine independent completion proof.

    Returns (authorized, reason_code).
    """
    if not isinstance(task, dict):
        return False, "MISSING_TASK"

    state = str(task.get("state") or "").lower()
    if state in {"cancelled", "failed", "blocked", "expired"}:
        return False, f"TERMINAL_NON_COMPLETE:{state}"
    if state != "completed":
        return False, f"NOT_COMPLETED:{state or 'unknown'}"

    ev = task.get("evidence")
    if not isinstance(ev, dict):
        return False, "MISSING_EVIDENCE"
    if ev.get("passed") is not True:
        return False, "EVIDENCE_NOT_PASSED"

    verifier = str(ev.get("verified_by") or "").strip().lower()
    allowed = TRUSTED_VERIFIERS | (extra_trusted_verifiers or frozenset())
    if not verifier or verifier not in allowed:
        return False, f"UNRECOGNIZED_VERIFIER:{verifier or 'empty'}"

    # Optional binding checks inside evidence summary/metadata
    ev_task_id = ev.get("task_id")
    actual_task_id = expected_task_id or task.get("task_id")
    if ev_task_id is not None and actual_task_id and str(ev_task_id) != str(actual_task_id):
        return False, "TASK_ID_MISMATCH"

    ev_device_id = ev.get("device_id")
    actual_device_id = expected_device_id or task.get("resolved_device_id")
    if ev_device_id is not None and actual_device_id and str(ev_device_id) != str(actual_device_id):
        return False, "DEVICE_TARGET_MISMATCH"

    # Freshness check: evidence timestamp must not precede task creation timestamp
    ev_dt = _parse_dt(ev.get("verified_at"))
    task_dt = _parse_dt(task.get("created_at"))
    if ev_dt is not None and task_dt is not None and ev_dt < task_dt:
        return False, "STALE_EVIDENCE"

    return True, "VERIFIED_OK"
