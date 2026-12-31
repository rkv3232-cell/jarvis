# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v0.5.0`** — Live Telegram cross-process status store, managed single-owner `SchedulerWorker`, zero-dependency MCP JSON-RPC 2.0 `stdio` server (16 narrow tools), real isolated Playwright Chromium browser automation, dedicated Windows QA editor marker + focus guard, pluggable RSS/Atom & approved URL research backend, Hermes/OpenClaw/CUA adapter boundaries with circular-delegation guard, and `49/49` passing tests.  
> **Model Rule:** **Cloud-first** — NO local LLM, vision, OCR, embedding, or voice models in v1.0. Paid usage disabled by default.

## Quick Commands
```powershell
.\scripts\doctor.ps1
.\scripts\raj_pc_discover_agents.ps1
python scripts/provider_doctor.py
.\scripts\telegram_doctor.ps1
.\scripts\node_doctor.ps1

# Start narrow MCP stdio server
python -m mcp_server.server --repo-root "D:\Agent anti\jarvis"

# Run all 49 automated tests
python -m pytest -q tests/test_foundation.py tests/test_phase2_core.py tests/test_phase3_engine.py tests/test_phase4_connectivity.py tests/test_phase5_integration.py
```

## Key Docs
- [PHASE_5_TEST_REPORT.md](docs/PHASE_5_TEST_REPORT.md) | [MCP_INTEGRATION.md](docs/MCP_INTEGRATION.md) | [BROWSER_AUTOMATION.md](docs/BROWSER_AUTOMATION.md) | [WINDOWS_AUTOMATION.md](docs/WINDOWS_AUTOMATION.md)
- [REPOSITORY_COMPARISON_V05.md](docs/REPOSITORY_COMPARISON_V05.md) | [ARCHITECTURE.md](docs/ARCHITECTURE.md) | [API_REFERENCE.md](docs/API_REFERENCE.md)
- [RAJ_PC_SETUP.md](docs/RAJ_PC_SETUP.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md) | [CURRENT_PROGRESS.md](docs/CURRENT_PROGRESS.md)
