# JARVIS v1.0.0-rc3 — Unified Computer-Use Architecture

## Core Design Principle
Every desktop, browser, screen, and workflow operation routes through the **single existing JARVIS Core** (`core/api.py`, `PolicyEngine`, `TaskJournal`, `CommandOrchestrator`, `TaskTruthEngine`). No adapter can grant itself permissions or mark an unverified action `COMPLETED`.

## Execution Pipeline
`Intent` → `Resolve Target` → `Policy & Privacy Guard` → `Approval (if L3)` → `Execute` → `Observe Outcome` → `Independent Verify` → `Report`

## Modular `computer_use/` Package

| Module | Tier | Role |
| :--- | :---: | :--- |
| `computer_use/contracts.py` | Shared | `ActionTier`, `ActionStepState`, `ActionEvidenceRecord`, `WorkflowStepResult`, `WorkflowReport` |
| `computer_use/cancellation.py` | Shared | Monotonic `ActionCancellationController` (`<50ms` signaling, generation guard, Emergency Stop) |
| `computer_use/scoped_files.py` | Tier 1 | Containment-enforced workspace file ops (blocks traversal, absolute paths, `.db`/`.dpapi`/`.env`/`.key`) |
| `computer_use/window_inspector.py` | Tier 1 / 1.5 | Real Win32 window list (`[REDACTED_PROTECTED_WINDOW]`), focus/min/max/restore, safe control enumeration (`ES_PASSWORD` redacted), extended CPU/RAM/battery/disk/display telemetry |
| `computer_use/screen_privacy.py` | Tier 3 | Earliest-boundary metadata guard blocking Aadhaar/UCL/banking/OTP/password/payment/secret windows; locks continuous capture `OFF`; separate cloud vision consent |
| `computer_use/screen_capture.py` | Tier 3 | One-shot Win32 `PrintWindow` capture into RAM (max `4` frames, `960px` cap), stdlib PNG encoder, SHA-256 hash, pixel-diff comparison, explicit `discard()` |
| `computer_use/workflows.py` | Workflows | Real multi-step Workflows A (QA Editor save/hash), B (Calc `458×24`), C (Playwright QA site), D (One-shot Vision diff), E (Offline PC zero fallback + cancel) |
| `computer_use/service.py` | Controller | Unified `ComputerUseService` integrating `PlaywrightBrowserAdapter`, `ExternalCUAAdapter` (`opensky`, `noca`, `nemoclaw`, `openshell`), `HermesAdapter`, `OpenClawAdapter` |

## Desktop Integration (`Ctrl` Tab)
- [ComputerControlPanel.tsx](file:///D:/Agent%20anti/jarvis/desktop/src/components/panels/ComputerControlPanel.tsx) connects strictly through Electron's allowlisted IPC proxy (`main.cjs`).
- Emergency Stop cancels **tasks**, **voice**, **and** `computer_use` (`ActionCancellationController` + frame discard) concurrently.
