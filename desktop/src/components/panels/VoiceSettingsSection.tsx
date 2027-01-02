import React from 'react';
import type { DesktopPrefs, TTSOutputMode, VoiceStatusResponse } from '../../types';
import type { MicDeviceOption } from '../../voice/audioCapture';
import type { LastAudioMeta } from '../../voice/voiceController';
import { VOICE_STATE_LABELS, type VoiceUIState } from '../../voice/voiceStateMachine';

interface VoiceSettingsSectionProps {
  prefs: DesktopPrefs;
  voiceState: VoiceUIState;
  voiceStatus: VoiceStatusResponse | null;
  mics: MicDeviceOption[];
  selectedMicId: string;
  playbackActive: boolean;
  lastAudioMeta: LastAudioMeta | null;
  voiceError: string | null;
  onUpdatePrefs: (partial: Partial<DesktopPrefs>) => Promise<void>;
  onSelectMic: (id: string) => void;
  onRefreshMics: () => Promise<void>;
  onRefreshStatus: () => Promise<void>;
  onTestVoice: () => Promise<void>;
  onStopPlayback: () => void;
}

export const VoiceSettingsSection: React.FC<VoiceSettingsSectionProps> = ({
  prefs,
  voiceState,
  voiceStatus,
  mics,
  selectedMicId,
  playbackActive,
  lastAudioMeta,
  voiceError,
  onUpdatePrefs,
  onSelectMic,
  onRefreshMics,
  onRefreshStatus,
  onTestVoice,
  onStopPlayback,
}) => {
  const voices = voiceStatus?.voices || [];
  const ttsReady = voiceStatus?.tts_status === 'SYSTEM_NATIVE_READY';
  const sttReady = voiceStatus?.live_stt_status === 'READY';
  const hindiMissing = (voiceStatus?.hindi_voices_installed ?? 0) === 0 && !voiceStatus?.cloud_tts_ready;

  return (
    <div className="card" data-testid="voice-settings-section">
      <div className="card-row">
        <strong>Voice &amp; Speech (v1.0.0-rc2)</strong>
        <span className={`pill mono ${ttsReady ? 'pill-ok' : 'pill-warn'}`} data-testid="voice-state-pill">
          {VOICE_STATE_LABELS[voiceState]}
        </span>
      </div>

      <div className="toolbar-group" style={{ gap: 5 }}>
        <span className={`pill mono ${ttsReady ? 'pill-ok' : 'pill-err'}`} data-testid="voice-tts-status">
          {ttsReady ? 'SYSTEM_NATIVE_READY' : 'TTS_UNAVAILABLE'}
        </span>
        {voiceStatus?.cloud_tts_ready && (
          <span className="pill mono pill-ok" data-testid="voice-cloud-tts-status">CLOUD_TTS_READY</span>
        )}
        {hindiMissing && (
          <span className="pill mono pill-warn" data-testid="voice-hindi-status">HINDI_VOICE_UNAVAILABLE</span>
        )}
        <span className={`pill mono ${sttReady ? 'pill-ok' : 'pill-warn'}`} data-testid="voice-stt-status">
          {sttReady ? `STT: ${voiceStatus?.default_stt_provider}` : 'STT_UNAVAILABLE'}
        </span>
        <span className="pill mono">Wake Word: OFF</span>
        <span className="pill mono">Clone: {voiceStatus?.voice_cloning || 'ON HOLD'}</span>
      </div>

      <label className="card-row" style={{ cursor: 'pointer' }}>
        <span>Auto-speak Replies (Opt-in)</span>
        <input
          type="checkbox"
          data-testid="voice-enabled-toggle"
          checked={Boolean(prefs.voiceEnabled)}
          onChange={(e) => void onUpdatePrefs({ voiceEnabled: e.target.checked })}
        />
      </label>

      <div className="card-row">
        <span>Speech Output Mode</span>
        <select
          aria-label="TTS output mode"
          data-testid="tts-output-mode-select"
          className="select-sm"
          value={prefs.ttsOutputMode || 'short_summary'}
          onChange={(e) => void onUpdatePrefs({ ttsOutputMode: e.target.value as TTSOutputMode })}
        >
          <option value="text_only">Text Only</option>
          <option value="voice_commands_only">Voice Commands Only</option>
          <option value="short_summary">Short Summary (Default)</option>
          <option value="speak_all">Speak Full Reply</option>
        </select>
      </div>

      <div className="card-row">
        <span>OS-Native Voice (SAPI)</span>
        <select
          aria-label="Installed SAPI voice"
          data-testid="tts-voice-select"
          className="select-sm"
          value={prefs.ttsVoiceId || ''}
          onChange={(e) => void onUpdatePrefs({ ttsVoiceId: e.target.value })}
        >
          <option value="">Default OS Voice</option>
          {voices.map((v) => (
            <option key={v.voice_id} value={v.voice_id}>
              {v.name} ({v.culture}, {v.gender})
            </option>
          ))}
        </select>
      </div>

      <div className="card-row">
        <span>Speech Rate ({prefs.ttsRate ?? 0})</span>
        <input
          type="range"
          min={-4}
          max={4}
          step={1}
          aria-label="Speech rate"
          data-testid="tts-rate-slider"
          value={prefs.ttsRate ?? 0}
          onChange={(e) => void onUpdatePrefs({ ttsRate: Number(e.target.value) })}
        />
      </div>

      <div className="card-row">
        <span>App Playback Volume ({Math.round((prefs.ttsVolume ?? 0.85) * 100)}%)</span>
        <input
          type="range"
          min={0}
          max={1}
          step={0.05}
          aria-label="App playback volume"
          data-testid="tts-volume-slider"
          value={prefs.ttsVolume ?? 0.85}
          onChange={(e) => void onUpdatePrefs({ ttsVolume: Number(e.target.value) })}
        />
      </div>
      <div className="muted" style={{ fontSize: 11 }}>
        Controls Web Audio app GainNode only — Windows system volume aur mute untouched rehte hain.
      </div>

      <div className="card-row">
        <span>Microphone (Starts OFF)</span>
        <div className="toolbar-group">
          <select
            aria-label="Microphone device"
            data-testid="mic-device-select"
            className="select-sm"
            value={selectedMicId}
            onChange={(e) => onSelectMic(e.target.value)}
          >
            <option value="">Default Microphone</option>
            {mics.map((m) => (
              <option key={m.deviceId} value={m.deviceId}>
                {m.label}
              </option>
            ))}
          </select>
          <button type="button" className="btn btn-xs" onClick={() => void onRefreshMics()}>
            Refresh
          </button>
        </div>
      </div>

      <label className="card-row" style={{ cursor: 'pointer' }}>
        <span>Allow Cloud Audio Upload (Explicit Consent)</span>
        <input
          type="checkbox"
          data-testid="explicit-audio-consent-toggle"
          checked={Boolean(prefs.explicitAudioConsent)}
          onChange={(e) => void onUpdatePrefs({ explicitAudioConsent: e.target.checked })}
        />
      </label>
      <div className="muted" style={{ fontSize: 11 }}>
        Text Cloud Chat permission audio upload nahi deti. Raw recordings disk par save nahi hoti (`retain_raw_audio: false`).
      </div>

      <div className="toolbar-group">
        <button
          type="button"
          className="btn btn-active"
          data-testid="test-voice-btn"
          disabled={!ttsReady}
          onClick={() => void onTestVoice()}
        >
          Test Voice
        </button>
        {playbackActive && (
          <button type="button" className="btn btn-danger" data-testid="settings-stop-voice-btn" onClick={onStopPlayback}>
            Stop Playback
          </button>
        )}
        <button type="button" className="btn btn-xs" onClick={() => void onRefreshStatus()}>
          Refresh Status
        </button>
      </div>

      {voiceError && (
        <div className="muted mono" style={{ color: 'var(--warn)' }} data-testid="voice-settings-error">
          {voiceError}
        </div>
      )}

      {lastAudioMeta && (
        <div className="muted mono" data-testid="voice-last-meta">
          Last TTS: {lastAudioMeta.providerId} • {lastAudioMeta.voiceId} • {lastAudioMeta.durationSec}s • sync: {lastAudioMeta.source} • synth: {lastAudioMeta.latencyMs}ms
        </div>
      )}
    </div>
  );
};
