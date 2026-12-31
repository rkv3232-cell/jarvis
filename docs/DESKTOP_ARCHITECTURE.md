# J.A.R.V.I.S 08 Desktop Architecture (`desktop/`, v0.6.0)

## Design Principle
**Zero second brain.** `desktop/` is a thin, hardened Electron + React + TypeScript + Vite shell connected strictly to the existing FastAPI `core/api.py` backend (`v0.5.1`). Business logic, policy enforcement (`L1–L4`), `TaskJournal`, `DeviceRegistry`, and independent verification remain inside the Python core.

## Component Map
```text
desktop/
  electron/
    main.cjs         # Hardened Electron main process (holds JARVIS_CORE_TOKEN in memory only)
    preload.cjs      # Restricted contextBridge (`window.jarvisApi`)
    hudPreload.cjs   # Restricted companion pet bridge (`window.jarvisHud`)
    hud.html + hud.js # Floating desktop pet (Open / Mute / Emergency Stop)
  src/
    types.ts         # 1:1 typed contracts matching FastAPI routes
    services/jarvisClient.ts  # Request IDs, idempotency keys, timeouts, offline errors
    components/VoiceCoreVisualizer.tsx  # Reconstructed J.A.R.V.I.S 08 2D Canvas Orb (7 states)
    components/panels/ChatPanel.tsx     # Multiline chat, search, no-match, doc attach, Cloud toggle
    components/panels/TasksPanel.tsx    # Task Center, filters, evidence viewer, events, cancel
    components/panels/MemorySkillsPanel.tsx # Scoped memory CRUD + honest 10-skill matrix
    components/panels/SettingsPanel.tsx # Theme, HUD/Dock/Focus/Cockpit, Low-CPU, Pet, Safety
    App.tsx          # Layout modes, target selector (AUTO/LAPTOP/PC/MOBILE), banners, shortcuts
    styles.css       # Lightweight dark/light glass HUD (zero heavy blur/CDN bloat)
```

## Security Model
- `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true` on **both** Main and Pet windows.
- `JARVIS_CORE_TOKEN` stays strictly inside `main.cjs` memory — **never** sent to renderer or `localStorage`.
- Allowlisted IPC HTTP proxy (`ALLOWED_ROUTE_PATTERNS` in `main.cjs`) blocks arbitrary URLs/paths (`..`, non-HTTP).
- Strict CSP header + `will-navigate` + `setWindowOpenHandler` deny popups/external navigation.
- **Private camera OFF** (`ensureCameraServer` removed), **zero silent screen capture**, **no global disruptive shortcuts**.
- Original backups (`D:\Agent anti\build\backups\*`) remain 100% read-only untouched.

## Resource Optimization (Laptop: 8 GB RAM, i5-10300H, GTX 1650)
- Zero Three.js/`.glb` GPU overhead — uses pure 2D `<canvas>` J.A.R.V.I.S 08 Vector Orb.
- Production renderer bundle: **`260.85 kB` JS (`80.96 kB` gzip) + `5.97 kB` CSS**.
- Automatic `requestAnimationFrame` pause when window is minimized, `document.hidden`, or **Low-Resource Mode** is ON.
- Lightweight `15 s` visible-only task refresh (no tight polling loops).
