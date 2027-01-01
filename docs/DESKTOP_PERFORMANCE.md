# J.A.R.V.I.S 08 Desktop Performance Report (`v0.7.0`)

| Metric | v0.6.2 (`Electron 45`, 2D Orb) | **v0.7.0 (`Electron 45`, 3D Robot)** | Goal / Note |
| :--- | :---: | :---: | :--- |
| Main JS bundle (initial) | `269.59 kB` (`83.54 kB` gz) | **`278.39 kB` (`86.29 kB` gz)** | 2D Orb startup pays ZERO 3D cost |
| Lazy 3D chunk (`Robot3DRenderer`) | — | **`594.77 kB` (`152.03 kB` gz)** | `three@0.188.0`, 0 runtime deps |
| Build time (`tsc && vite build`) | `2.53 s` | **`3.40 s`** | 0 TS errors |
| Cold Electron startup | `1331.88 ms` | **`889.64 ms`** | Fast lazy-loaded start |
| Warm relaunch (fresh backend) | `913.74 ms` | **`916.67 ms`** | Under 1 s |
| Tree RSS — Dark 3D Robot Mode | `370.89 MB` (2D) | **`447.28 MB`** | **UNDER `550 MB` goal!** |
| RSS delta (`3×` `3D ↔ 2D` switch) | — | **`-15.41 MB`** (`559.52 → 544.11 MB`) | Zero memory leak on disposal |
| Idle FPS (visible 3D robot) | — | **`30 FPS`** (verified on HUD pill) | Active states burst up to `60 FPS` |
| Narrow-window / Low-CPU FPS | — | **`10–24 FPS` / `0 FPS` hidden** | Hardware-friendly throttling |
| Graceful shutdown | `127.48 ms` | **`220.98 ms`** | Full WebGL + WS + stream cleanup |
| `npm audit` vulnerabilities | `0` | **`0`** | Clean after adding `three@0.188.0` |
| Real 3D scene complexity | — | **`97` meshes / `77` geometries** | Articulated procedural hierarchy |
