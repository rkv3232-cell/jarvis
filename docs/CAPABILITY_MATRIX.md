# JARVIS v0.7.2 — Truthful Capability Matrix (12 Areas + 10 Skills)

> Exposed live via `GET /api/capabilities/dashboard` and rendered inside the **Skills / Truthful Capabilities** tab.

| # | Area | Status | Evidence Level | Notes |
| :---: | :--- | :---: | :---: | :--- |
| 1 | Cloud AI Providers | **Blocked** *(or `QA_FIXTURE` in tests)* | `BLOCKED` / `QA_FIXTURE` | Strict `free_tier=False` default, `unknown` fail-closed (`PRICING_UNVERIFIED`), session budget guard (`20 req / 16k tok`), DPAPI Vault UI ready |
| 2 | Conversational Engine | **Locally tested** | `LIVE_E2E` | SOUL + natural Hinglish name-save/shorten/PC truth checks + session isolation + SSE |
| 3 | Scoped SQLite Memory | **Locally tested** | `LIVE_E2E` | FTS5 + Preferences + Project memory surviving restarts & isolated per actor |
| 4 | Document Q&A (7 formats) | **Locally tested** | `LIVE_E2E` | TXT/MD/CSV/JSON/PDF/DOCX/XLSX embedded text (no OCR) |
| 5 | Safe Windows Desktop Control | **Live verified** | `LIVE_E2E` | Verified Calc/Notepad + real external Win32 UIA QA Editor; `TRUSTED_VERIFIERS` allowlist enforced |
| 6 | Multi-Device Mesh (PC/Laptop) | **Partially working** | `ISOLATED_TEST` | Laptop online; RAJ PC offline (zero silent fallback) |
| 7 | Voice (STT / TTS / Cloning) | **Not supported** | `ON_HOLD` | Push-to-talk pending; cloning ON HOLD; zero local models |
| 8 | Private Camera / Screen Vision | **Blocked** | `POLICY_LOCK` | Private camera OFF; no silent screen uploads |
| 9 | Telegram Channel | **Implemented** | `MOCKED` | Disabled/not polling; single-receiver lock enforced |
| 10 | External Agent Adapters | **Not installed** | `STATIC_ONLY` | Hermes/OpenClaw/OpenSky/NOCA/NemoClaw boundaries ready |
| 11 | Original 3D Robot Renderer | **Live verified** | `LIVE_E2E` | `three@0.188.0` (`97` meshes, `35 FPS` observed) + 2D Orb fallback; GPU remount growth noted in soak report |
| 12 | Floating Desktop Companion | **Live verified** | `LIVE_E2E` | OS-level `inspectPet` checks: no duplicates, bounds persistence, always-on-top, edge dock, click-through recovery, mute, real `RUNNING` stop, `20×` cycle stability |
