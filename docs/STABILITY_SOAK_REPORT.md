# JARVIS v0.7.2 — Extended Stability Soak Report (`tests/e2e_soak_stability.py`)

- **Runtime:** Real Electron **`45.8.3`** + FastAPI Brain (`127.0.0.1:18793`), isolated temp `data_dir` & `userData`
- **Cloud Calls:** **`0`** (100% synthetic local workload)
- **Overall Check Result:** **`14/14 PASS`** (`50 s` duration, `task-22128`)

## Functional Checks (`14/14 PASS`)
- **Companion OS Checks (`7`):** `pet_no_duplicate`, `pet_reposition_bounds` (`110, 120` within `±10 px`), `pet_always_on_top_real`, `pet_edge_dock_right` (`x > 500`), `pet_click_through_recovery`, `pet_mute_and_emergency_stop_running` (real `RUNNING` worker halted & `cancelled`), `pet_hide_clean`, `pet_position_persisted_restart`.
- **Soak Workload Checks (`7`):** `soak_30_renderer_switches` (`3D ↔ 2D`), `soak_20_pet_cycles`, `soak_15_theme_changes`, `soak_100_local_chats`, `soak_min_restore_and_nav` (min/restore + 10 tab cycles), `soak_10_reconnect_probes` (10 stopped→started `/health` cycles).

## Process RSS Breakdown (MB, `4` Electron processes throughout)

| Stage | Total MB | Main MB | Renderer MB | GPU MB | Other MB | Procs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Baseline (3D Robot ready) | `401.11` | `106.79` | `98.58` | `148.27` | `47.47` | `4` |
| After `10` `3D ↔ 2D` switches | `478.14` | `111.24` | `118.70` | `200.57` | `47.62` | `4` |
| After `20` `3D ↔ 2D` switches | `534.21` | `111.46` | `125.98` | `249.11` | `47.67` | `4` |
| After `30` `3D ↔ 2D` switches (**Peak**) | **`560.75`** | `111.47` | `125.39` | **`276.22`** | `47.67` | `4` |
| After `20` Companion open/close cycles | `540.94` | `112.88` | `109.36` | `270.93` | `47.77` | `4` |
| After `15` Theme changes | `535.29` | `113.07` | `103.57` | `270.87` | `47.77` | `4` |
| After `100` Local chat turns (`1.65 s`) | `540.64` | `117.36` | `104.70` | `270.81` | `47.77` | `4` |
| Final Settled (after min/restore + nav) | **`523.14`** | `117.54` | `122.11` | **`235.72`** | `47.77` | `4` |

## Additional Timing & Health Metrics
- Cold startup: **`1354.71 ms`** | Warm relaunch: **`1165.22 ms`** | Graceful shutdown: **`250.18 ms`**
- `100` synthetic local chat turns: **`1.65 s`** total (**`16.5 ms`/turn**)
- Idle root CPU % (1 s sample): **`0.0%`**
- Observed 3D FPS: **`35 FPS`** (`97` meshes)
- Remaining child processes after shutdown: **`0`**

## Honest Memory Assessment (No Exaggerated "Zero Leak" Claim)
- Companion cycling (`20×`), theme toggling (`15×`), and local chat (`100` turns) stayed **flat or reclaimed** (`560.75 → 535.29 → 540.64 → 523.14 MB`, process count fixed at `4`).
- **Real Finding to Investigate in Phase 06B-7:** Across `30` rapid `3D ↔ 2D` remount switches, the Chromium **GPU process** climbed `+127.95 MB` (`148.27 → 276.22 MB`) before reclaiming `-40.50 MB` when settled (`235.72 MB`, still `+87.45 MB` above baseline GPU / `+122.03 MB` total). Likely ANGLE/WebGL context caching or GPU shader/buffer retention on repeated WebGL canvas disposal/recreation. Phase 06B-7 should test explicit `WEBGL_lose_context` / persistent canvas reuse or keeping the WebGL context hidden rather than recreating it on toggle.
