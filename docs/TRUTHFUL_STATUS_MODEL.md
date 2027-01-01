# JARVIS v0.7.1 — Truthful Semantic Status Model & Provenance

> Fixed independent review finding from `v0.7.0`: ordinary chat and document replies previously triggered `success` (`VERIFIED OK`) on the avatar.

## Semantic States (`core/conversation_engine.py` + `desktop/src/components/avatar/types.ts`)
| Semantic State | Avatar Label & Accent | Authorized When |
| :--- | :--- | :--- |
| `RESPONSE_READY` | `RESPONSE READY` (cyan) | Ordinary chat, memory save/recall, capabilities, telemetry, cloud text reply |
| `DOCUMENT_ANSWER_READY` | `DOCUMENT ANSWER` (cyan) | Embedded-text document Q&A retrieval completed |
| `TASK_ACCEPTED` | `TASK ACCEPTED` (cyan) | Task registered/queued (`received`/`ready`/`waiting_for_device`) |
| `EXECUTING` | `EXECUTING` (cyan) | Task actively `running` in `TaskJournal` |
| `AWAITING_APPROVAL` | `AWAITING APPROVAL` (amber) | Task waiting for explicit owner confirmation |
| `VERIFYING` | `VERIFYING` (cyan) | Independent postcondition check running |
| **`VERIFIED_COMPLETE`** | **`VERIFIED COMPLETE` (emerald)** | **STRICTLY ONLY** when non-LLM verifier returns `evidence.passed === true` |
| `CANCELLED` | `CANCELLED` (amber) | User stopped stream or task via `Stop Gen` / `STOP` |
| `FAILED` | `FAILED` (amber) | Validation or execution error |
| `BLOCKED` | `BLOCKED` (amber) | Policy lock, offline PC, or missing prerequisite |
| `UNVERIFIED` | `UNVERIFIED` (amber) | Action ran without independent proof |
| `PROVIDER_UNAVAILABLE` | `PROVIDER UNAVAILABLE` (amber) | Missing/invalid key, quota, or unreachable provider |
| `BACKEND_OFFLINE` | `BACKEND OFFLINE` (red/dim) | Core API unreachable |

## Explicit Source Provenance (`source_kind`)
- **`LIVE CLOUD`** — Real configured cloud provider (`source_kind='live_cloud'`)
- **`QA FIXTURE`** — Controlled test fixture (`source_kind='qa_fixture'`, **never** counted as `live_ready_count`!)
- **`MOCKED`** — Mocked adapter/channel
- **`LOCAL DETERMINISTIC`** — Local code/SQLite/device telemetry
- **`DOCUMENT RETRIEVAL`** — Extracted embedded file content
- **`AI Configuration Required`** — Shown on normal fresh startup when `live_ready_count === 0`
