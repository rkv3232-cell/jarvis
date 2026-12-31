---
name: system-doctor
description: Read-only service health, hardware/storage diagnostics, config validation, and evidence-backed troubleshooting reports.
permission_level: L1
allowed_tools:
  - health.check
  - device.status
  - skill.list
requires_approval: false
privacy_class: local_system
executable: false
---

## Purpose
Inspect system prerequisites, config validity, skill metadata, adapter readiness, and disk/RAM health without modifying the machine.

## Activation Conditions
- Owner asks for a health check, preflight check, or diagnosis of a failing/slow component.

## Required Inputs
- Target device (`PC` or `LAPTOP`) and optional diagnostic scope.

## Allowed Tools
- `health.check`
- `device.status`
- `skill.list`

## Permission Level
- **L1** (strictly read-only diagnostics). Service restarts or installs require **L3**.

## Execution Procedure
1. Run `scripts/doctor.ps1` or `scripts/health_check.py`.
2. Inspect structured JSON output for failures, warnings, and missing keys (never print secret values).
3. Present concise prioritized findings and safe next steps.

## Failure Handling
- If a probe times out or permission is denied, report `BLOCKED` or `TIMEOUT` honestly.

## Verification Criteria
- Every reported status references real command output or structured JSON evidence.

## Example Commands
- "Jarvis ka full system doctor check chalao."

## Privacy Restrictions
- Do not scan Aadhaar UCL paths or echo `.env` credential values.
