# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v1.0.0-rc2`** *(Integration Candidate — Electron `45.8.3` + Three.js `0.188.0` + Windows DPAPI Vault + Live Groq Free-Tier STT + OS-Native Windows SAPI TTS)* — Model-aware compact `PromptBuilder` (**fixes desktop `EMPTY_RESPONSE`**), honest single pre-output buffered fallback, **live Groq `whisper-large-v3-turbo` STT** (`100 RPD` Free Tier: EN `1.00`, Tech `0.80`), **lazy voice RAM optimization** (`383.24 MB` cold, `423.71 → 549.66 → 473.85 MB` soak, **`60 FPS`**), **`153.72 ms` first visible stream chunk** (`9.6×` faster), **`94/94` pytest**, **`4/4` `e2e_v100`**, **`5/5` `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron**, **`14/14` soak**.  
> **Locks:** Zero local AI model downloads. Paid APIs disabled. Native Hindi TTS (`HINDI_VOICE_UNAVAILABLE`), native human Hindi STT (`NOT_RUN`), wake-word `DISABLED_POLICY`, voice cloning `ON HOLD`, private camera `OFF`.

## Quick Launch
```powershell
.\scripts\desktop_doctor.ps1
.\scripts\start_desktop.ps1 -Port 8788
.\scripts\stop_desktop.ps1
```

## Key Docs
- [PHASE_09A_TEST_REPORT.md](docs/PHASE_09A_TEST_REPORT.md) | [PROMPT_OPTIMIZATION.md](docs/PROMPT_OPTIMIZATION.md) | [CLOUD_INTELLIGENCE.md](docs/CLOUD_INTELLIGENCE.md) | [VOICE_MEMORY_PERFORMANCE.md](docs/VOICE_MEMORY_PERFORMANCE.md)
- [VOICE_PROVIDER_SETUP.md](docs/VOICE_PROVIDER_SETUP.md) | [VOICE_CONVERSATION_EVIDENCE.md](docs/VOICE_CONVERSATION_EVIDENCE.md) | [VOICE_PRIVACY.md](docs/VOICE_PRIVACY.md) | [VOICE_ARCHITECTURE.md](docs/VOICE_ARCHITECTURE.md)
- [DESKTOP_PERFORMANCE.md](docs/DESKTOP_PERFORMANCE.md) | [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md)
