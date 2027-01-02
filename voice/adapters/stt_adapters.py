"""STT adapters: Sarvam AI (boundary), Groq Whisper (boundary) & Windows SAPI info.

Safety:
- NEVER fires unconfirmed live paid/unknown-credit cloud calls automatically.
- Supports injectable httpx.AsyncBaseTransport for deterministic isolated tests.
- Zero local Whisper/ONNX downloads.
"""

from __future__ import annotations

import asyncio
import os
import re
import time
from typing import Any, Optional

import httpx

from voice.contracts import STTResult
from voice.stt_base import BaseSTTAdapter

_NORM_SPACES = re.compile(r"\s+")


def normalize_hinglish_transcript(text: str) -> str:
    """Lightly normalize transcript spacing & common casual variants without altering meaning."""
    clean = _NORM_SPACES.sub(" ", (text or "").strip())
    return clean


class SarvamSTTAdapter(BaseSTTAdapter):
    provider_id = "sarvam_stt"
    display_name = "Sarvam AI (Saarika Hindi/Hinglish)"
    is_cloud_provider = True
    supports_hinglish = True
    supports_partial = False
    zero_cost_verified = False  # Previously returned HTTP 402; never assume free!

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        zero_cost_verified: bool = False,
    ) -> None:
        self._api_key = (api_key if api_key is not None else os.environ.get("SARVAM_API_KEY", "")).strip()
        self._transport = transport
        self.zero_cost_verified = zero_cost_verified

    def status(self) -> dict[str, Any]:
        configured = bool(self._api_key)
        readiness = (
            "READY_VERIFIED"
            if (configured and self.zero_cost_verified)
            else ("BLOCKED_UNCONFIRMED_COST" if configured else "UNCONFIGURED")
        )
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "configured": configured,
            "is_cloud_provider": True,
            "zero_cost_verified": self.zero_cost_verified,
            "supports_hinglish": True,
            "readiness": readiness,
            "note": (
                "Key present; credits/free eligibility unconfirmed (previously 402) — live calls blocked by policy."
                if (configured and not self.zero_cost_verified)
                else ("Configured and verified." if configured else "SARVAM_API_KEY not configured.")
            ),
        }

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language_hint: str = "hi-IN",
        timeout_sec: float = 15.0,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> STTResult:
        if cancel_event and cancel_event.is_set():
            return STTResult(ok=False, provider_id=self.provider_id, error_code="CANCELLED", message="STT cancelled.")
        if not self._api_key:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="MISSING_CREDENTIALS", message="Sarvam API key missing.")
        if not self.zero_cost_verified and self._transport is None:
            return STTResult(
                ok=False,
                provider_id=self.provider_id,
                error_code="COST_UNVERIFIED_BLOCKED",
                message="Sarvam free/credit eligibility confirmed nahi hai (pehle 402 aaya tha) — live audio upload blocked.",
            )

        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=timeout_sec) as client:
                resp = await client.post(
                    "https://api.sarvam.ai/speech-to-text",
                    headers={"api-subscription-key": self._api_key},
                    files={"file": ("voice.wav", audio_bytes, "audio/wav")},
                    data={"language_code": language_hint},
                )
        except httpx.TimeoutException:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="STT_TIMEOUT", message="Sarvam STT timed out.")
        except httpx.RequestError:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="NETWORK_ERROR", message="Sarvam STT network error.")

        lat = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code == 402:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="QUOTA_EXHAUSTED", message="Sarvam credits exhausted (HTTP 402).", latency_ms=lat)
        if resp.status_code in (401, 403):
            return STTResult(ok=False, provider_id=self.provider_id, error_code="INVALID_CREDENTIALS", message=f"Sarvam unauthorized (HTTP {resp.status_code}).", latency_ms=lat)
        if resp.status_code != 200:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="PROVIDER_UNAVAILABLE", message=f"Sarvam error (HTTP {resp.status_code}).", latency_ms=lat)

        try:
            body = resp.json()
            txt = str(body.get("transcript") or "").strip()
            lang = str(body.get("language_code") or language_hint)
            conf = float(body["confidence"]) if body.get("confidence") is not None else None
        except Exception:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="MALFORMED_RESPONSE", message="Malformed Sarvam JSON response.", latency_ms=lat)

        if not txt:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="EMPTY_TRANSCRIPT", message="Koi clear speech detect nahi hui.", latency_ms=lat)

        return STTResult(
            ok=True,
            provider_id=self.provider_id,
            text=txt,
            normalized_text=normalize_hinglish_transcript(txt),
            language=lang,
            confidence=conf,
            low_confidence=(conf is not None and conf < 0.65),
            latency_ms=lat,
        )


