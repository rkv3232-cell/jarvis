# JARVIS v0.6.0 — Known Limitations & Honest Blockers

1. **RAJ PC Offline:** Cross-machine physical `Laptop ↔ RAJ PC` `WS /ws/node` execution awaits RAJ PC coming online.
2. **External Agents Not Installed on Laptop:** `Hermes`, `OpenClaw`, `OpenSky`, `Open Skydive`, `NOCA`, `NemoClaw`, `OpenShell` remain adapter boundaries only.
3. **Live Cloud AI Blocked:** `GROQ`/`OPENROUTER` keys missing; `GEMINI` free-tier model unconfirmed; zero paid API usage enabled.
4. **Live Telegram Polling Not Run:** Credentials absent; single-receiver safety enforced.
5. **Streaming SSE UI Reader Pending (Phase 06B-2):** Backend `/api/chat/stream` is ready; desktop renderer currently uses `/api/chat`.
6. **Desktop Packaging (Portable `.exe`):** Runs cleanly via `scripts/start_desktop.ps1` using `desktop/node_modules/electron/dist/electron.exe`; `electron-builder` NSIS/portable packaging deferred to Phase 06B-2 to avoid large extra downloads on `C:`/`D:`.
7. **Voice Mic / TTS & Camera:** Voice cloning **ON HOLD**, private camera **OFF**, zero local AI/OCR/voice models.
8. **Old `D:\AI-Assistant-App` Skeleton Corrupt:** Missing `resources.pak` & `chrome_100_percent.pak`; doctor/launcher now explicitly verify `resources.pak` before trusting any Electron binary.
9. **Electron Memory Footprint:** Full Electron 35 multi-process tree measures `405.2 MB` RSS (normal for Chromium; Low-Resource Mode pauses orb rendering when idle/hidden).
