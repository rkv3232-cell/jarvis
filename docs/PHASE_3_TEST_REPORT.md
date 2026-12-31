# Phase 3 Test & Benchmark Report (Prompt 03 — `v0.3.0`, `2026-12-31`)

> **Environment:** Laptop (`Intel Core i5-10300H`, `7.87 GB RAM`, `C: 8.93 GB free`, `D: 37.65 GB free`, `Python 3.12.10`).  
> **Port / Storage:** Isolated temp port `127.0.0.1:18800` + isolated temp `JARVIS_DATA_DIR` (cleaned after shutdown). Zero paid API calls, zero live third-party Telegram messages, zero production DB mutations.

## 1. Automated & Live Test Summary
| Suite / Check | Evidence Level | Passed | Failed | Skipped | Duration | Exit |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `tests/test_foundation.py` (baseline) | `ISOLATED_TEST` | **16** | 0 | 0 | `1.77s` | `0` |
| `tests/test_phase2_core.py` (updated skill count `3→5`) | `ISOLATED_TEST` | **11** | 0 | 0 | `4.28s` | `0` |
| `tests/test_phase3_engine.py` (new v0.3.0 suite) | `ISOLATED_TEST` + `MOCKED` | **8** | 0 | 0 | `4.60s` | `0` |
| Live FastAPI v0.3.0 (`127.0.0.1:18800`, 12 endpoints, 30 probes) | `LIVE_API` | **1** | 0 | 0 | — | `0` |
| Live Cloud Provider calls (`Groq` / `OpenRouter` / `Gemini`) | `BLOCKED` | 0 | 0 | 0 | — | — |
| Live Telegram Polling (`channels/telegram`) | `NOT_RUN` | 0 | 0 | 0 | — | — |

**Total Automated Tests Passed: `35 / 35` (`0` failed, `0` skipped).**

- **Live Cloud Providers `BLOCKED` reason:** `GROQ_API_KEY` & `OPENROUTER_API_KEY` absent in shell; `GEMINI_API_KEY` env var is present but authorized free-tier status / model ID was not confirmed, so zero paid/unverified live HTTP requests were fired.
- **Live Telegram `NOT_RUN` reason:** `TELEGRAM_BOT_TOKEN` & `TELEGRAM_OWNER_CHAT_ID` absent; single-receiver rule prevents auto-polling.

## 2. Performance Comparison (Phase 2 `v0.2.0` vs Phase 3 `v0.3.0`)
| Metric | Phase 2 (`v0.2.0`) | Phase 3 (`v0.3.0`) | Note |
| :--- | :---: | :---: | :--- |
| Startup to `/health 200` | `2377.2 ms` | **`2095.4 ms`** | Improved `-281.8 ms` |
| `/health` median (30 probes) | `2.41 ms` | **`2.93 ms`** | Well under `500 ms` target |
| `/health` P95 (30 probes) | `4.51 ms` | **`7.51 ms`** | Well under `500 ms` target |
| Idle CPU (`1s` sample) | `0.0%` | **`0.0%`** | Under `3%` target |
| Idle RAM (RSS) | `50.89 MB` | **`54.23 MB`** | Only `+3.34 MB` overhead |
| Deterministic chat (`/api/chat` RAM) | `92.04 ms` (`/api/commands`) | **`837.6 ms`** | **Regression disclosed:** extra WAL writes (`conversations.db`, `sessions.db`) per turn — Phase 4 pooling optimization candidate |
| Memory retrieval (`/api/memory/search`) | N/A | **`40.7 ms`** | `1` hit |
| Document extraction & Q&A (`7+4=?`) | N/A | **`10.23 ms`** | Returned `"11"` |

## 3. Verified Security & Correctness Proofs
- **Strict Remote Target Binding (Part 1):** Online `PC` without `RemoteTransport` returned `BLOCKED / REMOTE_TRANSPORT_UNAVAILABLE` (never ran locally); explicit conflict (`LAPTOP` header vs `"PC par karo, laptop par nahi"`) returned `TARGET_CONFLICT`; bad `session_id` / mismatched `evidence.details.device_id` returned `UNVERIFIED / REMOTE_EVIDENCE_MISMATCH`.
- **Cloud Providers (Mocked HTTP):** Verified discovery, streaming, cancellation, `401`, `429`, malformed JSON, empty completion, `x-goog-api-key` header (no URL query leakage), privacy reroute block, circuit breaker `OPEN`, and fallback to healthy provider.
- **Memory Persistence & Continuity:** Verified cross-process SQLite restart (`ConversationStore`, `PreferenceStore`, `ProjectMemoryStore`), actor isolation, UPSERT preference correction, single-word formatting, and previous utterance recall.
- **Telegram (`MOCKED`):** Verified unknown sender rejection, `/help calculator random` returning help (**B05 fixed**), unknown slash rejection, duplicate update dedup, restart offset persistence, and document Q&A (`7 + 4 = 11`, `auto_saved=False`, `auto_printed=False`).
- **Documents:** Verified unique marker (`DELTA_99182`), arithmetic (`11`), prompt-injection flag (`injection_detected=True`), `.exe` rejected (`UNSUPPORTED_FORMAT`), `../../secret.txt` rejected (`PATH_TRAVERSAL_BLOCKED`), macro DOCX rejected (`MACRO_BLOCKED`).
- **Skills:** `5 / 10` runtime-bound & ready (`system-doctor`, `safe-pc-ops`, `quality-assurance`, `memory-recall`, `document-reader`).
