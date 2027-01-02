# Next Phase Plan — Phase 10 RAJ PC Dual-Machine Deployment (`v1.0.0` Candidate)

## Completed in `v1.0.0-rc3` (Phase 09B)
- **Live `AUTO` Nemotron Routing Verified (`2/2` cap):** Both coding Hinglish + Python code (`14.0 s`) and 2-line follow-up (`10.6 s`) hit `nvidia/nemotron-3.5-lightning:free` automatically inside real Electron.
- **Unified `computer_use/` Package & `Ctrl` Desktop Panel:** `WindowInspector`, `ScreenPrivacyGuard`, `ScreenCaptureService`, `ScopedFileOps`, `ActionCancellationController` (`0.008 ms` signal), and `ComputerControlPanel.tsx`.
- **Real Workflows A–E Verified:** WF-A QA Editor (`186.58 ms`, SHA-256), WF-B Calc (`458×24=10992`), WF-C Playwright (`2791.59 ms`, table+modal+form+delayed), WF-D Screen Vision (`78.62%` diff, Aadhaar guard blocked, frames discarded), WF-E Offline PC (zero local fallback, terminal `blocked`).
- **Full Regression Green:** **`98/98` pytest**, **`5/5` `e2e_v100rc3_computer_ui`**, **`4/4` `e2e_v100`**, **`5/5` `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron (`149.62 ms` first chunk)**, **`14/14` soak (`56 FPS`, `423.75 → 524.06 → 502.67 MB`, `procs: 4`, `0` leaks)**.

## Recommended RAJ PC Deployment Plan (`E:\raj verma\Raj Projects\Jarvis`)
1. **Sync & Preflight on RAJ PC (`i9-14900K`, `31.77 GB RAM`):** `git pull origin main` → run `scripts/raj_pc_preflight.ps1` + `pytest -q` (verify clean Python venv + DPAPI vault setup on PC — never copy `data/` over Git!).
2. **Enable Authenticated Dual-Machine Mesh (`WS /ws/node`):** Pair Laptop (`raj-laptop-node`) ↔ RAJ PC (`raj-pc-node`), verify live `PC` online status + real remote task execution (`PC par Notepad kholo`) with matching remote evidence + clean disconnect fallback.
3. **Evaluate Local RAJ PC Agent Checkouts (Read-Only First):** Inspect `hermes-agent/`, `openclaw/`, `NOCA/`, `NemoClaw/` already cloned on `E:\` behind `PolicyEngine` + `TaskTruthEngine`. Optionally evaluate `OpenSky` strictly inside an isolated runner.
4. **Final Human QA Before `v1.0.0` GA:** Owner manual Hindi mic check (`groq_whisper_stt`), optional Windows Hindi speech pack install, optional single Telegram receiver cutover, and optional zero-key weather API.
