# 3D Robot Audio Sync Architecture (`v1.0.0-rc1`)

## Zero Fake Lip-Sync Rule

`RobotAnimationController.ts` **never** animates talking jaw/mouth bars when `audioLevel <= 0.01`. Every movement of the 5 digital mouth segments in `speaking` state comes strictly from real PCM audio energy.

## Signal Pipeline

1. **Real Synthesis (`windows_sapi_tts`):** Windows `System.Speech.Synthesis` renders genuine PCM WAV audio via `SetOutputToWaveFile()`.
2. **Backend Real Waveform Extraction (`extract_rms_envelope`):** Computes a `20 Hz` RMS amplitude envelope (`0.0..1.0`) directly from real 16-bit/8-bit PCM samples inside the WAV bytes (verified example: `7.98s`, `160` samples, `max=0.718`).
3. **Frontend Playback & Dual Real-Amplitude Source (`AudioPlaybackEngine`):**
   - Primary: Web Audio `AnalyserNode` (`fftSize=256`) live time-domain RMS during active playback (`sync: analyser`).
   - Fallback (when Chromium audio output is suspended/muted or decode times out past `600ms`): Real backend-extracted PCM WAV `amplitude_envelope` clock (`sync: pcm_envelope`).
   - Pump interval: `40ms` (`25 Hz`) ensuring smooth updates even when `requestAnimationFrame` throttles under CPU load.
   - App-level volume: Web Audio `GainNode` only (`0..1`); Windows system volume/mute untouched.
4. **Smoothing (`AudioLevelSmoother`):** Fast attack (`0.58`), smooth release (`0.22`), exact `0` clamp below `0.008` so mouth closes cleanly during silence.
5. **3D Renderer Integration (`Robot3DRenderer`):**
   - `window.__jarvisAvatarDebug.audioLevel` and `.micActive` reflect the rendered frame's exact values.
   - **Occlusion Guard:** When `document.hidden === true`, `Robot3DRenderer` preserves its `0 FPS` power-saving pause; when visible, `SPEAKING` state runs at up to `60 FPS`.
   - On `Stop Voice`, `Pause`, `Emergency Stop`, or playback end, `audioLevel` snaps back to exact `0`.
