# J.A.R.V.I.S 08 Desktop Performance (`v1.0.0-rc2` — After Lazy Voice & Event-Loop Fixes)

## Soak Breakdown (`tests/e2e_soak_stability.py`, Real Electron `45.8.3`, `14/14 PASS`)

| Window | `v1.0.0-rc1` Total MB | `v1.0.0-rc2` Total MB | Main MB | Renderer MB | GPU MB | Other MB | Procs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline** (3D Robot ready, no voice) | `590.72` | **`423.71`** | `106.61` | `106.99` | `162.79` | **`47.32`** | **`4`** |
| Switch `10` (`3D ↔ 2D`) | `609.85` | `512.02` | `112.02` | `119.17` | `233.45` | `47.38` | `4` |
| Switch `20` | `627.02` | `522.11` | `111.56` | `121.22` | `241.93` | `47.40` | `4` |
| Switch `30` | `625.64` | `528.28` | `111.74` | `121.63` | `247.51` | `47.40` | `4` |
| After `20×` Companion cycles | `626.32` | `527.45` | `114.23` | `118.43` | `247.32` | `47.46` | `4` |
| After `15×` Theme changes | `627.06` | `538.14` | `114.78` | `127.88` | `248.02` | `47.46` | `4` |
| After `100` Local chat turns (`0.93s`) | `630.38` | `543.07` | `117.61` | `129.79` | `248.21` | `47.48` | `4` |
| **Peak / End of Workload** | `675.21` | **`549.66`** | `119.52` | `132.18` | `250.48` | `47.48` | `4` |
| **Post-Settling** *(+2.0 s idle GC)* | `674.03` | **`473.85`** | `119.31` | `132.42` | **`174.57`** | **`47.55`** | **`4`** |

## Key Latency & Startup Metrics (`v1.0.0-rc2`)
- **Cold startup:** `515.27 ms` (`soak`) | `576.19 ms` (`electron`) | `601.82 ms` (`3d`) | **`383.24 MB`** (`cold_no_voice`, `audio_utility: 0.0 MB`!)
- **Warm relaunch:** `504.10 ms` (`soak`) | `512.49 ms` (`electron`) | `520.94 ms` (`3d`)
- **Graceful shutdown:** `109.17 ms` (`soak`) | `68.66 ms` (`3d`) | `283.89 ms` (`electron`) | **`0` leaked children**
- **Stream First Visible Chunk (`e2e_electron`):** **`153.72 ms`** (down from **`1483.22 ms`** after fixing the `2061.8 ms` `capabilities_dashboard` PowerShell stall — **`9.6×` faster!**)
- **Stream Total / Cancel / Chat Roundtrip:** `750.98 ms` / **`16.7 ms`** / **`16.52 ms`**
- **Observed 3D FPS:** **`60 FPS`** (`108` meshes / `85` geometries)
- **Voice Playback RAM (`e2e_v100rc2`):** `515.57 MB` during playback → `497.08 MB` post-idle (`audio_utility: 91.06 MB` kept warm by Chromium once voice is used).
