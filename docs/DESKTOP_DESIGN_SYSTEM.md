# J.A.R.V.I.S 08 — Desktop Design System (`v0.7.0`)

## Themes & Color Tokens (`desktop/src/styles.css`)
- **Dark Graphite & Midnight-Blue (Default):** `--bg: #070b14`, stage radial `#13223b → #060a12`, `--surface: rgba(11,17,30,0.96)`, `--accent: #00e5ff`, `--accent-2: #38bdf8`, `--ok: #34d399`, `--warn: #fbbf24`, `--danger: #f87171`.
- **Soft Light Theme:** `--bg: #eef2f6`, stage radial `#ffffff → #dce5f0`, `--surface: #ffffff`, `--text: #0f172a`, `--accent: #0284c7`.

## 6 Distinct Layouts
1. **`hud` (Normal Assistant):** Balanced 3D stage + left dock (`68px`) + right panel (`440px`).
2. **`focus` (Focus Mode):** Full-width 3D robot stage only (`Esc` returns to `hud`).
3. **`cockpit` (Cockpit Mode):** Expanded `54%` right panel for Task Center / Skills / Memory.
4. **`minimal` (Minimal Mode):** Dock hidden, compact `280px` robot column + wide content panel.
5. **`conversation` (Conversation Mode):** Wide reading space for long Hindi/Hinglish/code answers.
6. **`companion` (Compact Companion Mode):** Vertical stacked layout for narrow panes (`@media max-width: 820px` auto-adapts with zero pill clipping).

## Honesty & Typography Rules
- All telemetry pills come strictly from live backend `/api/system/status`, `/api/devices`, `/api/skills`, and `window.__jarvisAvatarDebug.fps`.
- UI clearly distinguishes `ONLINE v0.7.0` (local core), `WS: CONNECTED`, `Cloud: 0/3 ready` (cloud unconfigured), and `PC offline` warning banners.
