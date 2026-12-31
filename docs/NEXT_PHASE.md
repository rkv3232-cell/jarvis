# Next Engineering Phase (Phase 2 — Vertical Slice & RAJ PC Manifest)

## Goal
Move from **verified Phase 0 + Phase 1 Foundation** to the **first real working end-to-end vertical slice** defined in `JARVIS_PC_FIRST_PRD.md` Section 1 & Section 14.

## Ordered Steps
1. **RAJ PC Phase 0 Manifest:** Run `.\scripts\doctor.ps1` on RAJ PC (`E:\raj verma\Raj Projects\Jarvis`), confirm GPU/disk/Docker/WSL2, and inspect any existing `jarvis-unified-brain`, `opensky`, `open-skydive`, `hermes-agent`, `openclaw`, `NOCA`, and `NemoClaw` checkouts.
2. **Persistent SQLite Task Journal:** Upgrade `core/task_controller.py` to persist task states, idempotency keys, approvals, and evidence across restarts (keeping existing production DBs untouched).
3. **Native Windows Adapter (`adapters/native_windows.py`):** Implement allowlisted app launch (`Calculator`, `Notepad`) with `pywinauto`/Win32 independent process + visible window verification (`B01`/`B02` regression tests).
4. **Device Node & Offline Contract:** Wire paired `PC` / `LAPTOP` heartbeats (`15s` / stale `45s`) so PC-offline explicitly blocks/waits without silent fallback.
5. **Single Telegram Receiver Adapter:** Deterministic `/start`, `/help`, `/status`, `/tasks`, `/cancel` (`B05`) + owner chat allowlist fail-closed auth.
6. **File Q&A Slice:** Local TXT/MD/CSV extraction (`FR-07`) with path validation and synthetic unique marker tests.
7. **Phase 3 Evaluation:** Head-to-head comparison of `Hermes Agent`, `OpenClaw`, `OpenSky`, and `NVIDIA NOCA` using the 100-point rubric before enabling any adapter.

## Open Decision Required From Owner
- If RAJ PC stays off frequently at night, decide whether PC-hosted Telegram is acceptable for v1.0 or if a separate lightweight always-on gateway is needed later.
