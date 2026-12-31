# JARVIS v0.6.1 — Known Limitations & Honest Blockers

1. **Live Cloud AI (`LIVE_API` — `BLOCKED`):** `GROQ_API_KEY` & `OPENROUTER_API_KEY` absent. `GEMINI_API_KEY` is present (`GEMINI_MODEL` absent) but read-only `discover_models()` returned `PROVIDER_UNAVAILABLE`. Zero paid calls attempted.
2. **RAJ PC Offline:** Cross-machine physical `Laptop ↔ RAJ PC` `WS /ws/node` execution awaits RAJ PC coming online.
3. **External Agents Not Installed on Laptop:** `Hermes`, `OpenClaw`, `OpenSky`, `Open Skydive`, `NOCA`, `NemoClaw`, `OpenShell` remain adapter boundaries only.
4. **Live Telegram Polling Not Run:** Credentials absent; single-receiver safety enforced.
5. **Original 3D Robot Avatar Not Recoverable:** `0` `.glb/.gltf/.fbx/.obj` assets exist in approved local backups (`docs/AVATAR_RECOVERY.md`); fast 2D Canvas J.A.R.V.I.S 08 Orb remains active.
6. **Portable `.exe` Packaging Deferred:** Launch via `scripts/start_desktop.ps1`; `electron-builder` packaging best done on RAJ PC (`E:` `132+ GB` free).
7. **Voice Cloning & Private Camera:** Intentionally **ON HOLD** / **OFF**; zero local AI/OCR/voice models.
8. **Electron Memory Footprint:** Multi-process Chromium tree is `401.62 MB` RSS (normal for Electron 35 on Windows; Low-Resource Mode pauses orb rendering).
