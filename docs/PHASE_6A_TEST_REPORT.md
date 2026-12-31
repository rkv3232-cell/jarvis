# JARVIS v0.5.1 — Phase 6A Production Hardening Test Report

- **Version:** `v0.5.1`
- **Previous Verified Baseline:** `9926a71d7edcc603337401b6bc4fbc22ab758af9` (`dc6ff7e` + SonarCloud fixes)
- **Host:** Windows Laptop (`Windows 11 Home 10.0.28120`, `i5-10300H`, `7.87 GB RAM`, `GTX 1650`, `C: 6.18 GB free`, `D: 38.10 GB free`, `Python 3.12.10`, `Node v26.5.0`)
- **Cloud-First Rule:** Zero local AI models installed/run; zero paid API calls made.

## Test Summary (All 6 Suites)
| Suite | Count | Result | Evidence Label |
| :--- | :---: | :---: | :--- |
| `tests/test_foundation.py` | 16 | **16/16 PASS** | `ISOLATED_TEST` |
| `tests/test_phase2_core.py` | 11 | **11/11 PASS** | `ISOLATED_TEST` + `LIVE_E2E` |
| `tests/test_phase3_engine.py` | 8 | **8/8 PASS** | `ISOLATED_TEST` + `MOCKED` |
| `tests/test_phase4_connectivity.py` | 6 | **6/6 PASS** | `ISOLATED_TEST` + `LIVE_E2E` (3-process WS) |
| `tests/test_phase5_integration.py` | 8 | **8/8 PASS** | `LIVE_E2E` + `ISOLATED_TEST` + `MOCKED` |
| `tests/test_phase6a_hardening.py` | 8 | **8/8 PASS** | `LIVE_E2E` + `ISOLATED_TEST` + `MOCKED` |
| **Total** | **57** | **57/57 PASS (0 FAIL, 0 SKIPPED, 1 pytest-asyncio warning)** | Mixed (labeled below) |

PowerShell AST validation: **`13 / 13` `.ps1` scripts `PARSE_ERRORS=0`**.

## Hardening Verification Results
1. **SQLite Pool Cross-Thread Leak (`ISOLATED_TEST` — PASS):**
   - Original repro before fix: `still open after close_all: 1` + `WinError 32`.
   - After `core/sqlite_pool.py` rewrite: `closed_n=1`, `active=0`, `is_closed=True`; old worker handle raises `ProgrammingError: Cannot operate on a closed database.`; post-close `pool.get()` raises `RuntimeError`; explicit `reopen()` restores fresh connections; **zero `WinError 32`** across tests & benchmark.
2. **Real External Windows UI Automation (`LIVE_E2E` — PASS):**
   - `adapters/windows_uia.py` launched an **empty** external native Win32 `Edit` child process (`target_self_writes=False`, `initial_empty=True`).
   - Controlled via real COM **`IUIAutomation` `ValuePattern`** (`comtypes`), cross-verified with `WM_GETTEXT`, closed **only** the JARVIS-owned target HWND (`qa_window_closed=True`).
   - Cancel and simulated focus-change takeover guards abort immediately (`CANCELLED`, `FOCUS_CHANGED_HUMAN_TAKEOVER`).
   - Old Tkinter fixture test in `native_windows.py` explicitly relabeled `fixture_self_test=True`.
3. **Official MCP Python SDK Interoperability (`LIVE_E2E` — PASS):**
   - Official `mcp 2.4.1` (`MIT`) installed in **isolated QA venv on `D:`** (`C:` untouched).
   - Handshake (`jarvis-core-mcp 0.5.1`, `protocolVersion=2024-11-05`), `list_tools()` (`16`), `jarvis_health`, `jarvis_qa_file_create` → `jarvis_qa_file_verify` → `jarvis_task_status` (`completed`), unsupported tool (`MCPError 'UNSUPPORTED_TOOL:jarvis_shell_exec'`), clean shutdown.
4. **Honest Capability Audit (`ISOLATED_TEST` — PASS):** `GET /api/skills` exposes `total=10`, `handler_registered_count=10`, `local_ready_count=10`, **`full_capability_ready_count=7`** (see `docs/CAPABILITY_MATRIX.md`).
5. **Document Intelligence (`ISOLATED_TEST` — PASS):** Fixed ISO-date `_ARITH_RE` false-positive (`2026-12-31` no longer evaluates to `2014`), added heading/paragraph grouping, DOCX tables, XLSX row refs (`sheet-Bookings:row-2`), conflicting-date detection (`conflict_detected=True`), Hindi retrieval, honest `found=False`, multi-doc isolation, injection flag, explicit `retrieval_method="deterministic_keyword_overlap"`.
6. **Historical Memory Compatibility (`ISOLATED_TEST` + RO schema check — PASS):** All 5 backup DBs verified `?mode=ro` (`chatgpt_history.db`, `jarvis_memory.db`, `agent_registry.db`, `instant_search.db`, `second_brain.db`) — all 5 FTS5 tables present, **`RO_WRITE_BLOCKED: True`**, zero personal data read. Synthetic redaction & missing-DB tests PASS.
7. **Cloud Provider Full Request Path (`MOCKED` — PASS):** Fixed missing `cloud_route` in `core/api.py` `/api/chat` and `/api/chat/stream`; verified multi-turn history forwarding and `provenance="model_generated"` via mock HTTP transports. Live cloud API: `BLOCKED` (keys/authorized free-tier model confirmation pending).
8. **Telegram Full 15-Command Receiver Lifecycle (`MOCKED` — PASS):** All 15 commands + `/help@JarvisTestBot` + unknown command + duplicate update dedup + unauthorized sender block + `/stop` emergency cancel + `v0.5.1` version string + honest `/skills` summary PASS. Live polling: `NOT_RUN`.
9. **Desktop Recovery & RAJ PC Preflight (`STATIC_ONLY` / `LIVE_E2E` local — PASS):** Full React/Electron snapshots located in `D:\Agent anti\build\backups\` (`docs/DESKTOP_RECOVERY_REPORT.md`). `scripts/raj_pc_setup_launcher.ps1 -DryRun` ran cleanly and wrote report outside Git tracking.

## Warm Performance Benchmark (`n=30`, `SchedulerWorker` ON)
| Metric | v0.5.0 | v0.5.1 | P95 | Max |
| :--- | :---: | :---: | :---: | :---: |
| Startup (create + lifespan) | — | **`288.61 ms`** | — | — |
| Shutdown (worker + all pools) | — | **`31.12 ms`** | — | — |
| `GET /health` median | `1.56 ms` | **`2.21 ms`** | `3.19 ms` | `8.81 ms` |
| `POST /api/commands` median | `6.05 ms` | **`7.82 ms`** | `11.68 ms` | `12.96 ms` |
| `POST /api/chat` median | `6.42 ms` | **`8.33 ms`** | `11.07 ms` | `16.17 ms` |
| Process RSS RAM | `55.35 MB` | **`55.66 MB`** | — | — |
| Windows `TemporaryDirectory` cleanup | `WinError 32` | **PASS (0 leaks)** | — | — |
