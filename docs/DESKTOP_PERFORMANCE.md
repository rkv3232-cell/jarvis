# J.A.R.V.I.S 08 Desktop Performance & Stability (`v0.7.2`)

| Metric | v0.7.1 | **v0.7.2 (`e2e_soak_stability` / `e2e_v070` / `e2e_electron`)** | Notes |
| :--- | :---: | :---: | :--- |
| Build time (`tsc && vite build`) | `3.48 s` | **`3.99 s`** | Main `288.45 kB` (`89.27 kB` gz); lazy 3D `595.06 kB` (`152.12 kB` gz) |
| Cold Electron startup | `1281.94 ms` | `1225.78 ms` / `1354.71 ms` | Includes isolated backend boot |
| Warm relaunch (fresh backend) | `1112.98 ms` | `1165.22 ms` / `1186.51 ms` | Persisted pet bounds & renderer restored |
| Baseline Tree RSS (3D Robot) | `448.45 MB` | **`401.11 MB`** (`soak`) / `445.29 MB` (`v070`) | `main 106.79`, `renderer 98.58`, `gpu 148.27`, `other 47.47` (`4` procs) |
| `30×` `3D ↔ 2D` Switch RSS | *Not run* | `401.11 → 560.75 MB` peak (`523.14 MB` settled) | GPU process rose `+127.95 MB` during rapid remounts; reclaimed `-40.50 MB` when settled — see [STABILITY_SOAK_REPORT.md](STABILITY_SOAK_REPORT.md) |
| `100` Local Chat Turns | *Not run* | **`1.65 s`** (`16.5 ms`/turn, `+5.35 MB`) | Zero cloud calls |
| Idle Root CPU % (1 s) | — | **`0.0%`** | Main Electron process |
| Observed 3D FPS | `26 FPS` | **`35 FPS`** (`97` meshes) | Real `requestAnimationFrame` sample in `e2e_soak_stability.py` |
| Stream `first visible / total` | `289.25 / 736.35 ms` | **`339.98 / 767.73 ms`** | Controlled `QA FIXTURE` (`82.71 ms` cancel) |
| Graceful shutdown | `165.13 ms` | **`161.19 ms` / `250.18 ms`** | **`0`** remaining child processes after shutdown |
| `npm audit` vulnerabilities | `0` | **`0`** | Clean (`Electron 45.8.3` + `three@0.188.0`) |
