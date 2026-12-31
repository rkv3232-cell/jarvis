# J.A.R.V.I.S 08 Desktop Performance Report (v0.6.1 Before vs After)

| Metric | v0.6.0 (06B-1) | v0.6.1 (06B-2) | Change / Note |
| :--- | :---: | :---: | :--- |
| Build time (`tsc && vite build`) | `2.35 s` | **`1.60 s`** | Faster |
| Renderer JS bundle | `260.85 kB` (`80.96 kB` gz) | **`264.16 kB`** (`81.88 kB` gz) | `+3.3 kB` for SSE + WS + UIA button |
| Cold Electron startup | `1530.8 ms` | **`1001.8 ms`** | Improved (`-34.5%`) |
| Warm relaunch (fresh backend + app) | — | **`1647.36 ms`** | Includes fresh backend readiness |
| Full Electron tree RSS | `405.2 MB` | **`401.62 MB`** | Slightly lower even with live WS + SSE |
| Chat SSE roundtrip (RAM query) | — | **`194.38 ms`** (`TTFT 82 ms`) | Incremental streaming IPC |
| Graceful shutdown | `133.93 ms` | **`163.05 ms`** | Cleanly closes WS + aborts streams |
| IPC stability (`10× /health`) | — | **10/10 PASS** | Zero leaks / errors |
| Python Core RSS | `55.66 MB` | `55.66 MB` | Zero regression |
