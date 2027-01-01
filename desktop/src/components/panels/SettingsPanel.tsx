import React from 'react';
import { ProviderSettingsSection } from './ProviderSettingsSection';
import { VoiceSettingsSection } from './VoiceSettingsSection';
import type { DesktopMeta, DesktopPrefs, DeviceItem, DisplayMode, RendererPreference, TargetDevice, VoiceStatusResponse } from '../../types';
import type { MicDeviceOption } from '../../voice/audioCapture';
import type { LastAudioMeta } from '../../voice/voiceController';
import type { VoiceUIState } from '../../voice/voiceStateMachine';

interface SettingsPanelProps {
  meta: DesktopMeta;
  prefs: DesktopPrefs;
  backendVersion: string | null;
  connected: boolean;
  devices: DeviceItem[];
  activeRendererLabel?: string;
  fps?: number;
  webglFallbackReason?: string | null;
  voiceState: VoiceUIState;
  voiceStatus: VoiceStatusResponse | null;
  mics: MicDeviceOption[];
  selectedMicId: string;
  playbackActive: boolean;
  lastAudioMeta: LastAudioMeta | null;
  voiceError: string | null;
  onSelectMic: (id: string) => void;
  onRefreshMics: () => Promise<void>;
  onRefreshVoiceStatus: () => Promise<void>;
  onTestVoice: () => Promise<void>;
  onStopPlayback: () => void;
  onUpdatePrefs: (partial: Partial<DesktopPrefs>) => Promise<void>;
  onTogglePet: (show: boolean) => Promise<void>;
  onReconnect: () => Promise<void>;
  onEmergencyStop: () => Promise<void>;
  onResetPose?: () => void;
  onGreetRobot?: () => void;
}

