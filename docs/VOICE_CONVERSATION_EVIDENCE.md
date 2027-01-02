# JARVIS v1.0.0-rc2 — Voice Conversation & STT Evidence

## 1. Real Live Cloud STT Evidence (`3 / 3` Exact Phase 09A Budget — Groq `whisper-large-v3-turbo`)

> **Important Honesty Note:** All 3 audio fixtures were generated via OS-native English Windows SAPI (`Microsoft David Desktop`) — **zero** owner microphone recording. Therefore, Fixture 2 tests **English-accented TTS speaking Roman Hinglish words**, NOT native human Hindi speech! Native Hindi human audio accuracy remains **`NOT_RUN`** until owner manually tests with explicit consent.

| Req | Fixture | Audio Sec | HTTP | Latency | Rate-Limit Rem | Word Overlap | Transcript |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **1/3** | English (`Hello Jarvis, check laptop RAM usage and Python list difference.`) | `5.03s` | `200` | `934.6 ms` | `99 / 100` | **`1.00`** | `"Hello Jarvis, check laptop RAM usage and Python list difference."` |
| **2/3** | Hinglish via `en-US` TTS (`Namaste Jarvis, mera naam TestUser hai. Laptop CPU status batao.`) | `6.67s` | `200` | `721.0 ms` | `98 / 100` | **`0.50`** | `"Namaste Jarvis, MaraNamTestUserHi Laptop CPU Status BatHio"` |
| **3/3** | Mixed Tech (`Explain JSON, API, HTTP 200, SQL database, and Python tuple.`) | `8.36s` | `200` | `812.4 ms` | `97 / 100` | **`0.80`** | `"explainjson, api, http 200, sql database, and python tuple"` |

**Evidence Level:** `LIVE_API` (English & mixed tech verified; **native human Hindi STT = `NOT_RUN` / unverified**).

## 2. End-to-End Voice Playback & 3D Mouth Sync (`LIVE_E2E`)
- `e2e_v100_voice_and_stream.py --skip-live`: **`4 / 4 PASS`**
  - Real Windows SAPI WAV synthesis: `Microsoft David Desktop`, **`7.978s`**, **`synth: 2297.34 ms`**
  - Live Web Audio `AnalyserNode` sync: **`sync: analyser`**, **`peak_robot_audio_level: 0.3145`**
  - `Stop Voice` resets `audioLevel` strictly to `0`

## 3. Realistic Command Routing Coverage
| Utterance | Path | Evidence | Status |
| :--- | :--- | :--- | :---: |
| `"Hello Jarvis"` | `ConversationEngine` local | `ISOLATED_TEST` (`test_phase09a`) | **PASS** |
| `"Tum kya kya kar sakte ho?"` | `ConversationEngine` local | `ISOLATED_TEST` (`test_phase09a`) | **PASS** |
| `"Mere laptop ki RAM kitni use ho rahi hai?"` | Local telemetry | `ISOLATED_TEST` (`test_phase09a`) | **PASS** |
| `"PC online hai kya?"` | Local DeviceRegistry truth (`offline`) | `ISOLATED_TEST` (`test_phase09a`) | **PASS** |
| `"Python list aur tuple explain karo"` | `AUTO` → `nvidia/nemotron-3.5-lightning:free` spy / live `liquid` | `LIVE_E2E` (`REQ 2/4`) + `ISOLATED_TEST` | **PASS** |
| `"Isko simple language mein short karo."` | Follow-up context (`includeSafeHistory=True`) | `LIVE_E2E` (`REQ 5` hit `256` bug, now fixed) | **PARTIAL** |
| `"Ab bolna band karo."` / `Stop Voice` / `STOP` | `AudioPlaybackEngine.stop()` + `POST /api/voice/cancel` | `LIVE_E2E` (`audioLevel -> 0`) | **PASS** |
| Transcript editing / double-submit / recursive mic-on-TTS | `transcriptDraft` review card + `mic_default: OFF` | `ISOLATED_TEST` + UI design | **PASS** |
