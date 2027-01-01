# JARVIS v0.7.1 — Truthful Capability Matrix (12 Areas + 10 Skills)

> Exposed live via `GET /api/capabilities/dashboard` and rendered inside the **Skills / Truthful Capabilities** tab.

| # | Area | Status | Evidence Level | Notes |
| :---: | :--- | :---: | :---: | :--- |
| 1 | Cloud AI Providers | **Blocked** *(or `Partially working` in QA fixture)* | `BLOCKED` / `QA_FIXTURE` | No valid free-tier key configured; DPAPI Vault UI ready |
| 2 | Conversational Engine | **Locally tested** | `LIVE_E2E` | SOUL + deterministic routing + multilingual follow-ups + SSE |
| 3 | Scoped SQLite Memory | **Locally tested** | `LIVE_E2E` | FTS5 + Preferences + Project memory surviving backend restarts |
| 4 | Document Q&A (7 formats) | **Locally tested** | `LIVE_E2E` | TXT/MD/CSV/JSON/PDF/DOCX/XLSX embedded text (no OCR) |
| 5 | Safe Windows Desktop Control | **Live verified** | `LIVE_E2E` | Verified Calc/Notepad + real external Win32 UIA QA Editor |
| 6 | Multi-Device Mesh (PC/Laptop) | **Partially working** | `ISOLATED_TEST` | Laptop online; RAJ PC offline (zero silent fallback) |
| 7 | Voice (STT / TTS / Cloning) | **Not supported** | `ON_HOLD` | Push-to-talk pending; cloning ON HOLD; zero local models |
| 8 | Private Camera / Screen Vision | **Blocked** | `POLICY_LOCK` | Private camera OFF; no silent screen uploads |
| 9 | Telegram Channel | **Implemented** | `MOCKED` | Disabled/not polling; single-receiver lock enforced |
| 10 | External Agent Adapters | **Not installed** | `STATIC_ONLY` | Hermes/OpenClaw/OpenSky/NOCA/NemoClaw boundaries ready |
| 11 | Original 3D Robot Renderer | **Live verified** | `LIVE_E2E` | `three@0.188.0` (`97` meshes) + 2D Canvas Orb fallback |
| 12 | Floating Desktop Companion | **Live verified** | `LIVE_E2E` | Mute/unmute, quick command, dock, click-through recovery, hide verified |
