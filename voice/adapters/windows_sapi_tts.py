"""Real OS-native Windows System.Speech TTS adapter (zero downloads, zero cloud, real WAV PCM)."""

from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from voice.audio_validation import extract_rms_envelope
from voice.contracts import TTSResult, VoiceVoiceInfo
from voice.tts_base import BaseTTSAdapter


class WindowsSapiTTSAdapter(BaseTTSAdapter):
    """Synthesizes speech strictly via built-in Windows `System.Speech.Synthesis`.

    Guarantees:
    - ZERO downloads, ZERO external network requests, ZERO local AI models.
    - NEVER modifies or unmutes Windows system volume (app playback GainNode handles volume).
    - Outputs genuine PCM WAV bytes + extracted real RMS envelope for 3D robot mouth lip-sync!
    """

    provider_id = "windows_sapi_tts"
    display_name = "Windows SAPI Voices (OS-Native, Offline)"
    is_cloud_provider = False
    supports_real_waveform = True

    def __init__(self) -> None:
        self._cached_voices: Optional[list[VoiceVoiceInfo]] = None

    def _is_windows(self) -> bool:
        return os.name == "nt"

    def list_voices(self) -> list[VoiceVoiceInfo]:
        if not self._is_windows():
            return []
        if self._cached_voices is not None:
            return list(self._cached_voices)

        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.GetInstalledVoices() | ForEach-Object { "
            "  $v = $_.VoiceInfo; "
            "  Write-Output ($v.Name + '|' + $v.Culture.Name + '|' + $v.Gender + '|' + $_.Enabled) "
            "}; $s.Dispose()"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=8.0,
            )
            voices: list[VoiceVoiceInfo] = []
            for line in proc.stdout.splitlines():
                parts = line.strip().split("|")
                if len(parts) == 4:
                    voices.append(
                        VoiceVoiceInfo(
                            voice_id=parts[0],
                            name=parts[0],
                            culture=parts[1],
                            gender=parts[2],
                            provider_id=self.provider_id,
                            enabled=(parts[3].lower() == "true"),
                        )
                    )
            self._cached_voices = voices
            return list(voices)
        except Exception:
            return []

    def status(self) -> dict[str, Any]:
        voices = self.list_voices()
        hindi_count = sum(1 for v in voices if v.culture.lower().startswith("hi"))
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "available": bool(voices),
            "is_cloud_provider": False,
            "supports_real_waveform": True,
            "voice_count": len(voices),
            "hindi_voices": hindi_count,
            "readiness": "SYSTEM_NATIVE_READY" if voices else "UNAVAILABLE",
            "note": (
                f"{len(voices)} installed OS voice(s) ({hindi_count} Hindi native). Zero downloads, preserves system volume."
                if voices
                else "Windows SAPI unavailable."
            ),
        }

    async def synthesize(
        self,
        text: str,
        *,
        voice_id: Optional[str] = None,
        rate: int = 0,
        timeout_sec: float = 15.0,
    ) -> TTSResult:
        clean = (text or "").strip()
        if not clean:
            return TTSResult(ok=False, provider_id=self.provider_id, error_code="EMPTY_TEXT", message="No text to speak.")
        if not self._is_windows():
            return TTSResult(ok=False, provider_id=self.provider_id, error_code="PLATFORM_UNSUPPORTED", message="Windows SAPI requires Windows.")

        safe_rate = max(-6, min(6, int(rate)))
        voices = self.list_voices()
        allowed_ids = {v.voice_id for v in voices}
        chosen_voice = voice_id if (voice_id and voice_id in allowed_ids) else (voices[0].voice_id if voices else "")

        t0 = time.perf_counter()

        def _synth_sync() -> tuple[bytes, str]:
            with tempfile.TemporaryDirectory() as td:
                txt_path = Path(td) / "say.txt"
                wav_path = Path(td) / "out.wav"
                # Pass text via UTF-8 temp file to prevent any PowerShell command injection!
                txt_path.write_text(clean[:600], encoding="utf-8")
                ps_script = (
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    f"$s.Rate = {safe_rate}; "
                    f"if ($env:JARVIS_TTS_VOICE) {{ $s.SelectVoice($env:JARVIS_TTS_VOICE) }}; "
                    "$t = [System.IO.File]::ReadAllText($env:JARVIS_TTS_TXT, [System.Text.Encoding]::UTF8); "
                    "$s.SetOutputToWaveFile($env:JARVIS_TTS_WAV); "
                    "$s.Speak($t); "
                    "$s.SetOutputToNull(); "
                    "$s.Dispose()"
                )
                env = os.environ.copy()
                env["JARVIS_TTS_VOICE"] = chosen_voice
                env["JARVIS_TTS_TXT"] = str(txt_path)
                env["JARVIS_TTS_WAV"] = str(wav_path)
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps_script],
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                    env=env,
                )
                if proc.returncode != 0 or not wav_path.exists():
                    raise RuntimeError("SAPI synthesis failed")
                return wav_path.read_bytes(), chosen_voice

        try:
            wav_bytes, used_voice = await asyncio.to_thread(_synth_sync)
        except subprocess.TimeoutExpired:
            return TTSResult(ok=False, provider_id=self.provider_id, error_code="TTS_TIMEOUT", message="Windows SAPI synthesis timed out.")
        except Exception:
            return TTSResult(ok=False, provider_id=self.provider_id, error_code="TTS_FAILED", message="Windows SAPI synthesis failed.")

        env_pts, dur = extract_rms_envelope(wav_bytes, fps=20)
        return TTSResult(
            ok=True,
            provider_id=self.provider_id,
            voice_id=used_voice,
            spoken_text=clean,
            audio_bytes=wav_bytes,
            mime_type="audio/wav",
            duration_sec=dur,
            amplitude_envelope=env_pts,
            supports_real_waveform=True,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
