# Architecture — J.A.R.V.I.S. PC-First Core (v0.5.0)

```text
CLI / HUD / Telegram Runner (live status_store) / MCP Client (stdio JSON-RPC 2.0)
                                      |
                        core/api.py (FastAPI v0.5.0)
     Fail-closed Bearer Auth + Request ID + Lifespan SchedulerWorker + WS
                                      |
                        core/conversation_engine.py
           IntentRouter -> ContextManager -> MemoryRetriever -> Doc Q&A
                                      |
                           core/orchestrator.py
       Strict Local vs Remote Binding + Idempotency + PolicyEngine + DelegationGuard
                                      |
   +------------------+---------------+----------------+------------------+
   |                  |               |                |                  |
SkillRegistry   NativeWindows    Playwright     ResearchService     WS /ws/node
(10/10 ready*)  (QA editor +     (isolated      (RSS/Atom + URL     RemoteTransport
                 focus guard)     Chromium)      SSRF/XXE guard)
   |
External Adapter Boundaries (honest detection only — NOT installed on Laptop):
  HermesAdapter | OpenClawAdapter | ExternalCUAAdapter (OpenSky, Open Skydive,
                                                        NOCA, NemoClaw, OpenShell)
                                      |
                     Independent Verification Evidence
                                      |
                core/task_journal.py (Pooled SQLite WAL, 15 states)
```

`*` `research-brief` is ready in public RSS/Atom & approved URL mode; paid general web-search keys remain disabled by default.
