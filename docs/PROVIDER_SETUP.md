# Cloud Provider Setup (`providers/`, v0.3.0)

> **v1.0 Rule:** Strictly cloud-first — NO local LLM, vision, OCR, embedding, or voice models. Paid usage is **disabled by default** (`paid_usage_enabled: false`). Zero hardcoded/guessed model IDs.

## Supported Providers
| Provider | Env Key | Env Model | Official Schema | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Groq** | `GROQ_API_KEY` | `GROQ_MODEL` | OpenAI-compatible (`/openai/v1/chat/completions`, `/models`) | Fast chat & streaming |
| **OpenRouter** | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL` | OpenAI-compatible (`/api/v1/chat/completions`, `/models`) | Deep reasoning & coding |
| **Gemini** | `GEMINI_API_KEY` | `GEMINI_MODEL` | REST `x-goog-api-key` header (NOT URL query!) | Reasoning & vision |

## Setup Rules
1. Set keys and **verified** model IDs in local `.env` (never commit `.env`, never paste keys in chat or argv).
2. Run `GET /api/providers/capabilities` (with Bearer auth) to confirm `configured` and `model_configured` without echoing values.
3. Discover available models via `await provider.discover_models()` before setting `*_MODEL`.
4. Free quota is never assumed permanent; confirm authorized free usage before enabling `allow_cloud_chat=true`.
5. Private context is **never silently forwarded** to a fallback provider (`PRIVACY_REROUTE_BLOCKED`).
