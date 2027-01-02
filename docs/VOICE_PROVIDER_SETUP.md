# JARVIS v1.0.0-rc2 — Voice Provider Setup

## Active OS-Native TTS (Zero Downloads, Zero Cost)
- **Provider:** `windows_sapi_tts` (`System.Speech.Synthesis`)
- **Readiness:** **`SYSTEM_NATIVE_READY`** + **`HINDI_VOICE_UNAVAILABLE`**
- **Installed Voices:** `Microsoft David Desktop` (`en-US`, Male), `Microsoft Zira Desktop` (`en-US`, Female). No native Hindi voice pack installed; `cloud_tts_ready: false` (Groq Orpheus offers English/Arabic only — no Hindi!).
- **Volume Guarantee:** Uses Web Audio `GainNode` only; Windows system volume & mute state stay untouched.

## Active Live Cloud STT (`GROQ` Free Tier Verified!)
- **Provider:** `groq_whisper_stt` (`whisper-large-v3-turbo`)
- **Credential:** Owner-authorized `GROQ_API_KEY` migrated securely into encrypted Windows DPAPI vault (`data/provider_secrets.dpapi`). Backup file untouched.
- **Readiness:** **`READY_VERIFIED`** (requires `privacy_mode: cloud_chat` **and** separate `explicitAudioConsent: true`!).
- **Verified Free-Tier Headers (Live Probe `2027-01-02`):** `x-ratelimit-limit-requests: 100` (`99` → `98` → `97` remaining — matches official Groq Free Tier `10 RPM / 100 RPD`, `30 min/hr`, `2 hr/day`).
- **Auto Language / Prompt Biasing:** Omits forced `language` on `"auto"` / `"hi-IN"` Hinglish turns and supplies technical prompt hints (`JARVIS, RAM, CPU, GPU, API, JSON, SQL, HTTP, Python, RAJ PC, Hinglish.`).

## Blocked / Held Voice Providers
- **Sarvam AI (`sarvam_stt` / `sarvam_tts`):** Key present in backup env, **`BLOCKED_UNCONFIRMED_COST`** (previous `HTTP 402` credits exhausted — strictly NOT retried).
- **Windows SAPI Recognizer (`windows_sapi_stt`):** `en-US` only (`MS-1033-80-DESK`), not used for Hinglish dictation.
- **Edge-TTS:** Disabled by default (unofficial endpoint).
- **Voice Cloning:** **`ON HOLD`**. **Wake Word:** **`DISABLED_POLICY`**. **Local Whisper/Piper/Kokoro:** **`DISABLED`**.
