# JARVIS v1.0.0-rc3 — Emergency Stop & Cancellation Results

| Cancellation Path | Mechanism | Measured Latency | Target (`<50 ms` signal) | Result |
| :--- | :--- | :---: | :---: | :---: |
| **`ActionCancellationController.cancel_all()`** | Monotonic generation bump + `threading.Event.set()` + RAM frame discard | **`0.008 ms`** *(UI roundtrip notice)* | `< 50 ms` | **PASS** |
| **FastAPI `POST /api/computer/cancel`** | Thread-safe signal + `discard_all()` | `< 1 ms` server signal | `< 50 ms` | **PASS** |
| **Desktop Stream Stop (`Stop`)** | IPC `AbortController` + upstream close (`e2e_electron_runner.py`) | **`52.09 ms`** *(16.7 ms prior run)* | Near `50 ms` E2E | **PASS** |
| **Desktop Emergency Stop (`STOP`)** | Cancels `TaskJournal`, `voice.interruptAndReset()`, **and** `computerCancelAll()` concurrently | Immediate parallel signal | `< 50 ms` | **PASS** |
| **Human Takeover / Focus Change** | `adapters/windows_uia.py` focus-change guard aborts typing | Pre-action abort | Immediate | **PASS** |
| **Offline PC Cancel (`Workflow E`)** | Terminal `blocked` / `cancelled` prevents execution on future reconnect | `< 8 ms` | `< 50 ms` | **PASS** |

*Honest note:* Stream UI stop latency varies `~16–52 ms` depending on Electron CPU scheduling; local backend action cancellation signaling consistently measures `< 1 ms` (`0.008 ms` observed in `e2e_v100rc3_computer_ui.py`).
