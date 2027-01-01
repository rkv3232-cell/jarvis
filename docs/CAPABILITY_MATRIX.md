# JARVIS v0.9.0 — Truthful Capability Matrix

| # | Area | Status | Evidence Level | Notes |
| :---: | :--- | :---: | :---: | :--- |
| 1 | Cloud AI Providers (OpenRouter) | **Live verified** | `LIVE_API` | Vault preserved (`liquid/lfm-3-1.7b:free`, `68/100`); `nemotron-3.5-lightning:free` (`reasoning:false` non-stream, `87/100`, `863 ms`); `stream=true + reasoning:false` fix awaits next budget |
| 2 | Cloud Privacy & Outbound Guard | **Live verified** | `LIVE_E2E` + `ISOLATED_TEST` | Default `local_only`, `private_session`, secret/OTP/Aadhaar regex block, outbound recorder proof |
| 3 | Multi-Model Router (12 categories) | **Locally tested** | `ISOLATED_TEST` | Auto/manual zero-cost routing, cooldown skip, local-stays-local |
| 4 | Safe Markdown Chat UI | **Live verified** | `LIVE_E2E` | Tables, syntax-highlighted code, `Copy Code`, safe/blocked links, XSS-proof, `Details` / `Edit` / `Regen` |
| 5 | Scoped SQLite Memory | **Locally tested** | `LIVE_E2E` | FTS5 + Preferences + Project memory surviving restarts & actor-isolated |
| 6 | Document Q&A (7 formats) | **Locally tested** | `LIVE_E2E` | Local embedded text only (no auto cloud upload, no OCR) |
| 7 | Safe Windows Desktop Control | **Live verified** | `LIVE_E2E` | Calc/Notepad + external Win32 UIA QA Editor; `TRUSTED_VERIFIERS` allowlist |
| 8 | Multi-Device Mesh | **Partially working** | `ISOLATED_TEST` | Laptop online; RAJ PC offline (zero silent fallback) |
| 9 | Voice (STT / TTS / Cloning) | **Not supported** | `ON_HOLD` | Phase 08 architecture proposed in `NEXT_PHASE.md`; cloning ON HOLD |
| 10 | Private Camera / Screen Vision | **Blocked** | `POLICY_LOCK` | Camera OFF; continuous screen capture OFF |
| 11 | Telegram Channel | **Implemented** | `MOCKED` | Disabled/not polling |
| 12 | Original 3D Robot & Companion | **Live verified** | `LIVE_E2E` | `108` meshes, `58 FPS`, `contextCount === 1`, `private_session` amber state, OS-level pet proof |
