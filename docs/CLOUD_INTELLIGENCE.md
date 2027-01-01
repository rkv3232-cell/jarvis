# JARVIS v0.6.2 — Cloud Intelligence Status & Provider Diagnosis

## Approved Configuration Audit (Strictly Key Names/Presence — Zero Values Printed)
Checked approved locations only:
- Process / User environment variables
- `D:\Agent anti\jarvis` (`.env.example` template only — no live `.env`)
- `D:\Agent anti\jarvis_brain` (no `.env` present)
- `D:\Agent anti\jarvis_node` (no `.env` present)
- `~/.jarvis/` (empty)

| Provider | Key Present | Key Length / Format | Model Env Set | `provider_doctor.py --probe` | Live Generation (`LIVE_API`) | Paid Usage |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `groq_cloud` | No | — | No | `MISSING_KEY` (`NOT_RUN`) | **`BLOCKED`** | Disabled (`false`) |
| `openrouter_cloud` | No | — | No | `MISSING_KEY` (`NOT_RUN`) | **`BLOCKED`** | Disabled (`false`) |
| `gemini_cloud` | **Yes** | **`14 chars`, `starts_with_AIza=False`** *(valid Google AI Studio keys are ~39 chars starting with `AIza`)* | No | **`INVALID_CREDENTIALS`** (`HTTP 400`, `INVALID_ARGUMENT`, `API_KEY_INVALID`) | **`BLOCKED`** | Disabled (`false`) |

## Exact Gemini Diagnosis Fix (`v0.6.2`)
Previously `GeminiProvider.discover_models()` mapped HTTP `400` responses into generic `PROVIDER_UNAVAILABLE` and did not catch `httpx.RequestError`.
In **`v0.6.2`**:
- Added `extract_sanitized_error_meta()` in `providers/base.py` (parses ONLY strict uppercase enum `error.status` and `error.details[].reason`, **never** raw messages or keys).
- Added `ProviderErrorCode.NETWORK_ERROR` and `ProviderErrorCode.BAD_REQUEST`.
- `classify_http_status()` now accurately maps Google's HTTP `400` + `API_KEY_INVALID` (or expired/blocked key reasons) → **`INVALID_CREDENTIALS`**, `RESOURCE_EXHAUSTED` → **`QUOTA_EXHAUSTED`**, `NOT_FOUND` → **`MODEL_UNAVAILABLE`**.
- Added `--probe` flag to `scripts/provider_doctor.py` for read-only `/models` discovery (zero paid generation calls).

## Current Official Gemini API Status (Checked 2027-01-01)
- `gemini-2.0-flash` / `gemini-2.0-flash-001` are retired/shut down, and `gemini-2.5-flash` is deprecated/transitioning toward newer Flash variants.
- **No model ID is hardcoded or auto-selected.** Once owner saves a valid free-tier key via `scripts/configure_provider.py --provider <gemini|groq|openrouter>`, run `provider_doctor.py --probe` to select an actually returned free-tier model ID.
