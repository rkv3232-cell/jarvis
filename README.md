# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v0.8.0`** (Desktop + Core, **Electron `45.8.3` + Three.js `0.188.0` + Windows DPAPI Vault**) — **LIVE OpenRouter verified** (`liquid/lfm-3-1.7b:free`, `verified_free`, zero paid fallback), `EMPTY_RESPONSE` reasoning-token root cause fixed (`max_tokens=192`), zero-cost `FreeModelRouter`, refined 3D **J.A.R.V.I.S 08** robot (`108` meshes / `85` geos, `39 FPS`), persistent WebGL canvas (**-92.9% GPU remount climb**, peak `436.27 MB`), restored **HUD Overview** tab, **`77/77` pytest**, **`8/8` live OpenRouter E2E**, **`14/14` soak**, **`13/13` 3D E2E**, **`18/18` core Electron E2E**.  
> **Model Rule:** **Cloud-first** — NO local LLM, vision, OCR, embedding, or voice models in v1.0. Paid usage disabled by default.

## Quick Launch
```powershell
.\scripts\desktop_doctor.ps1
.\scripts\start_desktop.ps1 -Port 8788
.\scripts\stop_desktop.ps1
```

## Key Docs
- [PHASE_6B7_V080_REPORT.md](docs/PHASE_6B7_V080_REPORT.md) | [FREE_MODEL_ROUTING.md](docs/FREE_MODEL_ROUTING.md) | [DESKTOP_PERFORMANCE.md](docs/DESKTOP_PERFORMANCE.md)
- [PROVIDER_SETTINGS.md](docs/PROVIDER_SETTINGS.md) | [FREE_TIER_ENFORCEMENT.md](docs/FREE_TIER_ENFORCEMENT.md) | [VERIFICATION_EVIDENCE.md](docs/VERIFICATION_EVIDENCE.md)
- [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md)
