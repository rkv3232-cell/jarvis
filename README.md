# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **Desktop `v0.6.0`** + **Core `v0.5.1`** — Reconstructed J.A.R.V.I.S 08 Electron `35.7.5` + React + TS + Vite desktop app connected directly to the hardened FastAPI Core (leak-free cross-thread `SQLiteConnectionPool`, real Windows UIA COM, official MCP SDK `2.4.1` verified, `10` local / `7` full-ready skills).  
> **Model Rule:** **Cloud-first** — NO local LLM, vision, OCR, embedding, or voice models in v1.0. Paid usage disabled by default.

## Quick Launch (Desktop + Brain)
```powershell
.\scripts\desktop_doctor.ps1
.\scripts\start_desktop.ps1 -Port 8788
.\scripts\stop_desktop.ps1
```

## Verify Everything
```powershell
python -m pytest -q tests/test_foundation.py tests/test_phase2_core.py tests/test_phase3_engine.py tests/test_phase4_connectivity.py tests/test_phase5_integration.py tests/test_phase6a_hardening.py tests/test_desktop_ipc_contract.py
python tests/e2e_electron_runner.py
```

## Key Docs
- [DESKTOP_ARCHITECTURE.md](docs/DESKTOP_ARCHITECTURE.md) | [DESKTOP_FEATURE_MATRIX.md](docs/DESKTOP_FEATURE_MATRIX.md) | [DESKTOP_TEST_REPORT.md](docs/DESKTOP_TEST_REPORT.md) | [DESKTOP_PERFORMANCE.md](docs/DESKTOP_PERFORMANCE.md)
- [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [DESKTOP_RECOVERY_REPORT.md](docs/DESKTOP_RECOVERY_REPORT.md) | [MCP_INTEGRATION.md](docs/MCP_INTEGRATION.md)
- [RAJ_PC_SETUP.md](docs/RAJ_PC_SETUP.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md)
