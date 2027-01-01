# Next Engineering Phase (`v0.8.1` — Multi-Model Free Quality Benchmark & RAJ PC Cutover)

## Completed in `v0.8.0` (Phase 06B-7)
- Live **OpenRouter** (`liquid/lfm-3-1.7b:free`, `windows_dpapi` vault) verified end-to-end inside Electron `45.8.3` (**`LIVE_API` + `LIVE_E2E`**)!
- Root-caused & fixed `EMPTY_RESPONSE` (`max_tokens=16 → 192`), `secret_store` sharing, `attempted_error` preservation, inline SSE errors, `Retry-After` cooldown, and `FreeModelRouter`.
- Refined original 3D **J.A.R.V.I.S 08** robot (`108` meshes / `85` geometries, larger head & eyes, 4-finger hands, dual-ring chest core, instant `Close-Up` zoom snap).
- Eliminated rapid `3D ↔ 2D` GPU RSS climb (`+127.95 MB → +9.10 MB`, peak `560.75 → 436.27 MB`, **`contextCount === 1`**).
- Restored **HUD Overview** tab (IST clock, `Weather UNCONFIGURED`, real `C:\`/`D:\` disk & RAM/CPU telemetry, Device Mesh, Scheduler, Voice `ON HOLD`, Camera `OFF (LOCKED)`, Discover Free Models).

## Recommended Next Phase (`v0.8.1` / RAJ PC Online)
1. Optionally probe higher-budget (`max_tokens=512–768`) Hinglish quality on `nvidia/nemotron-3.5-lightning:free`, `z-ai/glm-5.3:free`, and `google/gemma-4-31b-it:free` to add a stronger zero-cost Hinglish alternative alongside `liquid/lfm-3-1.7b:free`.
2. Optional free Groq key (`gsk_...`) added via **Config (`Ctrl+5`) → AI Providers** for ultra-low-TTFT fallback when OpenRouter returns HTTP `429`.
3. Optional weather API (Open-Meteo zero-key opt-in!) behind explicit user location confirmation.
4. RAJ PC online cutover: portable `.exe` build on `E:`, dual-machine `Laptop ↔ RAJ PC` live execution, optional cloud STT/TTS push-to-talk, and single Telegram receiver activation.
