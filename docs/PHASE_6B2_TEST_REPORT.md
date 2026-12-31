# JARVIS v0.6.1 — Phase 06B-2 Test Report

- **Baseline:** `77591057c91a49636c105650e5ddecf2b11966eb` (`v0.6.0`)
- **Cloud Live Access (`LIVE_API`):** **`BLOCKED`** — `GROQ_API_KEY` & `OPENROUTER_API_KEY` absent; `GEMINI_API_KEY` present (`GEMINI_MODEL` absent) but read-only `discover_models()` returned `PROVIDER_UNAVAILABLE` (zero paid calls executed; zero secrets printed).
- **Desktop Build:** `tsc --noEmit && vite build` → **PASS (`1.60 s`, `264.16 kB` JS / `81.88 kB` gzip)**
- **Total Python Automated Suites:** **`65/65 PASS` (`0 FAIL, 0 SKIPPED`, 1 `pytest-asyncio` warning)**
  - `test_foundation.py` (`16`), `test_phase2_core.py` (`11`), `test_phase3_engine.py` (`8`), `test_phase4_connectivity.py` (`6`), `test_phase5_integration.py` (`8`), `test_phase6a_hardening.py` (`8`), `test_desktop_ipc_contract.py` (`4`), **`test_phase6b2_streaming_ws.py` (`4`)**

## Real Streaming & Conversation Evidence (`test_phase6b2_streaming_ws.py`)
- Controlled delayed fixture (`5 × 70 ms`): **PASS** (`ISOLATED_TEST`) — `first_delta_ms < total_ms * 0.5` proved incremental delivery before upstream finished.
- Mid-stream failure: **PASS** (`ISOLATED_TEST`) — `mid_stream=True`, `partial_chars>0`, zero duplicate restart on fallback provider.
- Upstream cancel propagation: **PASS** (`ISOLATED_TEST`) — `cancelled_seen=True`.
- Non-streaming provider labeling: **PASS** (`ISOLATED_TEST`) — `streaming=False, buffered=True`.
- Name save/recall (`TestUser`), honest PC offline check, RAM telemetry, previous task status, shorten follow-up: **PASS** (`ISOLATED_TEST`).
- Safe Win32 UIA QA Editor via Orchestrator (`windows_uia_controller`): **PASS** (`LIVE_E2E`).

## Gap-Closed Real Electron `35.7.5` E2E (`tests/e2e_electron_runner.py` — **`16/16 PASS`**, `LIVE_E2E`)
Every action independently verified against backend SQLite `TaskJournal` / REST API — zero UI-only claims:
1. `01_online_and_ws_connected` — **PASS** (`WS: CONNECTED` live push bridge!)
2. `02_hinglish_stream_ram` — **PASS** (`chat_roundtrip_ms=194.38 ms`, `TTFT 82 ms`)
3. `03_name_save_and_recall` — **PASS**
4. `04_empty_rejected` — **PASS**
5. `05_document_qa` (`RVM-06B1`) — **PASS**
6. `06_chat_search_no_match` — **PASS**
7. `07_memory_save` — **PASS**
8. `08_safe_win32_uia_backend_verified` — **PASS** (`state=completed`, `verified_by=windows_uia_controller`, `evidence.passed=True`)
9. `09_offline_pc_no_local_fallback` — **PASS** (backend marked `blocked`, zero local execution)
10. `10_emergency_stop_backend_verified` — **PASS** (active `READY` task transitioned to `cancelled` + event history verified)
11. `11_zero_secret_leak_verified` — **PASS** (synthetic `gsk_SYNTHFAKE_06B2_SECRET_DO_NOT_LEAK` absent from `localStorage`, `getMeta()`, and DOM)
12. `12_theme_light` — **PASS**
13. `13_ipc_stability_10x` — **PASS**
14. `14_theme_relaunch_persisted` — **PASS**
15. `15_memory_survives_backend_and_app_restart` — **PASS** (fresh uvicorn backend process + Electron relaunch!)
16. `16_backend_disconnect_honest` — **PASS** (`OFFLINE` banner)
