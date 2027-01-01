# JARVIS v0.8.0 — Truthful Capability Matrix (12 Areas + 10 Skills)

> Exposed live via `GET /api/capabilities/dashboard` and rendered inside the **Skills / Truthful Capabilities** tab.

| # | Area | Status | Evidence Level | Notes |
| :---: | :--- | :---: | :---: | :--- |
| 1 | Cloud AI Providers | **Live verified** *(OpenRouter)* | **`LIVE_API`** | `openrouter_cloud` / `liquid/lfm-3-1.7b:free` (`verified_free`, `dpapi_vault`, `test-gen 760.54 ms`, live Hinglish stream `1737 ms`). Groq & Gemini unconfigured/invalid. |
| 2 | Conversational Engine | **Locally tested + Live Cloud** | `LIVE_E2E` | SOUL + Hinglish cloud stream + deterministic local routing + session isolation |
| 3 | Scoped SQLite Memory | **Locally tested** | `LIVE_E2E` | FTS5 + Preferences + Project memory surviving restarts & isolated per actor |
| 4 | Document Q&A (7 formats) | **Locally tested** | `LIVE_E2E` | TXT/MD/CSV/JSON/PDF/DOCX/XLSX embedded text (no OCR) |
| 5 | Safe Windows Desktop Control | **Live verified** | `LIVE_E2E` | Verified Calc/Notepad + real external Win32 UIA QA Editor; `TRUSTED_VERIFIERS` allowlist enforced |
| 6 | Multi-Device Mesh (PC/Laptop) | **Partially working** | `ISOLATED_TEST` | Laptop online; RAJ PC offline (zero silent fallback) |
| 7 | Voice (STT / TTS / Cloning) | **Not supported** | `ON_HOLD` | Push-to-talk pending; cloning ON HOLD; zero local models |
| 8 | Private Camera / Screen Vision | **Blocked** | `POLICY_LOCK` | Private camera OFF; continuous screen capture OFF; consent-locked |
| 9 | Telegram Channel | **Implemented** | `MOCKED` | Disabled/not polling; single-receiver lock enforced |
| 10 | External Agent Adapters | **Not installed** | `STATIC_ONLY` | Hermes/OpenClaw/OpenSky/NOCA/NemoClaw boundaries ready |
| 11 | Original 3D Robot Renderer | **Live verified** | `LIVE_E2E` | `three@0.188.0` refined robot (`108` meshes / `85` geos, `39 FPS` observed, persistent WebGL canvas `contextCount === 1`, instant `Close-Up` snap) |
| 12 | Floating Desktop Companion | **Live verified** | `LIVE_E2E` | OS-level `inspectPet` checks: no duplicates, bounds persistence, always-on-top, edge dock, click-through recovery, mute, real `RUNNING` stop |
