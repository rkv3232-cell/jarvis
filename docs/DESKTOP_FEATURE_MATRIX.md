# J.A.R.V.I.S 08 Desktop Feature Matrix (v0.6.0)

| Feature | Status | Backend Route / Mechanism | Notes |
| :--- | :---: | :--- | :--- |
| J.A.R.V.I.S 08 Vector Canvas Orb (7 states) | **Working** | `VoiceCoreVisualizer.tsx` | `idle/listening/thinking/executing/speaking/success/error` + Low-CPU & hidden pause |
| Multiline Command Input + Shortcuts | **Working** | `Enter` send, `Shift+Enter` newline, `Ctrl+1..5`, `Esc` | Window-scoped safe shortcuts only |
| Empty Command Safe Rejection | **Working** | Client validation + backend `422` | Honest alert without crashing |
| Chat History + Conversation Switcher | **Working** | `GET /api/conversations`, `/api/conversations/{id}` | Scoped to authenticated owner |
| Chat Search + No-Match State | **Working** | Client filter with `[data-testid="chat-no-match"]` | Honest `"No matching messages found"` |
| Document Attachments (7 formats) | **Working** | `POST /api/documents/analyze` (5 MB max) | Real file bytes (base64), ref citations, prompt-injection note |
| Target Selector (`AUTO/LAPTOP/PC/MOBILE`) | **Working** | `POST /api/chat` & `/api/commands` | Offline PC shows warning banner; **never** falls back to Laptop |
| Task Center + Filters + Events + Cancel | **Working** | `/api/tasks`, `/events`, `/cancel` | Shows independent `VerificationEvidence` before `COMPLETED` |
| Scoped Memory Save & Restart Recall | **Working** | `POST /api/memory`, `GET /api/memory/search` | Persists in SQLite across full app relaunch |
| Skills & Honest Capability Explorer | **Working** | `GET /api/skills` | `10` local / **`7/10` `full_capability_ready`**, lists missing capabilities |
| Providers, Channels & Adapters Status | **Working** | `/api/providers/capabilities`, `/api/channels/status`, `/api/adapters/status` | Zero secret values exposed |
| Settings + Dark/Light Theme Persistence | **Working** | Electron `userData` JSON (`jarvis_desktop_prefs.json`) | Zero tokens stored in prefs |
| `HUD`, `Dock`, `Focus`, `Cockpit` Modes | **Working** | CSS grid/flex + `mode-*` class | Responsive narrow-window stack |
| Floating Desktop Pet (HUD Companion) | **Working** | `electron/hud.html` + `hud.js` + `hudPreload.cjs` | `Open`, `Mute`, `Stop` buttons synced with orb state |
| Emergency Stop | **Working** | `jarvis:emergency-stop` IPC | Cancels active JARVIS-owned tasks only |
| Streaming SSE AI Responses | **Partial** | `POST /api/chat/stream` (backend ready) | Renderer currently uses `/api/chat`; SSE UI reader queued for Phase 06B-2 |
| Voice Mic / TTS | **On Hold / Deferred** | Cloud-only policy | Voice cloning ON HOLD; zero local voice models installed |
| Private Camera / Silent Capture | **Disabled (Policy)** | Intentionally removed from IPC | Strict privacy guardrail |
