# J.A.R.V.I.S 08 Desktop Performance — Consistent Measurement Windows (`v1.0.0-rc1`)

## Soak Breakdown (`tests/e2e_soak_stability.py`, Real Electron `45.8.3`, `14/14 PASS`)

| Window | Total Tree MB | Main MB | Renderer MB | GPU MB | Other MB | Procs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline** (3D Robot ready) | **`590.72`** | `107.54` | `98.88` | **`152.03`** | `232.27` | `6` |
| Switch `10` (`3D ↔ 2D`, persistent canvas) | `609.85` | `111.88` | `98.73` | `166.86` | `232.39` | `6` |
| Switch `20` | `627.02` | `112.71` | `99.46` | `171.38` | `243.47` | `6` |
| Switch `30` | `625.64` | `112.27` | `98.61` | **`171.34`** | `243.43` | `6` |
| After `20×` Companion open/close cycles | `626.32` | `115.01` | `97.49` | `170.29` | `243.54` | `6` |
| After `15×` Theme changes | `627.06` | `115.67` | `97.57` | `170.29` | `243.54` | `6` |
| After `100` Local chat turns (`1.51 s`) | `630.38` | `118.45` | `98.21` | `170.19` | `243.54` | `6` |
| **End of Workload / Peak** *(after min/restore + nav)* | **`675.21`** | `117.70` | `117.88` | `196.11` | `243.52` | `6` |
| **Post-Settling** *(+2.0 s idle GC)* | **`674.03`** | `117.44` | `120.21` | **`192.86`** | `243.52` | `6` |

## Additional Metrics (`v1.0.0-rc1`)
- Cold startup: **`947.61 ms`** (`e2e_soak`) | **`907.99 ms`** (`e2e_v070_3d`) | **`1067.42 ms`** (`e2e_electron`)
- Warm relaunch: **`1107.28 ms`** (`e2e_soak`) | **`878.76 ms`** (`e2e_v070_3d`) | **`1023.13 ms`** (`e2e_electron`)
- Graceful shutdown: **`188.28 ms`** (`e2e_soak`) | **`121.33 ms`** (`e2e_v070_3d`) | **`104.17 ms`** (`e2e_electron`)
- Observed 3D FPS: **`56 FPS`** (`108` meshes / `85` geometries) | Idle root CPU: **`0.0%`**
- `e2e_v070_3d_runner.py` `3×` switch delta: **`-10.85 MB`**
- `e2e_electron_runner.py`: stream `349.02 / 901.55 ms`, cancel **`32.86 ms`**, chat roundtrip **`29.15 ms`**
- Windows SAPI TTS synthesis (`7.978s` WAV): **`3582.77 ms`** (`sync: analyser`, `peak_robot_audio_level: 0.0964`)
- Remaining child processes after quit: **`0`**

## Honest Memory Note (`v0.9.0` → `v1.0.0-rc1`)
- Main (`107.54 MB`), Renderer (`98.88 MB`), and GPU (`152.03 MB`) baselines match `v0.9.0` almost identically (`30×` switch GPU delta `+19.31 MB`).
- **Process Overhead Change:** `procs` rose from `4` → `6` and `other` rose from `~47 MB` → `232–243 MB` because Electron spawned Chromium's utility/audio subsystem processes alongside voice hooks (`useVoiceController`). That raised total tree baseline from `407.30` → **`590.72 MB`** (settled **`674.03 MB`**). Deferring `AudioContext` / media checks strictly until user action should be evaluated in Phase 09 if 8 GB laptop pressure rises.
