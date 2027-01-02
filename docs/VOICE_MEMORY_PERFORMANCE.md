# JARVIS v1.0.0-rc2 — Voice Memory & Process-Tree Performance

## Root Cause Found in Phase 08 (`590.72 MB` vs `407.30 MB`)
`desktop/src/voice/voiceController.ts` called `navigator.mediaDevices.enumerateDevices()` inside `useEffect([cfg.connected])` on **startup**, which caused Chromium to immediately spawn its persistent **audio/media utility processes** (`procs: 4 → 6`, `other: ~47 MB → 232–243 MB`) before the user ever touched voice!

## Fixes Implemented in `v1.0.0-rc2`
1. **Strict Lazy Mic Enumeration:** Removed startup `refreshMics()` (`enumerateDevices()`) — executes ONLY when the user clicks `Refresh` in Settings or activates `Mic`.
2. **Lazy Engine Construction:** `AudioCaptureEngine` and `AudioPlaybackEngine` are constructed strictly on first voice interaction (zero `AudioContext` on cold startup!).
3. **Idle `AudioContext` Release (`3s`):** `AudioPlaybackEngine.scheduleIdleClose()` clears decoded audio buffers, disconnects `GainNode`/`AnalyserNode`, and calls `ctx.close()` 3 seconds after playback stops or finishes.
4. **Preserved WebGL Context Reuse:** Persistent Three.js canvas kept intact (`contextCount === 1`).

## Before vs After Measurement (`tests/e2e_v100rc2_live_and_ram.py`, Real Electron `45.8.3`)

| Window | `v1.0.0-rc1` (Before) | `v1.0.0-rc2` (After) | Delta | Procs | Main | Renderer | GPU | Audio Util | Other | Backend Py |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Cold startup (no voice)** | `590.72 MB` | **`383.24 MB`** | **`-207.48 MB`** | **`4`** | `106.30` | `98.80` | `149.74` | **`0.00 MB`** | `28.40` | `78.57` |
| **First voice playback** | N/A | **`515.57 MB`** | Inside `500–550 MB` target! | `5` | `111.98` | `111.79` | `172.32` | `91.03` | `28.45` | `81.68` |
| **Post-voice idle (+4.5s)** | N/A | **`497.08 MB`** | `-18.49 MB` vs playback | `5` | `112.41` | `105.00` | `160.14` | `91.06`* | `28.46` | `80.54` |
| **After `3D ↔ 2D ↔ 3D` switch** | `674.03 MB` (post-soak) | **`528.87 MB`** | **`-145.16 MB`** | `5` | `111.76` | `106.07` | `191.51` | `91.06`* | `28.46` | `80.54` |

*\*Honest Note:* Once a user triggers voice playback for the first time, Chromium keeps its `AudioService` utility process warm (`~91 MB`) until app exit even after `AudioContext.close()`. Cold startup without voice now uses **`0.00 MB` audio utility** and **`383.24 MB`** total — even lighter than `v0.9.0` (`407.30 MB`)!
