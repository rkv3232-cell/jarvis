# Next Phase Plan — Phase 10 RAJ PC Dual-Machine Cutover (`v1.0.0` Candidate)

## Completed in `v1.0.0-rc4` (Phase 09C)
- **Language-Independent Real Calculator GUI (`REAL_APP`, `LIVE_E2E PASS`):** Real Win11 Hindi Calculator operated via UIA `InvokePattern` (`458×24=10992`, `125+375=500`, `1000÷4=250`, Clear, focus abort, cancel `actions_after_cancel=0`, `2401.04 ms`).
- **Real Microsoft Notepad Safe Separation (`REAL_APP`, `BLOCKED`):** Full `RichEditD2DPT` + `#32770` `IDOK=1` save/reopen/SHA-256 flow implemented; honestly blocked on Laptop to protect restored user tab `JARVIS_FULL_AUDIT_HINGLISH.txt`.
- **Public Read-Only Browser (`docs.python.org`, `LIVE_E2E PASS`):** Isolated Playwright, `read_only_mode=True`, same-site link, section summary, `go_back`, 2-tab lifecycle, `0` errors (`3106.04 ms`).
- **Split-Latency Emergency Stop (`cancel_proof`, `LIVE_E2E PASS`):** Signal `0.009–0.037 ms`, stop `0.0 ms` (checkpoint), cleanup `687–735 ms` (Chromium), `actions_after_cancel=0`, Pause/Resume endpoints.
- **Screen Vision v2 (`workflow_d_v2`, `LIVE_E2E PASS`):** Crop + `pixel_diff_only` + `accessibility_tree_metadata` + vision metadata audit (`CLOUD_VISION: BLOCKED`).
- **NL Hinglish Actions & `Ctrl` Panel `v1.0.0-rc4`:** `REAL_APP` vs `QA_FIXTURE` vs `BOUNDARY_ONLY` matrix, Pause/Resume/Retry, Target Device badge.
- **RAJ PC Deployment Scripts Updated & Dry-Run Verified (`PARSE_ERRORS=0`).**
- **Full Regression Green:** **`102/102` pytest**, **`5/5` `e2e_v100rc4_computer_ui`**, **`4/4` `e2e_v100`**, **`5/5` `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron**, **`14/14` soak (`60 FPS`, `424.54 → 529.43 → 504.87 MB`, `procs: 4`, `0` leaks)**.

## Next Steps (Phase 10 — Physical RAJ PC)
1. Close user Notepad tabs (when convenient) and run `real_notepad` once cleanly to verify live Win11 save/reopen/SHA-256 on real `Notepad.exe`.
2. On RAJ PC (`E:\raj verma\Raj Projects\Jarvis`), run `git pull origin main` → `.\scripts\raj_pc_setup_launcher.ps1 -DryRun` → `.\scripts\raj_pc_discover_agents.ps1`.
3. Create clean `.venv`, verify `desktop/` build, configure fresh RAJ PC DPAPI vault (never copy Laptop vault!), start Brain + Desktop, and pair Laptop ↔ RAJ PC over `WS /ws/node` (Tailscale/LAN).
4. Evaluate cloned `hermes-agent`, `openclaw`, `NOCA`, `NemoClaw` read-only behind `PolicyEngine`, perform manual Hindi mic STT check, and verify zero-cost vision provider when non-429 free tier is available.
