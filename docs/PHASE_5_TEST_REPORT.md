# JARVIS v0.5.0 — Phase 5 Test Report (Prompt 05)

- **Version:** `v0.5.0`
- **Host:** Windows Laptop (`Python 3.12.10`, `Node v26.5.0`, `C: ~8.74 GB free`, `D: ~37.65 GB free`, `7.87 GB RAM`)
- **Cloud-First Rule:** Zero local AI models installed or executed; zero paid API credits consumed.

## Test Summary (All 5 Suites)
| Suite | Count | Result | Evidence Level |
| :--- | :---: | :---: | :--- |
| `tests/test_foundation.py` | 16 | **16/16 PASS** | `ISOLATED_TEST` |
| `tests/test_phase2_core.py` | 11 | **11/11 PASS** | `ISOLATED_TEST` + `LIVE_E2E` |
| `tests/test_phase3_engine.py` | 8 | **8/8 PASS** | `ISOLATED_TEST` + `MOCKED` |
| `tests/test_phase4_connectivity.py` | 6 | **6/6 PASS** | `ISOLATED_TEST` + `LIVE_E2E` (3-process localhost WS) |
| `tests/test_phase5_integration.py` | 8 | **8/8 PASS** | `LIVE_E2E` + `ISOLATED_TEST` + `MOCKED` |
| **Total** | **49** | **49/49 PASS (0 FAIL, 0 SKIPPED)** | Mixed (explicitly labeled below) |

PowerShell AST validation: **`11 / 11` `.ps1` scripts `PARSE_ERRORS=0`**.

## Prompt 05 Verification Details
1. **Issue A — Telegram Status Store (`ISOLATED_TEST` + `MOCKED`):** `disabled`, `configured`, `starting`, `polling` (`polling_active=True`, `last_poll_age_sec=4.0`), `stale` (after timeout), `conflicted` (`409` mock HTTP) all PASS. Live Telegram polling: `NOT_RUN` (credentials absent; single-receiver safety).
2. **Issue B — Managed `SchedulerWorker` (`LIVE_E2E` local lifespan):** Reminder scheduled via `POST /api/reminders` fired automatically to test sink **without calling `run_due()`**, atomic `status='firing'` claim active, duplicate worker lock rejected (`SchedulerWorkerLockError`), cancel verified.
3. **MCP `stdio` Server (`LIVE_E2E` real spawned child process):** Spawned `python -m mcp_server.server` over real `stdin`/`stdout` pipes: `initialize`, `notifications/initialized`, `tools/list` (16 narrow tools, zero unsafe shell/FS/cred/approval tools), `jarvis_qa_file_create` → `jarvis_qa_file_verify` → `jarvis_task_status` (`completed`), invalid args (`-32602`), unsupported tool (`-32601`), clean EOF exit `0`. Note: external `mcp` PyPI SDK is not installed on Laptop.
4. **Hermes / OpenClaw / External CUA (`ISOLATED_TEST` contract):** `DelegationContext` blocks cycles (`DELEGATION_CYCLE_BLOCKED`) & depth overflow (`DELEGATION_DEPTH_EXCEEDED`); `OpenClaw` blocks claiming Telegram receiver when native receiver active; `ExternalCUAAdapter` blocks silent cloud screenshot uploads (`SILENT_CLOUD_SCREENSHOT_BLOCKED`). Live external agent execution: `BLOCKED` (CLIs not installed on Laptop).
5. **Playwright Browser (`LIVE_E2E` real cached `chromium-1148`):** Against local `127.0.0.1` `tests/fixtures/qa_site.html`: `file://` blocked, open/title, search input+button, delayed dynamic render (`250 ms`), tab switch, disabled button rejection, synthetic form save, scroll, structured extract, redirect+`go_back`, HTTP 500 error detection, inert prompt-injection flagged `untrusted_external=True`, clean isolated shutdown.
6. **Windows QA Editor (`LIVE_E2E` real interactive Tkinter child window):** `get_foreground_window_info()` ok; `simulate_focus_change=True` aborted cleanly (`FOCUS_CHANGED_HUMAN_TAKEOVER`); real marker `JARVIS_V05_MARKER_991` written, independently read back, and QA-only window closed.
7. **Research Backend (`ISOLATED_TEST` + local HTTP):** RSS 2.0 + Atom + HTML extraction + URL dedup (`4 → 3` items), DOCTYPE/ENTITY XML injection blocked, `file://`/loopback/private/metadata IP blocked, redirect-to-metadata IP blocked.
8. **Workflows A–G Matrix:**
   - **A** RAM report (`/api/commands`): **PASS** (`task.state == completed`)
   - **B** QA editor marker: **PASS**
   - **C** Synthetic document upload Q&A (`RVM-505`): **PASS**
   - **D** QA website search (Playwright Chromium): **PASS**
   - **E** Automatic reminder delivery (`SchedulerWorker`): **PASS**
   - **F** Approved source doc fetch (`/api/research/fetch`): **PASS**
   - **G** MCP tool → persistent `TaskJournal` correlation: **PASS**

## Warm Latency & Memory Benchmark (`n=30`, `SchedulerWorker` enabled)
| Endpoint / Metric | v0.4.0 Median | v0.5.0 Median | v0.5.0 P95 | v0.5.0 Max |
| :--- | :---: | :---: | :---: | :---: |
| `GET /health` | `2.16 ms` | **`1.56 ms`** | `1.93 ms` | `2.62 ms` |
| `POST /api/commands` | `6.84 ms` | **`6.05 ms`** | `8.39 ms` | `13.71 ms` |
| `POST /api/chat` | `7.60 ms` | **`6.42 ms`** | `7.43 ms` | `13.48 ms` |
| Process RSS RAM | `54.23 MB` | **`55.35 MB`** | — | — |

## Known Low-Severity Follow-Up & Unresolved Blockers
- **Low-severity cleanup note:** During benchmark `TemporaryDirectory.__exit__` on Windows, `conversations.db` hit `WinError 32` (thread-local SQLite handle opened on FastAPI worker thread still held at shutdown). Tracked for Phase 6 (`SQLiteConnectionPool` cross-thread handle registry).
- **External Blockers:** Physical RAJ PC offline; live Cloud AI calls blocked (no authorized free-tier Groq/OpenRouter/Gemini confirmation); live Telegram polling not run (no credentials); external CLIs (`hermes`, `openclaw`, `opensky`, `noca`, `nemoclaw`, `openshell`) and optional PyPI libs (`mcp`, `pywinauto`, `defusedxml`) not installed on Laptop.
