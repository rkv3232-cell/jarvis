# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v0.5.1`** (Production Hardening) — Leak-free cross-thread `SQLiteConnectionPool`, real cross-process Windows UI Automation (`IUIAutomation` `ValuePattern`), official **MCP SDK `2.4.1`** interoperability verified (16 narrow tools), honest capability matrix (`10/10` local verified, **`7/10` `full_capability_ready`**), heading/table/conflict-aware document Q&A, fixed `/api/chat` → cloud provider routing, 15-command Telegram receiver verification, desktop source recovery report, and read-only RAJ PC preflight launcher.  
> **Model Rule:** **Cloud-first** — NO local LLM, vision, OCR, embedding, or voice models in v1.0. Paid usage disabled by default.

## Quick Commands
```powershell
.\scripts\raj_pc_setup_launcher.ps1 -DryRun
.\scripts\raj_pc_preflight.ps1
python scripts/provider_doctor.py
python scripts/configure_provider.py --provider groq --dry-run

# Run all 6 automated test suites (56 tests)
python -m pytest -q tests/test_foundation.py tests/test_phase2_core.py tests/test_phase3_engine.py tests/test_phase4_connectivity.py tests/test_phase5_integration.py tests/test_phase6a_hardening.py
```

## Key Docs
- [PHASE_6A_TEST_REPORT.md](docs/PHASE_6A_TEST_REPORT.md) | [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)
- [DESKTOP_RECOVERY_REPORT.md](docs/DESKTOP_RECOVERY_REPORT.md) | [MCP_INTEGRATION.md](docs/MCP_INTEGRATION.md) | [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [RAJ_PC_SETUP.md](docs/RAJ_PC_SETUP.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md) | [CURRENT_PROGRESS.md](docs/CURRENT_PROGRESS.md)
