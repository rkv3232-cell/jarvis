# Architecture — J.A.R.V.I.S. PC-First Core (v0.5.1)

```text
CLI / HUD (recovery ready) / Telegram Runner (15 cmds, live status) / MCP Client (SDK 2.4.1 verified)
                                              |
                              core/api.py (FastAPI v0.5.1)
         Fail-closed Bearer Auth + Request ID + Lifespan SchedulerWorker + Cloud Route Wiring
                                              |
                              core/conversation_engine.py
         IntentRouter -> Multi-turn Context -> MemoryRetriever -> Doc Q&A (heading/conflict-aware)
                                              |
                                   core/orchestrator.py
             Strict Local vs Remote Binding + Idempotency + PolicyEngine + DelegationGuard
                                              |
  +---------------------+---------------+----------------+------------------+--------------------+
  |                     |               |                |                  |                    |
SkillRegistry     NativeWindows +    Playwright     ResearchService     Cloud Providers      WS /ws/node
(10 local /       WindowsUIA COM     (isolated      (RSS/Atom + URL     (Groq/Gemini/        RemoteTransport
 7 full-ready*)   (zero self-write)   Chromium)      SSRF/XXE guard)     OpenRouter, opt-in)
                                              |
                             Independent Verification Evidence
                                              |
       core/task_journal.py (Leak-free thread-safe SQLiteConnectionPool WAL, 15 states)
```

`*` See [CAPABILITY_MATRIX.md](CAPABILITY_MATRIX.md) and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) for exact honest scopes.
