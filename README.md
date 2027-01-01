# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v0.7.1`** (Desktop + Core, **Electron `45.8.3` + Three.js `0.188.0` + Windows DPAPI Vault**) — Secure AI Provider Settings inside desktop Config (`Groq`, `Gemini`, `OpenRouter`), truthful semantic states (`RESPONSE READY`, `DOCUMENT ANSWER`, verifier-only `VERIFIED COMPLETE`), explicit `LIVE CLOUD` vs `QA FIXTURE` provenance, 12-area Capability Dashboard, original 3D **J.A.R.V.I.S 08** robot (`97` meshes), upgraded mini-robot companion, **`npm audit`: `0`**, **`72/72` pytest PASS**, **`18/18` + `13/13` Electron E2E PASS**. Live Cloud AI `LIVE_API` honestly **`BLOCKED`** until a valid free-tier key is saved in Settings.  
> **Model Rule:** **Cloud-first** — NO local LLM, vision, OCR, embedding, or voice models in v1.0. Paid usage disabled by default.

## Quick Launch
```powershell
.\scripts\desktop_doctor.ps1
.\scripts\start_desktop.ps1 -Port 8788
.\scripts\stop_desktop.ps1
```

## Key Docs
- [PHASE_6B2_TEST_REPORT.md](docs/PHASE_6B2_TEST_REPORT.md) | [CLOUD_INTELLIGENCE.md](docs/CLOUD_INTELLIGENCE.md) | [STREAMING_ARCHITECTURE.md](docs/STREAMING_ARCHITECTURE.md)
- [AVATAR_RECOVERY.md](docs/AVATAR_RECOVERY.md) | [DESKTOP_FEATURE_MATRIX.md](docs/DESKTOP_FEATURE_MATRIX.md) | [DESKTOP_PERFORMANCE.md](docs/DESKTOP_PERFORMANCE.md)
- [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md)
