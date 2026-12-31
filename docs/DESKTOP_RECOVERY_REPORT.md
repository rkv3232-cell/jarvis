# Desktop Source Recovery Report (Prompt 06A Part 9)

## Verdict: **PARTIAL-TO-STRONG SOURCE RECOVERED (in local backups)**
- **Original active location (`D:\AI-Assistant-App`):** Missing build/source files (only `node_modules\electron\dist` remnants remain; `0` `.tsx`/`.cjs`/`.html` source hits).
- **Recovered backup snapshots found inside approved project folder `D:\Agent anti\build\backups\`:**
  1. `pre-omega\code_snap\ai_app_electron\` — `main.cjs` (`12.3 KB`), `preload.cjs` (`2.7 KB`), `hud.html` (`3.1 KB`), `hudPreload.cjs` (`0.3 KB`), `desktopBridge.cjs` (`39.5 KB`)
  2. `pre-omega\code_snap\ai_app_src\` — **`App.tsx` (`29.7 KB`)**, `main.tsx`, `index.css`, `types.ts`, `BottomCommandBar.tsx`, `LeftCommandDock.tsx`, `LeftVisionPanel.tsx`, `RightContextHUD.tsx`, **`VoiceCoreVisualizer.tsx` (`23.7 KB`)**, all drawers (`Browser`, `Camera`, `Chat`, `CodeWorkspace`, `CommandOs`, `Memory`, `Settings`, `System`, `Tasks`), desktop shell (`DesktopCanvas`, `NativeDesktopShell`, `WindowManager`, `Taskbar`, `StartMenu`, `ControlCenter`, `NotificationCenter`, `useDesktopStore.ts`), and 7 mini-apps (`BuiltInBrowserApp`, `FileManagerApp`, `SystemMonitorApp`, etc.)
  3. `pre-omnivision\desktop_ui\` — updated `electron/{main.cjs, hud.html}` + `src/` (`FusionControlPanel.tsx`, `IntentValidationPanel.tsx`, `Omega300Panel.tsx`, `OmegaCommandPanel.tsx`)
  4. `pre-itachi-skydive-pack\` — latest `main.cjs` (`15.6 KB`), `hud.html` (`4.7 KB`)

## Missing Pieces
- `package.json`, `tsconfig.json`, `vite.config.*`, `index.html` (Vite entry shell) were **not** present in `code_snap`.
- **No external `.glb` / `.gltf` 3D robot model files found** — `App.tsx` line 601 explicitly uses a **60 FPS vector HTML5 `<canvas>` orb (`VoiceCoreVisualizer.tsx`)**, not a licensed 3D `.glb` mesh!

## API Compatibility With `v0.5.1`
- **Breaking mismatch detected:** Recovered `main.cjs` line 464 calls legacy routes like `/api/omega/omnivision/emergency-stop` on old `brainUrl`.
- **Required mapping for future Desktop Phase:** Rebind to `v0.5.1` endpoints (`/api/chat`, `/api/chat/stream`, `/api/commands`, `/api/tasks`, `/api/tasks/{id}/cancel`, `/api/devices`, `/api/skills`, `/api/channels/status`, `/api/adapters/status`, `WS /ws/tasks`) with Bearer auth (`JARVIS_CORE_TOKEN`).
- **Privacy note:** Keep `CameraDrawer` disabled by default (private camera **OFF**) and do NOT wire legacy `omnivision` auto-uploads.

## Provenance & Recommended Strategy
- **Provenance:** First-party user-owned React/Electron source snapshots (no third-party `.glb` assets found; verify npm dependency licenses when recreating `package.json`).
- **Recommended Strategy:** **DO NOT rebuild from scratch.** In a dedicated Desktop phase on RAJ PC, scaffold a clean minimal Vite + Electron `package.json` inside `desktop/` in the official `jarvis` repo, selectively migrate the recovered `App.tsx`, `VoiceCoreVisualizer.tsx`, `ChatDrawer`, `TasksDrawer`, `SystemDrawer`, `MemoryDrawer`, and `SettingsDrawer`, and wire strictly to `core/api.py` `v0.5.1`.
- **No UI rebuild was started during Prompt 06A** per scope guard.
