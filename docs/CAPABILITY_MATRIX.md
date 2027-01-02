# JARVIS v1.0.0-rc4 — Truthful Capability Matrix (`REAL APP` vs `QA FIXTURE`)

| # | Area | Classification | Status | Evidence Class | Notes |
| :---: | :--- | :---: | :---: | :---: | :--- |
| 1 | **Microsoft Calculator GUI** (`458×24`, `125+375`, `1000÷4`, Clear) | **`REAL_APP`** | **Live verified** | `LIVE_E2E` | Language-independent UIA `InvokePattern` + localized `CalculatorResults` (`'प्रदर्शन 10,992 है'`), focus abort + cancel `actions_after_cancel=0` (`2401.04 ms`) |
| 2 | **Microsoft Notepad** (Win11 `RichEditD2DPT`) | **`REAL_APP`** | **`BLOCKED`** *(safe separation)* | `LIVE_E2E` | Implemented end-to-end (`#32770` `IDOK=1` + reopen + SHA-256); honestly returned `EXISTING_NOTEPAD_SESSION_AMBIGUOUS` because Win11 restored user tab `JARVIS_FULL_AUDIT_HINGLISH.txt` |
| 3 | **Public Docs Browser** (`docs.python.org`) | **`REAL_PUBLIC_READONLY`** | **Live verified** | `LIVE_E2E` | Isolated Playwright (`3106.04 ms`), read-only blocked form input, same-site link, section summary, `go_back`, 2-tab lifecycle, `0` errors |
| 4 | **Emergency Stop & Cancellation** | **`REAL_APP` + `QA_FIXTURE`** | **Live verified** | `LIVE_E2E` | Signal **`0.009–0.037 ms`**, stop **`0.0 ms`** (next checkpoint), cleanup `687–735 ms` (Chromium), **`actions_after_cancel=0`**, Pause/Resume |
| 5 | **Screen Vision v2** (1-shot, crop, diff, a11y) | **`QA_FIXTURE`** | **Local OK / Cloud `BLOCKED`** | `LIVE_E2E` / `POLICY_LOCK` | Continuous capture `OFF`, `Aadhaar UCL` blocked, `120×80` crop, `78.62%` `pixel_diff_only`, a11y metadata (`is_visual_understanding=false`); **`CLOUD_VISION: BLOCKED`** |
| 6 | **QA Fixtures** (`workflow_a..c`, `workflow_e`) | **`QA_FIXTURE`** | **Verified** | `LIVE_E2E` / `ISOLATED_TEST` | Custom Win32 Editor, deterministic math, local `qa_site.html`, Offline PC zero fallback |
| 7 | **Natural-Language Hinglish Actions** | **`REAL_APP` + `QA_FIXTURE`** | **Live verified** | `ISOLATED_TEST` | Notepad buffer, Calc GUI, Python Docs, page title, controls, last result, `Ruko Jarvis` (0 LLM calls) |
| 8 | **Cloud AI** (`OpenRouter` `liquid` + `nemotron`) | **Cloud** | **Live verified (RC2/RC3)** | `LIVE_E2E` | Zero extra LLM calls in Phase 09C; `AUTO` Nemotron verified `2/2` in RC3 |
| 9 | **Voice** (SAPI TTS `en-US` + Groq STT) | **Hybrid** | **Partial** | `LIVE_E2E` / `LIVE_API` | `peak=0.0471` audio sync; `HINDI_VOICE_UNAVAILABLE`; native human Hindi STT `NOT_RUN` |
| 10 | **RAJ PC Deployment Scripts** | **Ops** | **Dry-run ready** | `STATIC_ONLY` | `v1.0.0-rc4` `PARSE_ERRORS=0`; physical RAJ PC offline |
| 11 | **OpenSky / NOCA / NemoClaw / Hermes / OpenClaw** | **`BOUNDARY_ONLY`** | **Not installed (Laptop)** | `STATIC_ONLY` | `OpenSky: TEMPLATE_ONLY`; `UI-TARS-desktop` permanently rejected |
| 12 | **Original 3D Robot + Companion + `Ctrl` Panel** | **Desktop** | **Live verified** | `LIVE_E2E` | `108` meshes, **`60 FPS`**, **`424.54 → 529.43 → 504.87 MB`**, `procs: 4`, `0` leaks |
| 13 | **Telegram / Wake-Word / Voice Cloning / Camera** | **Held** | **Disabled / Held** | `POLICY_LOCK` | All disabled per owner safety locks |
