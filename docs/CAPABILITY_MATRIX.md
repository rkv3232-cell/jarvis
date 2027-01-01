# JARVIS v1.0.0-rc1 — Truthful Capability Matrix

| # | Area | Status | Evidence Level | Notes |
| :---: | :--- | :---: | :---: | :--- |
| 1 | Cloud AI Providers (OpenRouter) | **Live verified** | `LIVE_API` | Direct API streaming PASS on both `liquid/lfm-3-1.7b:free` (`15` chunks, `2689 ms`) & `nvidia/nemotron-3.5-lightning:free` (`6` chunks, `5691 ms`); desktop full `SOUL.md` stream hit `EMPTY_RESPONSE` on `liquid` (reasoning budget) |
| 2 | Cloud Privacy & Voice Privacy | **Live verified** | `LIVE_E2E` + `ISOLATED_TEST` | Text `local_only` default + separate `explicitAudioConsent` default `false`; `retain_raw_audio: false`; spoken secret/OTP/Aadhaar redaction |
| 3 | Multi-Model Router (12 categories) | **Locally tested** | `ISOLATED_TEST` | Auto/manual zero-cost routing, cooldown skip, local-stays-local |
| 4 | Safe Markdown Chat UI + Voice Bar | **Live verified** | `LIVE_E2E` | Tables, code highlight, XSS-proof, `Details`/`Edit`/`Regen`/`Speak`, compact `Mic` + RMS meter + editable transcript |
| 5 | Scoped SQLite Memory | **Live verified** | `LIVE_E2E` | FTS5 + Preferences + Project memory surviving restarts & actor-isolated |
| 6 | Document Q&A (7 formats) | **Live verified** | `LIVE_E2E` | Local embedded text only (no auto cloud upload, no OCR) |
| 7 | Safe Windows Desktop Control | **Live verified** | `LIVE_E2E` | Calc/Notepad + external Win32 UIA QA Editor; `TRUSTED_VERIFIERS` allowlist |
| 8 | Multi-Device Mesh | **Partially working** | `ISOLATED_TEST` | Laptop online; RAJ PC offline (zero silent fallback) |
| 9 | Voice — OS-Native TTS (`SAPI`) | **Live verified** | `LIVE_E2E` | `Microsoft David Desktop` & `Zira` (`en-US`), real WAV + Web Audio `AnalyserNode` lip-sync (`peak=0.0964`) |
| 10 | Voice — Cloud STT / Wake / Clone | **Blocked / Held** | `MOCKED` / `POLICY_LOCK` | `LIVE_STT: BLOCKED` (`Sarvam` prior `402`, `Groq` missing); Wake-word `DISABLED_POLICY`; Cloning `ON HOLD` |
| 11 | Private Camera / Screen Vision | **Blocked** | `POLICY_LOCK` | Camera OFF; continuous screen capture OFF |
| 12 | Telegram Channel | **Implemented** | `MOCKED` | Disabled/not polling |
| 13 | Original 3D Robot & Companion | **Live verified** | `LIVE_E2E` | `108` meshes, `56 FPS`, real `SPEAKING` audioLevel sync, occlusion 0-FPS pause, OS-level pet proof |
