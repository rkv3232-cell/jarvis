# Next Engineering Phase (Phase 3 — Live Channels, Cloud Router & Adapter Evaluation)

## Already Working Today (Prompt 02 Complete)
- Durable SQLite `TaskJournal` (15 states, schema v1, WAL, atomic claims, restart recovery, cross-process idempotency).
- Executable FastAPI Core (`core/api.py`) with fail-closed auth (`401` before `422`), `/health`, `/ready`, scoped `/ws/tasks`, `start_brain.ps1` / `stop_brain.ps1`.
- Persistent `DeviceRegistry` (`15s/45s` heartbeat, session checks, strict no-fallback targeting) + `devices/laptop_node.py`.
- Safe allowlisted `NativeWindowsAdapter` (real Calculator `process_window` verification, telemetry, sanitized windows, QA file SHA-256).
- Hinglish/Hindi/English deterministic `CommandOrchestrator`.
- `3/10` executable skills (`system-doctor`, `safe-pc-ops`, `quality-assurance`).
- Isolated `AppMemoryStore` + read-only historical `scripts/memory_search.py`.

## Next Steps (Phase 3)
1. **RAJ PC Verification:** Pull `main` on `E:\raj verma\Raj Projects\Jarvis`, run `doctor.ps1`, both pytest suites, and live `start_brain.ps1` + Calculator proof.
2. **Single Owner-Only Telegram Receiver:** Implement deterministic `/start`, `/help`, `/status`, `/tasks`, `/cancel` (`B05`) + TXT/MD/CSV document Q&A (`FR-07`) with owner allowlist fail-closed auth.
3. **Cloud Provider Execution Wire-Up:** Attach live HTTP clients inside `ModelRouter` for approved free-tier `Groq` / `OpenRouter` / valid `Gemini` keys (keeping paid disabled by default and zero local models).
4. **Remote Device Mesh Transport:** Authenticated WebSocket/private-network node link between Laptop and RAJ PC (Tailscale or private LAN) so Laptop HUD dispatches directly to PC.
5. **100-Point Adapter Evaluation:** Benchmark `Hermes Agent`, `OpenClaw`, `OpenSky`, and `NVIDIA NOCA` on isolated RAJ PC tests before binding any adapter.
6. **Bind Remaining Skills:** Gradually attach real handlers for `memory-recall`, `document-reader`, `daily-briefing`, `research-brief`, `coding-assistant`, `raj-video-lab`, and `study-helper`.
