# Next Engineering Phase (`v0.7.2` — Live Cloud Smoke, Voice & RAJ PC Cutover)

## Completed in `v0.7.1` (Phase 06B-5)
- **Windows DPAPI Secret Vault + AI Provider Settings UI:** `providers/secret_store.py` (`win32crypt`), `ProviderSettingsSection.tsx`, 6 authenticated REST routes, zero plaintext keys on disk/UI/logs.
- **Truthful Semantic Status Model:** Eliminated false `VERIFIED OK` on ordinary chat & document replies (`RESPONSE_READY`, `DOCUMENT_ANSWER_READY`, `VERIFIED_COMPLETE` strictly verifier-only).
- **Explicit Source Provenance:** `LIVE CLOUD` vs `QA FIXTURE` vs `MOCKED` vs `LOCAL DETERMINISTIC` vs `DOCUMENT RETRIEVAL` + `AI Configuration Required` banner.
- **Truthful 12-Area Capability Dashboard** (`/api/capabilities/dashboard` + `MemorySkillsPanel.tsx`).
- **Companion Controls Functional Closure:** Mute/unmute, quick command → main chat, always-on-top, edge dock, click-through recovery, clean hide verified in real Electron `45.8.3`.
- **Verification:** **`72/72` pytest PASS**, **`18/18` `e2e_electron_runner.py` PASS**, **`13/13` `e2e_v070_3d_runner.py` PASS**, **`npm audit`: `0`**.

## Recommended Next Phase (`v0.7.2`)
1. Owner enters a valid free-tier API key (`Groq` / `Gemini AIza...` / `OpenRouter`) via **Settings → AI Providers (Secure Vault)** → `Discover Models` → `Test Gen` → bounded `LIVE_API` Hinglish/streaming verification!
2. Long soak test (`30×` renderer switches + `100` chat turns) to measure steady-state Chromium GC plateau.
3. Optional cloud STT/TTS push-to-talk feeding genuine `audioLevel` into the 3D robot mouth.
4. Portable `.exe` build on RAJ PC (`E:`), dual-machine `Laptop ↔ RAJ PC` live test, and single Telegram cutover.
