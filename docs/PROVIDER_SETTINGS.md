# JARVIS v0.7.1 — Secure AI Provider Settings (`windows_dpapi`)

## Architecture
- **Storage Backend (`providers/secret_store.py`):**
  - On Windows (`pywin32` `win32crypt` already installed — zero extra pip installs): API keys are encrypted with OS-level **Windows DPAPI** (`CryptProtectData` / `CryptUnprotectData`), bound strictly to the current Windows user account inside `<data_dir>/provider_secrets.dpapi` (outside Git).
  - Non-secret metadata (`enabled`, `priority`, `model`, `free_tier_only`, `last_success_at`, `last_latency_ms`, `last_error_code`, `context_window`) lives inside `<data_dir>/providers_config.json`.
  - **Zero plaintext API keys** in `localStorage`, React state after submit, SQLite conversation tables, logs, screenshots, or Git.
- **UI (`desktop/src/components/panels/ProviderSettingsSection.tsx`):**
  - Provider dropdown (`Groq`, `Google Gemini`, `OpenRouter`) explicitly showing `LIVE CLOUD` vs `QA FIXTURE` source kind.
  - Masked password input cleared immediately on Save.
  - Model ID input + **Discover Models** dropdown (read-only `/models` — never guesses obsolete models).
  - **Test Conn** (auth + latency ms) and **Test Gen** (bounded synthetic `"Reply with exactly: OK"`, `max_tokens=16`, zero private context, free-tier guard enforced).
  - Enable/Disable toggle, Priority selector (`1..5`), Free-Tier-Only guard, Cooldown status, Last Latency, Last OK timestamp, and **Remove Key** with confirmation dialog.
- **API Routes (`core/api.py`, all fail-closed Bearer-authenticated & allowlisted in `main.cjs`):**
  - `GET /api/providers/config`, `POST /api/providers/configure`, `POST /api/providers/{id}/remove-key`, `POST /api/providers/{id}/discover`, `POST /api/providers/{id}/test-connection`, `POST /api/providers/{id}/test-generation`.
- **CLI Alternative:** `scripts/configure_provider.py --provider <groq|gemini|openrouter>` remains supported.

## How Owner Configures a Valid Free-Tier Key
1. Launch desktop: `.\scripts\start_desktop.ps1 -Port 8788`
2. Open **Config (`Ctrl+5`) → AI Providers (Secure Vault)**.
3. Select provider (`Groq` / `Google Gemini` / `OpenRouter`), paste key into masked input (**NEVER paste keys into chat!**), click **Save Securely**.
4. Click **Discover Models** → pick a verified free-tier model → **Save Securely** → **Test Gen**.
