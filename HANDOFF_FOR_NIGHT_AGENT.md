# HANDOFF_FOR_NIGHT_AGENT — RAJ Jarvis Stack

> **Read this file FIRST.** You are picking up the **RAJ Jarvis Stack** project on RAJ's **laptop** while the main **PC is powered off** overnight. In the morning, RAJ will return to the main PC agent (`git pull` / folder sync) and continue from what you build tonight.

---

## 1. Project Identity & Hardware Context

- **Owner / Project Name:** **RAJ** (`RAJ Jarvis Stack`) — *Note: Windows hostname on the main PC is `CHANDAN`, do NOT call the user or project Chandan.*
- **Main PC (Daytime — currently OFF):**
  - CPU: Intel Core i9-14900K
  - RAM: 31.77 GB (32 GB)
  - GPU: Intel(R) UHD Graphics only (**no dedicated NVIDIA/AMD GPU** → Cloud Vision/LLM APIs required)
  - OS: Windows 11 Pro
  - Project folder: `E:\raj verma\Raj Projects\Jarvis` (`E:` has 132.34 GB free)
  - Aadhaar UCL: **NOT** on this PC (do not add unnecessary warnings about it)
- **Laptop (Nighttime — your current session):**
  - Lightweight 8 GB RAM / GTX 1650 4 GB VRAM — **do NOT install heavy local models, Docker, or WSL2 stacks on the laptop.** Do vibe coding, config design, scripts, and docs only.

---

## 2. Final Locked Stack (Already Cloned on Main PC)

All 4 official upstream repos are already cloned inside `E:\raj verma\Raj Projects\Jarvis` on the main PC (excluded via `.gitignore`):

| Folder | Upstream Repo | Assigned Role |
| :--- | :--- | :--- |
| `hermes-agent/` | `NousResearch/hermes-agent` | **Brain:** Deep reasoning, SQLite/FTS5 persistent memory, self-learning `SKILL.md` skills, coding, MCP orchestration |
| `openclaw/` | `openclaw/openclaw` | **Gateway:** All chat channels (WhatsApp, Telegram, Discord, Slack), voice STT/TTS, cron schedules, `SOUL.md` rules |
| `NOCA/` | `NVIDIA/NOCA` | **Visual Hands:** Secure computer-use GUI automation (desktop/browser/terminal) inside OpenShell sandbox via Cloud Vision API |
| `NemoClaw/` | `NVIDIA/NemoClaw` | **Sandbox Wrapper:** OpenShell runtime wrapping OpenClaw & Hermes for credential/network isolation |

> **Security Note:** Do **NOT** use or reference `bytedance/UI-TARS-desktop`. It was archived on Nov 9, 2026 (now 404 on GitHub) following critical vulnerability **CVE-2026-81735 (CVSS 10.0)** in its bundled MCP servers. `NVIDIA/NOCA` is the official replacement.

---

## 3. Non-Negotiable Architecture Rules

1. **Single Chat Gateway:** OpenClaw owns all messaging channels (`1 Telegram Bot Token = 1 app`). Never put the same bot token in both OpenClaw and Hermes.
2. **Single Memory Source:** Hermes Agent owns persistent SQLite/FTS5 memory. Existing backup DBs (`chatgpt_history.db`, `jarvis_memory.db`, `agent_registry.db`) will be attached read-only on the main PC.
3. **Cloud Inference First:** Use OpenRouter / Groq / working Gemini keys (no heavy local GPU inference assumed).
4. **Safety Gates:** Any destructive delete, payment, or external message broadcast requires explicit manual user approval.
5. **No Secrets in Git:** Never write real API keys, bot tokens, or `.db` files into tracked files. Use `.env.example` placeholders only.
6. **Do Not Touch Cloned Upstream Folders:** Put all custom work inside `config/`, `skills/`, `scripts/`, or `docs/`.

---

## 4. Safe, High-Value Tasks for Tonight (Laptop Vibe Coding)

Wait for RAJ to tell you which of these he wants built tonight:
- `config/SOUL.md` — RAJ Jarvis personality, Hinglish/Hindi natural tone, strict safety/approval rules, response style
- `config/hermes_mcp.yaml.template` — Ready-to-use `mcp_servers:` config wiring OpenClaw MCP (`openclaw mcp serve`) to Hermes
- `config/noca_cloud_profile.yaml.template` — Cloud Vision/LLM endpoint config template for `NVIDIA/NOCA`
- `skills/` — Custom `SKILL.md` templates tailored to RAJ's daily workflows
- `scripts/setup_check.ps1` — Non-destructive Windows preflight script for 1 Jan (checks WSL2, systemd, Docker, Node, Python, Git, drive space)
- `docs/` — Dashboard UI / control panel prototypes or workflow diagrams

---

## 5. Before Ending Tonight's Session (Mandatory)

1. Update `SESSION_LOG.md` with:
   - What files you created/edited
   - Decisions made with RAJ
   - Any exact next step for the **Morning PC Agent**
2. Remind RAJ to run `git status`, commit, and `git push` (or copy the edited files to USB/Drive) so the morning PC session picks up cleanly.
