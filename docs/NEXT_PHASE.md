# Next Engineering Phase (Phase 4 — Remote Mesh, Live Providers & Adapter Shootout)

## Completed in `v0.3.0` (Prompt 03)
- Strict local-vs-remote identity binding & `REMOTE_TRANSPORT_UNAVAILABLE` guard in `core/orchestrator.py`.
- Async cloud clients (`providers/`: Groq, OpenRouter, Gemini with `x-goog-api-key` header, circuit breaker, streaming, cancellation, usage tracker).
- Multilingual `ConversationEngine`, `IntentRouter` (13 categories), `ContextManager`, `ResponseFormatter`.
- Scoped persistent memory (`conversation_store`, `session_store`, `preference_store`, `project_memory`, `historical_search`, `retrieval`).
- Owner-only pluggable Telegram adapter (`channels/telegram/` — 15 commands, B05 fixed, TG-DOC-01 fixed, persistent offset dedup, polling OFF by default).
- Grounded document extraction & Q&A (`documents/` — TXT/MD/CSV/JSON + lazy PDF/DOCX/XLSX, zip-bomb/macro guards, injection detection).
- `5/10` runtime-bound skills (`system-doctor`, `safe-pc-ops`, `quality-assurance`, `memory-recall`, `document-reader`).
- New v0.3.0 API endpoints + `scripts/jarvis_chat.py` CLI client + `docs/ADAPTER_CONTRACTS.md`.
- **`35 / 35` automated tests passing.**

## Phase 4 Priorities
1. **Optimize `/api/chat` Latency:** Pool/reuse SQLite WAL connections inside `ConversationStore` / `SessionStore` (reduce `837.6 ms` turn latency back near `< 100 ms`).
2. **Encrypted Laptop ↔ RAJ PC Remote Transport:** Implement authenticated Tailscale/WebSocket `RemoteTransport` so online remote `PC` tasks execute genuinely on `RAJ PC` and verify `TaskResponseEnvelope`.
3. **Authorized Live Cloud Verification:** Confirm free-tier model IDs via `discover_models()` and run 1 bounded live chat smoke test per enabled provider.
4. **Live Owner-Only Telegram Polling:** Activate strictly after verifying zero competing receivers/webhooks on the bot token.
5. **100-Point Adapter Comparison on RAJ PC:** Benchmark `Hermes Agent`, `OpenClaw`, `OpenSky`, and `NVIDIA NOCA` using [ADAPTER_CONTRACTS.md](ADAPTER_CONTRACTS.md) and [REPOSITORY_EVALUATION.md](REPOSITORY_EVALUATION.md).
6. **Bind Remaining 5 Skills:** `research-brief`, `coding-assistant`, `daily-briefing`, `raj-video-lab`, `study-helper`.
