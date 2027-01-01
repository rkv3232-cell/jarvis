# JARVIS v1.0.0-rc1 — Current Progress Checkpoint (Phase 08 Integration Candidate)

- **Version:** Desktop + Core **`v1.0.0-rc1`** (`Electron 45.8.3` + `Three.js 0.188.0` + `windows_dpapi` Vault + OS-Native Windows SAPI Voice)
- **Status:** Voice integration candidate (`v1.0.0-rc1`) — **not** full production release ready until Phase 09 desktop cloud-prompt optimization, `LIVE_STT` activation, and RAJ PC dual-machine QA complete.
- **Key `v1.0.0-rc1` Achievements:**
  - **Live Streaming Re-Verification (`4/4` cap respected):** Direct API `stream=true` PASS on both `liquid/lfm-3-1.7b:free` (`15` chunks, `2689 ms`) & `nvidia/nemotron-3.5-lightning:free` (`6` chunks, `5691 ms`). Desktop full `SOUL.md` stream revealed `liquid` reasoning consumes `512`/`1024` tokens (`EMPTY_RESPONSE`).
  - **Modular Voice Subsystem (`voice/` + `desktop/src/voice/`):** Real Windows SAPI WAV TTS (`Microsoft David Desktop`, `Zira`), real PCM RMS envelope + Web Audio `GainNode` (system volume untouched) + `AnalyserNode` (`peak=0.0964`, `sync: analyser`), secret/OTP/Aadhaar/emoji speech redaction, strict WAV validation, separate `explicitAudioConsent` gate (`retain_raw_audio: false`), monotonic push-to-interrupt cancellation, `VoiceSettingsSection`, `ChatPanel` Voice Bar + editable transcript, Emergency Stop voice abort.
  - **Verification:** `npm run build` (`0` errors), **`87/87` pytest**, **`4/4` non-live `e2e_v100`**, **`5/5` non-live `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron**, **`14/14` soak (`56 FPS`, `590.72 → 675.21 → 674.03 MB`, `0` leaked procs)**.
