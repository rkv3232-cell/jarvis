# Next Engineering Phase (Phase 5 — Physical Dual-Machine E2E & Third-Party Shootout)

## Completed in `v0.4.0` (Prompt 04)
- `core/sqlite_pool.py` — **`15.2×`** faster `/api/commands` (`6.84 ms` median) & **`17.5×`** faster `/api/chat` (`7.60 ms` median).
- Real async Telegram Bot API client & lock-safe polling runner (`channels/telegram/{client,runner}.py`) + `start/stop/telegram_doctor.ps1`.
- `scripts/provider_doctor.py` + real local TCP HTTP tests for `Groq`, `OpenRouter`, `Gemini`.
- Real authenticated `RemoteTransport` WebSocket mesh (`devices/{pairing,connection_health,command_dispatcher,remote_transport,node_connection,node_runtime}.py`) + `start/stop/node_doctor.ps1` + passing **3-process localhost integration test**.
- All **7 document formats** verified (`TXT`, `MD`, `CSV`, `JSON`, embedded `PDF`, `DOCX`, `XLSX`) + `POST /api/documents/upload`.
- Persistent SQLite `ProactiveScheduler` (`core/scheduler.py`).
- All **`10 / 10` skills registered** (`9` `runtime_ready`, `1` honestly `blocked`: `research-brief`).
- `docs/THIRD_PARTY_INTEGRATION_BLUEPRINT.md` & `docs/REPOSITORY_COMPARISON_V04.md`.
- **`41 / 41` automated tests passing.**

## Phase 5 Priorities (When RAJ PC Is Online)
1. **Real Physical Laptop ↔ RAJ PC E2E:** Run `Core` on RAJ PC + `node_runtime.py` on Laptop over private Tailscale/LAN TLS tunnel and verify live Calculator + file digest across physical machines.
2. **Authorized Live Cloud Provider Smoke Test:** Set verified free-tier model IDs via `discover_models()` and run 1 bounded live request per enabled provider.
3. **Single Live Telegram Receiver Cutover:** Verify `getWebhookInfo` is empty and no competing bot process runs, then enable opt-in polling.
4. **Approved Research Backend:** Wire an approved free/configured search API to unblock `research-brief`.
5. **100-Point Adapter Evaluation on RAJ PC:** Compare `Hermes Agent`, `OpenClaw`, `OpenSky`, and `NVIDIA NOCA` using [REPOSITORY_COMPARISON_V04.md](REPOSITORY_COMPARISON_V04.md).
