# JARVIS v0.5.1 — MCP Integration & Official SDK Interoperability (`mcp_server/server.py`)

## Overview
JARVIS Core exposes **16 narrow, typed MCP tools** over newline-delimited JSON-RPC 2.0 `stdio` (`python -m mcp_server.server`), protocol version **`2024-11-05`**.

## Official MCP Python SDK Interoperability (Verified!)
- **Client SDK tested:** Official **`mcp 2.4.1`** (`MIT` license, `ClientSession` + `stdio_client`) installed strictly inside an **isolated QA venv on `D:`** (`C:` untouched at `6.18 GB` free).
- **Server runtime:** Zero-dependency `mcp_server/server.py` (no `mcp` package required inside core runtime).
- **Verified live handshake & calls:**
  - `initialize` → `jarvis-core-mcp 0.5.1`, `protocolVersion=2024-11-05`
  - `list_tools()` → `16` typed tools
  - `call_tool("jarvis_health", {})` → `ok: true`, `is_error=False`
  - `call_tool("jarvis_qa_file_create", ...)` → `completed` + persistent `task_id`
  - `call_tool("jarvis_qa_file_verify", ...)` → `ok: true`
  - `call_tool("jarvis_task_status", {"task_id": ...})` → `state: "completed"`
  - `call_tool("jarvis_shell_exec", {})` → `MCPError 'UNSUPPORTED_TOOL:jarvis_shell_exec'`
  - Clean shutdown with zero `WinError 32` DB lock leaks.

## Tool Evidence Matrix (16 Narrow Tools)
| Tool | Permission | Task Journal Correlation | Verification Level | Forbidden Conditions |
| :--- | :---: | :---: | :--- | :--- |
| `jarvis_health` | L1 | Read-only | `LIVE_E2E` (SDK + stdio) | — |
| `jarvis_capabilities` | L1 | Read-only | `LIVE_E2E` (stdio) | — |
| `jarvis_device_status` | L1 | Read-only | `ISOLATED_TEST` | — |
| `jarvis_system_telemetry` | L1 | Read-only | `ISOLATED_TEST` | — |
| `jarvis_list_tasks` | L1 | Scoped read | `ISOLATED_TEST` | Cross-actor denied |
| `jarvis_task_status` | L1 | Scoped read | `LIVE_E2E` (SDK + stdio) | Empty/other-actor denied |
| `jarvis_cancel_task` | L2 | TaskJournal cancel | `ISOLATED_TEST` | Other-actor denied |
| `jarvis_memory_search` | L1 | Read-only (`?mode=ro` hist.) | `ISOLATED_TEST` | No write/dump |
| `jarvis_document_analyze` | L1 | Validator-guarded | `ISOLATED_TEST` | Max 5 MB, no traversal/macros |
| `jarvis_list_reminders` | L1 | Scoped read | `ISOLATED_TEST` | — |
| `jarvis_create_reminder` | L2 | Persisted + evidence | `ISOLATED_TEST` | No external send |
| `jarvis_open_approved_application` | L2 | Process/window evidence | `ISOLATED_TEST` | Only `calculator`/`notepad` |
| `jarvis_browser_open` | L1 | URL policy + DOM evidence | `ISOLATED_TEST` | Blocks `file:`/private/metadata IPs |
| `jarvis_browser_read` | L1 | `untrusted_external=True` | `ISOLATED_TEST` | Never obeys page instructions |
| `jarvis_qa_file_create` | L2 | SHA-256 + `task_id` | `LIVE_E2E` (SDK + stdio) | Strictly inside `qa_sandbox` |
| `jarvis_qa_file_verify` | L1 | SHA-256 readback | `LIVE_E2E` (SDK + stdio) | Strictly inside `qa_sandbox` |

**Explicitly NOT Exposed:** Shell execution, arbitrary filesystem access, credentials/tokens, raw SQLite queries, registry edits, or self-approval flags.
