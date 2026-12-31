# JARVIS Core API Reference (`core/api.py`, v0.2.0)

> Binds to `127.0.0.1` by default. Missing server token (`JARVIS_CORE_TOKEN`) fails closed (`HTTP 503`). Protected endpoints enforce `Authorization: Bearer <token>` **before** Pydantic body validation (`401` before `422`).

| Method | Path | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/health` | No | Pure liveness check (zero DB scans or remote calls) |
| `GET` | `/ready` | No | Readiness check (`task_journal`, `device_registry`, `routing_config`, `auth_configured`) |
| `GET` | `/api/version` | No | Version, PRD reference, `no_local_models` flag |
| `GET` | `/api/capabilities` | Bearer | Native actions, target enum, executable skills, planned adapters |
| `POST` | `/api/commands` | Bearer | Runs full orchestrator pipeline (rejects whitespace-only with `422`; idempotency conflict `409`) |
| `GET` | `/api/tasks` | Bearer | Scoped list of tasks for authenticated actor |
| `GET` | `/api/tasks/{task_id}` | Bearer | Single task state and independent evidence |
| `GET` | `/api/tasks/{task_id}/events` | Bearer | Sanitized task state-transition event log |
| `POST` | `/api/tasks/{task_id}/cancel` | Bearer | Immediate cancellation request |
| `GET` | `/api/devices` | Bearer | Registered devices, connection state (`online`/`stale`/`offline`), telemetry |
| `POST` | `/api/devices/register` | Bearer | Register/re-register a paired node and session ID |
| `POST` | `/api/devices/heartbeat` | Bearer | Update heartbeat & read-only telemetry (rejects session mismatch `409`) |
| `GET` | `/api/providers/status` | Bearer | Cloud-first provider health summary (zero secret values) |
| `GET` | `/api/skills` | Bearer | All 10 skills with 7 honesty flags (`3` bound, `7` metadata-only) |
| `GET` | `/api/system/status` | Bearer | Runs `system-doctor` skill handler and returns verified telemetry |
| `WS` | `/ws/tasks` | Bearer header | Scoped per-actor task update stream (`1008` close on invalid/missing auth; `ping` → `pong`) |

## Response Security Headers
- `X-Request-ID` (propagated or generated per request)
- `X-Content-Type-Options: nosniff`
