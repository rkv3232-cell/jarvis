# JARVIS v0.6.1 — Cloud Intelligence Status & Provider Architecture

## Live Availability on Laptop (`2027-01-01`)
| Provider | Env Key Present | Model Env Present | Discovery Probe | Live Generation Status | Paid Usage |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `groq_cloud` | No | No | `NOT_RUN` | **`BLOCKED`** (key missing) | Disabled (`false`) |
| `gemini_cloud` | **Yes** | No | **`PROVIDER_UNAVAILABLE`** | **`BLOCKED`** (key/endpoint unavailable; free-tier model unconfirmed) | Disabled (`false`) |
| `openrouter_cloud` | No | No | `NOT_RUN` | **`BLOCKED`** (key missing) | Disabled (`false`) |

> **Honesty Rule:** Zero keys were printed or echoed. Zero paid calls were executed. Zero mock responses are ever counted as live AI intelligence.

## Capabilities Implemented (`providers/`)
- Official async REST schemas (`Groq`, `OpenRouter`, `Gemini` via `x-goog-api-key` header — never in query URLs).
- Model discovery (`discover_models()`), explicit free-tier gating (`paid_usage_enabled=False` default).
- Real incremental SSE streaming (`stream_with_route()` in `providers/provider_registry.py`) with bounded context window (`messages[-10:]`), mid-stream failure protection (never restarts silently on another provider), bounded backoff on transient errors, circuit breaker cooldown, and explicit `buffered: true` fallback labeling.
- Multi-turn history forwarding through `/api/chat` and `/api/chat/stream`.
- Hidden-input interactive configurator: `scripts/configure_provider.py --provider <groq|gemini|openrouter>`.
