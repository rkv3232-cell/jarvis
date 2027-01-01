# JARVIS v0.7.0 — Known Limitations & Honest Blockers

1. **Live Cloud AI (`LIVE_API` — `BLOCKED`):** `GROQ_API_KEY` & `OPENROUTER_API_KEY` missing. `GEMINI_API_KEY` (`len=14`, `starts_with_AIza=False`) returns **`INVALID_CREDENTIALS` (`HTTP 400 API_KEY_INVALID`)**. Zero paid calls attempted.
2. **Real Voice / Microphone:** Not connected in `v0.7.0`; `micActive=false` and `audioLevel=0` so mouth animation never fakes speaking. Voice cloning remains **ON HOLD**.
3. **RSS During Rapid Switch Stress:** Normal 3D Dark Mode sits cleanly at **`447.28 MB`** (`< 550 MB` goal). Rapid `3×` `3D ↔ 2D` switching peaked at `559.52 MB` before settling down to `544.11 MB` (`-15.41 MB` delta, no leak).
4. **GitHub Dependabot API / `pip-audit`:** `gh` CLI and `pip-audit` are not installed on Laptop; local `npm audit` is **`0` vulnerabilities**.
5. **RAJ PC Offline & External Agents:** Dual-machine live `Laptop ↔ RAJ PC` test, Hermes/OpenClaw trial, live Telegram polling, and portable `.exe` packaging (`electron-builder`) await RAJ PC coming online.
6. **Private Camera:** Permanently **OFF** (zero camera-based face tracking).
