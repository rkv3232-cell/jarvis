# JARVIS v0.5.0 — Advanced Native Windows Automation (`adapters/native_windows.py`)

## Overview
Extends the allowlisted native Windows adapter using installed `win32gui`, `win32process`, `psutil`, and stdlib `tkinter` (no `pywinauto` install required on Laptop).

## Capabilities (v0.5.0)
- Telemetry: `get_system_time`, `get_cpu_usage`, `get_ram_usage`, `get_disk_summary`, `get_battery_state`
- Sanitized window metadata: `list_running_windows`, `get_foreground_window_info` (**no private window titles logged**)
- Verified app launch: `launch_calculator`, `launch_qa_notepad` (checks real process + visible window, never closes pre-existing user apps)
- Isolated QA file sandbox: `write_qa_file`, `read_qa_file` (SHA-256 verification + traversal guard)
- **New in v0.5.0:** `run_qa_editor_marker_flow(marker, simulate_focus_change=False)`:
  - Launches a **dedicated isolated Tkinter QA editor window** (unique PID & title).
  - Never types into pre-existing user apps, browsers, chats, or terminals.
  - Enforces a **focus-change / human-takeover abort guard** (`FOCUS_CHANGED_HUMAN_TAKEOVER`).
  - Independently reads back rendered widget text, verifies title/PID/marker match, and closes **only** the QA-owned window.

## Explicit Non-Goals (Unchanged)
No shell execution, no volume/wallpaper/registry writes, no interaction with Aadhaar UCL resources.
