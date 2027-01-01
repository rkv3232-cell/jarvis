# Next Phase Plan — Phase 09 Desktop Cloud Prompt Fix, RAJ PC Cutover & Production QA (`v1.0.0`)

## Completed in `v1.0.0-rc1` (Phase 08)
- **Live OpenRouter Streaming Fix Re-Verified (`REQ 1 & 2/4`):** `liquid/lfm-3-1.7b:free` (`15` chunks, `2689 ms`) & `nvidia/nemotron-3.5-lightning:free` (`6` chunks, `5691 ms`) — Phase 07 HTTP `400` resolved!
- **Full Modular Voice Subsystem (`voice/` + `desktop/src/voice/`):** Strict WAV validation, 20 Hz real RMS envelope, speech formatter secret/OTP/Aadhaar/emoji/MD redaction, separate `explicitAudioConsent` gate (`retain_raw_audio: false`), monotonic `VoiceCancellationRegistry`, real **Windows SAPI `System.Speech` TTS**, Web Audio `GainNode` + `AnalyserNode` (`600ms` decode timeout + `40ms` pump), editable transcript preview, `VoiceSettingsSection`, `ChatPanel` Voice Bar, real 3D robot `audioLevel` lip-sync (`peak=0.0964`, `sync: analyser`).
- **Verification:** **`87/87` pytest**, **`4/4` non-live `e2e_v100`**, **`5/5` non-live `e2e_v090`**, **`13/13` 3D E2E**, **`18/18` Electron E2E**, **`14/14` soak (`56 FPS`, `0` leaked procs)**.

## Phase 09 Priorities (Path to True `v1.0.0` Production Release)
1. **Desktop Streaming Reasoning Budget Fix:** Add a compact chat system prompt mode + explicit `buffered (reasoning: false)` fallback option for OpenRouter reasoning models so desktop chat replies succeed reliably in `<1.5s` without burning `1024` hidden thinking tokens.
2. **Computer-Use & Safe Automation Architecture (RAJ PC Primary):** Evaluate & integrate an approved **isolated** computer-use adapter behind `PolicyEngine` + `TaskTruthEngine` (never bypassing verification or running destructive commands unapproved). Keep laptop focused on lightweight UI/HUD + control.
3. **Optional STT Activation (When Credits Confirmed):** Confirm active Sarvam or free-tier Groq Whisper key to unlock live Hindi/Hinglish voice dictation (`LIVE_STT`).
4. **Electron Utility Process Trim:** Lazy-enumerate audio devices only when `Config` opens or `Mic` is clicked to see if baseline tree RAM drops back closer to `~410–450 MB`.
5. **RAJ PC Online Cutover:** Dual-machine live mesh test (`LAPTOP` ↔ `RAJ PC`), single Telegram receiver activation, optional zero-key weather, and signed portable `.exe` packaging on `E:`.
