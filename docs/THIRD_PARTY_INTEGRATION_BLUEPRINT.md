# Third-Party Integration Blueprint (`v0.4.0`)

> Evidence-grounded review of the 10 candidate repositories using official upstream docs/code metadata verified in this session (no heavy clones, Docker, WSL, or local models installed on Laptop). Unknown measurements are marked **`UNKNOWN`**.

## Direct Architectural Answers

### 1. Can Hermes Agent operate as an optional reasoning engine without replacing JARVIS Core?
- **Answer: YES (via MCP / CLI adapter).** Hermes supports `mcp_servers` client config (`~/.hermes/config.yaml`) and exposes a CLI, under **MIT** license. JARVIS Core keeps ownership of `PolicyEngine`, `TaskJournal`, and `VerificationEvidence`; Hermes only proposes plans/tools behind `adapters/hermes_adapter.py`.
- **Constraint:** Disable Hermes' built-in Telegram gateway and duplicate memory store when wired behind JARVIS Core.

### 2. Can OpenClaw act only as a messaging gateway?
- **Answer: YES (via loopback gateway + `openclaw mcp serve`).** OpenClaw runs locally at `ws://127.0.0.1:18789` with token auth (`MIT` license). It can own channel transport (Telegram / future WhatsApp) while forwarding authorized commands into JARVIS Core.
- **Constraint:** **Never** run `channels/telegram/runner.py` and OpenClaw on the same `TELEGRAM_BOT_TOKEN` simultaneously.

### 3. Can NVIDIA NOCA operate against an isolated Windows target using an approved cloud provider?
- **Answer: YES by design (`Apache-2.0`).** NOCA uses a two-box architecture: `noca-agent` runs in OpenShell (WSL2 + Docker), while 3 HTTPS target controllers (`8000` Computer/Windows UIA, `8001` Browser CDP, `8002` Terminal) run on the target machine with **BYOM Cloud Vision/LLM** roles (`Planner`, `Executor`, `Assessor`).
- **Constraint:** Requires WSL2/Docker on **RAJ PC** (not Laptop). Runtime RAM/latency currently **`UNKNOWN`**. JARVIS Core still enforces `allow_self_certification=false`.

### 4. Can OpenSky safely expose selected capabilities without exposing internal credential/settings IPC?
- **Answer: YES with a narrow wrapper (`MIT`).** Only approved desktop-control actions should be exposed through a typed JARVIS adapter; internal settings/login/approval IPC must remain private.
- **Constraint:** Pin Node `24` isolated on RAJ PC vs system Node `v26.5` until compatibility matrix passes.

### 5. Can Open Skydive provide useful capabilities beyond OpenSky?
- **Answer: `UNKNOWN` (unverified community forks).** Multiple community forks exist (`MIT` / `Apache-2.0`); no single canonical verified upstream was confirmed beyond OpenSky + NOCA. Keep **DEFERRED** until exact fork/license/security audit is complete.

### 6. Which functionality should remain native in JARVIS Core?
- **Always Native (Non-Negotiable):**
  - `core/policy_engine.py` (L1–L4 safety gates, Aadhaar UCL block, secret redaction)
  - `core/task_journal.py` & `core/task_recovery.py` (durable SQLite journal, idempotency, verifier-only `COMPLETED`)
  - `devices/*` (enrollment, session binding, `RemoteTransport`, strict no-fallback targeting)
  - `core/scheduler.py` (single scheduler owner)
  - `adapters/native_windows.py` (fast deterministic telemetry, allowlisted app launch + `process_window` proof)
  - `memory/*` (actor-scoped SQLite memory + read-only historical search)
  - `documents/*` (local validation, zip-bomb/macro guards, grounded Q&A)

## Proposed Adapter Rollout
1. **Now (Native):** `Pywinauto` (when installed), `MCP Python SDK`, `Microsoft Playwright` (QA profile), `documents/*`, `core/scheduler.py`.
2. **Phase 5 (RAJ PC Head-to-Head):** Evaluate `Hermes Agent` (reasoning adapter), `OpenClaw` (messaging gateway), `OpenSky` vs `NVIDIA NOCA` (isolated GUI target).
3. **Keep Rejected:** `bytedance/UI-TARS-desktop` (archived Nov 9, 2026; unpatched CVE-2026-81735).
