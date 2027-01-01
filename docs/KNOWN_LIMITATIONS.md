# JARVIS v0.6.2 — Known Limitations & Honest Blockers

1. **Live Cloud AI (`LIVE_API` — `BLOCKED`):** `GROQ_API_KEY` & `OPENROUTER_API_KEY` absent. `GEMINI_API_KEY` is present (`14 chars`, `starts_with_AIza=False`, `GEMINI_MODEL` absent) and `provider_doctor.py --probe` returned **`INVALID_CREDENTIALS` (`HTTP 400`, `INVALID_ARGUMENT`, `API_KEY_INVALID`)**. Zero paid calls attempted.
2. **GitHub Dependabot API Inaccessible Locally:** `gh` CLI not installed; local `npm audit` dropped from **`47 → 0`** after upgrading to `electron@45.8.3`. Confirm GitHub banner after push.
3. **Python `pip-audit` Not Installed:** No automated Python CVE scanner run on this Laptop (`C:` untouched); run inside CI or RAJ PC venv (`E:`).
4. **RAJ PC Offline:** Cross-machine physical `Laptop ↔ RAJ PC` `WS /ws/node` execution awaits RAJ PC coming online.
5. **External Agents Not Installed on Laptop:** `Hermes`, `OpenClaw`, `OpenSky`, `Open Skydive`, `NOCA`, `NemoClaw`, `OpenShell` remain adapter boundaries only.
6. **Live Telegram Polling Not Run:** Credentials absent; single-receiver safety enforced.
7. **Original 3D Robot Avatar Reserved for Phase 06B-4:** Extensible `AvatarRenderer` interface (`11/11` states) is ready; fast 2D Canvas J.A.R.V.I.S 08 Orb remains active default (`docs/AVATAR_ARCHITECTURE.md`).
8. **Portable `.exe` Packaging Deferred:** Launch via `scripts/start_desktop.ps1`; `electron-builder` best done on RAJ PC (`E:` `132+ GB` free).
9. **Voice Cloning & Private Camera:** Intentionally **ON HOLD** / **OFF**; zero local AI/OCR/voice models.
