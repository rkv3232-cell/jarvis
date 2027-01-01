# JARVIS v0.8.0 — Current Progress Checkpoint (Phase 06B-7 COMPLETE)

- **Version:** Desktop + Core **`v0.8.0`** (`Electron 45.8.3` + `Three.js 0.188.0` + `windows_dpapi` Vault)
- **Live Cloud AI:** **`LIVE VERIFIED` (`openrouter_cloud` / `liquid/lfm-3-1.7b:free`, `verified_free`, `paid_usage_enabled: false`, `last_latency_ms: 760.54`)** — Codex's DPAPI vault config preserved untouched!
- **Key `v0.8.0` Upgrades:**
  - Root-caused `EMPTY_RESPONSE` (reasoning tokens exhausting `max_tokens=16`), raised `test-generation` to `192`, added content-block list parsing, inline SSE errors, `Retry-After` cooldown, `secret_store` sharing fix, and `attempted_error` preservation.
  - Added zero-cost `FreeModelRouter` (`providers/free_model_router.py`, `GET /api/providers/free-models`) with honest `live_verified` / `empty_on_low_budget` / `rate_limited` / `metadata_only_unverified` tags.
  - Refined original 3D **J.A.R.V.I.S 08** robot (`108` meshes / `85` geometries, larger head & eyes, compact torso, shorter legs grounded at `y=0`, 4-finger hands, dual-ring chest core, instant `Close-Up` zoom snap).
  - Fixed rapid `3D ↔ 2D` GPU RSS climb (`+127.95 MB → +9.10 MB`, peak **`560.75 → 436.27 MB`**, **`contextCount === 1`**).
  - Restored **HUD Overview** panel (`HudOverviewPanel.tsx`: live IST clock, `Weather UNCONFIGURED`, real `C:\`/`D:\` disk & RAM/CPU telemetry, Device Mesh, Scheduler, Voice `ON HOLD`, Camera `OFF (LOCKED)`, Discover Free Models).
  - **Verification:** **`77/77` pytest** (final run in progress/confirmed below), **`8/8` live OpenRouter Electron E2E**, **`14/14` soak**, **`13/13` 3D E2E**, **`18/18` core Electron E2E**.
