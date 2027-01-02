"""Unified Voice Service wiring Audio Validation, Voice Privacy, STT, ConversationEngine & TTS."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from core.cloud_privacy import PrivacyMode, resolve_privacy_mode
from core.contracts import TargetDevice, UserIdentity
from core.conversation_engine import ConversationEngine
from voice.audio_validation import validate_wav_audio
from voice.cancellation import VoiceCancellationRegistry
from voice.contracts import STTResult, TTSOutputMode, TTSResult
from voice.provider_registry import VoiceProviderRegistry
from voice.speech_formatter import format_for_speech
from voice.voice_privacy import evaluate_audio_egress
from voice.voice_status import build_voice_status


class VoiceService:
    """Authoritative backend coordinator for JARVIS Voice (v1.0.0 candidate)."""

    def __init__(
        self,
        *,
        registry: Optional[VoiceProviderRegistry] = None,
        cancellation: Optional[VoiceCancellationRegistry] = None,
        secret_store: Any = None,
    ) -> None:
        self.registry = registry or VoiceProviderRegistry(secret_store=secret_store)
        self.cancellation = cancellation or VoiceCancellationRegistry()

    def status(self) -> dict[str, Any]:
        return build_voice_status(self.registry, active_turn_id=self.cancellation.active_turn_id)

    def cancel_active(self) -> dict[str, Any]:
        tid = self.cancellation.cancel_active()
        return {"ok": True, "cancelled_turn_id": tid}

    async def transcribe_audio(
        self,
        *,
        audio_bytes: bytes,
        stt_provider_id: str = "sarvam_stt",
        language_hint: str = "hi-IN",
        privacy_mode: str = "local_only",
        explicit_audio_consent: bool = False,
        one_shot_private_approval: bool = False,
        timeout_sec: float = 15.0,
    ) -> dict[str, Any]:
        # 1. Validate audio signal (reject empty, corrupt, oversized, too long, or pure silence)
        val = validate_wav_audio(audio_bytes)
        if not val.valid:
            return {
                "ok": False,
                "stage": "validation",
                "validation": val.to_dict(),
                "error_code": val.error_code,
                "message": val.message,
            }

        # 2. Check STT adapter existence
        adapter = self.registry.get_stt(stt_provider_id)
        if adapter is None:
            return {"ok": False, "stage": "provider", "error_code": "UNKNOWN_STT_PROVIDER", "message": f"Unknown STT provider: {stt_provider_id}"}

        # 3. Strict Voice Privacy Gate (text cloud opt-in does NOT allow audio upload!)
        pm = resolve_privacy_mode(privacy_mode, allow_cloud_chat=(privacy_mode == "cloud_chat"))
        priv = evaluate_audio_egress(
            privacy_mode=pm,
            provider_id=stt_provider_id,
            is_cloud_provider=adapter.is_cloud_provider,
            explicit_audio_consent=explicit_audio_consent,
            one_shot_private_approval=one_shot_private_approval,
        )
        if not priv.allowed:
            return {
                "ok": False,
                "stage": "privacy",
                "validation": val.to_dict(),
                "voice_privacy": priv.to_dict(),
                "error_code": priv.code,
                "message": priv.reason,
            }

        # 4. Run transcription with monotonic cancellation guard (raw audio discarded after call!)
        turn_id = self.cancellation.start_turn()
        cancel_ev = asyncio.Event()
        stt_res: STTResult = await adapter.transcribe(
            audio_bytes,
            language_hint=language_hint,
            timeout_sec=timeout_sec,
            cancel_event=cancel_ev,
        )
        if self.cancellation.is_cancelled(turn_id):
            return {"ok": False, "stage": "cancelled", "error_code": "CANCELLED", "message": "Voice request cancelled by newer action."}

        return {
            "ok": stt_res.ok,
            "stage": "stt",
            "turn_id": turn_id,
            "validation": val.to_dict(),
            "voice_privacy": priv.to_dict(),
            "stt": stt_res.to_dict(),
            "error_code": stt_res.error_code,
            "message": stt_res.message,
        }

    async def synthesize_speech(
        self,
        *,
        text: str,
        tts_provider_id: str = "windows_sapi_tts",
        voice_id: Optional[str] = None,
        rate: int = 0,
        output_mode: str = "short_summary",
        is_voice_command: bool = True,
        privacy_mode: str = "local_only",
        explicit_audio_consent: bool = False,
        include_audio_base64: bool = True,
    ) -> dict[str, Any]:
        mode = TTSOutputMode(output_mode) if output_mode in {m.value for m in TTSOutputMode} else TTSOutputMode.SHORT_SUMMARY
        if mode == TTSOutputMode.TEXT_ONLY:
            return {"ok": True, "skipped": True, "reason": "TEXT_ONLY_MODE"}
        if mode == TTSOutputMode.VOICE_COMMANDS_ONLY and not is_voice_command:
            return {"ok": True, "skipped": True, "reason": "VOICE_COMMANDS_ONLY"}

        adapter = self.registry.get_tts(tts_provider_id)
        if adapter is None:
            return {"ok": False, "error_code": "UNKNOWN_TTS_PROVIDER", "message": f"Unknown TTS provider: {tts_provider_id}"}

        pm = resolve_privacy_mode(privacy_mode, allow_cloud_chat=(privacy_mode == "cloud_chat"))
        priv = evaluate_audio_egress(
            privacy_mode=pm,
            provider_id=tts_provider_id,
            is_cloud_provider=adapter.is_cloud_provider,
            explicit_audio_consent=explicit_audio_consent,
        )
        if not priv.allowed:
            return {"ok": False, "error_code": priv.code, "message": priv.reason, "voice_privacy": priv.to_dict()}

        spoken_text, redacted = format_for_speech(text, short_summary=(mode == TTSOutputMode.SHORT_SUMMARY))
        if not spoken_text:
            return {"ok": False, "error_code": "EMPTY_SPEECH_TEXT", "message": "No speakable text after formatting."}

        turn_id = self.cancellation.start_turn()
        res: TTSResult = await adapter.synthesize(spoken_text, voice_id=voice_id, rate=rate)
        res.redacted_sensitive = redacted
        if self.cancellation.is_cancelled(turn_id):
            return {"ok": False, "error_code": "CANCELLED", "message": "Playback cancelled by newer turn."}

        return {
            "ok": res.ok,
            "turn_id": turn_id,
            "voice_privacy": priv.to_dict(),
            "tts": res.to_dict(include_audio_base64=include_audio_base64),
            "error_code": res.error_code,
            "message": res.message,
        }

    async def execute_voice_transcript(
        self,
        *,
        engine: ConversationEngine,
        actor: UserIdentity,
        transcript: str,
        conversation_id: Optional[str] = None,
        target: TargetDevice = TargetDevice.AUTO,
        request_id: str,
        privacy_mode: str = "local_only",
        tts_provider_id: str = "windows_sapi_tts",
        voice_id: Optional[str] = None,
        tts_rate: int = 0,
        output_mode: str = "short_summary",
    ) -> dict[str, Any]:
        """Route a confirmed/edited voice transcript through the EXACT SAME ConversationEngine & PolicyEngine."""
        clean = (transcript or "").strip()
        if not clean:
            return {"ok": False, "error_code": "EMPTY_TRANSCRIPT", "message": "Transcript khali hai."}
        chat_res = await engine.process_message(
            actor=actor,
            text=clean,
            conversation_id=conversation_id,
            target=target,
            request_id=request_id,
            allow_cloud_chat=(privacy_mode == "cloud_chat"),
            privacy_mode=privacy_mode,
        )
        tts_out = await self.synthesize_speech(
            text=str(chat_res.get("reply") or ""),
            tts_provider_id=tts_provider_id,
            voice_id=voice_id,
            rate=tts_rate,
            output_mode=output_mode,
            is_voice_command=True,
            privacy_mode=privacy_mode,
            include_audio_base64=True,
        )
        return {
            "ok": bool(chat_res.get("ok")),
            "chat": chat_res,
            "speech": tts_out,
        }
