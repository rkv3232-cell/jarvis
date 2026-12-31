# Phase 2 Core Test & Benchmark Report (Prompt 02 — `2026-12-31`)

> **Environment:** Laptop (`Intel Core i5-10300H`, `7.87 GB RAM`, `Windows 11 Home Insider Preview Build 28120`, `Python 3.12.10`).  
> **Port / Storage:** Isolated temp port `127.0.0.1:18799` + isolated temp `JARVIS_DATA_DIR` (cleaned after shutdown). Zero production DBs or paid API credits touched.

## 1. Test Suites (Separated Honestly)
| Suite | Evidence Level | Passed | Failed | Skipped | Duration | Exit |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `tests/test_foundation.py` (original baseline) | `ISOLATED_TEST` | **16** | 0 | 0 | `1.44s` | `0` |
| `tests/test_phase2_core.py` (new Prompt 02 suite) | `ISOLATED_TEST` | **11** | 0 | 0 | `5.95s` | `0` |
| PowerShell parser (`start_brain.ps1`, `stop_brain.ps1`, `setup_check.ps1`, `doctor.ps1`) | `STATIC_ONLY` | **4** | 0 | 0 | — | `0` |
| Live FastAPI Core (`127.0.0.1:18799`) + 30 probes + endpoints | `LIVE_API` | **1** | 0 | 0 | — | `0` |
| Live Laptop Node (`devices/laptop_node.py`) register + heartbeat | `LIVE_API` | **1** | 0 | 0 | — | `0` |
| Live Native Calculator launch + process/window proof + duplicate replay | `LIVE_E2E` | **1** | 0 | 0 | `1.46s` | `0` |

*Note on Phase 2 fix:* First run of `test_phase2_core.py` caught a real state-machine bug (`RUNNING -> READY` missing in `ALLOWED_TRANSITIONS` for restart-recovery of read-only tasks). Fixed in `core/task_journal.py` with an explicit guard forbidding side-effect tasks from returning to `READY`; re-run passed `11/11`.

## 2. Live Performance & Resource Benchmarks (Real Measurements)
| Metric | Measured Value | PRD v1.0 Target | Status |
| :--- | :--- | :--- | :---: |
| Core startup to `/health` 200 | **`2377.2 ms`** (`~2.38 s`) | — | Measured |
| `/health` latency (30 probes) | median **`2.41 ms`**, P95 **`4.51 ms`**, min `1.85 ms`, max `30.42 ms` | Warm P95 `< 500 ms` | **PASS** |
| `/ready` latency | **`34.79 ms`** (`HTTP 200`, all 4 checks `true`) | — | **PASS** |
| Idle CPU (`pid=14884`, 1s sample) | **`0.0%`** | `< 3%` | **PASS** |
| Idle RAM (`pid=14884` RSS) | **`50.89 MB`** | `< 1 GB` | **PASS** |
| Deterministic RAM command E2E | **`92.04 ms`** (`completed`, real telemetry) | `< 1 s` ack | **PASS** |
| Native Calculator E2E (`already_open=false`) | **`1462.4 ms`** (`process_window` verified) | P95 `< 5 s` | **PASS** |
| Duplicate replay over live HTTP | `duplicate=true`, same `task_id` | No double execution | **PASS** |

## 3. Live Auth, Safety & Device Results
- Unauthenticated whitespace `POST /api/commands` → **`HTTP 401`** (runs before Pydantic `422`).
- Authenticated whitespace `POST /api/commands` → **`HTTP 422`**.
- Explicit `PC` target when unregistered/offline → **`state=blocked`**, `TARGET_NOT_REGISTERED` (zero silent Laptop fallback).
- Missing server `JARVIS_CORE_TOKEN` (isolated test) → `/health 200`, `/ready 503`, `/api/devices 503` (fail-closed).
- Live Calculator evidence: `evidence_type=process_window`, `verified_by=native_windows_verifier`, `passed=true`. *(Calculator was not force-closed after launch.)*
- All 9 live HTTP endpoints (`/api/version`, `/api/capabilities`, `/api/skills`, `/api/providers/status`, `/api/devices`, `/api/tasks`, `/api/system/status`, `/health`, `/ready`) returned **`200`**.
- `laptop_node.py` registered & sent telemetry (`cpu_percent`, `ram_percent`, `disk_free_gb=9.38`, `battery_percent=58.0`, `power_plugged=false`).
- Clean shutdown via `stop_brain.ps1`: `STOPPED pid=14884`.

## 4. Not Yet Run / Deferred
- Live Telegram receiver, live Cloud LLM API calls, WSL2/Docker `NOCA`/`NemoClaw` evaluation, and RAJ PC live hardware verification (all deferred to Phase 3 / RAJ PC session).
- 7 of 10 skills remain metadata-only (`handler_registered=False`).
