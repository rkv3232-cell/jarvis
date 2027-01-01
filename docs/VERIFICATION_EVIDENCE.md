# JARVIS v0.7.2 — Trusted Verifier Registry & Evidence Binding

> Closes the `v0.7.1` gap where any nonempty `verified_by` string outside a small denylist could authorize `VERIFIED_COMPLETE`.

## Trusted Verifiers (`core/verification_policy.py`)
`validate_completion_evidence(task, ...)` enforces an **explicit allowlist (`TRUSTED_VERIFIERS`)**:
- `windows_uia_controller`
- `native_windows_verifier`
- `native_windows_file_verifier`
- `playwright_adapter`
- `remote_response_validator`
- `device_registry_verifier`
- `task_journal_verifier`
- `system_doctor_handler`
- `qa_diagnostic_runner`
- `coding_assistant_handler`

## Mandatory Authorization Gates for `VERIFIED_COMPLETE`
1. `task["state"] == "completed"` (any `cancelled`, `failed`, `blocked`, `expired`, `running`, `verifying`, `awaiting_approval`, or `unverified` state is rejected immediately).
2. `task["evidence"]` exists as a dict with **`passed is True`**.
3. `evidence["verified_by"]` matches an exact entry in `TRUSTED_VERIFIERS` (rejects `"llm"`, empty strings, and arbitrary helper strings like `"my_fake_helper"`).
4. **Task Binding:** If `evidence["task_id"]` is present, it must equal `task["task_id"]` (`TASK_ID_MISMATCH`).
5. **Device Binding:** If `evidence["device_id"]` is present, it must equal `task["resolved_device_id"]` (`DEVICE_TARGET_MISMATCH`).
6. **Freshness:** If both ISO timestamps are present, `evidence["verified_at"] >= task["created_at"]` (`STALE_EVIDENCE`).

## Runtime Wiring
- `core/conversation_engine.py` uses `validate_completion_evidence(task_dict)` before returning `semantic_state="VERIFIED_COMPLETE"`. Otherwise a completed task without valid evidence is downgraded to **`UNVERIFIED`**.
- Automated proof: `tests/test_phase6b6_hardening.py::test_trusted_verifier_registry_and_evidence_binding`.
