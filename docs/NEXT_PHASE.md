# Next Engineering Phase (Phase 06B-3 — Live Cloud Smoke, Avatar Decision & RAJ PC Cutover)

## Completed in `v0.6.1` (Prompt 06B-2)
- Genuine incremental **SSE streaming** end-to-end (`ProviderRegistry.stream_with_route()` → `ConversationEngine.stream_message()` → FastAPI `/api/chat/stream` → Electron `main.cjs` `AbortController` → `ChatPanel` with `Stop Gen` & `TTFT` badge).
- Real-time **`WS /ws/tasks` push bridge** in `main.cjs` (RFC 6455, Bearer auth, bounded backoff, dedup, reconnect snapshot sync, polling fallback only when disconnected; fixed `did-finish-load` status sync!).
- Conversation upgrades: name save/recall (`TestUser`), honest PC offline check, previous task status, shorten follow-up.
- Safe **Win32 UIA QA Editor** wired into `TasksPanel` → `Orchestrator` → `PolicyEngine` → `TaskJournal` → `windows_uia_controller` (plus fixed `TasksPanel` `t.evidence` rendering!).
- **Original 3D avatar investigation:** `0` `.glb/.gltf` assets in backups (`docs/AVATAR_RECOVERY.md`).
- **Verification:** **`65/65` pytest PASS** + **`16/16` gap-closed real Electron `35.7.5` E2E PASS** (independent backend verification for Emergency Stop, Offline PC, Win32 UIA, full backend restart memory persistence, and zero synthetic secret leaks!).

## Recommended Phase 06B-3 Work
1. **Verified Free-Tier Cloud Provider Activation:** User configures a working free-tier key/model (`scripts/configure_provider.py`), then runs 1 bounded live SSE streaming smoke test (`LIVE_API`).
2. **Avatar Choice:** Keep the ultra-lightweight 2D Canvas J.A.R.V.I.S 08 Orb or optionally evaluate a licensed procedural/lightweight 3D avatar on RAJ PC.
3. **Portable Windows `.exe` Packaging** (`electron-builder`) on RAJ PC (`E:` `132+ GB` free).
4. **Live Dual-Machine `Laptop ↔ RAJ PC` E2E** + **Hermes MCP Trial** + **Single Live Telegram Cutover**.
