# JARVIS v0.7.2 — Secure AI Provider Settings (`windows_dpapi`)

## Architecture
- **Storage Backend (`providers/secret_store.py`):**
  - On Windows (`pywin32` `win32crypt` already installed — zero extra pip installs): API keys are encrypted with OS-level **Windows DPAPI** (`CryptProtectData` / `CryptUnprotectData`), bound strictly to the current Windows user account inside `<data_dir>/provider_secrets.dpapi` (outside Git).
  - Non-secret metadata (`enabled`, `priority`, `model`, `model_eligibility`, `free_tier_only`, `last_success_at`, `last_latency_ms`, `last_error_code`, `context_window`) lives inside `<data_dir>/providers_config.json`.
  - **Zero plaintext API keys** in `localStorage`, React state after submit, SQLite conversation tables, logs, screenshots, or Git.
- **First-Run Setup Experience (`desktop/src/components/panels/ProviderSettingsSection.tsx`):**
  - Displays prominent **`AI setup required`** banner (`data-testid="first-run-ai-notice"`) whenever `live_ready_count === 0`.
  - Shows **Model Eligibility** selector (`unknown` fail-closed default / `verified_free` / `paid`) and live **Session Budget** counter (`requests_used / max_requests`, `tokens_used / max_tokens`).
  - Changing a model ID resets `model_eligibility` back to `unknown` until explicitly re-validated.
  - Provider dropdown (`Groq`, `Google Gemini`, `OpenRouter`) explicitly showing `LIVE CLOUD` vs `QA FIXTURE` source kind.
  - Masked password input cleared immediately on Save, **Discover Models**, **Test Conn** (auth + latency ms), **Test Gen** (bounded synthetic `"Reply with exactly: OK"`, `max_tokens=16`, eligibility + budget enforced), Enable/Disable, Priority (`1..5`), Free-Tier-Only guard, Cooldown status, and confirm-gated **Remove Key**.
- **API Routes (`core/api.py`, Bearer-authenticated & allowlisted in `main.cjs`):**
  - `GET /api/providers/config` (now includes `budget` snapshot and `live_ready_count` gated on `model_eligibility === "verified_free"`), `POST /api/providers/configure`, `POST /api/providers/{id}/remove-key`, `POST /api/providers/{id}/discover`, `POST /api/providers/{id}/test-connection`, `POST /api/providers/{id}/test-generation`.
- **CLI Alternative:** `scripts/configure_provider.py --provider <groq|gemini|openrouter>` remains supported.

## How Owner Configures a Valid Free-Tier Key
1. Launch desktop: `.\scripts\start_desktop.ps1 -Port 8788`
2. Open **Config (`Ctrl+5`) → AI Providers (Secure Vault)**.
3. Select provider (`Groq` / `Google Gemini` / `OpenRouter`), paste key into masked input (**NEVER paste keys into chat!**), click **Save Securely**.
4. Click **Discover Models** → select a verified free-tier model → set **Model Eligibility** to **`verified_free`** → **Save Securely** → **Test Gen**.
