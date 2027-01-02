# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v1.0.0-rc4`** *(Integration Candidate — Electron `45.8.3` + Three.js `0.188.0` + Windows DPAPI Vault + Groq Free-Tier STT + Windows SAPI TTS + Real Windows UIA + Isolated Playwright Docs + Unified `computer_use/` + `Ctrl` Panel)* — **Real Win11 Calculator GUI (`LIVE_E2E PASS`, `2401.04 ms`)**, **Real Notepad Safe Separation (`BLOCKED` on restored user tab)**, **Public Read-Only `docs.python.org` (`3106.04 ms`, `0` errors)**, **Split-Latency Emergency Stop (signal `0.009–0.037 ms`, stop `0.0 ms`, cleanup `687–735 ms`, `0` actions after cancel)**, **`102/102` pytest**, **`5/5` `e2e_v100rc4_computer_ui`**, **`4/4` `e2e_v100`**, **`5/5` `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron (`462 ms` cold, `152 ms` first chunk)**, **`14/14` soak (`60 FPS`, `424.54 → 529.43 → 504.87 MB`, `procs: 4`, `0` leaks)**.  
> **Safety Locks:** Continuous screen capture `OFF`, Cloud Vision `BLOCKED`, OpenSky `TEMPLATE_ONLY`, Camera `OFF`, Wake-word `DISABLED_POLICY`, Voice Cloning `ON HOLD`, Aadhaar/banking/OTP earliest-boundary blocked.

## Quick Launch
```powershell
.\scripts\desktop_doctor.ps1
.\scripts\start_desktop.ps1 -Port 8788
.\scripts\stop_desktop.ps1
```

## Key Docs
- [PHASE_09C_TEST_REPORT.md](docs/PHASE_09C_TEST_REPORT.md) | [REAL_WINDOWS_CONTROL.md](docs/REAL_WINDOWS_CONTROL.md) | [BROWSER_WORKFLOWS.md](docs/BROWSER_WORKFLOWS.md) | [SCREEN_UNDERSTANDING.md](docs/SCREEN_UNDERSTANDING.md) | [RAJ_PC_DEPLOYMENT_READY.md](docs/RAJ_PC_DEPLOYMENT_READY.md)
- [EMERGENCY_STOP_RESULTS.md](docs/EMERGENCY_STOP_RESULTS.md) | [ACTION_VERIFICATION.md](docs/ACTION_VERIFICATION.md) | [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [DESKTOP_PERFORMANCE.md](docs/DESKTOP_PERFORMANCE.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md) | [RAJ_PC_SETUP.md](docs/RAJ_PC_SETUP.md)
- [PHASE_09B_TEST_REPORT.md](docs/PHASE_09B_TEST_REPORT.md) | [PHASE_09A_TEST_REPORT.md](docs/PHASE_09A_TEST_REPORT.md) | [COMPUTER_USE_ARCHITECTURE.md](docs/COMPUTER_USE_ARCHITECTURE.md) | [OPENSKY_COMPATIBILITY.md](docs/OPENSKY_COMPATIBILITY.md)
