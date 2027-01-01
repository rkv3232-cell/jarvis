"""Abstract base interface for replaceable Text-to-Speech (TTS) adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from voice.contracts import TTSResult, VoiceVoiceInfo


class BaseTTSAdapter(ABC):
    provider_id: str
    display_name: str
    is_cloud_provider: bool = False
    supports_real_waveform: bool = False

    @abstractmethod
    def status(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def list_voices(self) -> list[VoiceVoiceInfo]:
        ...

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        *,
        voice_id: Optional[str] = None,
        rate: int = 0,  # -10 .. +10
        timeout_sec: float = 15.0,
    ) -> TTSResult:
        ...
