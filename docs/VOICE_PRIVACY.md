# JARVIS v1.0.0-rc1 — Voice Privacy Policy

## Non-Negotiable Guarantees

1. **Microphone Starts OFF:** The microphone never auto-activates on startup, tab switch, or backend reconnect. Capture calls `getUserMedia` strictly on explicit user click on the `Mic` button.
2. **Immediate Hardware Release:** `AudioCaptureEngine.release()` calls `track.stop()` on every media track immediately upon Stop, Cancel, silence timeout, 25s max cap, error, or unmount.
3. **Zero Raw Audio Retention (`retain_raw_audio: false`):** Recorded PCM buffers exist strictly in RAM for the single request and are discarded immediately after transcription or cancellation. Nothing is written to SQLite or disk.
4. **Separate Audio Egress Consent:** Enabling text `cloud_chat` does **NOT** grant microphone audio upload permission.
   - `local_only` → **Blocks** all cloud STT/TTS (`CLOUD_AUDIO_DISABLED_LOCAL_ONLY`).
   - `private_session` → **Blocks** all cloud audio unless explicit one-shot approval (`PRIVATE_SESSION_AUDIO_BLOCKED`).
   - `cloud_chat` + `explicitAudioConsent=false` (default) → **Blocks** cloud audio (`AUDIO_UPLOAD_CONSENT_REQUIRED`).
   - `cloud_chat` + `explicitAudioConsent=true` → Approved strictly for the current request.
   - OS-native `windows_sapi_tts` → Always local (`LOCAL_ALLOWED`); zero audio/text leaves the laptop.
5. **Sensitive Speech Redaction:** `voice/speech_formatter.py` detects API keys (`sk-...`, `gsk_...`), OTPs, passwords, and Aadhaar-like digit patterns and replaces the entire spoken string with a safe notice (`"Sensitive data detected. Security ke liye is response ko bolkar nahi padha jayega; chat screen par dekhein."`) so secrets are never spoken aloud.
6. **Locked Features:** Wake-word listening = `DISABLED_POLICY`, voice cloning = `ON HOLD`, private camera = `OFF`, continuous screen capture = `OFF`.
7. **Unattended QA Rule:** Automated tests never record the owner's real microphone — only synthetic PCM WAV fixtures are used.
