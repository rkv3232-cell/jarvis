# JARVIS v1.0.0-rc1 — Voice Provider Setup

## Active OS-Native TTS (Zero Downloads, Zero Cost)

- **Provider:** `windows_sapi_tts` (`System.Speech.Synthesis`)
- **Status:** **`SYSTEM_NATIVE_READY`** (offline, zero network calls, zero local AI model downloads)
- **Discovered Voices on This Laptop:**
  - `Microsoft David Desktop` (`en-US`, Male)
  - `Microsoft Zira Desktop` (`en-US`, Female)
- **Volume Guarantee:** Playback volume uses Web Audio `GainNode` strictly inside the Electron app. Windows system volume and mute state are never modified.
- **Optional Hindi Voice Pack:** Windows Settings → Time & language → Speech → Add voices (`Hindi - India`) enables native Devanagari SAPI pronunciation without installing third-party AI weights.

## Cloud STT Providers (Currently `LIVE_STT: BLOCKED`)

| Provider | Env Var | Current State | Action Needed |
| :--- | :--- | :--- | :--- |
| **Sarvam AI (Saarika Hindi/Hinglish)** | `SARVAM_API_KEY` | Key present in env, **`BLOCKED_UNCONFIRMED_COST`** (previously returned `HTTP 402`) | Confirm active free/paid credits before enabling `zero_cost_verified=True`; never bypass policy |
| **Groq Whisper (`whisper-large-v3-turbo`)** | `GROQ_API_KEY` | `UNCONFIGURED` | Add free-tier Groq key via secure env only if desired; never commit keys to Git |
| **Windows SAPI STT** | OS built-in | `en-US` recognizer only (`MS-1033-80-DESK`); no Hindi pack | Not used for Hinglish dictation |

## Disabled / Held Voice Providers

- **Edge-TTS (`EdgeTTSOptInAdapter`):** Disabled by default (unofficial endpoint, requires explicit owner opt-in).
- **Sarvam TTS:** Blocked (`zero_cost_verified=False`, prior `HTTP 402`).
- **Voice Cloning:** **`ON HOLD`** per owner instruction.
- **Local Whisper / Piper / Kokoro / Wake-Word Weights:** **`DISABLED`** (zero large model downloads on 4 GB VRAM / 8 GB RAM laptop).

> Never paste API keys into chat, screenshots, `localStorage`, or tracked files.
