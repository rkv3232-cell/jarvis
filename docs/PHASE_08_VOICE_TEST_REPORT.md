# JARVIS v1.0.0-rc1 — Phase 08 Voice & Streaming Verification Report

> **Release Readiness:** **Integration Candidate (`v1.0.0-rc1`)** — **NOT** declared full production release ready until Phase 09 live desktop cloud-prompt optimization, `LIVE_STT` credit confirmation, and RAJ PC dual-machine QA complete.

## 1. Live OpenRouter Streaming Re-Verification (`4 / 4` Exact Phase 08 Budget Used — `0` Extra Calls)

| Req | Model | Context | HTTP | Chunks | Incremental | TTFT / Total | Outcome |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **1/4** | `liquid/lfm-3-1.7b:free` | Direct API short prompt (`12 + 15`) | `200` | `15` | **`true`** | `2689.1 ms` / `2806.1 ms` | **PASS** — `"12 + 15 ka jawaab **27** hai!"` |
| **2/4** | `nvidia/nemotron-3.5-lightning:free` | Direct API short prompt (`12 + 15`) | `200` | `6` | **`true`** | `5691.3 ms` / `5943.7 ms` | **PASS** — Phase 07 HTTP `400` fixed! |
| **3/4** | `liquid/lfm-3-1.7b:free` | Electron desktop (`SOUL.md` prompt, `max_tokens=512`) | `200` | `0` | N/A | N/A | Honest `EMPTY_RESPONSE` — hidden reasoning consumed `max_tokens=512` (`finish_reason=length`) |
| **4/4** | `liquid/lfm-3-1.7b:free` | Electron desktop (`SOUL.md` prompt, `max_tokens=1024`) | `200` | `0` | N/A | N/A | Honest `EMPTY_RESPONSE` — hidden reasoning STILL consumed `max_tokens=1024` (`finish_reason=length`) |

**Key Root Cause Discovered:** OpenRouter forbids `reasoning: {enabled: false}` when `stream=true`. With the longer `SOUL.md` system prompt inside desktop chat, `liquid/lfm-3-1.7b:free` burns even `1024` tokens in hidden thinking before emitting text, whereas bare short prompts stream cleanly (`15` chunks). In Phase 09, implement compact system prompt + explicit buffered non-stream `reasoning: false` option (`nvidia/nemotron-3.5-lightning:free` hit `863.1 ms`, `87/100` in Phase 07!).

## 2. Automated & Real Desktop Suite Results

| Suite | Result | Key Metrics / Evidence |
| :--- | :---: | :--- |
| **`pytest -q`** (incl. `test_phase08_voice.py` `8/8`) | **`87 / 87 PASS`** (`1` third-party warning) | `59.76s` — real Windows SAPI WAV synthesis + RMS envelope, formatter secret redaction, voice privacy gates, mocked Sarvam/Groq `200`/`402`/timeout, monotonic cancellation, `/api/voice/*` Bearer auth |
| **`e2e_v100_voice_and_stream.py --skip-live`** | **`4 / 4 PASS`** (live `SKIPPED`, budget `4/4` exhausted) | `installed_sapi_voice_options: 2`, `peak_robot_audio_level: 0.0964`, `sync: analyser`, `synth: 3582.77 ms`, `audioLevel === 0` after Stop |
| **`e2e_v090_chat_privacy_live.py --skip-live`** | **`5 / 5 PASS`** (live `NOT_RUN_BUDGET_CAP`) | Markdown/XSS, `local_only` default, `Details`, HUD Model Intelligence, `private_session` |
| **`e2e_v070_3d_runner.py`** | **`13 / 13 PASS`** | `108` meshes / `85` geometries, `3×` switch delta **`-10.85 MB`**, cold `907.99 ms`, warm `878.76 ms`, shutdown `121.33 ms` |
| **`e2e_electron_runner.py`** | **`18 / 18 PASS`** | Cold `1067.42 ms`, stream `349.02 / 901.55 ms`, cancel `32.86 ms`, chat roundtrip `29.15 ms`, shutdown `104.17 ms` |
| **`e2e_soak_stability.py`** | **`14 / 14 PASS`** | `56 FPS`, `idle_cpu_pct: 0.0`, `remaining_children_after_shutdown: 0`, `590.72 → 675.21 → 674.03 MB` (`procs: 6` incl. Audio/utility procs) |
| **`desktop/` `npm run build`** | **PASS** (`0` TS errors) | `index-Kdlpbz-p.js` `328.74 kB`, lazy `Robot3DRenderer-4d8CoDQS.js` `596.94 kB` |

## 3. Honest Voice Status (`LIVE_E2E` vs `BLOCKED`)

- **Windows SAPI OS-Native TTS:** **`LIVE_E2E PASS`** (`Microsoft David Desktop`, `Microsoft Zira Desktop`, real PCM WAV + live `AnalyserNode` lip-sync).
- **Cloud STT (`Sarvam` / `Groq Whisper`):** **`LIVE_STT: BLOCKED`** (`SARVAM_API_KEY` present but prior `HTTP 402` / unconfirmed credits; `GROQ_API_KEY` missing). Mocked HTTP tests PASS.
- **Unattended Real Microphone Recording:** **NOT RUN** (by strict privacy policy — mic starts `OFF` and owner's mic is never recorded unattended).
- **Wake Word:** **`DISABLED_POLICY`**. **Voice Cloning:** **`ON HOLD`**. **Private Camera:** **`OFF`**.

## 4. Visual Evidence (Inspected via `read_file`)

- `docs/DESKTOP_SCREENSHOTS/v100_01_chat_voice_bar.png` — `ONLINE v1.0.0-rc1`, `LOCAL ONLY`, compact `Mic` + RMS meter + `Audio: Local`.
- `docs/DESKTOP_SCREENSHOTS/v100_02_voice_settings.png` — `Voice & Speech (v1.0.0-rc1)`, `TTS: SYSTEM_NATIVE_READY`, `Live STT: BLOCKED`, `Wake Word: OFF (Policy)`, `Clone: ON HOLD`, SAPI voice selector, Rate/Volume sliders, `Test Voice`.
- `docs/DESKTOP_SCREENSHOTS/v100_03_voice_speaking_robot.png` — live `SPEAKING` state on both 3D robot stage and Voice card during real SAPI playback.

*(Screenshots remain gitignored and local per repository hygiene rules.)*
