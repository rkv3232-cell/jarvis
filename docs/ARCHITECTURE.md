# Architecture — J.A.R.V.I.S. PC-First Core (v0.4.0)

```text
CLI (scripts/jarvis_chat.py) / HUD / Telegram Runner (opt-in)
                            |
                core/api.py (FastAPI v0.4.0)
      Fail-closed Bearer Auth + Request ID + SSE + /ws/tasks
                            |
               core/conversation_engine.py
  IntentRouter -> ContextManager -> MemoryRetriever -> Doc Q&A
                            |
                  core/orchestrator.py
    Strict Local vs Remote Binding + Idempotency + PolicyEngine
                            |
   +------------------------+------------------------+
   |                        |                        |
SkillRegistry        NativeWindowsAdapter     WS /ws/node
(10 reg / 9 ready)   (typed, verified)     CommandDispatcher
                                           WebSocketRemoteTransport
                            |
             Independent Verification Evidence
                            |
       core/task_journal.py (Pooled SQLite WAL, 15 states)
```

## Major v0.4.0 Additions
- `core/sqlite_pool.py` — Thread-local pooled WAL connections (`15×–17.5×` faster warm API latency).
- `channels/telegram/{client,runner}.py` + `scripts/{start,stop,telegram_doctor}.ps1` — Full async Bot API HTTP client, `retry_after`, callback queries, file downloads, exclusive `ReceiverLock`, opt-in only.
- `devices/{pairing,connection_health,command_dispatcher,remote_transport,node_connection,node_runtime}.py` + `scripts/{start,stop,node_doctor}.ps1` — Real authenticated outbound WebSocket mesh (`LAPTOP`/`PC`), verified via 3-process localhost integration test.
- `core/scheduler.py` — Persistent SQLite proactive scheduler (recurring, timezone, missed policy, quiet hours, alert dedup, fake sink).
- `scripts/provider_doctor.py` — Sanitized provider readiness report.
- `core/skill_registry.py` — All `10` handlers bound (`9` ready, `1` honestly blocked `research-brief`).
