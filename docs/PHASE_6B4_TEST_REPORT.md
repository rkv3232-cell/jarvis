# JARVIS v0.7.0 — Phase 06B-4 Original 3D Robot Test Report

- **Baseline:** `30355d2b01d3ea0957735ab7e13b353e8010e84f` (`v0.6.2`)
- **3D Engine:** Vanilla **`three@0.188.0`** + `@types/three@0.188.0` (**0 runtime dependencies**, **`npm audit`: `0` vulnerabilities**)
- **Desktop Build:** `tsc --noEmit && vite build` → **PASS (`3.40 s`)** — Main `278.39 kB` (`86.29 kB` gz), lazy `Robot3DRenderer` `594.77 kB` (`152.03 kB` gz)
- **Python Full Regression Suite (Single Clean Run):** **`69/69 PASS` (`0 FAIL, 0 SKIPPED`, 1 `pytest-asyncio` warning, `52.89 s`)**
- **Real Electron `45.8.3` 3D E2E (`tests/e2e_v070_3d_runner.py`):** **`13/13 PASS`** (`41 s` initial, `51 s` post-polish build+run)

## Visual Inspection Loop (`docs/DESKTOP_SCREENSHOTS/`, gitignored — 16/16 Captured & Inspected)
- **Round 1 inspected** via 2 8-up contact sheets + hero close-ups — caught **4 real visual bugs:**
  1. `15_canvas_orb_fallback.png`: black canvas on `ResizeObserver` clear when `lowResourceMode === true` → **fixed** immediate redraw inside `resize()`.
  2. Duplicate caption pill on `CanvasOrbRenderer` → **fixed** with `hideCaption` prop on `VoiceCoreVisualizer`.
  3. `14_floating_companion.png`: antenna glow clipped slightly at top edge → **fixed** (`padding-top: 14px`, `228×252`).
  4. `16_narrow_window.png`: telemetry pills clipped at bottom of narrow `560×740` viewport → **fixed** (`flex: 0 0 auto`, compact responsive spacing) + raised eyebrows slightly (`browY: 0.132`).
- **Round 2 re-captured & visually verified:** All 4 fixed screenshots confirmed clean — **zero black canvas, zero duplicate pill, zero clipped antenna/pills, feet planted at `y = 0.000`, crisp ceramic lighting**.

## Real Evidence Matrix
| Check | Level | Result | Evidence |
| :--- | :---: | :---: | :--- |
| `01_webgl_and_real_geometry` | `LIVE_E2E` | **PASS** | `webglReady=true`, **`97` meshes**, **`77` geometries** |
| `02_long_hinglish_streaming` | `ISOLATED_TEST` + `LIVE_E2E` | **PASS** | Multi-paragraph Hinglish SSE fixture rendered live |
| `03_state_executing_sync` | `LIVE_E2E` | **PASS** | Driven by real `RUNNING` task in `TaskJournal` |
| `04_state_waiting_approval_sync` | `LIVE_E2E` | **PASS** | Driven by real `AWAITING_APPROVAL` task |
| `05_verified_success_uia` | `LIVE_E2E` | **PASS** | Real Win32 UIA (`windows_uia_controller`, `evidence.passed=True`) |
| `06_document_qa` | `LIVE_E2E` | **PASS** | `RVM-06B1` from real file bytes |
| `07_state_error` | `LIVE_E2E` | **PASS** | Empty command safe rejection |
| `08_companion_pet_window` | `LIVE_E2E` | **PASS** | Real frameless `hud.html` window captured via CDP |
| `09_repeated_renderer_switching` | `LIVE_E2E` | **PASS** | `3×` `3D ↔ 2D`, **`-15.41 MB` delta** (zero leak) |
| `10_low_resource_fallback` | `LIVE_E2E` | **PASS** | Switches cleanly to 2D Orb (`canvas-orb-2d`) |
| `11_narrow_window_layout` | `LIVE_E2E` | **PASS** | `560×740`, zero clipped pills |
| `12_renderer_persists_after_restart` | `LIVE_E2E` | **PASS** | Reloads `robot-3d` after fresh backend + Electron relaunch |
| `13_state_offline_honest` | `LIVE_E2E` | **PASS** | Honest `BACKEND OFFLINE` avatar + banner |
| Cloud Live Generation (`LIVE_API`) | `LIVE_API` | **`BLOCKED`** | `GROQ`/`OPENROUTER` missing; `GEMINI` `INVALID_CREDENTIALS` |
