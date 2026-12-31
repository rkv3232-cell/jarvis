# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v0.6.1`** (Desktop + Core) — Genuine incremental SSE streaming (`TTFT 82 ms`, `Stop Gen`, cancel propagation), real-time authenticated `WS /ws/tasks` push bridge, conversation name/task continuity, safe Win32 UIA QA Editor in Task Center, hardened Electron `35.7.5` (`16/16` independently verified E2E), **`65/65`** passing tests.  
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
