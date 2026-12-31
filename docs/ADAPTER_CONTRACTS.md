# Future Repository Adapter Contracts (Prompt 03 Part 10)

> None of these heavy external agent stacks are installed or activated on the Laptop yet.
> **Universal Invariant:** Every adapter plugs behind `adapters/base.py`, passes through `core/policy_engine.py`, logs to `core/task_journal.py`, and **cannot** self-certify `COMPLETED`.

## 1. Hermes Agent (`NousResearch/hermes-agent`)
- **Integration Method:** MCP client (`~/.hermes/config.yaml` → `mcp_servers`) or CLI subprocess bridge.
- **CLI / API / MCP:** CLI + MCP client + desktop GUI.
- **Auth Boundaries:** API keys live outside JARVIS Core audit logs; expose only narrow typed JARVIS MCP tools.
- **Dependencies / Runtime:** Python / Node (optional WSL2 for shell tasks).
- **Capability Overlap:** High overlap with `core/conversation_engine.py`, `memory/`, and `channels/telegram/`.
- **Duplicate Execution Risk:** High if Hermes Telegram gateway runs alongside `channels/telegram/adapter.py` → enforce single receiver rule.
- **Connects To:** `adapters/hermes_adapter.py` (future) → `core/orchestrator.py` (proposal only).

## 2. OpenClaw (`openclaw/openclaw`)
- **Integration Method:** Loopback gateway (`ws://127.0.0.1:18789`) + `openclaw mcp serve`.
- **CLI / API / MCP:** CLI + WebSocket gateway + MCP server/client.
- **Auth Boundaries:** Token auth (`OPENCLAW_GATEWAY_TOKEN`), loopback-only bind, owner allowlist.
- **Dependencies / Runtime:** Node.js / WSL / `openclaw-windows-node`.
- **Capability Overlap:** High overlap with `channels/telegram/` and cron scheduling.
- **Duplicate Execution Risk:** High if two polling receivers share one bot token → disable built-in Telegram adapter before switching.
- **Connects To:** `adapters/openclaw_adapter.py` (future) → `core/conversation_engine.py`.

## 3. OpenSky (`saadkamal/opensky`)
- **Integration Method:** Typed capability adapter over approved control actions only (never expose internal settings/auth IPC to LLM).
- **CLI / API / MCP:** Node IPC / helper actions (verify Node 24 vs v26.5 matrix on RAJ PC).
- **Auth Boundaries:** Strict foreground window re-check, held-key check, human takeover, emergency stop.
- **Dependencies / Runtime:** Node.js (`v24` pinned isolated).
- **Capability Overlap:** Overlaps `NVIDIA NOCA` and `adapters/native_windows.py`.
- **Duplicate Execution Risk:** Medium (must not dispatch desktop clicks concurrently with NOCA).
- **Connects To:** `adapters/opensky_adapter.py` (future) → `core/policy_engine.py` (L3 approval required).

## 4. Open Skydive (Community Fork — Unverified)
- **Integration Method:** Isolated QA desktop benchmark adapter only until exact fork & license are pinned.
- **CLI / API / MCP:** Fork-dependent (`UNKNOWN`).
- **Auth Boundaries:** Never connect directly to production user desktop before audit.
- **Dependencies / Runtime:** `UNKNOWN`.
- **Capability Overlap:** Overlaps OpenSky / NOCA.
- **Duplicate Execution Risk:** High without single GUI execution lock.
- **Connects To:** Future isolated evaluation harness.

## 5. NVIDIA NOCA (`NVIDIA/NOCA`, Apache-2.0)
- **Integration Method:** Three HTTPS controllers on isolated target (`8000` Computer, `8001` Browser CDP, `8002` Terminal) + BYOM Cloud Vision roles (`Planner`, `Executor`, `Assessor`).
- **CLI / API / MCP:** NOCA CLI + HTTPS target controllers.
- **Auth Boundaries:** Two-box security — model keys stay in OpenShell sandbox, outside target PC; `allow_self_certification=false` on JARVIS side.
- **Dependencies / Runtime:** WSL2 (systemd) + Docker + OpenShell (RAJ PC only, NOT Laptop).
- **Capability Overlap:** Overlaps OpenSky / Playwright for GUI/browser tasks.
- **Duplicate Execution Risk:** Medium (single active GUI controller lock).
- **Connects To:** `adapters/noca_adapter.py` (future) → `core/task_journal.py` verification gate.

## 6. NVIDIA NemoClaw (`NVIDIA/NemoClaw`, Apache-2.0)
- **Integration Method:** Sandbox wrapper around `OpenClaw` / `Hermes` inside OpenShell.
- **CLI / API / MCP:** CLI / container sandbox runtime.
- **Auth Boundaries:** Credential and network egress isolation.
- **Dependencies / Runtime:** WSL2 + Docker + OpenShell (RAJ PC only).
- **Capability Overlap:** Low (infrastructure wrapper).
- **Duplicate Execution Risk:** Low.
- **Connects To:** Deployment layer (`deploy/`) wrapping external agents during Phase 4 evaluation.
