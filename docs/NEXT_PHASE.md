# Next Engineering Phase (Phase 06B-2 & Live RAJ PC Cutover)

## Completed in `v0.6.0` (Prompt 06B-1)
- Reconstructed **`desktop/`** (React 19 + TypeScript + Vite + hardened Electron `35.7.5`) preserving the authentic **J.A.R.V.I.S 08 Vector Canvas Orb** (`7` states + Low-CPU/hidden pause).
- Strict Electron security (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, allowlisted IPC proxy, zero tokens in renderer/`localStorage`, private camera OFF).
- Detected corrupt old `D:\AI-Assistant-App` Electron skeleton (`resources.pak` missing); installed healthy official `electron@35.7.5` inside `desktop/` with caches strictly on `D:`.
- Added single-entry scripts: `scripts/desktop_doctor.ps1`, `scripts/start_desktop.ps1`, `scripts/stop_desktop.ps1`.
- Verified **`61/61` pytest PASS**, **`16/16` `.ps1` `PARSE_ERRORS=0`**, and **`18/18` real Electron `35.7.5` E2E PASS** + **7 sanitized screenshots** (`docs/DESKTOP_SCREENSHOTS/`, gitignored).

## Recommended Phase 06B-2 Work
1. Wire progressive **SSE streaming** (`POST /api/chat/stream`) directly into `ChatPanel.tsx`.
2. Add optional **WebSocket `/ws/tasks`** push updates inside `main.cjs` (replacing 15s visible polling).
3. Add **portable Windows `.exe` packaging** (`electron-builder`) on RAJ PC where disk space is abundant (`E:` `132+ GB` free).
4. Add **safe QA-only Windows action button** (`run_external_qa_editor_flow`) in `TasksPanel.tsx` behind explicit L2 endpoint.
5. Complete **live RAJ PC E2E**, **free-tier cloud smoke test**, **Hermes MCP trial**, and **single live Telegram cutover**.
