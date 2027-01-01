# JARVIS v0.7.1 — Known Limitations & Honest Blockers

1. **Live Cloud AI (`LIVE_API` — `BLOCKED`):** `GROQ_API_KEY` & `OPENROUTER_API_KEY` missing. `GEMINI_API_KEY` (`len=14`, `starts_with_AIza=False`) returns **`INVALID_CREDENTIALS` (`HTTP 400 API_KEY_INVALID`)**. Zero paid calls attempted.
2. **Extended Memory Leak Soak Not Yet Run:** `3×` rapid `3D ↔ 2D` switching varied across runs (`-82 MB` to `+84.66 MB` depending on Chromium GC timing, settling to `546.02 MB`); do not claim zero memory leaks from 3 switches alone.
3. **Voice / Mic & Camera:** Voice cloning **ON HOLD** (`audioLevel=0`, `micActive=false`); private camera **OFF**.
4. **RAJ PC Offline & External Agents:** Cross-machine `Laptop ↔ RAJ PC` live execution, Hermes/OpenClaw trials, live Telegram polling, and portable `.exe` packaging (`electron-builder`) await RAJ PC coming online.
5. **CLI Audit Tools:** `gh` CLI and `pip-audit` are not installed on Laptop (`npm audit` is **`0`** vulnerabilities).
