# JARVIS v0.5.0 — Current Progress Checkpoint (Prompt 05 COMPLETE)

- **Version:** `v0.5.0`
- **Completed Prompt 05 Milestones:**
  - **Issue A (Telegram Status):** `channels/telegram/status_store.py` wired into `runner.py`, `adapter.py`, and `core/api.py` (real persisted lifecycle states, stale heartbeat detection, `last_poll_age_sec`).
  - **Issue B (Scheduler Worker):** `core/scheduler_worker.py` + atomic `status='firing'` claim in `core/scheduler.py` + FastAPI lifespan startup/shutdown + `GET /api/scheduler/status` & `POST /api/reminders`.
  - **MCP `stdio` Server:** `mcp_server/server.py` (16 narrow typed tools, zero shell/FS/cred/approval tools, real spawned child-process JSON-RPC 2.0 test).
  - **Agent & CUA Boundaries:** `core/delegation_guard.py`, `adapters/{hermes_adapter,openclaw_adapter,external_cua}.py`, `scripts/raj_pc_discover_agents.ps1`.
  - **Real Playwright Browser Automation:** `adapters/browser_playwright.py` + `tests/fixtures/qa_site.html` (pre-installed `chromium-1148`, isolated context, untrusted page flagging).
  - **Advanced Native Windows Automation:** `adapters/native_windows.py` (`get_foreground_window_info`, `run_qa_editor_marker_flow` with focus-change abort guard).
  - **Real Research Backend:** `research/service.py` (RSS/Atom + explicit approved URLs, DOCTYPE/ENTITY block, SSRF/redirect IP guard, dedup) wired into `research-brief` & `POST /api/research/fetch`.
  - **Workflows A–G & Regression:** Verified end-to-end (exact counts recorded in `docs/PHASE_5_TEST_REPORT.md`).
- **Remaining External Blockers (Honest):**
  - Physical RAJ PC offline (cross-machine E2E pending)
  - Live Cloud AI calls (`GROQ`/`OPENROUTER` keys absent; `GEMINI` authorized free-tier model unconfirmed; zero paid spend allowed)
  - Live Telegram polling (credentials absent; single-receiver opt-in only)
  - `Hermes`, `OpenClaw`, `OpenSky`, `NOCA`, `NemoClaw`, `OpenShell`, `mcp` PyPI SDK, `pywinauto`, `defusedxml` not installed on Laptop
