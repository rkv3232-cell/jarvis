# JARVIS v1.0.0-rc3 — Independent Action Verification

## What Does **NOT** Count as Completion Proof
- HTTP `200` status code
- Model-generated text saying "Done" / "Saved" / "Opened"
- Process launcher return code or PID alone
- Button click without post-action state check
- Existence of a screenshot file without target binding

## Required Task-Specific Evidence (`ActionEvidenceRecord`)
Every workflow binds evidence to `task_id`, `device_id`, `target_window`, `attempt`, `timestamp`, `evidence_type`, `verified_by`, and `passed`:
- **Workflow A (QA Editor):** Owning PID + unique HWND + exact Win32 control readback + scoped file existence + exact substring match + SHA-256 hash.
- **Workflow B (Calculator):** Honest pre-existing instance check + exact arithmetic check (`458 × 24 = 10992`); explicitly records `gui_keystrokes_sent: false` instead of faking UWP UIA proof.
- **Workflow C (Browser QA):** Isolated Playwright DOM readback covering heading, table rows, form output, delayed dynamic element, and modal dialog (`untrusted_external: true`).
- **Workflow D (Screen Vision):** Earliest metadata privacy block (`Aadhaar UCL` blocked) + target-bound before/after PNG hashes + pixel-diff percentage + cloud vision block check + RAM discard confirmation.
- **Workflow E (Offline PC):** DeviceRegistry offline check + zero local fallback confirmation (`waiting_for_device` / `blocked`) + post-cancel state confirmation (`cancelled`).
