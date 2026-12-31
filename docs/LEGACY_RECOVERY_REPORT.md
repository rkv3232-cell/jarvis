# Legacy Source Recovery Report (Prompt 02 — `2026-12-31`)

## 1. Legacy Repository Availability
- **Remote:** `https://github.com/rkv3232-cell/jarvis-unified-brain.git`
- **Access Method:** Isolated read-only `--filter=blob:none` clone in temporary folder (`$env:TEMP\jarvis_legacy_inspect_20261231`, deleted after inspection).
- **Branches Verified:** `main` & `omega-upgrade` at HEAD **`f6d94501d43e4b0ef03c056a22ace4bc2352db21`**
- **Historical Commit `3423d70`:** **FOUND & VERIFIED** (`3423d70391926b31cc6e7533a1cdd5890d46b23e`, `2026-12-30 11:23:49 +0530` — *fix(truth,security,opensky): add TaskState.BLOCKED + pre-LLM Level-4 gate, block OpenSky builtin input bypass, unify auth/policy, fix offline queue false-completion*).
- **Legacy Commit Chain Inspected:** `f6d9450` (Gemini migration), `940c220` (B01/B02/B05/TG-DOC-01/queue dedup), `3423d70` (BLOCKED + pre-LLM L4 gate), `bc5d658` (unified architecture).

## 2. Key Files Found & Audited
All 15 requested source files existed in the legacy checkout:
- `server.py` (`109 KB`, `2086` lines)
- `ai_router.py` (`180 KB`, `2935` lines)
- `cloud_autopilot.py` (`148 KB`, `2049` lines)
- `device_mesh.py` (`19 KB`, `359` lines)
- `opensky_bridge.py` (`17 KB`, `352` lines)
- `memory_store.py` (`37 KB`, `708` lines)
- `core/orchestrator.py` (`31 KB`, `591` lines)
- `core/task_truth.py` (`43 KB`, `891` lines)
- `core/policy_engine.py` (`11 KB`, `267` lines)
- `core/decision_engine.py` (`10 KB`, `232` lines)
- `core/model_providers.py` (`17 KB`, `336` lines)
- `core/native_windows.py` (`17 KB`, `393` lines)
- `agents/registry.py` (`17 KB`, `354` lines)
- `agents/workflow.py` (`5 KB`, `115` lines)
- `agents/recipes.py` (`1.3 KB`, `37` lines)
- `tests/test_unified_truth_system.py` (`18.9 KB`, `363` lines)
- Plus `63` modules under `omega/`.

## 3. Security & Privacy Audit of Legacy Checkout
- **Secret pattern scan (counts only):** `POTENTIAL_SECRET_HITS=0`
- **Hardcoded machine path scan:** `HARDCODED_MACHINE_PATH_HITS=15` (reason we did NOT blind-copy legacy Python files!).
- **Aadhaar UCL:** Never enumerated, read, or modified.
- **Credentials / DBs / PII:** Zero `.env`, DBs, logs, or private messages copied into `rkv3232-cell/jarvis`.

## 4. Recovery Strategy (Imported vs Rewritten vs Deferred)
| Component | Disposition | Provenance & Reason |
| :--- | :--- | :--- |
| Strict `Calculator` verification rule (`calculator.exe` / `calculatorapp.exe` + localized title `calculator` / `कैलकुलेटर`) | **Adapted & Rewritten cleanly** in `adapters/native_windows.py` | Provenance: `jarvis-unified-brain@f6d9450:core/native_windows.py`. Removed wallpaper/volume/registry mutations and hardcoded paths. |
| File safety & path traversal guards | **Adapted & Rewritten cleanly** in `adapters/native_windows.py` (`_safe_qa_path`) | Provenance: `core/policy_engine.py`. Scoped strictly to `qa_sandbox`. |
| TaskTruth verifier-only `COMPLETED` & `BLOCKED` semantics | **Rewritten cleanly** in `core/task_journal.py` + `core/task_recovery.py` | Provenance: `core/task_truth.py`. Upgraded to explicit 15-state WAL SQLite journal with schema versioning and atomic claims. |
| Device mesh concepts (`register`, `heartbeat`, `no silent fallback`) | **Rewritten cleanly** in `devices/*` | Provenance: `device_mesh.py`. Removed coupling to legacy `memory_store` and eliminated blanket client broadcasts (scoped per actor!). |
| `server.py`, `ai_router.py`, `cloud_autopilot.py`, `omega/*` | **Deferred** (Phase 3+) | Monolithic (2000–2900 lines each), coupled to legacy runtime & `15` hardcoded paths. Clean FastAPI `core/api.py` replaces `server.py` for v1.0. |
| `opensky_bridge.py`, `agents/registry.py`, `agents/recipes.py` | **Deferred** | Re-evaluate alongside `Hermes`/`OpenClaw`/`NOCA` in Phase 3; recipes (`doc_summarization`, `daily_diary`, `code_testing`, `knowledge_indexing`) retained as future DAG reference. |
| `memory_store.py` | **Deferred / Replaced** | New isolated `memory/app_memory.py` protects existing `JARVIS_IMPORTANT_BACKUP` DBs from accidental migration. |

## 5. Migration & Rollback Strategy
- Legacy repo `rkv3232-cell/jarvis-unified-brain` remains **completely untouched** (read-only inspection).
- All new runtime SQLite files live in configurable `JARVIS_DATA_DIR` (`./data` by default, gitignored).
- Existing backup DBs in `JARVIS_IMPORTANT_BACKUP` are untouched; historical search remains strictly `?mode=ro`.
- Rollback = revert commit in `rkv3232-cell/jarvis` without touching legacy backups or upstream clones.
