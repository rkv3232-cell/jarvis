# JARVIS v0.5.0 — Repository Status Matrix & Gateway Comparison

## Per-Repository Honest Status Matrix
| Repository / Tool | License | Docs Reviewed | Source Inspected | Cloned | Installed (Laptop) | Adapter Implemented | Protocol Tested | Live Tested (Laptop) | Blocked / Notes |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| `NousResearch/hermes-agent` | MIT | Yes | Metadata/Schema | No | No | Yes (`adapters/hermes_adapter.py`) | Yes (contract + delegation guard) | No | CLI not installed on Laptop; RAJ PC eval pending |
| `openclaw/openclaw` | MIT | Yes | Metadata/Schema | No | No | Yes (`adapters/openclaw_adapter.py`) | Yes (contract + single-receiver guard) | No | CLI not installed on Laptop; high autonomy guard required |
| `saadkamal/opensky` | MIT | Yes | Prior audit | No (deleted) | No | Yes (`adapters/external_cua.py`) | Yes (boundary + screenshot block) | No | Deferred to RAJ PC visual GUI fallback |
| `Open Skydive` (forks) | MIT/Apache-2.0 | Yes | No canonical pin | No | No | Yes (`adapters/external_cua.py`) | Yes (boundary) | No | Exact upstream provenance unverified — do not auto-install |
| `NVIDIA/NOCA` | Apache-2.0 | Yes | Metadata | No | No | Yes (`adapters/external_cua.py`) | Yes (boundary) | No | RAJ PC prep only |
| `NVIDIA/NemoClaw` | Apache-2.0 | Yes | Metadata | No | No | Yes (`adapters/external_cua.py`) | Yes (boundary) | No | Heavy runtime / WSL2; off Laptop |
| `NVIDIA/OpenShell` | Apache-2.0 | Yes | Metadata | No | No | Yes (`adapters/external_cua.py`) | Yes (boundary) | No | Heavy sandbox runtime; off Laptop |
| `microsoft/playwright-python` | Apache-2.0 | Yes | API verified | N/A | Yes (`chromium-1148` cached) | Yes (`adapters/browser_playwright.py`) | Yes | **Yes (`LIVE_E2E` local QA site)** | Real Chromium verified cleanly |
| `bytedance/UI-TARS-desktop` | Rejected | Yes | Archived/404 | No | No | **No** | No | No | Permanently REJECTED (`CVE-2026-81735` / 404) |
| `mcp` PyPI SDK | MIT | Yes | Protocol spec | N/A | No (`mcp: False`) | Zero-dep `mcp_server/server.py` | **Yes (real spawned `stdio` pipes)** | Local `stdio` E2E | External PyPI SDK absent; stdlib JSON-RPC 2.0 used |

## Messaging Gateway Comparison (A vs B vs C)
- **Option A — Native JARVIS Telegram Adapter (`channels/telegram/`):** Best current choice. Direct `TaskJournal`/`PolicyEngine`/`DeviceRegistry` binding, live SQLite status store (`disabled`/`configured`/`starting`/`connected`/`polling`/`disconnected`/`conflicted`/`failed`/`stale`), lightest RAM, zero extra daemon. Telegram-only.
- **Option B — Hermes Gateway:** Strong pairing for MCP & self-improving skill loops, but not installed on Laptop; keep adapter boundary ready for RAJ PC evaluation.
- **Option C — OpenClaw Gateway:** Broadest omnichannel support (WhatsApp/Discord/etc.), but high autonomy surface requires strict policy wrapper & single-receiver lock before replacing Option A.

**Decision:** Keep **Option A** as the single active Telegram design until RAJ PC benchmarks justify switching.
