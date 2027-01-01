"""Abstract base interface for replaceable Speech-to-Text (STT) adapters."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Any, Optional

from voice.contracts import STTResult


class BaseSTTAdapter(ABC):
    provider_id: str
    display_name: str
    is_cloud_provider: bool = True
    supports_hinglish: bool = False
    supports_partial: bool = False
    zero_cost_verified: bool = False

    @abstractmethod
    def status(self) -> dict[str, Any]:
        ...

    @abstractmethod
    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language_hint: str = "hi-IN",
        timeout_sec: float = 15.0,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> STTResult:
        ...
