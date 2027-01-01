# J.A.R.V.I.S 08 — Floating Desktop Companion (`v0.7.0`)

Upgraded `desktop/electron/{hud.html,hud.js,hudPreload.cjs,main.cjs}` into a lightweight miniature animated **J.A.R.V.I.S 08** robot companion (**zero duplicate WebGL context**, zero extra GPU VRAM).

## Implemented Capabilities
- **Miniature Robot Design:** White ceramic rounded head & torso, dark glossy visor, blinking cyan eyes, glowing dual antennas (full top headroom), chest core synced with real backend states (`idle`, `thinking`, `executing`, `streaming`, `success`, `error`, `waiting_approval`, `offline`).
- **Frameless Transparent Window (`228 × 252 px`):** Draggable with persistent `petX` / `petY` coordinates and multi-monitor bounds clamping (`screen.getAllDisplays()`).
- **Controls & Recovery:** Speech bubble caption, real task progress bar, compact quick-command bar (`jarvis-hud:command` → main app `handleSendChat`), **Open**, **Mute**, **Hide**, and **Stop** (Emergency Stop).
- **Settings Toggles:** Always-on-Top, Safe Click-Through (recoverable directly from Settings → Floating Desktop Companion), and Left/Right Screen-Edge Docking.
- **Security:** `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, zero global cursor/screen capture, zero secrets in companion window.
