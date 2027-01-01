"""Shared typed contracts for the JARVIS Voice Subsystem (v1.0.0 candidate)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class VoiceState(str, Enum):
    IDLE = "idle"
    RECORDING = "recording"
    TRANSCRIBING = "transcribing"
    REVIEWING_TRANSCRIPT = "reviewing_transcript"
    THINKING = "thinking"
    SYNTHESIZING = "synthesizing"
    SPEAKING = "speaking"
    PAUSED = "paused"
    INTERRUPTED = "interrupted"
    CANCELLED = "cancelled"
    UNAVAILABLE = "unavailable"
    ERROR = "error"


class TTSOutputMode(str, Enum):
    TEXT_ONLY = "text_only"
    VOICE_COMMANDS_ONLY = "voice_commands_only"
    SHORT_SUMMARY = "short_summary"
    SPEAK_ALL = "speak_all"


@dataclass(frozen=True)
class VoiceVoiceInfo:
    voice_id: str
    name: str
    culture: str
    gender: str
    provider_id: str
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "voice_id": self.voice_id,
            "name": self.name,
            "culture": self.culture,
            "gender": self.gender,
            "provider_id": self.provider_id,
            "enabled": self.enabled,
        }


@dataclass(frozen=True)
class AudioValidationResult:
    valid: bool
    error_code: Optional[str] = None
    message: str = ""
    sample_rate: int = 0
    channels: int = 0
    sample_width: int = 0
    duration_sec: float = 0.0
    rms_level: float = 0.0  # normalized 0.0..1.0
    peak_level: float = 0.0  # normalized 0.0..1.0
    is_silent: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "error_code": self.error_code,
            "message": self.message,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "sample_width": self.sample_width,
            "duration_sec": round(self.duration_sec, 3),
            "rms_level": round(self.rms_level, 4),
            "peak_level": round(self.peak_level, 4),
            "is_silent": self.is_silent,
        }


@dataclass
class STTResult:
    ok: bool
    provider_id: str
    text: str = ""
    partial_text: str = ""
    normalized_text: str = ""
    language: str = "unknown"
    confidence: Optional[float] = None
    low_confidence: bool = False
    error_code: Optional[str] = None
    message: str = ""
    latency_ms: float = 0.0
    is_mock: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "provider_id": self.provider_id,
            "text": self.text,
            "partial_text": self.partial_text,
            "normalized_text": self.normalized_text,
            "language": self.language,
            "confidence": self.confidence,
            "low_confidence": self.low_confidence,
            "error_code": self.error_code,
            "message": self.message,
            "latency_ms": round(self.latency_ms, 2),
            "is_mock": self.is_mock,
        }


@dataclass
class TTSResult:
    ok: bool
    provider_id: str
    voice_id: str = ""
    spoken_text: str = ""
    audio_bytes: bytes = b""
    mime_type: str = "audio/wav"
    duration_sec: float = 0.0
    amplitude_envelope: list[float] = field(default_factory=list)  # real PCM RMS envelope (0..1)
    supports_real_waveform: bool = False
    redacted_sensitive: bool = False
    error_code: Optional[str] = None
    message: str = ""
    latency_ms: float = 0.0

    def to_dict(self, *, include_audio_base64: bool = False) -> dict[str, Any]:
        import base64

        out: dict[str, Any] = {
            "ok": self.ok,
            "provider_id": self.provider_id,
            "voice_id": self.voice_id,
            "spoken_text": self.spoken_text,
            "mime_type": self.mime_type,
            "duration_sec": round(self.duration_sec, 3),
            "amplitude_envelope": self.amplitude_envelope,
            "supports_real_waveform": self.supports_real_waveform,
            "redacted_sensitive": self.redacted_sensitive,
            "error_code": self.error_code,
            "message": self.message,
            "latency_ms": round(self.latency_ms, 2),
        }
        if include_audio_base64 and self.audio_bytes:
            out["audio_base64"] = base64.b64encode(self.audio_bytes).decode("ascii")
        return out
