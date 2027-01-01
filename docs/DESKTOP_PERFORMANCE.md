# J.A.R.V.I.S 08 Desktop Performance & GPU Fix Comparison (`v0.7.2 → v0.8.0`)

## Root Cause & Fix
- **Problem in `v0.7.2`:** Toggling `3D Robot ↔ 2D Canvas Orb` unmounted and recreated `THREE.WebGLRenderer`, leaving Chromium ANGLE/WebGL contexts alive until GC (`gpu-process` climbed `+127.95 MB` across `30×` switches).
- **Fix in `v0.8.0`:** `AvatarHost.tsx` keeps `Robot3DRenderer` mounted (hidden with `display: none` and `active=false` pausing `rAF` at `0 FPS`) after first mount, reusing **1 persistent WebGL context** (`contextCount === 1`). Real unmount / WebGL error fallback calls `renderer.dispose()` + `renderer.forceContextLoss()`.

## Measured Soak Comparison (`tests/e2e_soak_stability.py`, Real Electron `45.8.3`)

| Metric | `v0.7.2` (Before Fix) | **`v0.8.0` (After Fix)** | Delta |
| :--- | :---: | :---: | :---: |
| 3D Robot Complexity | `97` meshes / `77` geos | **`108` meshes / `85` geos** | Refined |
| Baseline Total / GPU RSS | `401.11 / 148.27 MB` | `418.55 / 158.50 MB` | `+17.44 / +10.23 MB` |
| Switch `10` GPU RSS | `200.57 MB` | **`166.09 MB`** | **-34.48 MB** |
| Switch `20` GPU RSS | `249.11 MB` | **`166.09 MB`** | **-83.02 MB** |
| Switch `30` GPU RSS | **`276.22 MB` (`+127.95`)** | **`167.60 MB` (`+9.10`)** | **-108.62 MB (-92.9% climb!)** |
| Peak Total RSS (whole soak) | `560.75 MB` | **`436.27 MB`** | **-124.48 MB** |
| `e2e_v070` `3×` switch delta | `+97.40 MB` | **`+3.39 MB`** | **-96.5%!** |
| Final Settled Total / GPU RSS | `523.14 / 235.72 MB` | **`476.80 / 193.60 MB`** | **-46.34 / -42.12 MB** |
| `100` Local Chat Turns | `1.65 s` | **`1.51 s` (`15.1 ms`/turn)** | Faster |
| Cold / Warm Startup | `1354.71 / 1165.22 ms` | **`1010.02 / 1152.22 ms`** | Faster |
| Idle Root CPU % | `0.0%` | `1.6%` | Normal variance |
| Observed 3D FPS | `35 FPS` | **`39 FPS`** | **+4 FPS** |
| Remaining children after quit | `0` | **`0`** | Clean |

> **Honest Assessment:** Rapid `3D ↔ 2D` GPU remount growth is now flat (`166.09 → 166.09 → 167.60 MB`). Settled GPU rose modestly (`167.04 → 193.60 MB`) during minimize/restore + tab cycling (still `-42.12 MB` lower than `v0.7.2`), so we report exact figures without claiming literal zero memory retention.
