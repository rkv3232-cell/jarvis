# Owner-Only Telegram Setup (`channels/telegram/`, v0.4.0)

- **HTTP Layer:** `channels/telegram/client.py` (`getMe`, `getWebhookInfo`, `getUpdates`, `sendMessage`, `editMessageText`, `answerCallbackQuery`, `getFile`, safe bounded download, `429 retry_after`, zero token leakage in errors/URLs).
- **Polling Runner:** `channels/telegram/runner.py` (exclusive `ReceiverLock` prevents duplicate receivers, refuses polling if a webhook is active, persists offset in `telegram_offsets.db`).
- **Default State:** Polling is **OFF** (`polling_active: false`).
- **Scripts:**
  - `.\scripts\telegram_doctor.ps1` (read-only sanitized check)
  - `.\scripts\start_telegram.ps1` (refuses unless `JARVIS_ENABLE_TELEGRAM_POLLING=1` + token + owner allowlist + no lock)
  - `.\scripts\stop_telegram.ps1` (stops recorded PID + removes lock)
- **Live Status:** Real Telegram network polling NOT yet run (no credentials in shell; zero external messages sent). Local mock HTTP server test verified full transport + dedup + callback + `retry_after`!
