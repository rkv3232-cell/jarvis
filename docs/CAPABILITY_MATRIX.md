# JARVIS v1.0.0-rc3 — Truthful Capability Matrix

| # | Area | Status | Evidence Level | Notes |
| :---: | :--- | :---: | :---: | :--- |
| 1 | Cloud AI (`OpenRouter` `liquid` + `nemotron`) | **Live verified** | `LIVE_E2E` | `AUTO` Nemotron forwarding verified (`2/2` live Electron PASS); `liquid` compact `PromptBuilder` (`5/6` RC2) |
| 2 | Cloud / Voice / Screen Privacy | **Live verified** | `LIVE_E2E` + `ISOLATED_TEST` | Default `local_only`, separate `explicitAudioConsent`, continuous screen capture `OFF`, Aadhaar/banking/OTP earliest block |
| 3 | Tier 1 — Native Windows & Scoped Files | **Live verified** | `LIVE_E2E` + `ISOLATED_TEST` | Safe window list/focus/min/max/restore, extended telemetry, containment-enforced file ops + SHA-256 |
| 4 | Tier 1.5 — External Win32 UIA (`WF-A`) | **Live verified** | `LIVE_E2E` | Disposable empty Edit → marker → readback → save → SHA-256 (`186.58 ms`, `passed=true`) |
| 5 | Calculator (`WF-B`) | **Partially working** | `ISOLATED_TEST` | Preserves user Calc session; `458×24=10992` isolated math (`gui_keystrokes_sent: false`) |
| 6 | Tier 2 — Isolated Playwright (`WF-C`) | **Live verified** | `LIVE_E2E` | Fresh ephemeral Chromium: heading, table, form, delayed element, modal (`2791.59 ms`) |
| 7 | Tier 3 — Screen Vision One-Shot (`WF-D`) | **Local verified / Cloud blocked** | `LIVE_E2E` / `POLICY_LOCK` | Local `PrintWindow` preview + `78.62%` pixel diff + discard PASS; **`CLOUD_VISION: BLOCKED`** |
| 8 | Tier 4 — OpenSky / NOCA / NemoClaw / Hermes / OpenClaw | **Boundary only** | `STATIC_ONLY` | OpenSky `TEMPLATE_ONLY_MISSING_CHECKOUT` on Laptop; `UI-TARS-desktop` permanently rejected |
| 9 | Multi-Device Mesh (`WF-E` Offline PC) | **Partially working** | `ISOLATED_TEST` | Zero local fallback on offline PC (`initial=blocked`, `never_executes=true`); RAJ PC offline |
| 10 | Voice — OS-Native TTS (`SAPI`) | **Live verified** | `LIVE_E2E` | `en-US` (`David`, `Zira`), `sync: analyser`; **`HINDI_VOICE_UNAVAILABLE`** |
| 11 | Voice — Cloud STT (`Groq Whisper`) | **Live verified (EN/Tech)** | `LIVE_API` | DPAPI vault, `100 RPD` Free Tier (EN `1.00`, Tech `0.80`); **native human Hindi `NOT_RUN`** |
| 12 | Emergency Stop & Cancellation | **Live verified** | `LIVE_E2E` | **`0.008 ms`** local cancel signal; parallel abort across tasks, voice, & computer-use |
| 13 | Original 3D Robot + Companion + `Ctrl` Panel | **Live verified** | `LIVE_E2E` | `108` meshes, `56–59 FPS`, **`423.75 → 524.06 → 502.67 MB`** soak, `procs: 4`, `0` leaks |
| 14 | Telegram / Wake-Word / Voice Cloning / Camera | **Disabled / Held** | `POLICY_LOCK` | All disabled per owner safety locks |
