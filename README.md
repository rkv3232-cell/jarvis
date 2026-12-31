# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0, 31 December 2026)  
> **Current Status:** **v0.2.0 Executable Core Ready** — durable SQLite Task Journal, FastAPI Core, Device Mesh, Native Windows Adapter, deterministic Hinglish/Hindi/English Orchestrator, 3 bound executable skills, isolated Memory Store, and verified live Calculator proof.  
> **Model Rule:** **Cloud-first** — NO local LLM, local vision, local OCR, local embedding, or local voice models in v1.0.

## Repository Layout
- `core/` — FastAPI API (`api.py`), Orchestrator (`orchestrator.py`), durable SQLite `TaskJournal` + `idempotency.py` + `task_recovery.py`, L1–L4 `PolicyEngine`, cloud-first `ModelRouter`, static `skill_loader.py`, runtime `skill_registry.py` (`3/10` bound).
- `devices/` — Persistent `DeviceRegistry`, `15s/45s` heartbeat monitor, strict `target_resolver`, `node_protocol`, and executable `laptop_node.py`.
- `adapters/` — Typed `NativeWindowsAdapter` (telemetry, sanitized windows, QA file SHA-256, verified Calculator & QA Notepad) + 10 planned adapter boundaries (`base.py`).
- `memory/` — Application-owned SQLite FTS5 `AppMemoryStore` (separate from read-only backup DBs).
- `config/` — `SOUL.md`, `safety_policy.md`, `model_routing.yaml`, and upstream integration templates.
- `skills/` — 10 validated `SKILL.md` specs (`3` runtime-bound: `system-doctor`, `safe-pc-ops`, `quality-assurance`; `7` metadata-only).
- `scripts/` — `setup_check.ps1`, `health_check.py`, `memory_search.py`, `doctor.ps1`, `start_brain.ps1`, `stop_brain.ps1`.
- `tests/` — `test_foundation.py` (`16/16 PASS`) and `test_phase2_core.py` (`11/11 PASS`).
- `docs/` — PRD, architecture, API reference, task lifecycle, device protocol, legacy recovery report, repo evaluation, RAJ PC setup, test reports, next phase.

## Quick Commands
```powershell
# Install dependencies (no local AI models)
python -m pip install -r requirements.txt

# Read-only diagnostics
.\scripts\doctor.ps1

# Run both automated test suites
python -m pytest -v tests/test_foundation.py
python -m pytest -v tests/test_phase2_core.py

# Start / stop localhost JARVIS Core (set JARVIS_CORE_TOKEN in env first)
.\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice
.\scripts\stop_brain.ps1
```

## Sync Workflow (Laptop ↔ RAJ PC)
- Laptop: `D:\Agent anti\jarvis`
- RAJ PC: `E:\raj verma\Raj Projects\Jarvis`
- Remote: `https://github.com/rkv3232-cell/jarvis.git` (`main`)
- Never commit `.env`, secrets, real databases, screenshots, logs, or upstream cloned repos.
