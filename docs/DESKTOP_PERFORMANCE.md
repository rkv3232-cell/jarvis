# J.A.R.V.I.S 08 Desktop Performance (`v1.0.0-rc3`)

## Soak Breakdown (`tests/e2e_soak_stability.py`, Real Electron `45.8.3`, `14/14 PASS`)

| Window | Total Tree MB | Main MB | Renderer MB | GPU MB | Other MB | Procs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline** (3D Robot ready, lazy audio/browser) | **`423.75`** | `106.93` | `105.98` | `163.07` | `47.78` | **`4`** |
| Switch `10` (`3D ↔ 2D`) | `502.11` | `111.23` | `117.49` | `225.57` | `47.82` | `4` |
| Switch `20` | `507.12` | `111.95` | `119.71` | `227.63` | `47.84` | `4` |
| Switch `30` | `507.09` | `111.54` | `120.14` | `227.57` | `47.84` | `4` |
| After `20×` Companion cycles | `505.55` | `114.16` | `116.07` | `227.42` | `47.89` | `4` |
| After `15×` Theme changes | `517.11` | `114.72` | `126.38` | `228.12` | `47.89` | `4` |
| After `100` Local chat turns (`0.93s`) | `522.14` | `117.38` | `128.70` | `228.17` | `47.89` | `4` |
| **Peak / End of Workload** | **`524.06`** | `117.20` | `131.51` | `227.45` | `47.91` | `4` |
| **Post-Settling** *(+2.0 s idle GC)* | **`502.67`** | `116.94` | `132.09` | `205.74` | `47.91` | **`4`** |

## Key Latency Summary (`v1.0.0-rc3`)
- **Cold startup:** `523.99 ms` (`electron`) | `568.87 ms` (`3d`) | `621.67 ms` (`soak`)
- **Warm relaunch:** `483.29 ms` (`3d`) | `538.41 ms` (`electron`) | `547.75 ms` (`soak`)
- **Graceful shutdown:** `121.92 ms` (`soak`) | `130.61 ms` (`electron`) | `218.48 ms` (`3d`) | **`0` leaked children**
- **Stream First Visible Chunk / Total / Cancel:** **`149.62 ms`** / `771.75 ms` / `52.09 ms`
- **Local `ActionCancellationController` signal:** **`0.008 ms`**
- **Workflow A (Win32 QA Editor + SHA-256) / Workflow C (Playwright QA):** **`186.58 ms`** / **`2791.59 ms`**
- **Observed 3D FPS:** **`56 FPS`** (`soak`) / **`59 FPS`** (`v100rc3_03`) | **`idle_cpu_pct: 0.0%`**
- **Lazy Loading Confirmed:** Neither Playwright Chromium nor Chromium's `AudioService` utility starts on cold launch (`procs: 4` baseline!).