class GroqWhisperSTTAdapter(BaseSTTAdapter):
    provider_id = "groq_whisper_stt"
    display_name = "Groq Whisper (Cloud STT)"
    is_cloud_provider = True
    supports_hinglish = True
    supports_partial = False
    zero_cost_verified = False

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        zero_cost_verified: bool = False,
    ) -> None:
        self._api_key = (api_key if api_key is not None else os.environ.get("GROQ_API_KEY", "")).strip()
        self._transport = transport
        self.zero_cost_verified = zero_cost_verified

    def status(self) -> dict[str, Any]:
        configured = bool(self._api_key)
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "configured": configured,
            "is_cloud_provider": True,
            "zero_cost_verified": self.zero_cost_verified,
            "supports_hinglish": True,
            "readiness": "READY_VERIFIED" if (configured and self.zero_cost_verified) else ("BLOCKED_UNCONFIRMED_COST" if configured else "UNCONFIGURED"),
            "note": "GROQ_API_KEY not configured." if not configured else "Configured.",
        }

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language_hint: str = "hi",
        timeout_sec: float = 15.0,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> STTResult:
        if cancel_event and cancel_event.is_set():
            return STTResult(ok=False, provider_id=self.provider_id, error_code="CANCELLED", message="STT cancelled.")
        if not self._api_key:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="MISSING_CREDENTIALS", message="Groq API key missing.")
        if not self.zero_cost_verified and self._transport is None:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="COST_UNVERIFIED_BLOCKED", message="Groq free STT eligibility unconfirmed.")

        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=timeout_sec) as client:
                form_data: dict[str, str] = {
                    "model": "whisper-large-v3-turbo",
                    "response_format": "verbose_json",
                    "prompt": "JARVIS, RAM, CPU, GPU, API, JSON, SQL, HTTP, Python, RAJ PC, Hinglish.",
                }
                lh = (language_hint or "").strip().lower()
                if lh and lh not in {"auto", "hinglish", "hi-in"}:
                    form_data["language"] = lh[:2]
                resp = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    files={"file": ("voice.wav", audio_bytes, "audio/wav")},
                    data=form_data,
                )
        except httpx.TimeoutException:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="STT_TIMEOUT", message="Groq STT timed out.")
        except httpx.RequestError:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="NETWORK_ERROR", message="Groq STT network error.")

        lat = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code != 200:
            code = "RATE_LIMITED" if resp.status_code == 429 else ("INVALID_CREDENTIALS" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE")
            return STTResult(ok=False, provider_id=self.provider_id, error_code=code, message=f"Groq STT HTTP {resp.status_code}.", latency_ms=lat)

        try:
            body = resp.json()
            txt = str(body.get("text") or "").strip()
            detected_lang = str(body.get("language") or language_hint)
            avg_logprob = None
            segs = body.get("segments")
            if isinstance(segs, list) and segs:
                lps = [float(s["avg_logprob"]) for s in segs if isinstance(s, dict) and s.get("avg_logprob") is not None]
                if lps:
                    avg_logprob = sum(lps) / len(lps)
        except Exception:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="MALFORMED_RESPONSE", message="Malformed Groq STT response.", latency_ms=lat)
        if not txt:
            return STTResult(ok=False, provider_id=self.provider_id, error_code="EMPTY_TRANSCRIPT", message="Empty transcript returned.", latency_ms=lat)

        low_conf = bool(avg_logprob is not None and avg_logprob < -0.8)
        return STTResult(
            ok=True,
            provider_id=self.provider_id,
            text=txt,
            normalized_text=normalize_hinglish_transcript(txt),
            language=detected_lang,
            low_confidence=low_conf,
            latency_ms=lat,
        )


class WindowsSapiSTTAdapter(BaseSTTAdapter):
    """Honest status adapter for Windows built-in System.Speech recognizer (en-US only)."""

    provider_id = "windows_sapi_stt"
    display_name = "Windows SAPI Recognizer (en-US only)"
    is_cloud_provider = False
    supports_hinglish = False
    supports_partial = False
    zero_cost_verified = True

    def status(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "configured": os.name == "nt",
            "is_cloud_provider": False,
            "zero_cost_verified": True,
            "supports_hinglish": False,
            "readiness": "SYSTEM_ENGLISH_ONLY" if os.name == "nt" else "UNAVAILABLE",
            "note": "Built-in MS-1033-80-DESK (en-US only; no Hindi/Hinglish pack installed).",
        }

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language_hint: str = "en-US",
        timeout_sec: float = 15.0,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> STTResult:
        return STTResult(
            ok=False,
            provider_id=self.provider_id,
            error_code="LIMITED_ENGLISH_ONLY_USE_UI",
            message="Built-in Windows SAPI supports en-US only. Hinglish/Hindi STT requires an approved configured cloud provider or transcript input.",
        )
