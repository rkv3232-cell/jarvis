# JARVIS v0.9.0 — Phase 07 Test Report (Cloud Privacy, Multi-Model Routing, Safe Markdown Chat & Soak)

- **Version:** Core + Desktop **`v0.9.0`** (`Electron 45.8.3` + `Three.js 0.188.0` + `windows_dpapi` Vault)
- **Previous Baseline:** `v0.8.0` (`9948f79`)
- **Live Request Budget:** **`12 / 12`** used strictly (0 extra calls past cap, 0 paid calls, vault config `liquid/lfm-3-1.7b:free` untouched!)

## Test Scoreboard (Classified by Evidence Level)

| Suite / Check | Evidence Level | Result | Key Metrics / Notes |
| :--- | :---: | :---: | :--- |
| Desktop build (`tsc --noEmit && vite build`) | `STATIC_ONLY` | **PASS** | `3.96 s`, `0` TS errors (`303.64 kB` main / `93.44 kB` gz; lazy 3D `596.71 kB` / `152.65 kB` gz) |
| Full Python suite (`pytest -q`) | `ISOLATED_TEST` | **`79/79 PASS`** | Final clean post-edit run (`test_phase07_v090.py` outbound recorder, 12-cat router, privacy blocks, stream omits `reasoning:false`) |
| `tests/e2e_v090_chat_privacy_live.py --skip-live` | `LIVE_E2E` | **`5/5 PASS`** (`1 NOT_RUN_BUDGET_CAP`) | Default `local_only`, Markdown+table+code+XSS safe, expandable `Details`, `Model Intelligence` HUD, amber `PRIVATE SESSION • LOCAL` |
| Live Benchmark REQ 1–10 (`cost: 0`) | `LIVE_API` | **`PARTIAL` (2 live verified, 5 tested/429/budget)** | `nemotron-3.5-lightning:free` (`reasoning:false`): **`863.1 ms`** P1 + **`1929.6 ms`** valid JSON P2 (**87/100**); `liquid/lfm-3-1.7b:free`: **`2476.6 ms`** P1 (**68/100**) |
| Live Electron Cloud Stream REQ 11–12 (`stream=true + reasoning:false`) | `LIVE_E2E` | **`FAIL → FIXED IN CODE`** *(re-test `NOT_RUN_BUDGET_CAP`)* | Returned HTTP `400 BAD_REQUEST`; fixed `openrouter_provider.py` to send `reasoning: {enabled: false}` on `not stream` only |
| `tests/e2e_soak_stability.py` (consistent windows) | `LIVE_E2E` | **`14/14 PASS`** | `baseline 407.30` → `peak/end 477.83` → `post_settling 470.63 MB`, `30×` GPU flat `+11.56 MB`, **`58 FPS`**, `0` child leaks |
| `tests/e2e_v070_3d_runner.py` (3D Robot + Fallback) | `LIVE_E2E` | **`13/13 PASS`** | `rss_switch_delta_mb: 2.71 MB`, `cold 1091.68 ms`, `warm 934.23 ms`, `shutdown 175.82 ms`, `108` meshes / `85` geos |
| `tests/e2e_electron_runner.py` (Core + Stream + UIA) | `LIVE_E2E` | **`18/18 PASS`** | `cold 1173.1 ms`, `stream 184.34 / 776.15 ms`, `cancel 48.29 ms`, `shutdown 112.28 ms`, `418.81 MB` RSS |

## Inspected Screenshots (`docs/DESKTOP_SCREENSHOTS/`, gitignored)
- `v090_01_markdown_xss_chat.png` — Heading, bullets, inline code, table, syntax-highlighted Python + `Copy Code`, safe/blocked links, escaped `<script>`, expandable `Details`, `You / Edit`.
- `v090_02_model_intelligence_hud.png` — HUD **Model Intelligence** card, live IST clock, `Weather UNCONFIGURED`, real `C:\`/`D:\` disk & RAM/CPU telemetry.
- `v090_03_private_session_mode.png` — Amber **`PRIVATE SESSION • LOCAL`** 3D robot state + `PRIVATE SESSION` chat bar.
- `v090_04_live_cloud_markdown.png` — Captured honest HTTP `400 BAD_REQUEST` error handling (which revealed the `stream=true + reasoning:false` fix!).
