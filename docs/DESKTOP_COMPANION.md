# J.A.R.V.I.S 08 — Floating Desktop Companion (`v0.7.2`)

Upgraded `desktop/electron/{hud.html,hud.js,hudPreload.cjs,main.cjs}` into a lightweight miniature animated **J.A.R.V.I.S 08** robot companion (**zero duplicate WebGL context**, zero extra GPU VRAM).

## Implemented Capabilities
- **Miniature Robot Design:** White ceramic rounded head & torso, dark glossy visor, blinking cyan eyes, glowing dual antennas (full top headroom), chest core synced with real backend states (`idle`, `thinking`, `executing`, `streaming`, `success`, `error`, `waiting_approval`, `offline`).
- **Frameless Transparent Window (`228 × 252 px`):** Draggable with persistent `petX` / `petY` coordinates and multi-monitor bounds clamping (`screen.getAllDisplays()`).
- **Controls & Recovery:** Speech bubble caption, real task progress bar, compact quick-command bar (`jarvis-hud:command` → main app `handleSendChat`), **Open**, **Mute**, **Hide**, and **Stop** (Emergency Stop against real `RUNNING` worker tasks).
- **Settings Toggles & OS Inspection IPC (`v0.7.2`):** Always-on-Top, Safe Click-Through (recoverable directly from Settings → Floating Desktop Companion), Left/Right Screen-Edge Docking, explicit `{x, y}` repositioning, and **`jarvis:pet:inspect`** IPC returning live OS window bounds, `alwaysOnTop`, `clickThrough`, `open`, `count`, `visible`, and `muted` state.
- **Security:** `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, zero global cursor/screen capture, zero secrets in companion window.

## OS-Level Verification (`v0.7.2`, `tests/e2e_soak_stability.py`)
All 8 companion OS checks **PASS**: no duplicate windows (`count === 1`), reposition (`110, 120`), `alwaysOnTop` toggle, right edge dock (`x > 500`), click-through toggle & recovery, mute toggle + Emergency Stop halting real `RUNNING` worker, clean hide, `20×` open/close cycles flat RSS, and bounds persisted across Electron restart.
