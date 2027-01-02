# Next Phase Plan — Phase 09B Screen Understanding & Safe Computer-Use Architecture

## Completed in `v1.0.0-rc2` (Phase 09A)
- **Root-Caused & Fixed `EMPTY_RESPONSE`:** Confirmed `liquid/lfm-3-1.7b:free` has `reasoning.mandatory: True` and `nvidia/nemotron-3.5-lightning:free` has `reasoning.mandatory: False`. Built compact model-aware `core/prompt_builder.py` + single pre-output buffered fallback + fixed `AUTO` model forwarding bug (`core/conversation_engine.py`).
- **Activated Live Free-Tier Groq STT:** Migrated owner-authorized `GROQ_API_KEY` into Windows DPAPI vault (`openrouter_cloud` untouched). Verified `whisper-large-v3-turbo` (`x-ratelimit-limit-requests: 100` Free Tier; EN `1.00`, mixed tech `0.80`, Hinglish-via-en-TTS `0.50`). Respected Sarvam `402`.
- **Crushed Voice RAM Regression (`590.72 → 383.24 MB`) & Event-Loop Stall (`1483 → 153.72 ms`):** Lazy `enumerateDevices()`, lazy audio engines, `3s` idle `AudioContext.close()`, removed synchronous PowerShell `list_voices()` from `capabilities_dashboard()`.
- **Verification:** **`94/94` pytest**, **`5/6` live Electron desktop**, **`4/4` non-live `e2e_v100` (`peak=0.3145`)**, **`5/5` non-live `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron**, **`14/14` soak (`60 FPS`, `423.71 → 549.66 → 473.85 MB`, `procs: 4`, `0` leaks)**.

## Recommended Phase 09B — Screen Understanding & Safe Computer-Use Architecture (PC-First)
1. **Tiered Control Stack (Zero Fragile Click-Spam!):**
   - **Tier 1 — Native Deterministic Windows APIs / Win32 UIA (`adapters/windows_uia.py`):** Fastest, safest, zero vision tokens (`Calculator`, `Notepad`, `Window list`, focus/bounds, file ops).
   - **Tier 2 — Playwright Structured DOM (`adapters/browser_playwright.py`):** Web automation via accessibility tree / selectors instead of brittle screenshots.
   - **Tier 3 — Opt-In On-Demand Vision Screenshot Understanding (Explicit L3 Approval Only!):** Single-frame screenshot **only when requested** (NEVER continuous background capture!), redacted/cropped preview shown before cloud vision upload, strictly gated by `PolicyEngine` + `cloud_privacy.py`.
   - **Tier 4 — Isolated Computer-Use Adapter (`RAJ PC` Primary):** Connect approved sandboxed runner (`Agent-S` / `OpenSky`-style boundary / `NOCA`) behind `PolicyEngine` L3 confirmation + `TaskTruthEngine` independent post-action readback verification. No agent may self-approve or mark `COMPLETED`.
2. **Safety Guardrails for Phase 09B:** Single-step confirm for L3 destructive/external actions, Emergency Stop aborting mouse/keyboard/browser hooks in `<50 ms`, Aadhaar UCL / banking / OTP / password windows hard-blocked from screenshot capture, zero autonomous payments/publishing.
3. **Also Finish in Phase 09B:** Bounded live Electron verification of `nvidia/nemotron-3.5-lightning:free`, optional owner manual Hindi STT mic check, and **RAJ PC online dual-machine cutover**.
