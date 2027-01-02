# JARVIS v1.0.0-rc3 — Known Limitations & Honest Blockers

1. **Cloud Vision Understanding = `BLOCKED`:** One-shot local window preview, earliest protected-target blocking, SHA-256 hash, and before/after pixel diff are live-verified. Cloud vision upload remains blocked because no zero-cost vision provider is authorized/verified yet.
2. **OpenSky Runtime Absent on Laptop:** Only `config/opensky.yaml.template` and `ExternalCUAAdapter("opensky")` boundary exist locally (`TEMPLATE_ONLY_MISSING_CHECKOUT`). Evaluate on RAJ PC.
3. **Calculator UWP Keystrokes (`WF-B`):** Preserves user's open Calculator context — does not send blind GUI keystrokes into UWP Calc (`gui_keystrokes_sent: false`). Arithmetic check `458 × 24 = 10992` passed isolated.
4. **Streaming Latency on `nemotron-3.5-lightning:free`:** Verified `AUTO` desktop routing (`2/2` PASS) took `10.6–14.0 s` under `stream=true` because reasoning cannot be disabled when streaming on OpenRouter (non-stream `reasoning:false` in Phase 07 was `863 ms`).
5. **Voice Gaps:** Native human Hindi STT `NOT_RUN`, native Hindi SAPI voice pack unavailable (`HINDI_VOICE_UNAVAILABLE`), Sarvam `HTTP 402` respected, Groq LLM `model_eligibility: "unknown"`.
6. **Held / Offline Features:** Wake-word `DISABLED_POLICY`, voice cloning `ON HOLD`, private camera `OFF`, continuous screen capture `OFF`, Telegram disabled, weather unconfigured, Gemini invalid, RAJ PC offline.
