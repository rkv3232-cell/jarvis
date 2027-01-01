# Wake-Word Feasibility Assessment (Phase 08)

## Current Decision: **`DISABLED_POLICY`**

Always-on wake-word detection ("Hey JARVIS") is **intentionally disabled** in `JARVIS v1.0.0-rc1`.

## Technical & Policy Reasons

1. **Zero Local Model Downloads Constraint:** Open-source wake-word engines (`openWakeWord`, `Porcupine`, `Snowboy`, Whisper-tiny VAD) require downloading binary weights/ONNX runtimes onto disk and running a continuous audio-inference thread.
2. **Hardware Load on 8 GB RAM / 4 GB GTX 1650 Laptop:** During Electron + Three.js 3D verification, this laptop already showed `88–89%` RAM usage and spikes toward `100%` CPU during synthesis. An always-on microphone DSP loop adds constant CPU/RAM and battery overhead.
3. **Privacy First:** The owner's privacy policy requires `mic_default = OFF` with zero background listening or ambient audio capture.
4. **False Positives in Hinglish/Background Audio:** Generic English wake-word models frequently false-trigger on Hindi/Bhojpuri speech or wedding-lab video editing audio playing in the room.

## Future Path (Only If Explicitly Requested Later)

- **Recommended Option:** Lightweight local push-to-talk hotkey (window-scoped or optional user-enabled global hotkey) — **zero** background microphone listening and **zero** model download.
- **If True Wake-Word Is Ever Approved:** Evaluate `openWakeWord` inside a separate opt-in worker with explicit hardware mic LED indicator, mute kill-switch, and measured idle CPU `< 2%` / RAM `< 80 MB`.
