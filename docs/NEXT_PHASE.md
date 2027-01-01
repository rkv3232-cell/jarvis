# Next Phase Plan — Phase 08 Voice Assistant Architecture (`v1.0.0-alpha`)

## Completed in `v0.9.0` (Phase 07)
- **Cloud Privacy Fix (`core/cloud_privacy.py`):** Default `local_only`, `private_session`, secret/OTP/Aadhaar regex block, outbound recorder proof across `/api/chat` and `/api/chat/stream`, zero auto-enabling in `App.tsx`.
- **12-Request Zero-Cost Benchmark & Multi-Model Router:** Proved `nvidia/nemotron-3.5-lightning:free` (`reasoning:false` non-stream, **`863 ms`**, **`87/100`**) vs preserved default `liquid/lfm-3-1.7b:free` (`68/100`). Added 12-category `intelligent_router.py` + `ModelCapabilityRegistry`.
- **Safe Markdown Chat UI & Model Intelligence HUD:** Zero-dependency XSS-proof `SafeMarkdown.tsx` (tables, highlighted code, `Copy Code`, blocked `javascript:` links, escaped `<script>`), `You / Edit`, `Details / Regen / Copy`, amber `PRIVATE SESSION • LOCAL` 3D state.
- **Consistent Soak & Verification:** **`79/79` pytest**, **`5/5` non-live `v0.9.0` UI E2E**, **`14/14` soak (`58 FPS`, `407.30 → 477.83 → 470.63 MB`)**, **`13/13` 3D E2E**, **`18/18` core Electron E2E**.

## Recommended Phase 08 — Cloud-First Voice Assistant Architecture (Zero Local Models)
1. **Push-to-Talk Audio Capture (Explicit Consent Only):** Hold hotkey or UI Mic button in Electron (`micActive=true` ONLY while pressed — zero always-on background listening!). Feed real RMS amplitude into `Robot3DRenderer` `audioLevel` for genuine lip-sync.
2. **Cloud STT Adapter Boundary:** Add replaceable `voice/stt_base.py` supporting approved free/credits-verified Indian-accent Hinglish STT (Sarvam / Groq Whisper when key configured) — never local Whisper on 8 GB laptop.
3. **Lightweight Free TTS (`edge-tts` / Browser SpeechSynthesis opt-in):** Sanitize markdown/code/emojis before speaking Hinglish cleanly (never read `*`, `` ` ``, or emoji names!). Voice cloning remains **ON HOLD**.
4. **Live Re-verification of OpenRouter Streaming (`reasoning` fix):** Run 2 bounded live requests confirming `openrouter_provider.py` streaming works cleanly after omitting `reasoning: false` on `stream=True`.
5. **RAJ PC Online Cutover:** Dual-machine live test, portable `.exe` packaging on `E:`, optional zero-key Open-Meteo weather (with explicit location opt-in), and single Telegram receiver activation.
