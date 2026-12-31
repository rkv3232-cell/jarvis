# JARVIS Core API Reference (`core/api.py`, v0.5.0)

> Binds to `127.0.0.1` by default. Missing `JARVIS_CORE_TOKEN` fails closed (`HTTP 503`). Auth runs **before** Pydantic body validation (`401` before `422`).

| Method | Path | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/health` | No | Pure liveness check |
| `GET` | `/ready` | No | Readiness check (`task_journal`, `device_registry`, `routing_config`, `auth_configured`) |
| `GET` | `/api/version` | No | Version (`0.5.0`), PRD ref, `no_local_models` |
| `GET` | `/api/capabilities` | Bearer | Native actions, target enum, runtime-ready skills, planned adapters |
| `POST` | `/api/commands` | Bearer | Orchestrator pipeline (`422` whitespace, `409` conflict, `REMOTE_TRANSPORT_UNAVAILABLE` if unconnected) |
| `GET` | `/api/tasks` | Bearer | Scoped task list |
| `GET` | `/api/tasks/{task_id}` | Bearer | Single task & verification evidence |
| `GET` | `/api/tasks/{task_id}/events` | Bearer | Sanitized task event log |
| `POST` | `/api/tasks/{task_id}/cancel` | Bearer | Immediate cancellation |
| `GET` | `/api/devices` | Bearer | Registered devices & telemetry |
| `POST` | `/api/devices/register` | Bearer | Register/update device + session |
| `POST` | `/api/devices/heartbeat` | Bearer | Heartbeat (`409` session mismatch) |
| `GET` | `/api/mesh/health` | Bearer | Live WebSocket node connect/disconnect/heartbeat stats |
| `GET` | `/api/providers/status` | Bearer | YAML routing health summary |
| `GET` | `/api/providers/capabilities` | Bearer | Async provider capabilities, circuit breaker & usage |
| `GET` | `/api/skills` | Bearer | All 10 skills (`10` handlers registered, `10` ready in RSS/URL mode; paid web search unconfigured) |
| `GET` | `/api/system/status` | Bearer | Runs `system-doctor` skill |
| `POST` | `/api/chat` | Bearer | Memory-aware multilingual conversation engine |
| `POST` | `/api/chat/stream` | Bearer | SSE streaming chat (`meta`, `chunk`, `done`) |
| `GET` | `/api/conversations` | Bearer | Actor-scoped conversation list |
| `GET` | `/api/conversations/{conversation_id}` | Bearer | Actor-scoped messages |
| `GET` | `/api/memory/search` | Bearer | Bounded provenance-tagged memory retrieval |
| `POST` | `/api/memory` | Bearer | Write `fact`, `preference`, or `project` memory |
| `POST` | `/api/documents/analyze` | Bearer | Base64 document extraction & grounded Q&A |
| `POST` | `/api/documents/upload` | Bearer | Multipart upload extraction & Q&A (`5 MB` max, `413` oversize) |
| `GET` | `/api/reminders` | Bearer | Scoped persistent scheduler reminders |
| `POST` | `/api/reminders` | Bearer | Create persistent reminder (picked up automatically by `SchedulerWorker`) |
| `POST` | `/api/reminders/{reminder_id}/cancel` | Bearer | Cancel scheduled reminder |
| `GET` | `/api/scheduler/status` | Bearer | Managed `SchedulerWorker` state (`running`, `ticks`, `last_error`, `last_result`) |
| `GET` | `/api/channels/status` | Bearer | Real Telegram receiver lifecycle state (`disabled`..`polling`/`stale`/`conflicted`), poll age |
| `GET` | `/api/adapters/status` | Bearer | Honest availability for Hermes, OpenClaw, OpenSky/OpenSkydive/NOCA/NemoClaw/OpenShell & Research |
| `POST` | `/api/research/fetch` | Bearer | Safe RSS/Atom & explicit approved public URL fetch (SSRF/XXE protected, `untrusted_external=True`) |
| `WS` | `/ws/tasks` | Bearer header | Scoped per-actor task progress stream |
| `WS` | `/ws/node` | Bearer header | Authenticated outbound node enrollment, heartbeat & `RemoteTransport` dispatch |
