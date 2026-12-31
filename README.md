# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0, 31 December 2026)  
> **Status:** Phase 0 + Phase 1 Foundation implemented (isolated tests passing; live RAJ PC adapters not yet activated).  
> **Model Rule:** **Cloud-first** — NO local LLM, local vision, local OCR, local embedding, or local voice models in v1.0.

## Repository Structure
- `core/` — Authoritative JARVIS Core contracts, L1–L4 `PolicyEngine`, `TaskController` (idempotency + verification gate + offline no-fallback), cloud-first `ModelRouter`, and `SKILL.md` validator.
- `adapters/` — Replaceable integration boundaries (currently honest `PLANNED` / `NOT_CONNECTED` / `NOT_CONFIGURED` contracts).
- `config/` — `SOUL.md`, `safety_policy.md`, `model_routing.yaml`, and upstream integration templates (no real secrets).
- `skills/` — 10 validated `SKILL.md` specifications (`executable: false` until runtime-bound).
- `scripts/` — Portable read-only `setup_check.ps1`, `health_check.py`, `memory_search.py`, and `doctor.ps1`.
- `tests/` — Isolated pytest suite using synthetic data only.
- `docs/` — PRD, architecture, existing system map, 17-repo evaluation, RAJ PC setup guide, test report, and next phase plan.

## Quick Diagnostics (Read-Only)
```powershell
.\scripts\doctor.ps1
```

## Run Isolated Foundation Tests
```powershell
python -m pytest -v tests/test_foundation.py
```

## Sync Workflow (Laptop ↔ RAJ PC)
- Laptop working directory: `D:\Agent anti\jarvis`
- RAJ PC deployment directory: `E:\raj verma\Raj Projects\Jarvis`
- Official remote: `https://github.com/rkv3232-cell/jarvis.git` (`main`)
- Never commit `.env`, secrets, real databases, screenshots, logs, or upstream cloned repos.
