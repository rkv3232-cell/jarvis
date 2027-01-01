# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v1.0.0-rc1`** *(Voice Integration Candidate — Electron `45.8.3` + Three.js `0.188.0` + Windows DPAPI Vault + OS-Native Windows SAPI Voice)* — Modular **Voice Subsystem** (`voice/` + `desktop/src/voice/`, real WAV PCM RMS + Web Audio `AnalyserNode` 3D robot lip-sync `peak=0.0964`, strict secret/OTP/Aadhaar/emoji speech redaction, separate `explicitAudioConsent` gate, `mic_default: OFF`, `retain_raw_audio: false`), **Live OpenRouter Streaming Re-Verified** (`liquid` `15` chunks & `nemotron` `6` chunks — HTTP `400` fixed!), **`87/87` pytest**, **`4/4` non-live `e2e_v100`**, **`5/5` non-live `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron**, **`14/14` soak (`56 FPS`)**.  
> **Model & Voice Locks:** **Zero local AI model downloads**. Paid APIs disabled. `LIVE_STT: BLOCKED` (credits unconfirmed), wake-word `DISABLED_POLICY`, voice cloning `ON HOLD`, private camera `OFF`.

## Quick Launch
```powershell
.\scripts\desktop_doctor.ps1
.\scripts\start_desktop.ps1 -Port 8788
.\scripts\stop_desktop.ps1
```

## Key Docs
- [PHASE_08_VOICE_TEST_REPORT.md](docs/PHASE_08_VOICE_TEST_REPORT.md) | [VOICE_ARCHITECTURE.md](docs/VOICE_ARCHITECTURE.md) | [VOICE_PROVIDER_SETUP.md](docs/VOICE_PROVIDER_SETUP.md) | [VOICE_PRIVACY.md](docs/VOICE_PRIVACY.md)
- [VOICE_COMMAND_MATRIX.md](docs/VOICE_COMMAND_MATRIX.md) | [WAKE_WORD_FEASIBILITY.md](docs/WAKE_WORD_FEASIBILITY.md) | [ROBOT_AUDIO_SYNC.md](docs/ROBOT_AUDIO_SYNC.md)
- [PHASE_07_TEST_REPORT.md](docs/PHASE_07_TEST_REPORT.md) | [CLOUD_PRIVACY_POLICY.md](docs/CLOUD_PRIVACY_POLICY.md) | [AI_MODEL_SCORECARD.md](docs/AI_MODEL_SCORECARD.md) | [MULTI_MODEL_ROUTING.md](docs/MULTI_MODEL_ROUTING.md)
- [DESKTOP_PERFORMANCE.md](docs/DESKTOP_PERFORMANCE.md) | [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md)
