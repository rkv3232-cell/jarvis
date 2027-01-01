# J.A.R.V.I.S 08 Desktop Feature Matrix (`v0.7.0`)

| Feature | Status | Mechanism | Notes |
| :--- | :---: | :--- | :--- |
| Original Procedural 3D Robot (`J.A.R.V.I.S 08`) | **Working** | `three@0.188.0`, `Robot3DRenderer.tsx` | **`97` meshes / `77` geometries**, lazy-loaded (`152.03 kB` gz), grounded feet (`y=0`) |
| 14-State Animation Engine | **Working** | `RobotAnimationController.ts` + `AvatarStateController.ts` | Boot wave, breathing, blinking, cursor eye tracking, priority preemption |
| Renderer Switching + Fallback | **Working** | `AvatarHost.tsx` | `auto` / `robot-3d` / `canvas-orb-2d` + ErrorBoundary + WebGL context-loss fallback |
| Low-Resource 2D Canvas Orb | **Working** | `CanvasOrbRenderer.tsx` + `VoiceCoreVisualizer.tsx` | Fixed `ResizeObserver` redraw + single caption pill |
| 6 Professional Layouts | **Working** | `styles.css` | `hud`, `focus`, `cockpit`, `minimal`, `conversation`, `companion` + narrow responsive |
| Floating Mini-Robot Companion | **Working** | `electron/hud.html` + `main.cjs` | Zero duplicate WebGL, quick command bar, bounds clamp, click-through recovery, edge dock |
| Dark Graphite & Soft Light Themes | **Working** | Electron `userData` JSON | Studio 3-point lighting adapts per theme |
| Real Backend Sync (`WS` + `SSE`) | **Working** | `main.cjs` + `App.tsx` | `ONLINE`, `WS: CONNECTED`, `executing`, `waiting_approval`, `success` (verifier-only), `offline` |
| Safe Win32 UIA QA Editor | **Working** | `TasksPanel` → `windows_uia.py` | Independently verified (`windows_uia_controller`) |
| `npm audit` Security | **Clean** | Electron `45.8.3` + `three@0.188.0` | **`0` vulnerabilities** |
| Live Cloud AI Generation | **Blocked** | `providers/` ready | `GROQ`/`OPENROUTER` missing; `GEMINI` `INVALID_CREDENTIALS` |
| Live Voice / Mic Amplitude | **On Hold / Unavailable** | `micActive=false`, `audioLevel=0` | Never fakes speaking animation |
| Private Camera | **OFF** | Policy locked | Zero camera capture or face tracking |
