# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v0.4.0`** — Pooled low-latency FastAPI Core (`6.84 ms` `/api/commands`, `7.60 ms` `/api/chat` median), real async Telegram Bot API client & lock-safe polling runner (opt-in), authenticated `WS /ws/node` `RemoteTransport` mesh (verified across 3 real local processes), all 7 document formats + upload endpoint, persistent SQLite proactive scheduler, `10/10` registered skills (`9` ready, `1` honestly blocked), and `41/41` passing tests.  
> **Model Rule:** **Cloud-first** — NO local LLM, vision, OCR, embedding, or voice models in v1.0. Paid usage disabled by default.

## Quick Commands
```powershell
.\scripts\doctor.ps1
python scripts/provider_doctor.py
.\scripts\telegram_doctor.ps1
.\scripts\node_doctor.ps1

# Run all 41 automated tests
python -m pytest -q tests/test_foundation.py
python -m pytest -q tests/test_phase2_core.py
python -m pytest -q tests/test_phase3_engine.py
python -m pytest -q tests/test_phase4_connectivity.py
```

## Key Docs
- [ARCHITECTURE.md](docs/ARCHITECTURE.md) | [API_REFERENCE.md](docs/API_REFERENCE.md) | [PERFORMANCE_REPORT.md](docs/PERFORMANCE_REPORT.md)
- [PHASE_4_TEST_REPORT.md](docs/PHASE_4_TEST_REPORT.md) | [THIRD_PARTY_INTEGRATION_BLUEPRINT.md](docs/THIRD_PARTY_INTEGRATION_BLUEPRINT.md) | [REPOSITORY_COMPARISON_V04.md](docs/REPOSITORY_COMPARISON_V04.md)
- [TELEGRAM_SETUP.md](docs/TELEGRAM_SETUP.md) | [PROVIDER_SETUP.md](docs/PROVIDER_SETUP.md) | [DEVICE_PROTOCOL.md](docs/DEVICE_PROTOCOL.md)
- [RAJ_PC_SETUP.md](docs/RAJ_PC_SETUP.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md) | [CURRENT_PROGRESS.md](docs/CURRENT_PROGRESS.md)
