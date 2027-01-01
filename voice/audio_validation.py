"""Lightweight WAV/PCM audio validator, RMS calculator, and envelope extractor (zero AI models)."""

from __future__ import annotations

import io
import math
import struct
import wave

from voice.contracts import AudioValidationResult

MAX_AUDIO_BYTES = 2 * 1024 * 1024  # 2 MB cap
MAX_DURATION_SEC = 30.0
MIN_DURATION_SEC = 0.12
SILENCE_RMS_THRESHOLD = 0.008  # normalized 0..1


def _decode_samples_normalized(raw: bytes, sample_width: int) -> list[float]:
    if sample_width == 2:
        count = len(raw) // 2
        if count == 0:
            return []
        vals = struct.unpack(f"<{count}h", raw[: count * 2])
        return [v / 32768.0 for v in vals]
    if sample_width == 1:
        return [(b - 128) / 128.0 for b in raw]
    return []


def extract_rms_envelope(wav_bytes: bytes, *, fps: int = 20) -> tuple[list[float], float]:
    """Compute a genuine PCM RMS amplitude envelope (0..1) from real WAV bytes."""
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            nframes = wf.getnframes()
            if sr <= 0 or nframes <= 0:
                return [], 0.0
            dur = nframes / float(sr)
            raw = wf.readframes(nframes)
    except Exception:
        return [], 0.0

    samples = _decode_samples_normalized(raw, sw)
    if not samples:
        return [], dur
    if ch > 1:
        samples = samples[::ch]
    step = max(1, int(sr / max(1, fps)))
    env: list[float] = []
    for i in range(0, len(samples), step):
        seg = samples[i : i + step]
        if not seg:
            break
        rms = math.sqrt(sum(s * s for s in seg) / len(seg))
        # Clamp gently with mild speech-range scaling for clean visual sync
        env.append(round(min(1.0, rms * 2.8), 3))
    return env[:600], dur


def validate_wav_audio(
    audio_bytes: bytes,
    *,
    max_duration_sec: float = MAX_DURATION_SEC,
    silence_threshold: float = SILENCE_RMS_THRESHOLD,
) -> AudioValidationResult:
    """Validate WAV/PCM bytes strictly: reject empty, corrupt, oversized, too-long, or silent audio."""
    if not audio_bytes:
        return AudioValidationResult(valid=False, error_code="EMPTY_AUDIO", message="Empty recording rejected.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        return AudioValidationResult(valid=False, error_code="AUDIO_TOO_LARGE", message="Audio exceeds 2 MB safety cap.")
    if len(audio_bytes) < 44 or audio_bytes[:4] != b"RIFF" or audio_bytes[8:12] != b"WAVE":
        return AudioValidationResult(valid=False, error_code="INVALID_AUDIO_FORMAT", message="Only valid PCM WAV audio is supported here.")

    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)
    except Exception:
        return AudioValidationResult(valid=False, error_code="CORRUPT_WAV", message="WAV header/stream is corrupted.")

    if sr < 8000 or sr > 48000 or ch < 1 or ch > 2 or sw not in (1, 2):
        return AudioValidationResult(valid=False, error_code="UNSUPPORTED_AUDIO_PARAMS", message=f"Unsupported WAV format (sr={sr}, ch={ch}, sw={sw}).")

    duration = nframes / float(sr) if sr > 0 else 0.0
    if duration < MIN_DURATION_SEC:
        return AudioValidationResult(valid=False, error_code="AUDIO_TOO_SHORT", message="Recording too short to transcribe.", sample_rate=sr, channels=ch, sample_width=sw, duration_sec=duration)
    if duration > max_duration_sec:
        return AudioValidationResult(valid=False, error_code="AUDIO_TOO_LONG", message=f"Recording exceeds {max_duration_sec:.0f}s cap.", sample_rate=sr, channels=ch, sample_width=sw, duration_sec=duration)

    samples = _decode_samples_normalized(raw, sw)
    if not samples:
        return AudioValidationResult(valid=False, error_code="EMPTY_PCM", message="No PCM samples found.")

    rms = math.sqrt(sum(s * s for s in samples) / len(samples))
    peak = max(abs(s) for s in samples)
    is_silent = rms < silence_threshold
    if is_silent:
        return AudioValidationResult(
            valid=False,
            error_code="SILENCE_DETECTED",
            message="Sirf silence detect hua — koi speech submit nahi hui.",
            sample_rate=sr,
            channels=ch,
            sample_width=sw,
            duration_sec=duration,
            rms_level=rms,
            peak_level=peak,
            is_silent=True,
        )

    return AudioValidationResult(
        valid=True,
        sample_rate=sr,
        channels=ch,
        sample_width=sw,
        duration_sec=duration,
        rms_level=rms,
        peak_level=peak,
        is_silent=False,
    )


def make_synthetic_wav(*, duration_sec: float = 0.6, sample_rate: int = 16000, freq_hz: float = 440.0, amplitude: float = 0.25) -> bytes:
    """Create a synthetic PCM WAV fixture for isolated tests (tone or silence when amplitude=0)."""
    nframes = max(1, int(duration_sec * sample_rate))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(nframes):
            val = int(max(-1.0, min(1.0, amplitude * math.sin(2.0 * math.pi * freq_hz * i / sample_rate))) * 32767.0)
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()
