# JARVIS v1.0.0-rc1 — Voice Architecture

## Overview

The Phase 08 voice subsystem integrates directly into the existing **JARVIS Core** (`core/api.py`, `core/conversation_engine.py`, `core/cloud_privacy.py`) and **Electron 45.8.3 / React 19 Desktop** (`desktop/src/voice/`). It is **not** a separate assistant or duplicate brain.

## Backend Subsystem (`voice/`)

| Module | Responsibility |
| :--- | :--- |
| `voice/contracts.py` | Typed `VoiceState`, `TTSOutputMode`, `VoiceVoiceInfo`, `AudioValidationResult`, `STTResult`, `TTSResult` |
| `voice/audio_validation.py` | Strict WAV/PCM checks (empty, corrupt, >2 MB, <0.12s, >30s, silence RMS threshold) + genuine 20 Hz RMS envelope extraction (`extract_rms_envelope`) |
| `voice/speech_formatter.py` | Strips Markdown (`##`, `**`, fenced code blocks, tables), URLs, and emojis; expands abbreviations; **redacts secrets/OTPs/Aadhaar-like strings** so sensitive values are never spoken aloud |
| `voice/voice_privacy.py` | Separate audio egress gate (`evaluate_audio_egress`). Text `cloud_chat` does **not** grant cloud audio upload permission — requires explicit `explicit_audio_consent=True`. `retain_raw_audio=False` |
| `voice/cancellation.py` | Monotonic `VoiceCancellationRegistry` turn IDs enforcing push-to-interrupt (prevents stale replies from speaking after interruption or Emergency Stop) |
| `voice/adapters/windows_sapi_tts.py` | Real OS-native Windows `System.Speech.Synthesis` WAV synthesizer (zero downloads, zero network, passes text via UTF-8 temp file & env vars preventing injection, never modifies Windows system volume) |
| `voice/adapters/stt_adapters.py` | Replaceable `SarvamSTTAdapter` & `GroqWhisperSTTAdapter` boundaries (fail closed when credits/free eligibility unconfirmed; injectable `httpx.AsyncBaseTransport` for deterministic tests) + `WindowsSapiSTTAdapter` info stub |
| `voice/adapters/cloud_tts_stubs.py` | `EdgeTTSOptInAdapter` (disabled by default, unofficial) & `SarvamTTSAdapter` (blocked unconfirmed credits) |
| `voice/provider_registry.py` | Central registry of STT/TTS adapters |
| `voice/voice_status.py` | Sanitized capability & lock status report (`mic_default: OFF`, `wake_word: DISABLED_POLICY`, `voice_cloning: ON HOLD`, `live_stt_status: BLOCKED`) |
| `voice/voice_service.py` | Unified backend coordinator wired into `core/api.py` (`/api/voice/status`, `/api/voice/transcribe`, `/api/voice/speak`, `/api/voice/cancel` — all Bearer-protected) |

## Desktop Subsystem (`desktop/src/voice/`)

| Module | Responsibility |
| :--- | :--- |
| `voiceStateMachine.ts` | `VoiceUIState` definitions & monotonic `TurnGuard` |
| `robotAudioSync.ts` | `AudioLevelSmoother` (fast attack `0.58`, smooth decay `0.22`, exact `0` floor) |
| `audioPlayback.ts` | Web Audio `AudioContext` + app-level `GainNode` (system volume untouched) + `AnalyserNode` real RMS + `600ms` decode timeout + `40ms` (`25 Hz`) interval pump + real backend PCM envelope fallback |
| `audioCapture.ts` | Opt-in `getUserMedia` ONLY on user action (`micActive=false` default), 16 kHz mono PCM WAV encoder, 25s–30s cap, silence detection, immediate `track.stop()` release |
| `voiceController.ts` | React hook unifying mic capture, editable transcript preview, unified `onSend()`, speech playback, pause/resume/stop, push-to-interrupt & Emergency Stop |

## Unified Routing Flow

`Mic (Opt-In)` → `AudioCapture (16kHz PCM WAV)` → `/api/voice/transcribe` (validation + privacy gate + STT adapter) → **Editable Transcript Preview** → Owner confirms → `ConversationEngine` (same routing, memory, privacy, task journal, and `TaskTruthEngine` as typed chat) → `/api/voice/speak` (speech formatter + secret redaction + Windows SAPI WAV + 20 Hz RMS envelope) → `AudioPlaybackEngine` (`AnalyserNode` RMS) → `Robot3DRenderer` (`audioLevel`).
