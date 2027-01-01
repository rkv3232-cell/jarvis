# JARVIS v0.9.0 — Known Limitations & Honest Blockers

1. **Streaming + `reasoning: {enabled: false}` Live Re-test Pending Budget:** In `v0.9.0`, `stream=true` combined with `reasoning: {"enabled": false}` returned HTTP `400` on OpenRouter (REQ 11 & 12). Code is fixed (`openrouter_provider.py` now omits `reasoning: false` when `stream=True`), verified via unit test — live streaming re-verification awaits Phase 08 budget (we strictly respected the `12/12` cap!).
2. **Small Benchmark Sample Size:** `AI_MODEL_SCORECARD.md` covers 2 synthetic prompts across top free candidates (`12` total live requests); `gemma-4-31b-it:free`, `particle-1:free`, and `glm-5.3:free` hit HTTP `429 RATE_LIMITED`. Not a comprehensive global ranking.
3. **Free-Tier Reasoning Token Overhead:** Default reasoning on free models can consume `385–768+` tokens before producing visible text.
4. **Memory Settling Note:** `30×` `3D ↔ 2D` GPU RSS stayed flat (`+11.56 MB`), while minimize/restore + tab cycles raised post-settling total tree RAM from `407.30` to `470.63 MB` (`+63.33 MB`). Do not claim zero memory retention.
5. **Weather, Voice, Vision & RAJ PC:** Weather `UNCONFIGURED`, voice cloning `ON HOLD`, private camera & continuous screen capture `OFF`, Telegram disabled, RAJ PC offline, Groq/Gemini unconfigured/invalid.
