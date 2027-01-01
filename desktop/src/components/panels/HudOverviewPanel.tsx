import React, { useEffect, useState } from 'react';
import { jarvisClient } from '../../services/jarvisClient';
import type {
  DesktopMeta,
  DeviceItem,
  FreeModelsResponse,
  ProviderCapItem,
  TaskItem,
} from '../../types';

interface HudOverviewPanelProps {
  meta: DesktopMeta;
  connected: boolean;
  telemetryRaw: Record<string, Record<string, number>> | null;
  devices: DeviceItem[];
  tasks: TaskItem[];
  providers: ProviderCapItem[];
  schedulerInfo: Record<string, unknown> | null;
  onRefresh: () => Promise<void>;
  onOpenConfig: () => void;
  onEmergencyStop: () => Promise<void>;
}

/**
 * Restored J.A.R.V.I.S 08 HUD Overview Panel (v0.8.0).
 *
 * Truthful single-column cards:
 * - Local IST time live; Weather explicitly UNCONFIGURED (never fabricated!).
 * - Real CPU/RAM/Disk/Battery telemetry from `/api/system/status`.
 * - Real Device Mesh, Scheduler Worker, and Task progress counts.
 * - Private Camera OFF, Screen Vision continuous capture OFF (consent-locked).
 * - Voice ON HOLD / micActive=false (no fake listening).
 * - Zero-cost Free-Model Router discovery via `/api/providers/free-models`.
 */
export const HudOverviewPanel: React.FC<HudOverviewPanelProps> = ({
  meta,
  connected,
  telemetryRaw,
  devices,
  tasks,
  providers,
  schedulerInfo,
  onRefresh,
  onOpenConfig,
  onEmergencyStop,
}) => {
  const [clockText, setClockText] = useState(() => new Date().toLocaleTimeString('en-IN', { hour12: true }));
  const [dateText, setDateText] = useState(() =>
    new Date().toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }),
  );
  const [freeModels, setFreeModels] = useState<FreeModelsResponse | null>(null);
  const [loadingFree, setLoadingFree] = useState(false);

  useEffect(() => {
    const id = setInterval(() => {
      const now = new Date();
      setClockText(now.toLocaleTimeString('en-IN', { hour12: true }));
      setDateText(now.toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }));
    }, 1000);
    return () => clearInterval(id);
  }, []);

  const loadFreeModels = async () => {
    setLoadingFree(true);
    try {
      const r = await jarvisClient.freeModels('openrouter_cloud');
      if (r.ok && r.data) setFreeModels(r.data);
    } finally {
      setLoadingFree(false);
    }
  };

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

  return (
    <>
      <div className="panel-header">
        <span className="panel-title">HUD Overview</span>
        <button type="button" className="btn" onClick={() => void onRefresh()}>
          Refresh
        </button>
      </div>

      <div className="panel-scroll" data-testid="hud-overview-panel">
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
          <span className="muted" style={{ fontSize: 11 }}>
            Live weather API configured nahi hai — koi fake forecast nahi dikhaya jayega.
          </span>
        </div>

        <div className="card" data-testid="hud-telemetry-card">
          <div className="card-row">
            <strong>System Telemetry</strong>
            <span className={`pill mono ${connected ? 'pill-ok' : 'pill-err'}`}>
              {connected ? 'LIVE' : 'OFFLINE'}
            </span>
          </div>
          <div className="card-row muted mono">
            <span>CPU Usage</span>
            <span>{cpuPct !== undefined ? `${cpuPct}%` : '—'}</span>
          </div>
          <div className="card-row muted mono">
            <span>RAM Usage</span>
            <span>
              {ramPct !== undefined ? `${ramPct}%` : '—'}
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

        <div className="card" data-testid="hud-provider-card">
          <div className="card-row">
            <strong>Active AI Provider</strong>
            <button type="button" className="btn btn-xs" onClick={onOpenConfig}>
              Configure
            </button>
          </div>
          {primaryLive ? (
            <>
              <div className="mono" style={{ fontSize: 12, color: 'var(--ok)' }}>
                {primaryLive.display_name || primaryLive.provider_id} • {primaryLive.model}
              </div>
              <div className="muted mono">
                Eligibility: {primaryLive.model_eligibility} • Key: {primaryLive.key_source} • Paid fallback: OFF
              </div>
            </>
          ) : (
            <div className="muted" style={{ color: 'var(--warn)' }}>
              No verified free-tier live provider active.
            </div>
          )}
          <div className="toolbar-group">
            <button
              type="button"
              className="btn btn-xs"
              data-testid="load-free-models-btn"
              disabled={loadingFree || !connected}
              onClick={() => void loadFreeModels()}
            >
              {loadingFree ? 'Loading...' : 'Discover Free Models'}
            </button>
          </div>
          {freeModels && freeModels.ok && (
            <div className="card" style={{ marginTop: 4 }} data-testid="free-models-summary">
              <div className="muted mono">
                Zero-cost eligible: {freeModels.eligible_count ?? freeModels.models.length} • Default: {freeModels.configured_default}
              </div>
              {freeModels.models.slice(0, 6).map((m) => (
                <div key={m.model_id} className="card-row muted mono" style={{ fontSize: 10 }}>
                  <span>{m.model_id}</span>
                  <span className={`pill mono ${m.verified_status === 'live_verified' ? 'pill-ok' : m.verified_status === 'rate_limited' ? 'pill-err' : 'pill-warn'}`}>
                    {m.verified_status === 'live_verified'
                      ? 'LIVE OK'
                      : m.verified_status === 'empty_on_low_budget'
                        ? 'LOW BUDGET EMPTY'
                        : m.verified_status === 'rate_limited'
                          ? '429 LIMIT'
                          : 'META ONLY'}
                  </span>
                </div>
              ))}
            </div>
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
            Tasks: {runningCount} running • {pendingCount} queued • {completedCount} completed
          </div>
          <div className="muted mono">
            Scheduler Worker: {schedulerInfo ? String(schedulerInfo.running ? 'RUNNING' : 'IDLE/OFF') : 'UNKNOWN'}
          </div>
        </div>

        <div className="card" data-testid="hud-vision-voice-card">
          <strong>Voice &amp; Screen Vision Controls</strong>
          <div className="card-row muted">
            <span>Voice (STT / TTS / Cloning)</span>
            <span className="pill mono pill-warn">{meta.privacy.voiceCloning}</span>
          </div>
          <div className="card-row muted">
            <span>Private Camera</span>
            <span className="pill mono pill-err">{meta.privacy.privateCamera} (LOCKED)</span>
          </div>
          <div className="card-row muted">
            <span>Continuous Screen Capture</span>
            <span className="pill mono pill-err">OFF</span>
          </div>
          <label className="card-row muted" style={{ opacity: 0.7 }}>
            <span>Single-Frame Screen Vision (Explicit Consent)</span>
            <input type="checkbox" checked={false} disabled readOnly aria-label="Single-frame screen vision disabled" />
          </label>
          <span className="muted" style={{ fontSize: 11 }}>
            Privacy policy: camera aur silent screen capture band hain; vision sirf explicit consent handler wire hone par enable hoga.
          </span>
        </div>
      </div>
    </>
  );
};
