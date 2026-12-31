# JARVIS v0.5.0 — MCP Integration (`mcp_server/server.py`)

## Overview
JARVIS Core exposes a **narrow, typed MCP JSON-RPC 2.0 `stdio` server** (`python -m mcp_server.server`) over newline-delimited `stdin`/`stdout` pipes.

> **Honest Transport Disclosure:** The external `mcp` PyPI SDK package is **not installed** on this Laptop (`C:` drive space constrained to `~8.74 GB` free; zero heavy/system-wide installs). `mcp_server/server.py` implements the official MCP JSON-RPC 2.0 `stdio` framing (`initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`, protocol version `2024-11-05`) with zero extra dependencies and is verified via a real spawned child-process client integration test.

## Launch Command
```powershell
python -m mcp_server.server --repo-root "D:\Agent anti\jarvis" --data-dir "<runtime-data-dir>"
```

## Exposed Tools (16 Narrow Typed Tools)
- **Read-Only / Diagnostics:** `jarvis_health`, `jarvis_capabilities`, `jarvis_device_status`, `jarvis_system_telemetry`, `jarvis_list_tasks`, `jarvis_task_status`, `jarvis_memory_search`, `jarvis_list_reminders`
- **Scoped Task Operations (Policy + TaskJournal + Verifier):** `jarvis_cancel_task`, `jarvis_document_analyze`, `jarvis_create_reminder`, `jarvis_open_approved_application` (`calculator` / `notepad`), `jarvis_browser_open`, `jarvis_browser_read`, `jarvis_qa_file_create`, `jarvis_qa_file_verify`

## Explicitly Forbidden (NOT Exposed)
- Arbitrary shell / PowerShell execution
- Arbitrary filesystem access outside `qa_sandbox`
- Credential / `.env` / secret reading
- Raw SQLite query execution or registry editing
- Self-approval / internal `COMPLETED` override flags

## Security & Correlation
- Every state-changing/action tool registers a persistent task in `TaskJournal`, evaluates `PolicyEngine` (`L1–L4`), and requires independent `VerificationEvidence` before reaching `completed`.
- External clients (e.g., Hermes Agent) cannot bypass `PolicyEngine` or mark tasks `completed`.
- Verified over real child-process pipes (`tests/test_phase5_integration.py::test_real_mcp_stdio_child_process_protocol`).
