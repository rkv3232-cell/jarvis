# J.A.R.V.I.S 08 Desktop Performance (`v1.0.0-rc4`)

## Soak Breakdown (`tests/e2e_soak_stability.py`, Real Electron `45.8.3`, `14/14 PASS`)

| Window | Total Tree MB | Main MB | Renderer MB | GPU MB | Other MB | Procs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline** (3D Robot ready, lazy audio/browser) | **`424.54`** | `109.77` | `104.64` | `162.71` | `47.41` | **`4`** |
| Switch `10` (`3D ↔ 2D`) | `509.04` | `114.25` | `116.23` | `231.12` | `47.44` | `4` |
| Switch `20` | `510.49` | `114.70` | `115.83` | `232.50` | `47.46` | `4` |
| Switch `30` | `513.00` | `114.88` | `116.41` | `234.24` | `47.46` | `4` |
| After `20×` Companion cycles | `514.52` | `116.46` | `116.37` | `234.21` | `47.49` | `4` |
| After `15×` Theme changes | `522.80` | `117.03` | `123.24` | `235.01` | `47.52` | `4` |
| After `100` Local chat turns (`0.90s`) | `527.03` | `119.68` | `124.70` | `235.12` | `47.52` | `4` |
| **Peak / End of Workload** | **`529.43`** | `119.74` | `127.94` | `234.22` | `47.53` | `4` |
| **Post-Settling** *(+2.0 s idle GC)* | **`504.87`** | `119.51` | `126.55` | `211.28` | `47.53` | **`4`** |

## Key Latency Summary (`v1.0.0-rc4`)
- **Cold startup:** **`462.28 ms`** (`electron`) | `465.47 ms` (`soak`) | `547.69 ms` (`3d`)
- **Warm relaunch:** `504.08 ms` (`electron`) | `532.70 ms` (`soak`) | `538.10 ms` (`3d`)
- **Graceful shutdown:** **`69.90 ms`** (`electron`) | `111.25 ms` (`3d`) | `112.06 ms` (`soak`) | **`0` leaked children**
- **Stream First Visible / Total / Cancel:** **`152.44 ms`** / `762.90 ms` / `55.11 ms`
- **Real Calculator GUI (`real_calculator`):** **`2401.04 ms`** (verify `1442.40 ms`)
- **Public Docs Browser (`docs.python.org`):** **`3106.04 ms`** (`0` errors)
- **Split Cancellation (`cancel_proof`):** Signal **`0.009–0.037 ms`**, Stop **`0.0 ms`** (checkpoint), Cleanup **`687–735 ms`** (Chromium), **`0` actions after cancel**
- **Screen Vision v2 (`workflow_d_v2`):** **`587.61 ms`** (`120×80` crop + `78.62%` pixel diff + a11y + discard)
- **Observed 3D FPS:** **`60 FPS`** (`soak` & `v100rc4_02..04` screenshots) | **`idle_cpu_pct: 0.0%`**
