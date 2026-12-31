# Next Engineering Phase (Phase 6 — Live RAJ PC Evaluation & Cutover)

## Completed in `v0.5.0` (Prompt 05)
- Fixed **Issue A** (real Telegram receiver lifecycle + stale heartbeat + poll age in `channels/telegram/status_store.py`).
- Fixed **Issue B** (managed single-owner `SchedulerWorker` + atomic `status='firing'` claim + `POST /api/reminders` + `GET /api/scheduler/status`).
- Built zero-dependency **MCP JSON-RPC 2.0 `stdio` server** (`mcp_server/server.py`, 16 narrow tools, verified via spawned child process).
- Built **Hermes**, **OpenClaw**, and **External CUA** (`OpenSky`, `Open Skydive`, `NOCA`, `NemoClaw`, `OpenShell`) boundaries with `DelegationContext` cycle/depth guard + `scripts/raj_pc_discover_agents.ps1`.
- Built real **Playwright Chromium** isolated browser adapter (`adapters/browser_playwright.py`) verified against `tests/fixtures/qa_site.html`.
- Extended **Native Windows Automation** with `get_foreground_window_info` and `run_qa_editor_marker_flow` (focus-change abort guard).
- Built safe **Research Backend** (`research/service.py`: RSS/Atom + explicit approved URLs, SSRF/redirect/XXE guards, dedup).

## Phase 6 Priorities (When RAJ PC Is Online)
1. **Run `scripts/raj_pc_discover_agents.ps1` on RAJ PC** to inspect cloned `hermes-agent/`, `openclaw/`, `NOCA/`, `NemoClaw/`.
2. **Real Physical Laptop ↔ RAJ PC E2E** over private Tailscale/LAN TLS tunnel (`WS /ws/node`).
3. **Live Hermes MCP Trial** connecting real `hermes-agent` on RAJ PC to `python -m mcp_server.server` (keep `TaskTruth` & `PolicyEngine` inside JARVIS).
4. **Authorized Free-Tier Cloud Provider Smoke Test** (Groq/OpenRouter/Gemini verified model IDs only; zero paid usage).
5. **Single Live Telegram Receiver Cutover** once webhook is verified empty and no duplicate bot runs.
6. **Optional Approved Web-Search Key** if broad keyword web search (beyond RSS/Atom & explicit URLs) is desired.
