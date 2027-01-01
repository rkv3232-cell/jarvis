"""Optional cloud TTS adapter boundaries (strictly opt-in; never used silently!)."""

from __future__ import annotations

import os
from typing import Any, Optional

from voice.contracts import TTSResult, VoiceVoiceInfo
from voice.tts_base import BaseTTSAdapter


class EdgeTTSOptInAdapter(BaseTTSAdapter):
    """Documents installed `edge_tts` honestly as unofficial/opt-in — disabled by default."""

    provider_id = "edge_tts_opt_in"
    display_name = "Edge-TTS (Unofficial Cloud — Disabled by Default)"
    is_cloud_provider = True
    supports_real_waveform = False

    def __init__(self, *, enabled: bool = False) -> None:
        self.enabled = enabled
        try:
            import edge_tts  # noqa: F401

            self._pkg_installed = True
        except Exception:
            self._pkg_installed = False

    def status(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "available": self._pkg_installed and self.enabled,
            "is_cloud_provider": True,
            "supports_real_waveform": False,
            "voice_count": 2 if self._pkg_installed else 0,
            "hindi_voices": 2 if self._pkg_installed else 0,
            "readiness": "DISABLED_UNOFFICIAL_OPT_IN",
            "note": "Package installed, lekin unofficial third-party service hone ki wajah se default OFF hai (Windows SAPI default).",
        }

    def list_voices(self) -> list[VoiceVoiceInfo]:
        return [
            VoiceVoiceInfo("hi-IN-MadhurNeural", "Madhur (hi-IN Neural)", "hi-IN", "Male", self.provider_id, enabled=False),
            VoiceVoiceInfo("hi-IN-SwaraNeural", "Swara (hi-IN Neural)", "hi-IN", "Female", self.provider_id, enabled=False),
        ]

    async def synthesize(self, text: str, *, voice_id: Optional[str] = None, rate: int = 0, timeout_sec: float = 15.0) -> TTSResult:
        return TTSResult(
            ok=False,
            provider_id=self.provider_id,
            error_code="UNOFFICIAL_PROVIDER_DISABLED",
            message="Edge-TTS disabled by default (unofficial service). Official Windows SAPI voices use karein.",
        )


class SarvamTTSAdapter(BaseTTSAdapter):
    """Sarvam Bulbul Hindi TTS boundary (unconfirmed credits — zero silent live calls)."""

    provider_id = "sarvam_tts"
    display_name = "Sarvam AI (Bulbul Hindi TTS)"
    is_cloud_provider = True
    supports_real_waveform = False

    def __init__(self, *, api_key: Optional[str] = None, zero_cost_verified: bool = False) -> None:
        self._api_key = (api_key if api_key is not None else os.environ.get("SARVAM_API_KEY", "")).strip()
        self.zero_cost_verified = zero_cost_verified

    def status(self) -> dict[str, Any]:
        cfg = bool(self._api_key)
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "available": cfg and self.zero_cost_verified,
            "is_cloud_provider": True,
            "supports_real_waveform": False,
            "voice_count": 0,
            "hindi_voices": 0,
            "readiness": "BLOCKED_UNCONFIRMED_COST" if cfg else "UNCONFIGURED",
            "note": "SARVAM_API_KEY present; credits/free eligibility unconfirmed (previously 402)." if cfg else "SARVAM_API_KEY missing.",
        }

    def list_voices(self) -> list[VoiceVoiceInfo]:
        return []

    async def synthesize(self, text: str, *, voice_id: Optional[str] = None, rate: int = 0, timeout_sec: float = 15.0) -> TTSResult:
        return TTSResult(
            ok=False,
            provider_id=self.provider_id,
            error_code="COST_UNVERIFIED_BLOCKED",
            message="Sarvam TTS credits unconfirmed — live synthesis blocked.",
        )
