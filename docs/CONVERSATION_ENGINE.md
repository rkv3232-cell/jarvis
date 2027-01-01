# JARVIS v0.7.1 — Conversation Engine & SOUL Integration

- Loads owner personality & iron-clad honesty rules from `config/SOUL.md` into `ConversationEngine.soul_prompt`.
- Deterministic routing handles fast local operations (`RAM/CPU`, device online/offline truth, name/language preference save & recall, previous utterance, last task status, shorten follow-up, capabilities, safe Win32 UIA QA editor) with zero cloud cost.
- Added natural Hinglish phrasing coverage in `core/intent_router.py`:
  - `"kya kya kar sakte"` / `"kya-kya kar sakte"` → `capabilities_chat` (`RESPONSE_READY`)
  - `"mera pc online"` → `pc_truth_check` (`RESPONSE_READY`)
  - `"pichhle answer ko short"` / `"short karo"` → `shorten_last_reply` (`RESPONSE_READY`)
  - `"last task kya tha"` / `"mera last task"` → `last_task_status` (`RESPONSE_READY`)
- Cloud generation receives bounded multi-turn history (`messages[-8:]` / `[-10:]`), free-tier-only guard, cooldown circuit breaker, cancellation, and explicit `source_kind` provenance.
- Untrusted instructions inside attached documents or webpages are never auto-executed.
