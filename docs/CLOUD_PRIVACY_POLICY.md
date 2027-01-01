# JARVIS v0.9.0 — Cloud Privacy Policy & Outbound Context Guard

> Closes the two `v0.8.0` privacy issues: (1) auto-enabling Cloud AI on provider availability, and (2) sending the last 8 conversation messages with hardcoded `contains_private_context=False`.

## Explicit Privacy Modes (`core/cloud_privacy.py`)
| Mode | Default? | Cloud Requests | History Sent | Provider Fallback |
| :--- | :---: | :---: | :---: | :---: |
| **`local_only`** | **YES** | **Blocked** (`CLOUD_DISABLED_LOCAL_ONLY`) | None | None |
| **`cloud_chat`** | Opt-in only | Allowed when owner selects | **Excluded by default** (`include_safe_history=False`); if opted in, strictly `model_generated` / `current_request_cloud` turns only | Eligible uncooled zero-cost only |
| **`private_session`** | Opt-in | **Blocked** unless `explicit_outbound_approval=True` for that single turn | **Never** | **Blocked** (`contains_private_context=True`) |

## Context Classification & Blocks
- Classified via `classify_message_sensitivity()`: `current_turn_user`, `conversation_history`, `memory_data`, `document_content`, `system_telemetry`, `private_session`, `secret_or_pii`.
- High-confidence secret/PII regex (`api_key`, `private_key`, `telegram_token`, `otp_code`, `password_literal`, `aadhaar_like`) blocks outbound requests **before** network egress (`SENSITIVE_CONTENT_BLOCKED`).
- Attached documents stay local (`DOCUMENT_EGRESS_APPROVAL_REQUIRED`).
- Shared gate across **both** `POST /api/chat` and `POST /api/chat/stream`.
- UI (`ChatPanel.tsx`) shows exact egress summary (`Current prompt only → OpenRouter (...)` vs `Local Only — cloud ko kuch bhi nahi bheja jayega`) + expandable per-message `Details` (`sent_msgs`, `excluded`, `privacyMode`).

## Proof
- `tests/test_phase07_v090.py::test_cloud_privacy_excludes_sensitive_markers_on_chat_and_stream` (synthetic outbound HTTP recorder proves `SENS_MARKER_MEM`, `SENS_MARKER_PRIV`, telemetry, OTPs, API keys, and Aadhaar-like strings NEVER leave the machine).
- `tests/e2e_v090_chat_privacy_live.py` verifies `default_privacy_local_only`, `private_session` amber avatar state, and zero auto-override even when a live provider is configured.
