# J.A.R.V.I.S 08 Desktop Feature Matrix (v0.6.2)

| Feature | Status | Backend Route / Mechanism | Notes |
| :--- | :---: | :--- | :--- |
| Electron `45.8.3` Security Hardening | **Working** | `contextIsolation`, `sandbox: true`, `nodeIntegration: false` | `npm audit` **`47 → 0`** vulnerabilities |
| Genuine Progressive SSE Streaming | **Working** | `POST /api/chat/stream` → `main.cjs` → `ChatPanel` | Proven in Electron `45.8.3` (`218.78 ms` first visible vs `804.57 ms` total; `24.95 ms` cancel) |
| Real-Time `WS /ws/tasks` Push | **Working** | RFC 6455 Node client in `main.cjs` | Bearer header, bounded backoff, dedup, snapshot sync |
| Provider Availability & Last OK Time | **Working** | `ChatPanel` pill (`Cloud Ready: X/Y`) + `Last OK:` | Accurate distinction between Local/Cloud/Document/Error |
| Copy Response & Retry Last | **Working** | `ChatPanel` inline buttons | Clipboard copy + safe conversational retry |
| Conversation Rename | **Working** | `POST /api/conversations/{id}/rename` | Actor-scoped SQLite persist, allowlisted IPC |
| Auto-Scroll + Manual Preservation | **Working** | `ChatPanel` scroll threshold (`80 px`) | Preserves manual reading position |
| Attachment Processing Progress | **Working** | `ChatPanel` `doc-processing-indicator` | Real file bytes (`7` formats) |
| Extensible `AvatarRenderer` Interface | **Ready** | `desktop/src/components/avatar/` | `11/11` states synchronized; `2D Canvas Orb` active, `3D` slot reserved for Phase 06B-4 |
| Emergency Stop (`RUNNING` Worker) | **Working** | `app.state.active_workers` + `POST /api/tasks/{id}/cancel` | Halts synthetic worker ticks immediately, survives restart |
| Offline PC Guard | **Working** | `target=PC` | Zero local executor call, zero sandbox marker creation |
| Safe Win32 UIA QA Editor | **Working** | `TasksPanel` → `windows_uia.py` | Independently verified (`windows_uia_controller`) |
| Live Cloud AI Generation | **Blocked** | `providers/` ready | `GROQ`/`OPENROUTER` missing; `GEMINI` `INVALID_CREDENTIALS` (`HTTP 400 API_KEY_INVALID`) |
| Private Camera / Voice Cloning | **Disabled / On Hold** | Policy locked | Zero local AI/OCR/voice models |
