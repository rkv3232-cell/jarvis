# JARVIS v0.8.0 — Phase 06B-7 Report (Live OpenRouter, Free-Model Routing, Refined 3D Robot & GPU Fix)

- **Version:** Core + Desktop **`v0.8.0`** (`Electron 45.8.3` + `Three.js 0.188.0` + `windows_dpapi` Vault)
- **Previous Baseline:** `v0.7.2` (`c84244a`)
- **Live Cloud Provider:** **`openrouter_cloud`** (`priority: 1`, model **`liquid/lfm-3-1.7b:free`**, `model_eligibility: verified_free`, `free_tier_only: true`, `paid_usage_enabled: false`, encrypted inside `windows_dpapi`). Preserved untouched!

## Root Cause Found: `EMPTY_RESPONSE` & `RATE_LIMITED`
1. **Why short non-streaming requests returned `EMPTY_RESPONSE`:**
   - `liquid/lfm-3-1.7b:free` is a **reasoning model**. At `max_tokens=16`, ALL `16` tokens were spent in hidden `reasoning_tokens` (`finish_reason="length"`, `message.content=None`, `cost=0`).
   - At `max_tokens=128`, it returned `"OK"` cleanly (`64` reasoning tokens, `finish_reason="stop"`, `cost=0`).
   - Fix: increased `/api/providers/{id}/test-generation` to **`max_tokens=192`** (live latency **`760.54 ms`**, `sample_reply="OK"`), added content-block list parsing, explicit reasoning-exhaustion diagnostics, inline SSE error handling, and sanitized `Retry-After` cooldown propagation.
2. **Real Production Bug Fixes Caught by Live Electron Testing:**
   - `core/api.py`: `create_app()` now reuses `provider_registry.secret_store` instead of creating a separate empty `ProviderSecretStore`.
   - `providers/provider_registry.py`: preserves `attempted_error` so a real OpenRouter `RATE_LIMITED` / `EMPTY_RESPONSE` error is never overwritten by an unconfigured fallback provider's `PRICING_UNVERIFIED`.
   - `core/intent_router.py`: removed overly broad `short mein` match so new coding questions like `"Python list aur tuple ka difference short mein batao"` route to live cloud AI instead of `shorten_last_reply`.

## Complete `v0.8.0` Test Scoreboard

| Suite | Result | Key Metrics |
| :--- | :---: | :--- |
| Desktop build (`tsc --noEmit && vite build`) | **PASS** | `3.68 s`, `0` TS errors (`296.81 kB` main / `91.25 kB` gz; lazy 3D `596.64 kB` / `152.62 kB` gz) |
| Full Python suite (`pytest -q`) | **`77/77 PASS`** | Verified final run (includes `test_phase6b7_v080.py`) |
| `tests/e2e_v080_live_and_visual.py` (**LIVE_API + LIVE_E2E**) | **`8/8 PASS`** | Live OpenRouter `14+28=42` (`TTFT 1737 ms`), Python list/tuple (`TTFT 1819 ms`), `test-gen 760.54 ms`, `closeup_cameraZ: 1.95`, `contextCount: 1` |
| `tests/e2e_soak_stability.py` (OS Companion + `30×` Soak) | **`14/14 PASS`** | GPU RSS climb **`+127.95 → +9.10 MB` (-92.9%!)**, peak RSS **`560.75 → 436.27 MB`**, **`39 FPS`**, `100` chats in `1.51 s`, `0` child leaks |
| `tests/e2e_v070_3d_runner.py` (3D Robot + Fallback) | **`13/13 PASS`** | `rss_switch_delta_mb`: `97.4 → 3.39 MB`, `warm_startup: 906.78 ms`, `shutdown: 143.69 ms`, `108` meshes / `85` geometries |
| `tests/e2e_electron_runner.py` (Core Desktop + Stream + UIA) | **`18/18 PASS`** | `cold: 919.86 ms`, `stream: 188.99 / 726.9 ms`, `cancel: 36.05 ms`, `shutdown: 106.75 ms`, `422.61 MB` RSS |

## Visual Screenshots Inspected (Local, Gitignored)
Saved under `docs/DESKTOP_SCREENSHOTS/`: `v080_01_robot_dark_hud.png`, `v080_02_robot_closeup.png`, `v080_03_robot_light.png`, `v080_04_provider_settings.png`, `v080_05_hud_overview.png`, `v080_06_capabilities_dashboard.png`, `v080_07_live_ai_chat.png`.

## Honest Quality & Limitation Notes
- `liquid/lfm-3-1.7b:free` understands arithmetic and CS concepts accurately (`14 + 28 = 42`, mutable vs immutable), though Hinglish phrasing from a 1.7B model can include occasional quirky words (e.g. `(baadam)`/`(bhit)`).
- Rapid burst calls to free OpenRouter models can trigger HTTP `429 RATE_LIMITED`; JARVIS surfaces this honestly without paid fallback or fake replies.
- Camera remains **OFF**, continuous screen capture **OFF**, voice cloning **ON HOLD**, weather **UNCONFIGURED**, RAJ PC offline.
