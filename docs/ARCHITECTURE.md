# Architecture — J.A.R.V.I.S. PC-First Core (v0.2.0)

> Grounded in [JARVIS_PC_FIRST_PRD.md](JARVIS_PC_FIRST_PRD.md) v1.0. Updated after Prompt 02 executable Core implementation.

## Core Execution Pipeline
```text
Desktop HUD / CLI / Future Telegram Adapter
                     |
            core/api.py (FastAPI)
       Bearer Auth (fail-closed) + Req ID
                     |
          core/orchestrator.py
   Input Validation -> Deterministic Intent
                     |
      core/task_journal.py + idempotency.py
    (SQLite WAL, schema v1, BEGIN IMMEDIATE)
                     |
    core/policy_engine.py (L1..L4, no bypass)
                     |
   devices/target_resolver.py (no fallback)
                     |
   +-----------------+-----------------+
   |                 |                 |
SkillRegistry   NativeWindows     Planned Adapters
(3/10 bound)    Adapter (typed)   (Hermes/OpenClaw/NOCA/...)
   |                 |                 |
   +-----------------+-----------------+
                     |
     Independent Verification Evidence
                     |
  COMPLETED | UNVERIFIED | FAILED | CANCELLED
```

## Module Ownership
- **`core/contracts.py`** — Shared Pydantic models.
- **`core/policy_engine.py`** — Deterministic L1–L4 gates, `redact_secrets()`, prompt-injection guard.
- **`core/idempotency.py`** — SHA-256 semantic payload hashing & persistent lookup.
- **`core/task_journal.py`** — Transactional SQLite task/event store, finite-state validator, atomic queue claim, expiry.
- **`core/task_recovery.py`** — Safe crash/restart reconciliation (never auto-repeats side effects).
- **`core/task_controller.py`** — Retained lightweight foundation controller (keeps Phase 1 tests passing).
- **`core/model_router.py`** — Cloud-first config loader (`no_local_models=True`, `paid_usage_enabled=False`, cooldowns).
- **`core/skill_loader.py`** — Static `SKILL.md` validator (`executable=False`).
- **`core/skill_registry.py`** — Runtime handler registry (`3/10` bound: `system-doctor`, `safe-pc-ops`, `quality-assurance`).
- **`core/orchestrator.py`** — Hinglish/Hindi/English deterministic router + full verified pipeline.
- **`core/api.py`** — Runnable FastAPI server + scoped WebSocket `/ws/tasks`.
- **`devices/*`** — SQLite device registry, `15s/45s` heartbeat monitor, strict target resolver, node protocol, `laptop_node.py`.
- **`adapters/native_windows.py`** — Typed allowlisted Windows telemetry, sanitized window list, QA file SHA-256 ops, verified Calculator & QA Notepad launches.
- **`memory/app_memory.py`** — Isolated application-owned SQLite FTS5 memory store (separate from backup DBs).
- **`scripts/*`** — `setup_check.ps1`, `health_check.py`, `memory_search.py`, `doctor.ps1`, `start_brain.ps1`, `stop_brain.ps1`.
