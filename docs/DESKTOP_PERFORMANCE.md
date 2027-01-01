# J.A.R.V.I.S 08 Desktop Performance — Consistent Measurement Windows (`v0.9.0`)

> **Measurement Correction:** `v0.8.0` reported `peak_rss_mb` before the final minimize/restore + tab cycle (`end_of_workload`). `v0.9.0` explicitly separates **Baseline**, **Peak**, **End of Workload**, and **Post-Settling (2.0 s GC settle)** windows.

## Soak Breakdown (`tests/e2e_soak_stability.py`, Real Electron `45.8.3`, `14/14 PASS`)

| Window | Total Tree MB | Main MB | Renderer MB | GPU MB | Other MB | Procs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline** (3D Robot ready) | **`407.30`** | `109.23` | `98.17` | **`152.51`** | `47.40` | `4` |
| Switch `10` (`3D ↔ 2D`, persistent canvas) | `420.75` | `113.69` | `99.09` | `160.46` | `47.51` | `4` |
| Switch `20` | `424.47` | `114.40` | `98.49` | `164.07` | `47.51` | `4` |
| Switch `30` | `422.69` | `113.69` | `97.39` | **`164.07`** | `47.54` | `4` |
| After `20×` Companion open/close cycles | `425.15` | `115.94` | `97.46` | `164.13` | `47.61` | `4` |
| After `15×` Theme changes | `425.21` | `115.97` | `97.51` | `164.11` | `47.61` | `4` |
| After `100` Local chat turns (`1.92 s`) | `429.70` | `120.09` | `97.89` | `164.11` | `47.61` | `4` |
| **End of Workload / Peak** *(after min/restore + nav)* | **`477.83`** | `120.05` | `117.46` | `192.71` | `47.61` | `4` |
| **Post-Settling** *(+2.0 s idle GC)* | **`470.63`** | `119.75` | `114.25` | **`189.02`** | `47.61` | `4` |

## Additional Metrics
- Cold startup: **`960.67 ms`** | Warm relaunch: **`927.01 ms`** | Graceful shutdown: **`166.43 ms`**
- Observed 3D FPS: **`58 FPS`** (`108` meshes / `85` geometries) | Idle root CPU: `6.2%` *(1 s window right after nav)*
- `e2e_v070_3d_runner.py` `3×` switch delta: **`+2.71 MB`**
- `e2e_electron_runner.py`: stream `184.34 / 776.15 ms`, cancel `48.29 ms`, RSS `418.81 MB`, shutdown `112.28 ms`
- Remaining child processes after quit: **`0`**
- **Honest Assessment:** Persistent WebGL canvas keeps `30×` `3D ↔ 2D` GPU RSS virtually flat (`+11.56 MB`: `152.51 → 164.07 MB`). Minimize/restore + tab navigation raised settled tree RAM `+63.33 MB` above baseline (`407.30 → 470.63 MB`), so we do **not** claim literal zero memory retention from this bounded soak.
