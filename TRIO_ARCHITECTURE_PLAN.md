# RAJ Jarvis Stack — Architecture & Setup Plan

> **Owner / Name:** RAJ  
> **Host PC:** Intel Core i9-14900K | 31.77 GB RAM | Intel UHD Graphics (No Dedicated GPU) | Windows 11 Pro  
> **Workspace:** `E:\raj verma\Raj Projects\Jarvis` (`E:` Free: 132.34 GB)  
> **Target Date:** 1 Jan 2027

---

## 1. Cloned Repositories (`E:\raj verma\Raj Projects\Jarvis`)

| Folder | Upstream Repo | Role | Status |
| :--- | :--- | :--- | :--- |
| `hermes-agent/` | `NousResearch/hermes-agent` | Main Brain, SQLite/FTS5 Memory, `SKILL.md` Self-Learning, MCP Tools | Cloned |
| `openclaw/` | `openclaw/openclaw` | Omnichannel Gateway (WhatsApp, Telegram, Discord, Slack, Voice, Cron, `SOUL.md`) | Cloned |
| `NOCA/` | `NVIDIA/NOCA` | Secure Visual GUI Hands (desktop/browser/terminal via OpenShell sandbox) | Cloned |
| `NemoClaw/` | `NVIDIA/NemoClaw` | Security Sandbox Wrapper (OpenShell runtime for OpenClaw & Hermes) | Cloned |

> **Security Note:** `bytedance/UI-TARS-desktop` was intentionally skipped — archived Nov 9, 2026 (now 404 on GitHub) following critical vulnerability CVE-2026-81735 (CVSS 10.0) in its bundled MCP servers. `NVIDIA/NOCA` replaces it cleanly with credential isolation and deterministic screenshot state checks.

---

## 2. Conflict-Free Role Split

1. **OpenClaw** owns all chat channels (WhatsApp, Telegram, Discord, Slack), voice STT/TTS, cron schedules, and `SOUL.md` rules. *(Single Telegram bot token rule.)*
2. **Hermes Agent** owns persistent SQLite/FTS5 memory, self-learning `SKILL.md` skills, deep reasoning, coding, and MCP orchestration.
3. **NVIDIA NOCA** executes visual desktop/browser/terminal GUI actions on-demand via Cloud Vision/LLM API (no dedicated GPU required).
4. **NVIDIA NemoClaw** wraps agent execution inside **OpenShell** sandboxes (WSL2 + Docker) so API keys and host credentials stay isolated.

---

## 3. Clean Step-by-Step Setup Order (1 Jan)

### Prerequisite (Windows)
- Enable **WSL2** with `systemd` enabled + **Docker Engine** accessible inside WSL2 (needed for `NOCA` / `NemoClaw` OpenShell sandboxes).

### Step 1 — Hermes Agent (Brain)
```powershell
iex (irm https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.ps1)
hermes setup
hermes desktop
```

### Step 2 — OpenClaw (Omnichannel Gateway)
```powershell
iwr -useb https://openclaw.ai/install.ps1 | iex
# Local gateway default: ws://localhost:18789
# MCP bridge: openclaw mcp serve
```

### Step 3 — NVIDIA NemoClaw + NOCA (Secure Sandbox & GUI Hands)
- Configure OpenShell runtime in WSL2 + Docker using `NemoClaw/` and `NOCA/` docs.
- Wire **Cloud Vision/LLM API** (OpenRouter / Groq / working Gemini keys) since this PC has Intel UHD Graphics (no dedicated NVIDIA/AMD GPU).

### Step 4 — Bridge & Smoke Test
1. Wire OpenClaw MCP <-> Hermes `config.yaml` (`mcp_servers`).
2. Attach old backup DBs (`chatgpt_history.db`, `jarvis_memory.db`, `agent_registry.db`) read-only to Hermes.
3. Smoke test: Chat -> OpenClaw -> Hermes memory -> reply, plus one sandboxed `NOCA` browser/desktop task.
