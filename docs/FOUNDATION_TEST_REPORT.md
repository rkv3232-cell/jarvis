# Foundation Test Report — Phase 0 + Phase 1 (`2026-12-31`)

> **Environment:** Laptop (`Intel Core i5-10300H`, `7.87 GB RAM`, `Windows 11 Home Insider Preview Build 28120`, `Python 3.12.10`, `Node v26.5.0`, `Git 2.55.0.windows.2`, `Docker: False`, `WSL: True`, `C: 9.52 GB free`, `D: 37.65 GB free`).  
> **Scope:** Isolated synthetic tests and read-only diagnostics only. Zero real secrets, production DBs, or paid API credits touched.

## Summary Counts
| Check | Evidence Level | Passed | Failed | Skipped | Blocked | Exit Code |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `python -m py_compile` (11 Python files) | `STATIC_ONLY` | 11 | 0 | 0 | 0 | `0` |
| `pytest -v tests/test_foundation.py` | `ISOLATED_TEST` | 16 | 0 | 0 | 0 | `0` (`3.32s`) |
| PowerShell parser (`setup_check.ps1`, `doctor.ps1`) | `STATIC_ONLY` | 2 | 0 | 0 | 0 | `0` |
| `scripts/doctor.ps1` live read-only run | `LIVE_E2E` (read-only) | 1 | 0 | 0 | 0 | `0` |

## Passed Automated Tests (`tests/test_foundation.py`)
1. `test_valid_routing_config_loads_and_forbids_local_models` — `PASS`
2. `test_invalid_routing_config_rejects_local_model` — `PASS`
3. `test_invalid_routing_config_rejects_paid_without_limit` — `PASS`
4. `test_invalid_routing_config_rejects_unknown_route_provider` — `PASS`
5. `test_all_ten_skills_discover_valid_and_not_marked_executable` — `PASS`
6. `test_invalid_skill_frontmatter_is_rejected` — `PASS`
7. `test_policy_l1_l2_l3_l4_enforcement` — `PASS`
8. `test_secret_redaction_masks_sensitive_patterns` — `PASS`
9. `test_task_verification_gate_and_disallowed_self_certifier` — `PASS`
10. `test_duplicate_request_idempotency_and_payload_conflict` — `PASS`
11. `test_offline_target_never_falls_back_silently` — `PASS`
12. `test_task_cancel_blocks_completion` — `PASS`
13. `test_missing_provider_and_cooldown_behavior` — `PASS`
14. `test_memory_search_synthetic_redaction_and_readonly_protection` — `PASS`
15. `test_planned_adapters_refuse_fake_execution` — `PASS`
16. `test_health_check_and_cross_machine_relative_paths` — `PASS`

## Diagnostic Highlights (`scripts/doctor.ps1`)
- `ok`: `true`
- `no_local_models`: `true`
- `skills`: `total=10`, `valid=10`, `invalid=[]`, `executable_runtime_bound=0`
- `missing`: `None` (`Status: READY`)
- `providers`: `local_code` & `sqlite_fts5` available; `gemini_cloud` env key detected (redacted — live API validity not tested in this phase); `groq_cloud`, `openrouter_cloud`, `approved_cloud_vision` not set in current shell; `cloud_stt` & `cloud_tts` disabled.
- `adapters`: All 10 adapter boundaries honestly report `planned`, `not_connected`, or `not_configured`.
- `memory_db`: `CHATGPT_HISTORY_DB` not set in current shell (`mode: read_only_check_only`).

## Warnings & Limitations
- 1 deprecation warning from `anyio` pytest plugin (`_pytest.python.CallSpec2` — third-party package, not repo code).
- Live RAJ PC checks, live Telegram bot tests, live Cloud API calls, and native Windows app-launch proofs are **NOT_RUN** in Phase 0+1 (scheduled for Phase 2 on RAJ PC).
- `chatgpt_history.db` live query was NOT printed to avoid exposing private data; schema only was inspected read-only and tested against a synthetic FTS5 fixture.
