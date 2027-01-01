# J.A.R.V.I.S 08 Desktop Performance Report (v0.6.2 Before vs After)

| Metric | v0.6.0 (`Electron 35`) | v0.6.1 (`Electron 35`) | **v0.6.2 (`Electron 45.8.3`)** | Notes |
| :--- | :---: | :---: | :---: | :--- |
| Build time (`tsc && vite build`) | `2.35 s` | `1.60 s` | `2.53 s` | Includes `avatar/` & UX upgrades |
| Renderer JS bundle | `260.85 kB` | `264.16 kB` | `269.59 kB` (`83.54 kB` gz) | `+5.4 kB` for AvatarHost + UX |
| Cold Electron startup | `1530.8 ms` | `1001.8 ms` | **`1331.88 ms`** | Chromium 156 cold start |
| Warm relaunch (fresh backend + app) | — | `1647.36 ms` | **`913.74 ms`** | **`-44.5%` faster!** |
| Full Electron tree RSS | `405.2 MB` | `401.62 MB` | **`370.89 MB`** | **`-30.7 MB` RAM saved!** |
| Chat roundtrip (RAM query) | — | `194.38 ms` | **`10.05 ms`** | Direct IPC streaming path |
| Controlled stream first visible | — | — | **`218.78 ms`** / `804.57 ms` | `27.2%` of total (`ISOLATED_TEST`) |
| Stream `Stop Gen` cancel latency | — | — | **`24.95 ms`** | Immediate abort |
| Graceful shutdown | `133.93 ms` | `163.05 ms` | **`127.48 ms`** | Clean WS + stream teardown |
| IPC stability (`10× /health`) | — | `10/10` | **`10/10 PASS`** | Zero leaks / errors |
| `npm audit` vulnerabilities | `47` | `47` | **`0`** | Electron `45.8.3` resolved all |
