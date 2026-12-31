# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v0.3.0`** — Intelligent, memory-aware Core with strict local-vs-remote device binding, async cloud provider clients (Groq/OpenRouter/Gemini), permanent scoped memory, grounded document Q&A, owner-only Telegram adapter, `5/10` runtime-bound skills, and CLI chat client.  
> **Model Rule:** **Cloud-first** — NO local LLM, vision, OCR, embedding, or voice models in v1.0. Paid usage disabled by default.

## Quick Commands
```powershell
# Read-only system doctor
.\scripts\doctor.ps1

# Run all 35 isolated automated tests
python -m pytest -q tests/test_foundation.py
python -m pytest -q tests/test_phase2_core.py
python -m pytest -q tests/test_phase3_engine.py

# Start / stop localhost Core (set JARVIS_CORE_TOKEN first)
.\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice
.\scripts\stop_brain.ps1

# Interactive CLI chat client (token from env or hidden prompt)
python scripts/jarvis_chat.py --url http://127.0.0.1:8788
```

## Key Docs
- [ARCHITECTURE.md](docs/ARCHITECTURE.md) | [API_REFERENCE.md](docs/API_REFERENCE.md)
- [PROVIDER_SETUP.md](docs/PROVIDER_SETUP.md) | [TELEGRAM_SETUP.md](docs/TELEGRAM_SETUP.md)
- [MEMORY_ARCHITECTURE.md](docs/MEMORY_ARCHITECTURE.md) | [DOCUMENT_PROCESSING.md](docs/DOCUMENT_PROCESSING.md)
- [ADAPTER_CONTRACTS.md](docs/ADAPTER_CONTRACTS.md) | [PHASE_3_TEST_REPORT.md](docs/PHASE_3_TEST_REPORT.md)
- [RAJ_PC_SETUP.md](docs/RAJ_PC_SETUP.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md)