export const SettingsPanel: React.FC<SettingsPanelProps> = ({
  meta,
  prefs,
  backendVersion,
  connected,
  devices,
  activeRendererLabel,
  fps,
  webglFallbackReason,
  voiceState,
  voiceStatus,
  mics,
  selectedMicId,
  playbackActive,
  lastAudioMeta,
  voiceError,
  onSelectMic,
  onRefreshMics,
  onRefreshVoiceStatus,
  onTestVoice,
  onStopPlayback,
  onUpdatePrefs,
  onTogglePet,
  onReconnect,
  onEmergencyStop,
  onResetPose,
  onGreetRobot,
}) => {
  return (
    <>
      <div className="panel-header">
        <span className="panel-title">Settings &amp; Safety</span>
      </div>
      <div className="panel-scroll" data-testid="settings-panel">
        <div className="card">
          <strong>Connection Diagnostics</strong>
          <div className="muted mono">Desktop: v{meta.desktopVersion} • Electron: {String(meta.isElectron)}</div>
          <div className="muted mono">Backend URL: {meta.brainUrl}</div>
          <div className="muted mono">
            Status: {connected ? `ONLINE (API v${backendVersion || '?'})` : 'OFFLINE'} • Auth Token: {String(meta.authConfigured)}
          </div>
          <button type="button" className="btn" onClick={() => void onReconnect()}>
            Reconnect &amp; Refresh
          </button>
        </div>

        <ProviderSettingsSection onConfigChanged={onReconnect} />

        <VoiceSettingsSection
          prefs={prefs}
          voiceState={voiceState}
          voiceStatus={voiceStatus}
          mics={mics}
          selectedMicId={selectedMicId}
          playbackActive={playbackActive}
          lastAudioMeta={lastAudioMeta}
          voiceError={voiceError}
          onUpdatePrefs={onUpdatePrefs}
          onSelectMic={onSelectMic}
          onRefreshMics={onRefreshMics}
          onRefreshStatus={onRefreshVoiceStatus}
          onTestVoice={onTestVoice}
          onStopPlayback={onStopPlayback}
        />

        <div className="card">
          <strong>Avatar &amp; 3D Renderer</strong>
          <div className="card-row">
            <span>Renderer</span>
            <select
              aria-label="Avatar renderer"
              data-testid="renderer-select"
              className="select-sm"
              value={prefs.rendererPreference}
              onChange={(e) => void onUpdatePrefs({ rendererPreference: e.target.value as RendererPreference })}
            >
              <option value="auto">Auto (Best for Laptop)</option>
              <option value="robot-3d">Original 3D Robot</option>
              <option value="canvas-orb-2d">2D Canvas Orb (Light)</option>
            </select>
          </div>
          <div className="muted mono" data-testid="active-renderer-status">
            Active: {activeRendererLabel || 'detecting'} {typeof fps === 'number' && fps > 0 ? `• ${fps} FPS` : ''}
          </div>
          {webglFallbackReason && (
            <div className="muted mono" style={{ color: 'var(--warn)' }}>
              Fallback: {webglFallbackReason}
            </div>
          )}
          <div className="toolbar-group">
            {onGreetRobot && (
              <button type="button" className="btn" onClick={onGreetRobot}>
                Test Greeting Wave
              </button>
            )}
            {onResetPose && (
              <button type="button" className="btn" onClick={onResetPose}>
                Reset 3D Pose
              </button>
            )}
          </div>
          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Reduced Motion Mode</span>
            <input
              type="checkbox"
              data-testid="reduced-motion-toggle"
              checked={Boolean(prefs.reducedMotion)}
              onChange={(e) => void onUpdatePrefs({ reducedMotion: e.target.checked })}
            />
          </label>
          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Low-Resource Mode (2D Orb, paused)</span>
            <input
              type="checkbox"
              data-testid="low-resource-toggle"
              checked={prefs.lowResourceMode}
              onChange={(e) => void onUpdatePrefs({ lowResourceMode: e.target.checked })}
            />
          </label>
        </div>

        <div className="card">
          <strong>Appearance &amp; Layouts</strong>
          <div className="card-row">
            <span>Theme</span>
            <div className="toolbar-group">
              <button
                type="button"
                className={`btn ${prefs.theme === 'dark' ? 'btn-active' : ''}`}
                data-testid="theme-dark-btn"
                onClick={() => void onUpdatePrefs({ theme: 'dark' })}
              >
                Dark
              </button>
              <button
                type="button"
                className={`btn ${prefs.theme === 'light' ? 'btn-active' : ''}`}
                data-testid="theme-light-btn"
                onClick={() => void onUpdatePrefs({ theme: 'light' })}
              >
                Light
              </button>
            </div>
          </div>

          <div className="card-row">
            <span>Layout Mode</span>
            <select
              aria-label="Display mode"
              data-testid="settings-mode-select"
              className="select-sm"
              value={prefs.displayMode}
              onChange={(e) => void onUpdatePrefs({ displayMode: e.target.value as DisplayMode })}
            >
              <option value="hud">Normal Assistant (HUD)</option>
              <option value="focus">Focus (Robot Only)</option>
              <option value="cockpit">Cockpit (Wide Panel)</option>
              <option value="minimal">Minimal (Compact Strip)</option>
              <option value="conversation">Conversation (Reading Wide)</option>
              <option value="companion">Companion (Mini Stacked)</option>
            </select>
          </div>

          <div className="card-row">
            <span>Default Target</span>
            <select
              aria-label="Default target"
              className="select-sm"
              value={prefs.defaultTarget}
              onChange={(e) => void onUpdatePrefs({ defaultTarget: e.target.value as TargetDevice })}
            >
              <option value="AUTO">AUTO</option>
              <option value="LAPTOP">LAPTOP</option>
              <option value="PC">PC (RAJ PC)</option>
              <option value="MOBILE">MOBILE</option>
            </select>
          </div>
        </div>

        <div className="card">
          <strong>Floating Desktop Companion</strong>
          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Enable Mini Robot Companion</span>
            <input
              type="checkbox"
              data-testid="pet-toggle"
              checked={prefs.petEnabled}
              onChange={(e) => void onTogglePet(e.target.checked)}
            />
          </label>
          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Always on Top</span>
            <input
              type="checkbox"
              checked={prefs.petAlwaysOnTop !== false}
              onChange={(e) => void onUpdatePrefs({ petAlwaysOnTop: e.target.checked })}
            />
          </label>
          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Safe Click-Through (recover here!)</span>
            <input
              type="checkbox"
              checked={Boolean(prefs.petClickThrough)}
              onChange={(e) => void onUpdatePrefs({ petClickThrough: e.target.checked })}
            />
          </label>
          <div className="card-row">
            <span>Screen Edge Dock</span>
            <select
              aria-label="Companion edge dock"
              className="select-sm"
              value={prefs.petDockEdge || 'none'}
              onChange={(e) => void onUpdatePrefs({ petDockEdge: e.target.value as 'none' | 'left' | 'right' })}
            >
              <option value="none">Free Float</option>
              <option value="left">Dock Left</option>
              <option value="right">Dock Right</option>
            </select>
          </div>
        </div>

        <div className="card">
          <strong>Registered Devices ({devices.length})</strong>
          {devices.length === 0 ? (
            <span className="muted">No devices registered yet.</span>
          ) : (
            devices.map((d) => (
              <div key={d.device_id} className="card-row muted">
                <span>{d.display_name} ({d.device_class})</span>
                <span className={`pill ${d.connection_state === 'online' ? 'pill-ok' : 'pill-err'}`}>
                  {d.connection_state.toUpperCase()}
                </span>
              </div>
            ))
          )}
        </div>

        <div className="card">
          <strong>Privacy &amp; Safety Locks</strong>
          <div className="muted mono">Private Camera: {meta.privacy.privateCamera}</div>
          <div className="muted mono">Voice Cloning: {meta.privacy.voiceCloning}</div>
          <div className="muted mono">Local AI Models: {meta.privacy.localModels}</div>
          <div className="muted mono">Paid Cloud APIs: {meta.privacy.paidApis}</div>
          <button type="button" className="btn btn-danger" onClick={() => void onEmergencyStop()}>
            Emergency Stop Active Tasks
          </button>
        </div>

        <div className="card">
          <strong>Keyboard Shortcuts (Window-Scoped)</strong>
          <div className="muted mono">Enter → Send | Shift+Enter → Newline</div>
          <div className="muted mono">Ctrl+1..6 → Switch Tabs (6 = HUD)</div>
          <div className="muted mono">Esc → Return to Normal HUD</div>
        </div>
      </div>
    </>
  );
};
