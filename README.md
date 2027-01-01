# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v0.7.2`** (Desktop + Core, **Electron `45.8.3` + Three.js `0.188.0` + Windows DPAPI Vault**) — Strict model-level free-tier protection (`free_tier=False` default, `unknown` fail-closed, `20 req / 16k tok` session budget), explicit `TRUSTED_VERIFIERS` evidence binding, first-run AI setup UX, OS-level floating companion verification (`jarvis:pet:inspect`), original 3D **J.A.R.V.I.S 08** robot (`97` meshes, `35 FPS` observed), **`npm audit`: `0`**, **`75/75` pytest PASS**, **`14/14` soak + `13/13` 3D + `18/18` Electron E2E PASS**. Live Cloud AI `LIVE_API` honestly **`BLOCKED`** until a valid free-tier key is saved and marked `verified_free` in Settings.  
> **Model Rule:** **Cloud-first** — NO local LLM, vision, OCR, embedding, or voice models in v1.0. Paid usage disabled by default.

## Quick Launch
```powershell
.\scripts\desktop_doctor.ps1
.\scripts\start_desktop.ps1 -Port 8788
.\scripts\stop_desktop.ps1
```

## Key Docs
- [PHASE_6B6_TEST_REPORT.md](docs/PHASE_6B6_TEST_REPORT.md) | [FREE_TIER_ENFORCEMENT.md](docs/FREE_TIER_ENFORCEMENT.md) | [VERIFICATION_EVIDENCE.md](docs/VERIFICATION_EVIDENCE.md) | [STABILITY_SOAK_REPORT.md](docs/STABILITY_SOAK_REPORT.md)
- [PROVIDER_SETTINGS.md](docs/PROVIDER_SETTINGS.md) | [TRUTHFUL_STATUS_MODEL.md](docs/TRUTHFUL_STATUS_MODEL.md) | [DESKTOP_COMPANION.md](docs/DESKTOP_COMPANION.md) | [DESKTOP_PERFORMANCE.md](docs/DESKTOP_PERFORMANCE.md)
- [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md)
