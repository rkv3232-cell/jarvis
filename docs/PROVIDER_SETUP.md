# Cloud Provider Setup (`providers/`, v0.4.0)

- **Readiness Checker:** `python scripts/provider_doctor.py` (never prints keys or auth headers).
- **Current Shell State (verified 2026-12-31):**
  - `groq_cloud`: `MISSING_KEY`
  - `openrouter_cloud`: `MISSING_KEY`
  - `gemini_cloud`: `configured: true`, `configured_model: false`, `auth_test_status: NOT_RUN_NO_PAID_AUTH` (no live paid/unverified request sent!)
- **Local Mock HTTP Server Verified:** `GroqProvider`, `OpenRouterProvider`, and `GeminiProvider` passed real localhost TCP HTTP chat, streaming, cancellation, error mapping, and fallback tests.
- **No Local Models Rule:** Still strictly enforced in v1.0 (`no_local_models: true`, `paid_usage_enabled: false`).
