# JARVIS v1.0.0-rc1 — Voice Command Matrix

All voice transcripts pass through the **Editable Transcript Preview** card (owner can review/edit/discard before sending) and then execute through the **same** unified `ConversationEngine` + `PolicyEngine` + `TaskJournal` + `TaskTruthEngine` pipeline as typed chat.

| Control / Flow | Route | Privacy Gate | Current Status | Evidence |
| :--- | :--- | :--- | :---: | :--- |
| `Test Voice` (Settings) | `POST /api/voice/speak` → `windows_sapi_tts` | Local OS-native (always allowed) | **Live verified** | `LIVE_E2E` (`e2e_v100`) |
| `Speak` button on assistant message | `POST /api/voice/speak` → `windows_sapi_tts` | Local OS-native | **Implemented** | `ISOLATED_TEST` + UI wired |
| `Auto-speak Replies` (default OFF) | Triggered on stream `done` when enabled | Respects `ttsOutputMode` | **Implemented** | Unit/UI wired |
| `Pause` / `Resume` / `Stop Voice` | Web Audio `AudioPlaybackEngine` | Local | **Live verified** | `LIVE_E2E` (`audioLevel -> 0`) |
| `Push-to-Interrupt` (`Mic` while speaking) | `TurnGuard.invalidate()` + `POST /api/voice/cancel` | Local | **Locally tested** | `ISOLATED_TEST` |
| `Emergency Stop` (`STOP`) | Cancels active tasks **and** voice playback/mic | Local | **Implemented** | UI + IPC wired |
| Speech Formatter (secret/emoji/MD strip) | `voice/speech_formatter.py` | Prevents secret speech | **Locally tested** | `ISOLATED_TEST` (`pytest`) |
| `Mic` capture & WAV encode | `AudioCaptureEngine` (`16 kHz` mono PCM) | Default OFF, `retain_raw_audio: false` | **Locally tested** | Code + UI verified (unattended real mic not activated) |
| Cloud STT (`Sarvam` / `Groq Whisper`) | `POST /api/voice/transcribe` | `cloud_chat` + `explicitAudioConsent` | **Blocked** | `MOCKED` PASS; `LIVE_STT` **`BLOCKED`** (cost unconfirmed / prior `402`) |
| Continuous Wake Word ("Hey JARVIS") | None (policy disabled) | Always-on mic disallowed | **Disabled** | See `WAKE_WORD_FEASIBILITY.md` |
| Voice Cloning | None | Owner hold | **ON HOLD** | Policy lock |
