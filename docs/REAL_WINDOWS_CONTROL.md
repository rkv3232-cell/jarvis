# JARVIS v1.0.0-rc4 — Real Windows Application Control (Language-Independent UIA)

## Key Empirical Discovery (`hi-IN` Windows 11)
This Laptop's Windows 11 display language is **Hindi (`hi-IN`)**:
- Microsoft Notepad (`11.2609.14.0`): window title `'अनामांकित - नोटपैड'` (localized), **process `Notepad.exe`**, **class `Notepad`**, editable control **`RichEditD2DPT`** (`ControlType=50030`), tab list `AutomationId='TabListView'`.
- Microsoft Calculator (`11.2607.0.0`): window title `'कैल्क्यूलेटर'` (localized), **class `ApplicationFrameWindow`**, **`AutomationId='CalculatorResults'`** (`'प्रदर्शन 10,992 है'`), and language-independent button `AutomationId`s (`num0Button`..`num9Button`, `multiplyButton`, `plusButton`, `divideButton`, `equalButton`, `clearButton`).

Neither adapter relies on English window titles or localized button labels!

## 1. Real Microsoft Calculator (`computer_use/real_calculator.py`) — **`LIVE_E2E PASS`**
- **Safety Separation:** Checks running `CalculatorApp.exe` / `calculator.exe` before launch; preserves existing user sessions by returning `BLOCKED` (`EXISTING_CALCULATOR_SESSION_ACTIVE`).
- **Mechanism:** Launches `calc.exe`, locates exact new `ApplicationFrameWindow` containing `CalculatorResults`, waits for XAML buttons to hydrate, validates `BoundTarget` & `ActionCancellationController` before **every single UIA `InvokePattern.Invoke()` call**, and reads back live `CalculatorResults`.
- **Live Evidence (`task-calc-b256c355`, `2401.04 ms`, verify `1442.40 ms`):**
  - `458 × 24` → `'प्रदर्शन 10,992 है'` → **`10992`** (`8` presses, `395.24 ms`) — **PASS**
  - `125 + 375` → `'प्रदर्शन 500 है'` → **`500`** (`9` presses, `406.41 ms`) — **PASS**
  - `1000 ÷ 4` → `'प्रदर्शन 250 है'` → **`250`** (`8` presses, `364.35 ms`) — **PASS**
  - `Clear` → `'प्रदर्शन 0 है'` → **`0`** (`1` press, `56.30 ms`) — **PASS**
  - Unexpected focus-change guard → aborted safely (`USER_TAKEOVER_FOCUS_CHANGED`) — **PASS**
  - Mid-expression cancel guard → `Cancelled=True, actions_after_cancel=0` — **PASS**
  - Closed cleanly (`closed_cleanly: true`).

## 2. Real Microsoft Notepad (`computer_use/real_notepad.py`) — **`BLOCKED` (Honest Safe Separation)**
- **Implementation:** Complete language-independent `RichEditD2DPT` workflow: launch → confirm single empty tab → bind `BoundTarget` → enter marker (`ValuePattern` / `WM_SETTEXT` / `SendInput`) → independent UIA readback → Save As via `#32770` (`Edit` `1001` + `IDOK=1`, refuses overwrite) → verify disk file + SHA-256 → close → reopen saved file → re-read marker via UIA → close cleanly.
- **Actual Laptop Result:** Returned **`BLOCKED` (`EXISTING_NOTEPAD_SESSION_AMBIGUOUS`)** because Windows 11 Notepad automatically restored an existing user tab (`JARVIS_FULL_AUDIT_HINGLISH.txt`). Per safety policy, we **did not** touch, type into, or close that tab, and **did not** substitute the custom QA Editor fixture!

## 3. Target Integrity & Human Takeover Guard (`computer_use/target_guard.py`)
Revalidates before every side effect: `device_id`, authorization TTL, PID liveness, process name, HWND validity, class name, window title constraint, sensitive-surface metadata guard, and foreground window ownership. Zero global keylogging or continuous input monitoring.
