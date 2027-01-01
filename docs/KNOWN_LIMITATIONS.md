# JARVIS v0.8.0 — Known Limitations & Honest Blockers

1. **Free-Tier Rate Limits & Model Size Quality:**
   - OpenRouter free models return HTTP **`429 RATE_LIMITED`** under rapid burst calls (seen on turn 2 of first `v0.8.0` live run, and on `z-ai/glm-5.3:free` / `google/gemma-4-26b-a4b-it:free`).
   - `liquid/lfm-3-1.7b:free` is fast and accurate on arithmetic (`14+28=42`) & core CS concepts, but its 1.7B Hinglish phrasing can produce occasional quirky words (e.g. `(baadam)`/`(bhit)`).
   - `nvidia/nemotron-3.5-lightning:free` & `recursive/flint-v1.1:free` hit `finish_reason="length"` with empty visible text at `max_tokens=160`.
   - Zero paid fallback is enabled; `groq_cloud` and `gemini_cloud` remain unconfigured/invalid in `providers_config.json`.
2. **GPU Settled Memory Note:** Rapid `30×` `3D ↔ 2D` remount GPU RSS climb is fixed (`+127.95 MB → +9.10 MB`, `contextCount === 1`, peak `436.27 MB`). Settled total/GPU rose slightly (`436.27 → 476.80 MB`, GPU `167.04 → 193.60 MB`) after minimize/restore + tab cycles — still `-42.12 MB` GPU lower than `v0.7.2`, without claiming literal zero memory retention.
3. **Weather, Voice & Vision:** Weather is honestly `UNCONFIGURED` (no weather API). Voice cloning is **ON HOLD** (`micActive=false`). Private camera & continuous screen capture are **OFF (LOCKED)**.
4. **RAJ PC Offline & External Agents:** Cross-machine `Laptop ↔ RAJ PC` live execution, Hermes/OpenClaw installs, live Telegram polling, and portable `.exe` packaging (`electron-builder`) await RAJ PC coming online.
5. **Original `D:\Agent anti\build\backups` Source Folder:** Not present on disk during `v0.8.0` audit (referenced read-only via `docs/DESKTOP_RECOVERY_REPORT.md`); restored HUD panels were implemented cleanly against verified `v0.8.0` backend routes.
