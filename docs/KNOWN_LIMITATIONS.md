# JARVIS v0.7.2 — Known Limitations & Honest Blockers

1. **Live Cloud AI (`LIVE_API` — `BLOCKED`):** `GROQ_API_KEY` & `OPENROUTER_API_KEY` missing. `GEMINI_API_KEY` (`len=14`, `starts_with_AIza=False`) returns **`INVALID_CREDENTIALS` (`HTTP 400 API_KEY_INVALID`)**. Zero paid calls attempted.
2. **GPU Process RSS Growth on Rapid `3D ↔ 2D` Remounts (Measured in `v0.7.2` Soak):** Over `30` rapid WebGL unmount/remount cycles, Chromium `gpu-process` climbed `148.27 → 276.22 MB` (`+127.95 MB`, total peak `560.75 MB`) before settling to `235.72 MB` (`523.14 MB` total). Companion cycling (`20×`), theme toggling (`15×`), and `100` local chats remained flat. Tracked for persistent-canvas / `WEBGL_lose_context` tuning in Phase 06B-7 — do **not** claim zero GPU memory retention.
3. **Voice / Mic & Camera:** Voice cloning **ON HOLD** (`audioLevel=0`, `micActive=false`); private camera **OFF**.
4. **RAJ PC Offline & External Agents:** Cross-machine `Laptop ↔ RAJ PC` live execution, Hermes/OpenClaw trials, live Telegram polling, and portable `.exe` packaging (`electron-builder`) await RAJ PC coming online.
5. **CLI Audit Tools:** `gh` CLI and `pip-audit` are not installed on Laptop (`npm audit` is **`0`** vulnerabilities).
6. **Minor Test-Run Ordering Note:** `e2e_electron_runner.py` (`18/18`) and `e2e_v070_3d_runner.py` (`13/13`) ran in `v0.7.2` immediately prior to the 2-line `intent_router.py`/`conversation_engine.py` patch; `pytest -q` (`75/75`) and `e2e_soak_stability.py` (`14/14`) ran cleanly post-patch.
