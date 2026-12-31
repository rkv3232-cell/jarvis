# Memory Architecture (`memory/`, v0.3.0)

> **Safety Guarantee:** Existing databases in `JARVIS_IMPORTANT_BACKUP` (`chatgpt_history.db`, `jarvis_memory.db`, `agent_registry.db`, etc.) are **NEVER modified, migrated, or ingested** automatically.

## 7 Memory Categories & Modules
| Module | Storage DB | Scope | Purpose |
| :--- | :--- | :--- | :--- |
| `memory/conversation_store.py` | `conversations.db` | `actor_ref` | Current & past conversations/messages |
| `memory/session_store.py` | `sessions.db` | `(actor_ref, session_key)` | Multi-turn task continuity (`"Ab ise band karo"`, `"Pichhla task cancel karo"`) |
| `memory/preference_store.py` | `preferences.db` | `(actor_ref, pref_key)` | Explicit preferences (UPSERT prevents contradictions) |
| `memory/project_memory.py` | `project_memory.db` | `(actor_ref, project_id, fact_key)` | Project facts & verified solution references |
| `memory/app_memory.py` | `app_memory.db` | `scope` | Approved long-term facts (FTS5 search) |
| `memory/historical_search.py` | `CHATGPT_HISTORY_DB` (`?mode=ro`) | Read-only | Bounded snippets via `scripts/memory_search.py` |
| `memory/retrieval.py` | Unified | Bounded | Context-size capped retrieval with provenance |

## Provenance Tags
- `current_request`, `conversation_history`, `memory_preference`, `memory_project`, `memory_fact`, `historical_chatgpt`, `document_content`, `verified_tool`, `model_generated`.

## Privacy Rules
- All writes & reads pass through `redact_secrets()`.
- Zero local embedding models.
- Never sends full history to any cloud provider.
