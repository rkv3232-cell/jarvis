---
name: safe-pc-ops
description: Verified app launches and safe Windows operations with explicit device targeting and independent window/process proof.
permission_level: L2
allowed_tools:
  - device.status
  - app.launch
  - task.cancel
requires_approval: false
privacy_class: local_system
executable: false
---

## Purpose
Execute allowlisted Windows operations (such as launching Calculator or checking device status) strictly on the intended host with independent verification.

## Activation Conditions
- Owner asks to check PC/Laptop status or launch an allowlisted desktop application.

## Required Inputs
- Action name, target device (`PC`, `LAPTOP`, or `AUTO`), and exact app alias.

## Allowed Tools
- `device.status`
- `app.launch`
- `task.cancel`

## Permission Level
- **L1** for status checks; **L2** for safe app launch; **L3** for setting changes, installs, or GUI automation.

## Execution Procedure
1. Resolve exact target device identity. If offline, stop and report (no silent cross-device fallback).
2. Check if the app window is already open; report honestly if already running.
3. Invoke allowlisted native launcher (never treat wrapper PID as proof).
4. Verify matching process and visible window on the same target host.

## Failure Handling
- Timeout or unverified window -> report `unverified` ("request bheji, window verify nahi hui"); do not blind-retry.

## Verification Criteria
- Independent `process_window` evidence matches target device and session ID.

## Example Commands
- "RAJ PC par Calculator kholo."
- "Laptop ka status dikhao."

## Privacy Restrictions
- Never touch Aadhaar UCL paths/services/registry entries or locked private folders.
