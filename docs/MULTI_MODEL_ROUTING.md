# JARVIS v0.9.0 — Intelligent Multi-Model Routing (`providers/intelligent_router.py`)

## All 12 Supported Task Categories
| Category | Execution Mode | Privacy Rule |
| :--- | :---: | :--- |
| `LOCAL_DEVICE_COMMAND`, `MEMORY`, `TASK_STATUS`, `DOCUMENT_QA` | **`local`** (`local_core`) | Strictly local — zero cloud calls even in `cloud_chat` |
| `UNSUPPORTED` (`BROWSER`, `COMPUTER_USE`, `SCHEDULE` chat dispatch) | **`blocked`** | Honest boundary — never fakes execution |
| `FAST_CHAT`, `HINGLISH_CHAT`, `GENERAL_KNOWLEDGE`, `EDUCATION`, `REASONING`, `CODING`, `SUMMARIZATION` | **`cloud_auto`** / **`cloud_manual`** | Allowed only in `cloud_chat` (or single-shot approved `private_session`) |

## Selection Order (`select_model_for_task`)
1. Enforce `PrivacyMode` (`local_only` blocks cloud immediately).
2. If owner picked a `manual_model`, verify `pricing_eligibility == "verified_free"` and not in cooldown (never allows `unknown`/`paid`).
3. Otherwise rank `ModelCapabilityRegistry.list_all(only_verified_free=True)` excluding cooled models by: `(lifecycle_stage == live_verified, rate_limit_hits, -score_100, category_tag_match, configured_default_bias, observed_latency_ms)`.
4. Every decision emits a human-readable `reason` shown inside expandable chat `Details`.
5. Mid-stream errors never silently replay on another model and duplicate partial output.
6. Cloud output can never directly authorize local system actions (all actions go through `PolicyEngine` + `TRUSTED_VERIFIERS`).
