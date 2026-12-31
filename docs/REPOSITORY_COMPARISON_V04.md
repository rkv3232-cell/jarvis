# Repository Comparison Matrix (`v0.4.0`)

> Untested runtime metrics (dependency size, RAM, latency) are explicitly marked **`UNKNOWN`**.

| Repository | Integration Method | Key Module / API / CLI | Windows Support | Runtime | Cloud-Only Feasibility | Hardware / Size | Auth Boundary | Overlap | Memory Owner | Telegram Owner | Desktop Owner | License |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **NousResearch/hermes-agent** | MCP client / CLI | `~/.hermes/config.yaml` (`mcp_servers`), `hermes` CLI | Native app + optional WSL2 | Python / Node | Yes | UNKNOWN | Narrow MCP tools; isolate creds | High (brain/memory/skills) | Disable if Core owns | Disable if Core/OpenClaw owns | Optional | MIT (excl. Nous OAuth creds) |
| **openclaw/openclaw** | WS Gateway + MCP | `ws://127.0.0.1:18789`, `openclaw mcp serve` | Node CLI / WSL / Windows node | Node.js | Yes | UNKNOWN | Loopback + `OPENCLAW_GATEWAY_TOKEN` | High (channels/cron) | Disable if Core owns | Optional single owner | Optional | MIT |
| **NVIDIA/NOCA** | Two-box HTTPS controllers | Ports `8000`/`8001`/`8002`, `noca-agent` | Target UIA native; sandbox WSL2/Docker | Python + OpenShell | Yes (BYOM) | Heavy (WSL2/Docker; exact RAM UNKNOWN) | API keys isolated in OpenShell | Medium (GUI/browser) | No | No | Isolated target | Apache-2.0 |
| **NVIDIA/NemoClaw** | Sandbox wrapper | OpenShell runtime wrapper | WSL2 / Docker | Docker/OpenShell | N/A | Heavy (RAM UNKNOWN) | Network/cred egress isolation | Low (infra) | No | No | No | Apache-2.0 |
| **ai-openshell/openshell** | Sandbox runtime | OpenShell CLI/container | WSL2 / Linux | Docker/Linux | N/A | Heavy (RAM UNKNOWN) | Container isolation | Low (infra) | No | No | No | Apache-2.0 |
| **saadkamal/opensky** | Narrow typed IPC adapter | Node IPC helpers | Windows (pin Node 24 test) | Node.js | Yes | UNKNOWN | Hide internal settings/auth IPC | Medium (GUI) | No | No | Optional | MIT |
| **Open Skydive (forks)** | Deferred benchmark | Fork-dependent | Unverified | UNKNOWN | Varies | UNKNOWN | Audit required | Medium (GUI) | No | No | Deferred | MIT/Apache (fork-dependent) |
| **microsoft/playwright-python** | Python API / MCP | `playwright.sync_api` / `async_api` | Native Windows | Python + Chromium | N/A | Medium (~300+ MB browser) | Dedicated QA profile | Low | No | No | Browser only | Apache-2.0 |
| **pywinauto/pywinauto** | Python API | Win32 / UIA wrappers | Native Windows only | Python | N/A | Low (not installed on Laptop; `pywin32` active) | Allowlisted windows | Low | No | No | Native UIA | BSD-3-Clause |
| **modelcontextprotocol/python-sdk** | stdio / Python SDK | `mcp` server/client | Native Windows | Python | N/A | Low | Policy gate before tool call | Low | No | No | No | MIT |
