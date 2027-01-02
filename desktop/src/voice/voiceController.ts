/**
 * Unified JARVIS Voice Controller Hook (v1.0.0-rc1).
 *
 * Connects:
 * - Opt-in AudioCapture (mic OFF by default, immediate release on stop/cancel)
 * - Backend /api/voice/* (Windows SAPI real WAV TTS, strict voice privacy STT, turn cancellation)
 * - Web Audio AudioPlaybackEngine (app-level GainNode + AnalyserNode RMS + real PCM envelope fallback)
 * - AudioLevelSmoother → Robot3DRenderer audioLevel lip-sync
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { jarvisClient } from '../services/jarvisClient';
import type { PrivacyMode, TTSOutputMode, VoiceStatusResponse } from '../types';
import { AudioCaptureEngine, type CaptureResult, type MicDeviceOption } from './audioCapture';
import { AudioPlaybackEngine } from './audioPlayback';
import { AudioLevelSmoother } from './robotAudioSync';
import { TurnGuard, type VoiceUIState } from './voiceStateMachine';

export interface VoiceControllerConfig {
  connected: boolean;
  privacyMode: PrivacyMode;
  ttsOutputMode: TTSOutputMode;
  ttsVoiceId: string;
  ttsRate: number;
  ttsVolume: number;
  explicitAudioConsent: boolean;
}

export interface LastAudioMeta {
  providerId: string;
  voiceId: string;
  durationSec: number;
  latencyMs: number;
  source: 'analyser' | 'pcm_envelope' | 'idle';
  realWaveform: boolean;
  redactedSensitive: boolean;
  spokenText: string;
}

export function useVoiceController(cfg: VoiceControllerConfig) {
  const [voiceState, setVoiceState] = useState<VoiceUIState>('idle');
  const [voiceStatus, setVoiceStatus] = useState<VoiceStatusResponse | null>(null);
  const [mics, setMics] = useState<MicDeviceOption[]>([]);
  const [selectedMicId, setSelectedMicId] = useState<string>('');
  const [micActive, setMicActive] = useState(false);
  const [micLevel, setMicLevel] = useState(0);
  const [audioLevel, setAudioLevel] = useState(0);
  const [peakAudioLevel, setPeakAudioLevel] = useState(0);
  const [playbackActive, setPlaybackActive] = useState(false);
  const [playbackPaused, setPlaybackPaused] = useState(false);
  const [transcriptDraft, setTranscriptDraft] = useState('');
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [micPermissionDenied, setMicPermissionDenied] = useState(false);
  const [lastAudioMeta, setLastAudioMeta] = useState<LastAudioMeta | null>(null);

  const captureRef = useRef<AudioCaptureEngine | null>(null);
  const playbackRef = useRef<AudioPlaybackEngine | null>(null);
  const smootherRef = useRef<AudioLevelSmoother>(new AudioLevelSmoother());
  const turnGuardRef = useRef<TurnGuard>(new TurnGuard());
  const cfgRef = useRef(cfg);
  cfgRef.current = cfg;

  const ensureCapture = () => {
    if (!captureRef.current) captureRef.current = new AudioCaptureEngine();
    return captureRef.current;
  };
  const ensurePlayback = () => {
    if (!playbackRef.current) playbackRef.current = new AudioPlaybackEngine();
    return playbackRef.current;
  };

  useEffect(() => {
    return () => {
      captureRef.current?.cancel();
      playbackRef.current?.dispose();
    };
  }, []);

  useEffect(() => {
    playbackRef.current?.setVolume(cfg.ttsVolume);
  }, [cfg.ttsVolume]);

  const refreshVoiceStatus = useCallback(async () => {
    const r = await jarvisClient.voiceStatus();
    if (r.ok && r.data) {
      setVoiceStatus(r.data);
    }
  }, []);

  // LAZY (v1.0.0-rc2 RAM fix): NEVER call navigator.mediaDevices.enumerateDevices() on startup!
  // Calling enumerateDevices on mount spawns Chromium audio/media utility processes (~185 MB).
  const refreshMics = useCallback(async () => {
    const list = await ensureCapture().listMicrophones();
    setMics(list);
  }, []);

  useEffect(() => {
    if (cfg.connected) {
      void refreshVoiceStatus();
    }
  }, [cfg.connected, refreshVoiceStatus]);

  const stopPlayback = useCallback((silentReset = false) => {
    playbackRef.current?.stop();
    setPlaybackActive(false);
    setPlaybackPaused(false);
    setAudioLevel(smootherRef.current.reset());
    if (!silentReset) {
      setVoiceState((prev) => (prev === 'speaking' || prev === 'paused' || prev === 'synthesizing' ? 'idle' : prev));
    }
  }, []);

  const interruptAndReset = useCallback(async () => {
    turnGuardRef.current.invalidate();
    captureRef.current?.cancel();
    setMicActive(false);
    setMicLevel(0);
    stopPlayback(true);
    setVoiceState('interrupted');
    setVoiceError(null);
    await jarvisClient.voiceCancel().catch(() => {});
    setTimeout(() => {
      setVoiceState((prev) => (prev === 'interrupted' ? 'idle' : prev));
    }, 600);
  }, [stopPlayback]);

  const transcribeCaptured = useCallback(async (res: CaptureResult) => {
    if (!res.ok || !res.audioBase64) {
      setVoiceError(res.message || res.errorCode || 'Recording failed.');
      setVoiceState('error');
      return;
    }
    const turnId = turnGuardRef.current.next();
    setVoiceState('transcribing');
    setVoiceError(null);
    const cur = cfgRef.current;
    const r = await jarvisClient.voiceTranscribe({
      audio_base64: res.audioBase64,
      stt_provider_id: voiceStatus?.default_stt_provider || 'groq_whisper_stt',
      language_hint: 'auto',
      privacy_mode: cur.privacyMode,
      explicit_audio_consent: cur.explicitAudioConsent,
    });
    if (!turnGuardRef.current.isCurrent(turnId)) return;

    if (!r.ok || !r.data?.ok) {
      const code = r.data?.error_code || r.errorCode || 'STT_BLOCKED';
      const msg = r.data?.message || r.message || 'STT provider unavailable or blocked by voice privacy.';
      setVoiceError(`${code}: ${msg}`);
      setVoiceState('unavailable');
      return;
    }
    const text = (r.data.stt?.normalized_text || r.data.stt?.text || '').trim();
    if (!text) {
      setVoiceError('Empty transcript returned.');
      setVoiceState('error');
      return;
    }
    setTranscriptDraft(text);
    setVoiceState('reviewing');
  }, [voiceStatus]);

  const startMic = useCallback(async () => {
    // Push-to-interrupt: always silence active playback & invalidate stale turns!
    turnGuardRef.current.invalidate();
    stopPlayback(true);
    await jarvisClient.voiceCancel().catch(() => {});
    setVoiceError(null);
    setMicPermissionDenied(false);

    const res = await ensureCapture().start({
      deviceId: selectedMicId || undefined,
      maxDurationSec: 25,
      onLevel: (lvl) => {
        setMicLevel(lvl);
      },
      onMaxReached: (capRes) => {
        setMicActive(false);
        setMicLevel(0);
        void transcribeCaptured(capRes);
      },
    });
    if (!res.ok) {
      setMicActive(false);
      setMicLevel(0);
      if (res.errorCode === 'MIC_PERMISSION_DENIED') setMicPermissionDenied(true);
      setVoiceError(`${res.errorCode || 'MIC_ERR'}: ${res.message || 'Cannot open microphone.'}`);
      setVoiceState('error');
      return;
    }
    setMicActive(true);
    setVoiceState('recording');
  }, [selectedMicId, stopPlayback, transcribeCaptured]);

  const stopMic = useCallback(async () => {
    if (!captureRef.current?.isRecording) return;
    const res = captureRef.current.stop();
    setMicActive(false);
    setMicLevel(0);
    await transcribeCaptured(res);
  }, [transcribeCaptured]);

  const cancelMic = useCallback(() => {
    turnGuardRef.current.invalidate();
    captureRef.current?.cancel();
    setMicActive(false);
    setMicLevel(0);
    setVoiceError(null);
    setVoiceState('idle');
  }, []);

  const togglePausePlayback = useCallback(() => {
    if (!playbackRef.current || !playbackActive) return;
    if (playbackPaused) {
      playbackRef.current.resume();
      setPlaybackPaused(false);
      setVoiceState('speaking');
    } else {
      playbackRef.current.pause();
      setPlaybackPaused(true);
      setAudioLevel(smootherRef.current.reset());
      setVoiceState('paused');
    }
  }, [playbackActive, playbackPaused]);

  const speakText = useCallback(
    async (text: string, opts?: { forceSpeak?: boolean; isVoiceCommand?: boolean }): Promise<boolean> => {
      const clean = (text || '').trim();
      if (!clean) return false;
      const cur = cfgRef.current;
      const mode: TTSOutputMode = opts?.forceSpeak ? 'speak_all' : cur.ttsOutputMode;
      if (mode === 'text_only') return false;

      // Interrupt prior audio immediately
      const turnId = turnGuardRef.current.next();
      stopPlayback(true);
      setVoiceError(null);
      setVoiceState('synthesizing');
      smootherRef.current.resetPeak();
      setPeakAudioLevel(0);

      const resp = await jarvisClient.voiceSpeak({
        text: clean,
        tts_provider_id: 'windows_sapi_tts',
        voice_id: cur.ttsVoiceId || undefined,
        rate: cur.ttsRate,
        output_mode: mode,
        is_voice_command: opts?.isVoiceCommand ?? true,
        privacy_mode: cur.privacyMode,
        explicit_audio_consent: cur.explicitAudioConsent,
      });

      if (!turnGuardRef.current.isCurrent(turnId)) return false;

      if (!resp.ok || !resp.data?.ok) {
        const msg = resp.data?.message || resp.message || resp.errorCode || 'TTS synthesis failed.';
        setVoiceError(msg);
        setVoiceState('error');
        return false;
      }

      if (resp.data.skipped || !resp.data.tts?.audio_base64) {
        setVoiceState('idle');
        return false;
      }

      const t = resp.data.tts;
      setLastAudioMeta({
        providerId: t.provider_id,
        voiceId: t.voice_id,
        durationSec: t.duration_sec,
        latencyMs: t.latency_ms,
        source: 'idle',
        realWaveform: t.supports_real_waveform,
        redactedSensitive: t.redacted_sensitive,
        spokenText: t.spoken_text,
      });

      const player = ensurePlayback();
      setPlaybackActive(true);
      setPlaybackPaused(false);
      setVoiceState('speaking');

      const started = await player.playWav({
        audioBase64: t.audio_base64 || '',
        mimeType: t.mime_type,
        durationSec: t.duration_sec,
        amplitudeEnvelope: t.amplitude_envelope || [],
        volume: cur.ttsVolume,
        onLevel: (snap) => {
          if (!turnGuardRef.current.isCurrent(turnId)) return;
          const smoothed = smootherRef.current.update(snap.level);
          setAudioLevel(smoothed);
          if (smoothed > 0) setPeakAudioLevel((p) => Math.max(p, smoothed));
          if (snap.source !== 'idle') {
            setLastAudioMeta((prev) => (prev ? { ...prev, source: snap.source } : prev));
          }
        },
        onEnded: () => {
          if (!turnGuardRef.current.isCurrent(turnId)) return;
          setPlaybackActive(false);
          setPlaybackPaused(false);
          setAudioLevel(smootherRef.current.reset());
          setVoiceState('idle');
        },
        onError: (errMsg) => {
          if (!turnGuardRef.current.isCurrent(turnId)) return;
          setPlaybackActive(false);
          setPlaybackPaused(false);
          setAudioLevel(smootherRef.current.reset());
          setVoiceError(errMsg);
          setVoiceState('error');
        },
      });
      if (!started) {
        setPlaybackActive(false);
        setVoiceState('error');
      }
      return started;
    },
    [stopPlayback],
  );

  return {
    voiceState,
    voiceStatus,
    mics,
    selectedMicId,
    setSelectedMicId,
    micActive,
    micLevel,
    audioLevel,
    peakAudioLevel,
    playbackActive,
    playbackPaused,
    transcriptDraft,
    setTranscriptDraft,
    clearTranscript: () => {
      setTranscriptDraft('');
      setVoiceState((prev) => (prev === 'reviewing' ? 'idle' : prev));
    },
    voiceError,
    micPermissionDenied,
    clearVoiceError: () => setVoiceError(null),
    lastAudioMeta,
    refreshVoiceStatus,
    refreshMics,
    startMic,
    stopMic,
    cancelMic,
    speakText,
    stopPlayback: () => stopPlayback(false),
    togglePausePlayback,
    interruptAndReset,
  };
}
