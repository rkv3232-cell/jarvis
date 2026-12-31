# RAJ PC Setup Guide (Next Session — `E:\raj verma\Raj Projects\Jarvis`)

> **Do NOT run heavy installs yet** until Phase 0 manifest check completes cleanly on RAJ PC.

## 1. Sync Official Repository
```powershell
cd "E:\raj verma\Raj Projects\Jarvis"
git status
git pull origin main
```
*(If `E:\raj verma\Raj Projects\Jarvis` is not yet linked to `origin` cleanly, verify `git remote -v` first — never force-overwrite uncommitted work.)*

## 2. Run Read-Only Doctor Preflight
```powershell
.\scripts\doctor.ps1
```
Check and record:
- Actual Windows edition/build, CPU, RAM, GPU (confirm whether dedicated GPU exists or Intel UHD only).
- Free space on `C:` and `E:`.
- Non-Store Python 3.12+, Node version (note OpenSky Node 24 guidance vs system Node), Git, WSL2, Docker.
- `health_check.py` JSON output (`ok: true`, `no_local_models: true`, `10/10` valid skills, `0` runtime-bound executable).

## 3. Run Isolated Foundation Tests
```powershell
python -m pytest -v tests/test_foundation.py
```

## 4. Prepare Local Private `.env` (Never Commit)
1. Copy `.env.example` → `.env`.
2. Fill ONLY working keys locally (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, valid `GEMINI_API_KEY`, optional `VISION_API_KEY`).
3. Set `CHATGPT_HISTORY_DB` to the verified local backup copy path (strictly read-only).
4. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_OWNER_CHAT_ID` ONLY for the **one** chosen active receiver.

## 5. Test Read-Only Memory Search Safely
```powershell
python scripts/memory_search.py "trading" --db "<PATH_TO_CHATGPT_HISTORY_DB>" --limit 3
```

## 6. Clean Decision Gates Before Installing Heavy Stacks
1. Confirm **PC-off Telegram availability** (PC-hosted default vs future always-on server).
2. Confirm existing `jarvis-unified-brain` / `opensky` / `open-skydive` folders present on RAJ PC.
3. Verify WSL2 + Docker health ONLY if evaluating `NVIDIA/NOCA` + `NVIDIA/NemoClaw`.
