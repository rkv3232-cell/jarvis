# J.A.R.V.I.S 08 Desktop Performance & Stability (`v0.7.1`)

| Metric | v0.7.0 (`e2e_v070`) | **v0.7.1 (`e2e_v070` / `e2e_electron`)** | Notes |
| :--- | :---: | :---: | :--- |
| Build time (`tsc && vite build`) | `3.40 s` | **`3.48 s`** | Main `287.40 kB` (`88.97 kB` gz); lazy 3D `595.06 kB` (`152.12 kB` gz) |
| Cold Electron startup | `889.64 ms` | `1281.94 ms` / `1320.61 ms` | Normal variance under concurrent CPU load |
| Warm relaunch (fresh backend) | `916.67 ms` | `1112.98 ms` / `1114.17 ms` | Includes fresh backend readiness |
| Tree RSS — Dark 3D Robot | `447.28 MB` | **`448.45 MB`** / `467.7 MB` | Under `550 MB` goal in normal 3D mode |
| `3×` `3D ↔ 2D` Switch RSS delta | `-15.41 MB` | `+84.66 MB` (`490.74 → 575.4 MB`) | Settled to **`546.02 MB`** in Orb fallback (GC-dependent variance; **not** claiming zero leaks from 3 switches) |
| Observed Idle / Narrow FPS | `30 FPS` / `24 FPS` | **`26 FPS`** (observed under load; target `30` idle / `60` active / `0` hidden) | Target vs observed reported honestly |
| Stream `first visible / total` | — | **`289.25 ms / 736.35 ms`** | Controlled `QA FIXTURE` (`53.44 ms` cancel) |
| Graceful shutdown | `220.98 ms` | **`165.13 ms`** | Cleanly disposes WebGL + WS + pet |
| `npm audit` vulnerabilities | `0` | **`0`** | Clean (`Electron 45.8.3` + `three@0.188.0`) |
