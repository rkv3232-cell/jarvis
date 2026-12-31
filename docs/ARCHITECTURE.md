# Architecture — J.A.R.V.I.S. PC-First Core (v0.3.0)

> Grounded in [JARVIS_PC_FIRST_PRD.md](JARVIS_PC_FIRST_PRD.md) v1.0.

## System Flow
```text
CLI (scripts/jarvis_chat.py) / HUD / Owner-Only Telegram Adapter
                            |
                core/api.py (FastAPI v0.3.0)
         Fail-closed Bearer Auth + Request ID + SSE/WS
                            |
               core/conversation_engine.py
  IntentRouter -> ContextManager -> MemoryRetriever -> Doc Q&A
                            |
                  core/orchestrator.py
    Strict Local vs Remote Identity Binding + Idempotency
                            |
         core/policy_engine.py (L1..L4, no bypass)
                            |
   +------------------------+------------------------+
   |                        |                        |
SkillRegistry        NativeWindowsAdapter     ProviderRegistry
(5/10 bound)         (typed, verified)        (Groq/OR/Gemini)
   |                        |                        |
   +------------------------+------------------------+
                            |
             Independent Verification Evidence
                            |
      core/task_journal.py (SQLite WAL, 15 states)
```

## Key Security Invariant (Fixed in v0.3.0)
- **Strict Local-vs-Remote Binding:** If a resolved target device (`device_id`) differs from `local_device_id`, `CommandOrchestrator` **never** runs the action locally. Without a verified `RemoteTransport`, it returns `BLOCKED / REMOTE_TRANSPORT_UNAVAILABLE`. With a transport, it validates `task_id`, `device_id`, `session_id`, freshness, and `evidence.details.device_id` before allowing `COMPLETED`.
