# JARVIS v1.0.0-rc2 — Phase 09A Test & Verification Report

> **Release Readiness:** **Integration Candidate (`v1.0.0-rc2`)** — **NOT** declared full production readiness until native human Hindi STT testing, `nemotron` live Electron confirmation, and Phase 09B / RAJ PC dual-machine QA complete.

## 1. Live LLM Desktop Comparison (`6 / 6` Exact Phase 09A Budget — ZERO Extra Calls)

| Req | Requested Model | Actual Model Hit | Prompt Mode | Total ms | Result |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **1/6** | `liquid/lfm-3-1.7b:free` | `liquid/lfm-3-1.7b:free` | Compact `PromptBuilder` | `3769.2 ms` | **PASS** — `"20 + 22 ka sum 42 hota hai."` |
| **2/6** | `liquid/lfm-3-1.7b:free` | `liquid/lfm-3-1.7b:free` | Compact coding | `4120.4 ms` | **PASS** — Hinglish bullets + Python `l.append(4)` / `t[0]=99` |
| **3/6** | `nvidia/nemotron-3.5-lightning:free`* | `liquid/lfm-3-1.7b:free`* | Compact | `915.3 ms` | **PASS** — `"20 + 22 ka sum 42 hota hai."` *(buffered)* |
| **4/6** | `nvidia/nemotron-3.5-lightning:free`* | `liquid/lfm-3-1.7b:free`* | Compact coding | `6472.9 ms` | **PASS** — Hinglish bullets + Python code block *(buffered)* |
| **5/6** | `nvidia/nemotron-3.5-lightning:free`* | `liquid/lfm-3-1.7b:free`* | Short (`256` tok mismatch)* | `1356.4 ms` | **PARTIAL / Bug Caught** — `EMPTY_RESPONSE` (`256` tok exhausted) |
| **6/6** | `nvidia/nemotron-3.5-lightning:free`* | `liquid/lfm-3-1.7b:free`* | Compact JSON | `1686.8 ms` | **PASS** — valid JSON `{"topic":"Python list","mutable":true}` |

*\*Real Bug Caught & Fixed:* `HudOverviewPanel` fetched registry options asynchronously so `manual_model` remained empty (`AUTO`), exposing a real bug in `core/conversation_engine.py` where `route_dec.selected_model` was NOT forwarded to `ProviderRequest.model`. Fixed (`model=(target_model_id or None)`) and verified via isolated spy test (`test_auto_router_forwards_selected_model_to_provider_request`). Live `nemotron` desktop re-run is **`NOT_RUN`** due to strict `6/6` budget cap.

## 2. Live Groq STT Results (`3 / 3` Exact Phase 09A Budget — `whisper-large-v3-turbo`)

| Req | Fixture (`en-US` SAPI WAV) | HTTP | Latency | Rate-Limit Rem | Word Overlap | Evidence Level |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| **1/3** | English (`5.03s`) | `200` | `934.6 ms` | `99 / 100` | **`1.00`** | `LIVE_API` **PASS** |
| **2/3** | Hinglish via `en-US` TTS (`6.67s`) | `200` | `721.0 ms` | `98 / 100` | **`0.50`** | `LIVE_API` **PARTIAL** (not native Hindi audio!) |
| **3/3** | Mixed Tech (`8.36s`) | `200` | `812.4 ms` | `97 / 100` | **`0.80`** | `LIVE_API` **PASS** |

- **Native Human Hindi STT:** **`NOT_RUN`** (unattended owner mic recording prohibited).
- **Sarvam AI STT/TTS:** **`BLOCKED`** (prior `HTTP 402` respected, `0` retries).

## 3. Complete Regression Scoreboard (Separated by Evidence Class)

| Suite | Evidence Level | Score | Key Metrics |
| :--- | :---: | :---: | :--- |
| **`pytest -q`** (incl. `test_phase09a_prompt_stt.py` `7/7`, `test_phase08_voice.py` `8/8`) | `ISOLATED_TEST` + `MOCKED` | **`94 / 94 PASS`** (`1` warning) | `65.67s` clean single run (+ post-fix `11/11` dashboard/voice re-check in `9.08s`) |
| **`e2e_v100rc2_live_and_ram.py`** | `LIVE_E2E` | **`5 / 6` live + RAM PASS** | Cold **`383.24 MB`**, voice **`515.57 MB`**, post-idle **`497.08 MB`**, `STT: groq_whisper_stt`, `HINDI_VOICE_UNAVAILABLE` |
| **`e2e_v100_voice_and_stream.py --skip-live`** | `LIVE_E2E` | **`4 / 4 PASS`** (live `SKIPPED`) | `peak_robot_audio_level: 0.3145`, `sync: analyser`, `synth: 2297.34 ms` |
| **`e2e_v090_chat_privacy_live.py --skip-live`** | `LIVE_E2E` | **`5 / 5 PASS`** (live `NOT_RUN_BUDGET_CAP`) | Markdown/XSS, `local_only`, `Details`, HUD Model Intelligence, `private_session` |
| **`e2e_v070_3d_runner.py`** | `LIVE_E2E` | **`13 / 13 PASS`** | Cold `601.82 ms`, warm `520.94 ms`, shutdown `68.66 ms`, `455.64 MB`, switch `+3.24 MB` |
| **`e2e_electron_runner.py`** *(after event-loop fix!)* | `LIVE_E2E` | **`18 / 18 PASS`** | **`first_visible: 153.72 ms`** (was `1483 ms`!), stream `750.98 ms`, cancel **`16.7 ms`**, chat `16.52 ms`, RSS `482.93 MB` |
| **`e2e_soak_stability.py`** | `LIVE_E2E` | **`14 / 14 PASS`** | **`60 FPS`**, cold `515.27 ms`, baseline **`423.71 MB`**, peak **`549.66 MB`**, post-settling **`473.85 MB`**, `procs: 4`, `0` leaks |
| **`desktop/` `npm run build`** | `STATIC_ONLY` | **PASS** (`0` TS errors) | `index-xI6YNj_U.js` `330.09 kB`, lazy `Robot3DRenderer-FpYv5O3N.js` `596.94 kB` |

## 4. Major Bugs Caught & Fixed in Phase 09A
1. **`EMPTY_RESPONSE` on `liquid/lfm-3-1.7b:free`:** Root-caused `reasoning.mandatory=True` + bloated `2,600`-char `SOUL.md`. Fixed via `core/prompt_builder.py` + single pre-output buffered fallback.
2. **Voice Startup RAM Regression (`590.72 → 383.24 MB`):** Removed eager startup `enumerateDevices()` + added lazy engine init & `3s` idle `AudioContext.close()`.
3. **`AUTO` Router Model Forwarding Bug:** Fixed `core/conversation_engine.py` passing `manual_model` instead of `target_model_id` into `ProviderRequest.model`.
4. **FastAPI Event-Loop Stall (`1483 → 153.72 ms`, `9.6×` faster!):** Removed synchronous `voice_svc.status()` PowerShell `GetInstalledVoices()` (`2061.8 ms`) from `capabilities_dashboard()`.
