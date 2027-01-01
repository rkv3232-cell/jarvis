# JARVIS v0.7.1 — Cloud Intelligence Status & Approved Configuration

## Laptop Approved Source Audit (Zero Values Printed)
- Checked process/user env vars, `D:\Agent anti\jarvis`, `D:\Agent anti\jarvis_brain`, `D:\Agent anti\jarvis_node`, and `~/.jarvis/`.
- **`groq_cloud`:** Key missing (`MISSING_KEY`), model unset → **`BLOCKED`**
- **`openrouter_cloud`:** Key missing (`MISSING_KEY`), model unset → **`BLOCKED`**
- **`gemini_cloud`:** `GEMINI_API_KEY` present (`len=14`, `starts_with_AIza=False`), model unset → **`INVALID_CREDENTIALS` (`HTTP 400`, `INVALID_ARGUMENT`, `API_KEY_INVALID`)** → **`BLOCKED`**
- **Windows DPAPI Vault (`win32crypt`):** **`WIN32CRYPT_DPAPI_OK=True`** — ready inside **Settings → AI Providers (Secure Vault)**!
- **Free-Tier Enforcement:** `paid_usage_enabled=False` and `free_tier_only=True` default. Never assumes `free` in model name guarantees permanent free access; never hardcodes obsolete models (`gemini-2.0-flash` retired, `gemini-2.5-flash` deprecated).
- **Truthful Provenance:** `qa_fixture` / `mocked` providers are explicitly tagged in the UI and **never** counted as `live_ready_count`.
