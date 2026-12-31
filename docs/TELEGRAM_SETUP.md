# Owner-Only Telegram Setup (`channels/telegram/`, v0.3.0)

> **Strict Single-Receiver Rule:** Never activate a second polling receiver or webhook while another bot/gateway is using the same `TELEGRAM_BOT_TOKEN`.

## Current State
- Adapter implemented and **mock-verified** (`channels/telegram/adapter.py`).
- Live polling is **OFF** (`polling_active: false`) — safe by default.
- Zero live third-party messages sent.

## Secure Activation Checklist (When Ready)
1. Confirm NO existing Telegram receiver / webhook is running on that bot token (`getWebhookInfo` check manually or via owner console).
2. Set in local private `.env` (never commit):
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_OWNER_CHAT_ID`
   - `TELEGRAM_OWNER_USER_ID` (defaults to chat ID if omitted)
3. Verify `/api/channels/status` shows `token_configured: true` and `owner_allowlist_configured: true`.
4. All unauthorized senders/chats fail closed (`UNKNOWN_SENDER_REJECTED` / `UNAUTHORIZED_CHAT_REJECTED`).
5. `/help` dynamically lists only the 15 supported commands; unknown slash commands never fall through into unrelated tasks (**B05 fixed**).
6. Document captions default to read-only Q&A (**no auto-save/print — TG-DOC-01 fixed**).
7. Update offsets persist across restarts in `telegram_offsets.db`.
