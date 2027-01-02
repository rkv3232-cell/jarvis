# JARVIS v1.0.0-rc2 — Voice Privacy Policy

1. **Default `local_only`:** Cloud AI and cloud speech are strictly OFF by default.
2. **Separate Audio Egress Consent:** Text `cloud_chat` does **NOT** authorize microphone audio upload. Cloud STT (`groq_whisper_stt` or `sarvam_stt`) requires BOTH `privacy_mode: cloud_chat` **AND** explicit `explicitAudioConsent: true` (or one-shot approval inside `private_session`).
3. **Microphone Starts OFF & Zero Background Listening:** No `getUserMedia` or `enumerateDevices()` runs on startup (`v1.0.0-rc2` lazy fix!). Immediate `track.stop()` on stop/cancel/max cap/error/unmount.
4. **Zero Raw Audio Retention:** `retain_raw_audio: false` — PCM buffers live strictly in RAM during a single request and are discarded immediately after.
5. **No Context Leakage to Speech Providers:** Only the single audio clip (and optional short technical prompt hint) is sent to STT — never conversation history, personal memory, documents, or telemetry.
6. **Sensitive Speech Redaction:** `voice/speech_formatter.py` suppresses API keys, OTPs, passwords, and Aadhaar-like numbers before TTS synthesis.
7. **Recursive Loop Prevention:** TTS playback never starts or unlocks the microphone.
8. **Locked Features:** Wake word `DISABLED_POLICY`, voice cloning `ON HOLD`, private camera `OFF`, continuous screen capture `OFF`, Sarvam HTTP `402` respected, Aadhaar UCL strictly untouched.
