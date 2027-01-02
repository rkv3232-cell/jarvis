# J.A.R.V.I.S. — PC-First Personal AI Assistant (`rkv3232-cell/jarvis`)

> **Primary Spec:** [docs/JARVIS_PC_FIRST_PRD.md](docs/JARVIS_PC_FIRST_PRD.md) (v1.0)  
> **Current Version:** **`v1.0.0-rc3`** *(Integration Candidate — Electron `45.8.3` + Three.js `0.188.0` + Windows DPAPI Vault + Groq Free-Tier STT + Windows SAPI TTS + Unified `computer_use/` + `Ctrl` Panel)* — Real Workflows **A–E** (Win32 QA Editor SHA-256, Calc `458×24=10992` isolated, isolated Playwright table+modal+form, privacy-first one-shot `PrintWindow` + pixel diff, Offline PC zero fallback), **`AUTO` Nemotron live-verified (`2/2`)**, **`0.008 ms`** local cancel signal, **`98/98` pytest**, **`5/5` `e2e_v100rc3_computer_ui`**, **`4/4` `e2e_v100`**, **`5/5` `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron (`149.62 ms` first chunk)**, **`14/14` soak (`56 FPS`, `423.75 → 524.06 → 502.67 MB`, `procs: 4`)**.  
> **Safety Locks:** Continuous screen capture `OFF`, Cloud Vision `BLOCKED`, OpenSky `TEMPLATE_ONLY`, Camera `OFF`, Wake-word `DISABLED_POLICY`, Voice Cloning `ON HOLD`, Aadhaar/banking/OTP earliest-boundary blocked.

## Quick Launch
```powershell
.\scripts\desktop_doctor.ps1
.\scripts\start_desktop.ps1 -Port 8788
.\scripts\stop_desktop.ps1
```

## Key Docs
- [PHASE_09B_TEST_REPORT.md](docs/PHASE_09B_TEST_REPORT.md) | [COMPUTER_USE_ARCHITECTURE.md](docs/COMPUTER_USE_ARCHITECTURE.md) | [WINDOWS_CONTROL_MATRIX.md](docs/WINDOWS_CONTROL_MATRIX.md) | [BROWSER_AUTOMATION.md](docs/BROWSER_AUTOMATION.md)
- [SCREEN_PRIVACY.md](docs/SCREEN_PRIVACY.md) | [OPENSKY_COMPATIBILITY.md](docs/OPENSKY_COMPATIBILITY.md) | [ACTION_VERIFICATION.md](docs/ACTION_VERIFICATION.md) | [EMERGENCY_STOP_RESULTS.md](docs/EMERGENCY_STOP_RESULTS.md) | [WORKFLOW_EVIDENCE.md](docs/WORKFLOW_EVIDENCE.md)
- [PHASE_09A_TEST_REPORT.md](docs/PHASE_09A_TEST_REPORT.md) | [DESKTOP_PERFORMANCE.md](docs/DESKTOP_PERFORMANCE.md) | [CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | [NEXT_PHASE.md](docs/NEXT_PHASE.md)
