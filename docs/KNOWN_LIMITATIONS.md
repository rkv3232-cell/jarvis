# JARVIS v0.5.1 — Known Limitations & Honest Blockers

1. **External Agent Stacks Not Installed on Laptop:** `Hermes Agent`, `OpenClaw`, `OpenSky`, `Open Skydive`, `NVIDIA NOCA`, `NemoClaw`, and `OpenShell` have verified adapter boundaries + cycle guards only; none are installed or live-tested on this Laptop.
2. **Physical Dual-Machine Mesh Pending:** `WS /ws/node` `RemoteTransport` is verified via a real **3-process localhost** test; physical **Laptop ↔ RAJ PC** execution over Tailscale/private LAN awaits RAJ PC coming online.
3. **Live Cloud AI Calls Blocked:** `GROQ_API_KEY` and `OPENROUTER_API_KEY` are absent on Laptop; `GEMINI_API_KEY` free-tier model authorization is unconfirmed; zero paid API usage is permitted. Full `/api/chat` → HTTP provider path is verified via real local mock transports.
4. **Live Telegram Polling Not Run:** Bot token and owner chat ID are not configured in this shell; polling stays opt-in only to protect single-receiver ownership. All 15 slash commands are verified against a mock HTTP receiver.
5. **Document Reader Uses Deterministic Keyword Retrieval:** No local LLM, local OCR (scanned PDFs rejected), or local embedding models in v1.0 (`no_local_models=true`). Retrieval method is always labeled `deterministic_keyword_overlap`.
6. **Skill Scope Boundaries:** `research-brief` covers public RSS/Atom & approved URLs (no general keyword web search without `TAVILY_API_KEY`). `study-helper` covers 3 predefined topics without cloud AI. `raj-video-lab` is draft-only. `coding-assistant` is `git_status` read-only.
7. **Desktop App Missing `package.json` / Vite Shell:** Recovered React/Electron source exists in local backups (`docs/DESKTOP_RECOVERY_REPORT.md`) and still targets legacy `/api/omega/*` paths.
8. **External `mcp` PyPI SDK:** Not installed in the main system Python on Laptop (keeps `C:` clean at `~6.18 GB` free). Interoperability was independently verified using official `mcp 2.4.1` inside a separate isolated QA venv on `D:`.
9. **Voice Cloning & Private Camera:** Intentionally **ON HOLD** / **OFF** per safety rules.
10. **Windows Disk Constraint (Laptop):** `C:` has `~6.18 GB` free — avoid system-wide installs or Docker/WSL images on Laptop.
