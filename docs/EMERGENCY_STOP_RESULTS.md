# JARVIS v1.0.0-rc4 — Emergency Stop & Split-Latency Cancellation Results

We strictly separate **signal latency**, **execution stop latency**, and **resource cleanup latency** — never conflating signaling time with full teardown!

| Scenario | Signal Latency | Stop Latency | Cleanup Latency | Actions After Cancel | Result |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`cancel_all()` local (`e2e_v100rc4`)** | **`0.009 ms`** | immediate | RAM frames cleared | **`0`** | **PASS** |
| **Browser Fill → Submit (`cancel_proof`)** | **`0.011 ms`** | **`0.0 ms`** *(next checkpoint)* | **`687.0 ms`** *(Chromium close)* | **`0`** | **PASS** |
| **Browser Delayed `wait_for` (`cancel_proof`)** | **`0.037 ms`** | **`0.0 ms`** *(Event.wait wakeup)* | **`735.0 ms`** *(Chromium close)* | **`0`** | **PASS** |
| **Real Calculator Mid-Expression (`real_calculator`)** | `< 0.1 ms` | immediate | window closed | **`0`** | **PASS** |
| **Desktop Stream Stop (`e2e_electron_runner`)** | IPC abort | **`55.11 ms`** *(16–55 ms OS jitter)* | upstream closed | **`0`** | **PASS** |
| **Offline PC Cancel (`workflow_e`)** | `< 1 ms` | `7.7 ms` | terminal `blocked`/`cancelled` | **`0`** | **PASS** |
| **Pause / Resume Gate (`POST /api/computer/pause|resume`)** | `< 1 ms` | pauses at next checkpoint | unblocks on `cancel_all()` | **`0`** | **PASS** |
| **Desktop `STOP` Button** | parallel | cancels `TaskJournal` + `voice` + `computer_use` | immediate | **`0`** | **PASS** |
