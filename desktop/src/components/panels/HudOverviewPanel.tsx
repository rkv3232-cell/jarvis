import React, { useEffect, useState } from 'react';
import { jarvisClient } from '../../services/jarvisClient';
import type {
  DesktopMeta,
  DeviceItem,
  ModelRegistryResponse,
  PrivacyMode,
  ProviderCapItem,
  TaskItem,
} from '../../types';

interface HudOverviewPanelProps {
  meta: DesktopMeta;
  connected: boolean;
  privacyMode: PrivacyMode;
  manualModel: string;
  telemetryRaw: Record<string, Record<string, number>> | null;
  devices: DeviceItem[];
  tasks: TaskItem[];
  providers: ProviderCapItem[];
  schedulerInfo: Record<string, unknown> | null;
  onChangeManualModel: (modelId: string) => void;
  onRefresh: () => Promise<void>;
  onOpenConfig: () => void;
  onEmergencyStop: () => Promise<void>;
}

/**
 * Restored J.A.R.V.I.S 08 HUD Overview Panel with Model Intelligence (v0.9.0).
 */
export const HudOverviewPanel: React.FC<HudOverviewPanelProps> = ({
  meta,
  connected,
  privacyMode,
  manualModel,
  telemetryRaw,
  devices,
  tasks,
  providers,
  schedulerInfo,
  onChangeManualModel,
  onRefresh,
  onOpenConfig,
  onEmergencyStop,
}) => {
  const [clockText, setClockText] = useState(() => new Date().toLocaleTimeString('en-IN', { hour12: true }));
  const [dateText, setDateText] = useState(() =>
    new Date().toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }),
  );
  const [registry, setRegistry] = useState<ModelRegistryResponse | null>(null);

  useEffect(() => {
    const id = setInterval(() => {
      const now = new Date();
      setClockText(now.toLocaleTimeString('en-IN', { hour12: true }));
      setDateText(now.toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }));
    }, 1000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (!connected) return;
    void jarvisClient.modelRegistry().then((r) => {
      if (r.ok && r.data) setRegistry(r.data);
    });
  }, [connected]);

  const cpuPct = telemetryRaw?.cpu?.cpu_percent;
  const ramPct = telemetryRaw?.ram?.ram_percent;
  const ramAvail = telemetryRaw?.ram?.available_gb;
  const diskDrives = Array.isArray((telemetryRaw?.disk as unknown as { drives?: Array<{ mount?: string; free_gb?: number }> } | undefined)?.drives)
    ? ((telemetryRaw?.disk as unknown as { drives: Array<{ mount?: string; free_gb?: number }> }).drives)
    : [];
  const diskSummary = diskDrives.length > 0
    ? diskDrives.map((d) => `${d.mount || '?'} ${d.free_gb ?? '?'} GB`).join(' • ')
    : (telemetryRaw?.disk?.free_gb !== undefined ? `${telemetryRaw.disk.free_gb} GB` : '—');
  const battPct = telemetryRaw?.battery?.percent;

  const runningCount = tasks.filter((t) => t.state === 'running').length;
  const pendingCount = tasks.filter((t) => ['received', 'validating', 'planning', 'ready', 'awaiting_approval', 'waiting_for_device'].includes(t.state)).length;
  const completedCount = tasks.filter((t) => t.state === 'completed').length;

  const primaryLive = providers.find(
    (p) =>
      p.source_kind === 'live_cloud' &&
      p.enabled !== false &&
      p.configured &&
      p.model_configured &&
      p.model_eligibility === 'verified_free',
  );

  const selectedModel = manualModel.trim() || registry?.configured_default_model || primaryLive?.model || 'none';
  const routingModeLabel = manualModel.trim() ? 'MANUAL' : 'AUTO';

  return (
    <>
      <div className="panel-header">
        <span className="panel-title">HUD &amp; Model Intelligence</span>
        <button type="button" className="btn btn-xs" onClick={() => void onRefresh()}>
          Refresh
        </button>
      </div>

      <div className="panel-scroll" data-testid="hud-overview-panel">
        <div className="card" data-testid="model-intelligence-card">
          <div className="card-row">
            <strong>Model Intelligence</strong>
            <div className="toolbar-group">
              <span className={`pill mono ${privacyMode === 'cloud_chat' ? 'pill-ok' : 'pill-warn'}`}>
                {privacyMode.toUpperCase()}
              </span>
              <span className="pill mono">{routingModeLabel}</span>
            </div>
          </div>

          <div className="card-row muted mono">
            <span>Provider</span>
            <span>{primaryLive ? primaryLive.provider_id : 'unconfigured'}</span>
          </div>
          <div className="card-row muted mono">
            <span>Selected Model</span>
            <span>{selectedModel}</span>
          </div>
          <div className="card-row muted mono">
            <span>Last OK / Latency</span>
            <span>
              {registry?.last_success_at ? registry.last_success_at.slice(11, 19) : 'Never'} • {registry?.last_latency_ms ?? '—'} ms
            </span>
          </div>
          <div className="card-row muted mono">
            <span>Cooldown / Paid Fallback</span>
            <span>{registry?.cooldown_active ? 'ACTIVE' : 'OFF'} • DISABLED</span>
          </div>

          <div className="card-row">
            <span className="muted" style={{ fontSize: 11 }}>Routing Override</span>
            <select
              aria-label="Model routing selection"
              data-testid="hud-model-select"
              className="select-sm"
              style={{ maxWidth: 230, fontSize: 11 }}
              value={manualModel}
              onChange={(e) => onChangeManualModel(e.target.value)}
            >
              <option value="">Auto (Default: {registry?.configured_default_model || 'liquid/lfm-3-1.7b:free'})</option>
              {(registry?.models || []).map((m) => (
                <option key={m.model_id} value={m.model_id}>
                  {m.model_id} ({m.lifecycle_stage}{m.score_100 ? ` • ${m.score_100}/100` : ''})
                </option>
              ))}
            </select>
          </div>

          <div className="card-row">
            <span className="muted" style={{ fontSize: 11 }}>
              Eligible zero-cost models: {registry?.models?.length ?? 0}
            </span>
            <button type="button" className="btn btn-xs" onClick={onOpenConfig}>
              Vault Config
            </button>
          </div>
        </div>

        <div className="card">
          <div className="card-row">
            <strong>Local Time &amp; Weather</strong>
            <span className="pill mono">{dateText}</span>
          </div>
          <div style={{ fontSize: 20, fontWeight: 800, color: 'var(--accent)', letterSpacing: '0.06em' }} data-testid="hud-clock">
            {clockText}
          </div>
          <div className="card-row muted">
            <span>Weather</span>
            <span className="pill mono pill-warn">UNCONFIGURED</span>
          </div>
        </div>

        <div className="card" data-testid="hud-telemetry-card">
          <div className="card-row">
            <strong>System Telemetry</strong>
            <span className={`pill mono ${connected ? 'pill-ok' : 'pill-err'}`}>
              {connected ? 'LIVE' : 'OFFLINE'}
            </span>
          </div>
          <div className="card-row muted mono">
            <span>CPU / RAM</span>
            <span>
              {cpuPct !== undefined ? `${cpuPct}%` : '—'} • {ramPct !== undefined ? `${ramPct}%` : '—'}
              {ramAvail !== undefined ? ` (${ramAvail} GB free)` : ''}
            </span>
          </div>
          <div className="card-row muted mono">
            <span>Disk Free</span>
            <span>{diskSummary}</span>
          </div>
          {battPct !== undefined && (
            <div className="card-row muted mono">
              <span>Battery</span>
              <span>{battPct}%</span>
            </div>
          )}
        </div>

        <div className="card" data-testid="hud-devices-card">
          <strong>Device Mesh ({devices.length})</strong>
          {devices.length === 0 ? (
            <span className="muted">No devices registered.</span>
          ) : (
            devices.map((d) => (
              <div key={d.device_id} className="card-row muted">
                <span>
                  {d.display_name} ({d.device_class})
                </span>
                <span className={`pill mono ${d.connection_state === 'online' ? 'pill-ok' : 'pill-err'}`}>
                  {d.connection_state.toUpperCase()}
                </span>
              </div>
            ))
          )}
        </div>

        <div className="card" data-testid="hud-scheduler-card">
          <div className="card-row">
            <strong>Background Tasks &amp; Scheduler</strong>
            <button type="button" className="btn btn-xs btn-danger" onClick={() => void onEmergencyStop()}>
              STOP ALL
            </button>
          </div>
          <div className="muted mono">
            Tasks: {runningCount} running • {pendingCount} queued • {completedCount} completed • Scheduler: {schedulerInfo ? (schedulerInfo.running ? 'RUNNING' : 'IDLE/OFF') : 'UNKNOWN'}
          </div>
          <div className="muted mono">
            Voice: {meta.privacy.voiceCloning} • Camera: {meta.privacy.privateCamera} • Screen Vision: OFF
          </div>
        </div>
      </div>
    </>
  );
};
