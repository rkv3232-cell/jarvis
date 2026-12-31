# J.A.R.V.I.S 08 Desktop Feature Matrix (v0.6.1)

| Feature | Status | Backend Route / Mechanism | Notes |
| :--- | :---: | :--- | :--- |
| Genuine Progressive SSE Streaming | **Working** | `POST /api/chat/stream` → `main.cjs` → `ChatPanel` | Incremental deltas, `TTFT` badge, `Stop Gen` button, `buffered` fallback label |
| Real-Time `WS /ws/tasks` Push | **Working** | RFC 6455 Node client in `main.cjs` | Bearer header, bounded backoff (`1–15 s`), dedup, snapshot reconcile, polling fallback only when disconnected |
| Conversation Continuity & Name Recall | **Working** | `ConversationEngine` + `IntentRouter` | Name save/recall, previous task status, PC offline truth, shorten follow-up |
| Safe Win32 UIA QA Editor Button | **Working** | `TasksPanel` → `POST /api/commands` → `windows_uia.py` | Verified independently in `TaskJournal` (`verified_by=windows_uia_controller`) |
| Task Center Evidence Viewer | **Working** | Reads nested `task.evidence` | Shows `verified_by`, `summary`, green/amber pass status |
| Emergency Stop | **Working** | Aborts active SSE streams + cancels active tasks | Independently verified `READY → cancelled` in `TaskJournal` |
| Offline PC Guard | **Working** | `target=PC` | Backend honestly blocks (`blocked`/`waiting_for_device`); zero Laptop fallback |
| Document Attachments (7 formats) | **Working** | `POST /api/documents/analyze` | Real file bytes, citations, conflict/injection flags |
| Scoped Memory + Full Backend Restart | **Working** | SQLite FTS5 + Preferences | Survives fresh backend process restart + Electron relaunch |
| Dark/Light Theme & 4 Modes | **Working** | Electron `userData` JSON | `HUD`, `Dock`, `Focus`, `Cockpit` + Low-CPU pause |
| Floating Companion Pet | **Working** | `electron/hud.html` | `Open`, `Mute`, `Stop` synced with orb |
| Live Cloud AI Generation | **Blocked** | `providers/` ready | `GROQ`/`OPENROUTER` missing; `GEMINI` discovery returned `PROVIDER_UNAVAILABLE` |
| 3D Robot `.glb` Avatar | **Not Recoverable** | `docs/AVATAR_RECOVERY.md` | `0` `.glb/.gltf` assets in approved backups; 2D Canvas Orb preserved |
| Private Camera / Voice Cloning | **Disabled / On Hold** | Policy locked | Zero local AI/OCR/voice models |
