# RAJ PC Setup Guide (`E:\raj verma\Raj Projects\Jarvis`, v0.3.0)

## 1. Sync & Verify
```powershell
cd "E:\raj verma\Raj Projects\Jarvis"
git pull origin main
.\scripts\doctor.ps1
python -m pytest -q tests/test_foundation.py
python -m pytest -q tests/test_phase2_core.py
python -m pytest -q tests/test_phase3_engine.py
```

## 2. Configure Local Private `.env` (Never Commit)
- Copy `.env.example` → `.env`.
- Add verified free-tier keys + model IDs (`GROQ_API_KEY` / `GROQ_MODEL`, `OPENROUTER_API_KEY` / `OPENROUTER_MODEL`, `GEMINI_API_KEY` / `GEMINI_MODEL`). See [PROVIDER_SETUP.md](PROVIDER_SETUP.md).
- For Telegram: confirm NO other receiver/webhook is active, then fill `TELEGRAM_BOT_TOKEN` & `TELEGRAM_OWNER_CHAT_ID`. See [TELEGRAM_SETUP.md](TELEGRAM_SETUP.md).
- Set `CHATGPT_HISTORY_DB` to read-only backup path if desired.

## 3. Run JARVIS Core & CLI Client
```powershell
$env:JARVIS_CORE_TOKEN = "<strong-random-token>"
$env:JARVIS_DEVICE_ROLE = "PC"
$env:JARVIS_DEVICE_ID = "raj-pc-primary"
.\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice
python scripts/jarvis_chat.py --url http://127.0.0.1:8788
```
Stop cleanly: `.\scripts\stop_brain.ps1`.
