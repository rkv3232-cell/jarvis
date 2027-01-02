# JARVIS v1.0.0-rc2 — Truthful Capability Matrix

| # | Area | Status | Evidence Level | Notes |
| :---: | :--- | :---: | :---: | :--- |
| 1 | Cloud AI Providers (OpenRouter) | **Live verified** | `LIVE_E2E` | `liquid/lfm-3-1.7b:free` desktop `5/6` PASS (`915–6472 ms`, Hinglish + code + JSON) after `PromptBuilder` fix; `AUTO` forwarding fixed (`ISOLATED_TEST`) |
| 2 | Cloud Privacy & Voice Privacy | **Live verified** | `LIVE_E2E` + `ISOLATED_TEST` | Default `local_only`; separate `explicitAudioConsent`; `retain_raw_audio: false`; secret/OTP/Aadhaar speech redaction |
| 3 | Multi-Model Router + `PromptBuilder` | **Locally tested** | `ISOLATED_TEST` | 12 categories + 6 compact prompt modes + `AUTO` model forwarding fix + pre-output buffered fallback |
| 4 | Safe Markdown Chat UI + Voice Bar | **Live verified** | `LIVE_E2E` | Tables, code highlight, XSS-proof, `Details`/`Edit`/`Regen`/`Speak`, readiness badges (`SYSTEM_NATIVE_READY`, `HINDI_VOICE_UNAVAILABLE`, `STT: groq_whisper_stt`) |
| 5 | Scoped SQLite Memory | **Live verified** | `LIVE_E2E` | FTS5 + Preferences + Project memory surviving restarts |
| 6 | Document Q&A (7 formats) | **Live verified** | `LIVE_E2E` | Local embedded text only (no OCR, no auto upload) |
| 7 | Safe Windows Desktop Control | **Live verified** | `LIVE_E2E` | Calc/Notepad + external Win32 UIA QA Editor; `TRUSTED_VERIFIERS` |
| 8 | Multi-Device Mesh | **Partially working** | `ISOLATED_TEST` | Laptop online; RAJ PC offline (zero silent fallback) |
| 9 | Voice — OS-Native TTS (`SAPI`) | **Live verified** | `LIVE_E2E` | `en-US` (`David`, `Zira`), real WAV + `AnalyserNode` (`peak=0.3145`, `synth=2297 ms`); **`HINDI_VOICE_UNAVAILABLE`** |
| 10 | Voice — Cloud STT (`Groq Whisper`) | **Live verified (EN/Tech)** | `LIVE_API` | DPAPI vault key; `100 RPD` Free Tier headers; EN `1.00`, Tech `0.80`, Hinglish-via-en-TTS `0.50`; **native Hindi `NOT_RUN`** |
| 11 | Voice — Sarvam / Wake / Clone | **Blocked / Held** | `POLICY_LOCK` | Sarvam prior `HTTP 402` respected; Wake-word `DISABLED_POLICY`; Cloning `ON HOLD` |
| 12 | Private Camera / Screen Vision | **Blocked** | `POLICY_LOCK` | Camera OFF; continuous screen capture OFF |
| 13 | Telegram Channel | **Implemented** | `MOCKED` | Disabled/not polling |
| 14 | Original 3D Robot & Companion | **Live verified** | `LIVE_E2E` | `108` meshes, **`60 FPS`**, real `SPEAKING` mouth sync, **`383–474 MB`** idle/settled |
