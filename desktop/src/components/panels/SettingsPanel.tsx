import React from 'react';
import type { DesktopMeta, DesktopPrefs, DeviceItem, DisplayMode, TargetDevice } from '../../types';

interface SettingsPanelProps {
  meta: DesktopMeta;
  prefs: DesktopPrefs;
  backendVersion: string | null;
  connected: boolean;
  devices: DeviceItem[];
  onUpdatePrefs: (partial: Partial<DesktopPrefs>) => Promise<void>;
  onTogglePet: (show: boolean) => Promise<void>;
  onReconnect: () => Promise<void>;
  onEmergencyStop: () => Promise<void>;
}

export const SettingsPanel: React.FC<SettingsPanelProps> = ({
  meta,
  prefs,
  backendVersion,
  connected,
  devices,
  onUpdatePrefs,
  onTogglePet,
  onReconnect,
  onEmergencyStop,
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
            Status: {connected ? `ONLINE (API v${backendVersion || '?'})` : 'OFFLINE'} • Auth Token Loaded: {String(meta.authConfigured)}
          </div>
          <button type="button" className="btn" onClick={() => void onReconnect()}>
            Reconnect &amp; Refresh
          </button>
        </div>

        <div className="card">
          <strong>Appearance &amp; Resource Mode</strong>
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
            <span>Display Mode</span>
            <select
              aria-label="Display mode"
              className="select-sm"
              value={prefs.displayMode}
              onChange={(e) => void onUpdatePrefs({ displayMode: e.target.value as DisplayMode })}
            >
              <option value="hud">HUD (Standard)</option>
              <option value="dock">Dock (Compact Top)</option>
              <option value="focus">Focus (Orb Only)</option>
              <option value="cockpit">Cockpit (Wide Panel)</option>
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

          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Low-Resource Mode (pause Orb animation)</span>
            <input
              type="checkbox"
              checked={prefs.lowResourceMode}
              onChange={(e) => void onUpdatePrefs({ lowResourceMode: e.target.checked })}
            />
          </label>

          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Floating Desktop Pet (HUD Companion)</span>
            <input
              type="checkbox"
              checked={prefs.petEnabled}
              onChange={(e) => void onTogglePet(e.target.checked)}
            />
          </label>
        </div>

        <div className="card">
          <strong>Registered Devices ({devices.length})</strong>
          {devices.length === 0 ? (
            <span className="muted">No devices registered yet.</span>
          ) : (
            devices.map((d) => (
              <div key={d.device_id} className="card-row muted">
                <span>
                  {d.display_name} ({d.device_class})
                </span>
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
          <div className="muted mono">Ctrl+1..5 → Switch Tabs</div>
          <div className="muted mono">Esc → Return to HUD Mode</div>
        </div>
      </div>
    </>
  );
};
