import React, { useEffect, useState } from 'react';
import { jarvisClient } from '../../services/jarvisClient';
import type { TargetDevice } from '../../types';

interface SafeWindowRow {
  hwnd: number;
  pid: number;
  process_name: string;
  title: string;
  class_name: string;
  width: number;
  height: number;
  protected: boolean;
  protection_reason?: string;
  is_minimized: boolean;
}

interface ControlRow {
  hwnd: number;
  role: string;
  name: string;
  class_name: string;
  enabled: boolean;
}

interface AppMatrixRow {
  id: string;
  name: string;
  tier: string;
  classification: string;
  approval: string;
  notes: string;
}

interface CapturePreview {
  frame_id: string;
  title: string;
  width: number;
  height: number;
  sha256: string;
  timestamp: string;
  preview_base64: string;
  cloud_vision_status: string;
}

interface ComputerControlPanelProps {
  connected: boolean;
  targetDevice?: TargetDevice;
  onStateHint?: (state: 'executing' | 'verifying' | 'success' | 'blocked' | 'failed' | 'cancelled' | 'idle', caption: string) => void;
}

export const ComputerControlPanel: React.FC<ComputerControlPanelProps> = ({ connected, targetDevice = 'AUTO', onStateHint }) => {
  const [windows, setWindows] = useState<SafeWindowRow[]>([]);
  const [selectedHwnd, setSelectedHwnd] = useState<number>(0);
  const [controls, setControls] = useState<ControlRow[]>([]);
  const [a11ySummary, setA11ySummary] = useState<string | null>(null);
  const [capture, setCapture] = useState<CapturePreview | null>(null);
  const [workflowOut, setWorkflowOut] = useState<Record<string, unknown> | null>(null);
  const [lastWfKey, setLastWfKey] = useState<{ name: string; label: string } | null>(null);
  const [statusMeta, setStatusMeta] = useState<Record<string, unknown> | null>(null);
  const [paused, setPaused] = useState(false);
  const [busy, setBusy] = useState(false);
  const [currentStep, setCurrentStep] = useState<string>('Idle');
  const [notice, setNotice] = useState<string | null>(null);

  const loadStatusAndWindows = async () => {
    if (!connected) return;
    const [st, ws] = await Promise.all([jarvisClient.computerStatus(), jarvisClient.computerWindows()]);
    if (st.ok && st.data) {
      setStatusMeta(st.data);
      const cancelObj = (st.data.cancellation || {}) as Record<string, unknown>;
      setPaused(Boolean(cancelObj.paused));
    }
    if (ws.ok && ws.data) {
      const list = ws.data.windows || [];
      setWindows(list);
      if (!selectedHwnd) {
        const firstSafe = list.find((w) => !w.protected);
        if (firstSafe) setSelectedHwnd(firstSafe.hwnd);
      }
    }
  };

  useEffect(() => {
    void loadStatusAndWindows();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [connected]);

  const selectedWin = windows.find((w) => w.hwnd === selectedHwnd) || null;

  const runWindowAction = async (act: 'focus' | 'minimize' | 'maximize' | 'restore') => {
    if (!selectedHwnd || selectedWin?.protected) return;
    setBusy(true);
    setCurrentStep(`Window: ${act}`);
    setNotice(null);
    onStateHint?.('executing', `Window ${act} executing...`);
    const r = await jarvisClient.computerWindowAction(selectedHwnd, act);
    setBusy(false);
    setCurrentStep('Idle');
    if (!r.ok || !r.data?.ok) {
      setNotice(r.data?.message || r.data?.error_code || r.message || 'Window action failed.');
      onStateHint?.(r.data?.error_code === 'PROTECTED_TARGET_BLOCKED' ? 'blocked' : 'failed', 'Window action blocked/failed.');
      return;
    }
    setNotice(`Window action '${act}' verified.`);
    onStateHint?.('success', `Window '${act}' verified.`);
  };

  const inspectControlsAndA11y = async () => {
    if (!selectedHwnd || selectedWin?.protected) return;
    setBusy(true);
    setCurrentStep('Inspecting safe controls & a11y');
    setNotice(null);
    onStateHint?.('verifying', 'Enumerating safe controls...');
    const [r, a11y] = await Promise.all([
      jarvisClient.computerWindowControls(selectedHwnd),
      jarvisClient.computerWindowA11y(selectedHwnd),
    ]);
    setBusy(false);
    setCurrentStep('Idle');
    if (!r.ok || !r.data?.ok) {
      setControls([]);
      setA11ySummary(null);
      setNotice(r.data?.error_code || r.message || 'Control inspection blocked.');
      onStateHint?.('blocked', 'Control inspection blocked.');
      return;
    }
    setControls(r.data.controls || []);
    setA11ySummary(a11y.ok && a11y.data?.ok ? `${a11y.data.summary || ''} (source: a11y metadata — NOT visual understanding)` : null);
    setNotice(`Found ${r.data.count} safe control(s). Password fields redacted.`);
    onStateHint?.('idle', `Inspected ${r.data.count} controls.`);
  };

  const captureOneShot = async () => {
    if (!selectedHwnd || selectedWin?.protected) return;
    setBusy(true);
    setCurrentStep('One-shot window capture');
    setNotice(null);
    onStateHint?.('executing', 'One-shot local window capture...');
    const r = await jarvisClient.computerCaptureWindow(selectedHwnd);
    setBusy(false);
    setCurrentStep('Idle');
    if (!r.ok || !r.data?.ok || !r.data.preview_base64 || !r.data.frame_id) {
      setNotice(r.data?.message || r.data?.error_code || r.message || 'Capture blocked or failed.');
      onStateHint?.(r.data?.error_code === 'PROTECTED_TARGET_BLOCKED' ? 'blocked' : 'failed', 'Capture blocked.');
      return;
    }
    setCapture({
      frame_id: r.data.frame_id,
      title: r.data.title || '',
      width: r.data.width || 0,
      height: r.data.height || 0,
      sha256: r.data.sha256 || '',
      timestamp: r.data.timestamp || '',
      preview_base64: r.data.preview_base64,
      cloud_vision_status: r.data.cloud_vision_status || 'BLOCKED',
    });
    setNotice('One-shot frame captured locally (Cloud Vision upload OFF / BLOCKED).');
    onStateHint?.('idle', 'One-shot capture ready locally.');
  };

  const cropPreviewCenter = async () => {
    if (!capture) return;
    const cw = Math.max(40, Math.round(capture.width * 0.5));
    const ch = Math.max(40, Math.round(capture.height * 0.5));
    const cx = Math.max(0, Math.round((capture.width - cw) / 2));
    const cy = Math.max(0, Math.round((capture.height - ch) / 2));
    const r = await jarvisClient.computerCropFrame(capture.frame_id, cx, cy, cw, ch);
    if (!r.ok || !r.data?.ok || !r.data.frame_id || !r.data.preview_base64) {
      setNotice(r.data?.error_code || r.message || 'Crop failed.');
      return;
    }
    setCapture({
      ...capture,
      frame_id: r.data.frame_id,
      width: r.data.width || cw,
      height: r.data.height || ch,
      sha256: r.data.sha256 || '',
      preview_base64: r.data.preview_base64,
    });
    setNotice(`Cropped center (${r.data.width}×${r.data.height}) in RAM only.`);
  };

  const discardFrame = async () => {
    if (!capture) return;
    await jarvisClient.computerDiscardFrame(capture.frame_id);
    setCapture(null);
    setNotice('Temporary frame discarded from RAM.');
  };

  const runWf = async (name: string, label: string) => {
    setBusy(true);
    setLastWfKey({ name, label });
    setCurrentStep(`Running: ${label}`);
    setNotice(null);
    onStateHint?.('executing', `Running ${label}...`);
    const r = await jarvisClient.computerRunWorkflow(name);
    setBusy(false);
    setCurrentStep('Idle');
    if (!r.ok || !r.data) {
      setNotice(r.message || r.errorCode || 'Workflow failed.');
      onStateHint?.('failed', `${label} failed.`);
      return;
    }
    setWorkflowOut(r.data);
    void loadStatusAndWindows();
    const st = String(r.data.state || 'unverified');
    if (st === 'completed') onStateHint?.('success', `${label} verified complete.`);
    else if (st === 'cancelled') onStateHint?.('cancelled', `${label} cancelled.`);
    else if (st === 'blocked') onStateHint?.('blocked', `${label} blocked safely.`);
    else onStateHint?.('failed', `${label}: ${st}.`);
  };

  const togglePause = async () => {
    const r = paused ? await jarvisClient.computerResume() : await jarvisClient.computerPause();
    if (r.ok && r.data) {
      setPaused(Boolean(r.data.paused));
      setNotice(r.data.paused ? 'Workflow gate PAUSED.' : 'Workflow gate RESUMED.');
    }
  };

  const handleCancelAll = async () => {
    const r = await jarvisClient.computerCancelAll();
    setCapture(null);
    setPaused(false);
    setCurrentStep('Cancelled');
    setNotice(`Cancel signal sent (${r.data?.signal_latency_ms ?? '?'} ms).`);
    onStateHint?.('cancelled', 'Computer-use actions cancelled.');
  };

  const ext = (statusMeta?.external || {}) as Record<string, unknown>;
  const openSkyStatus = String(ext.opensky_runtime_status || 'TEMPLATE_ONLY_MISSING_CHECKOUT');
  const appMatrix = (Array.isArray(statusMeta?.application_matrix) ? statusMeta.application_matrix : []) as AppMatrixRow[];
  const lastReport = (statusMeta?.last_report || null) as Record<string, unknown> | null;
  const wfEvidence = (workflowOut?.evidence || null) as Record<string, unknown> | null;
  const wfSteps = Array.isArray(workflowOut?.steps) ? (workflowOut.steps as Array<Record<string, unknown>>) : [];

  return (
    <>
      <div className="panel-header">
        <span className="panel-title">Computer Control v1.0.0-rc4</span>
        <div className="toolbar-group">
          <button type="button" className="btn btn-xs" onClick={() => void loadStatusAndWindows()}>Refresh</button>
          <button type="button" className="btn btn-xs" data-testid="cu-pause-btn" onClick={() => void togglePause()}>
            {paused ? 'Resume' : 'Pause'}
          </button>
          <button type="button" className="btn btn-xs btn-danger" data-testid="cu-cancel-btn" onClick={() => void handleCancelAll()}>
            Stop
          </button>
        </div>
      </div>

      <div className="panel-scroll" data-testid="computer-control-panel">
        <div className="card">
          <div className="card-row">
            <strong>Safety Locks &amp; Target</strong>
            <span className="pill mono" data-testid="cu-target-badge">Device: {targetDevice}</span>
          </div>
          <div className="toolbar-group" style={{ gap: 5 }}>
            <span className="pill mono pill-ok">Continuous Capture: OFF</span>
            <span className="pill mono pill-warn" data-testid="cu-vision-status">Cloud Vision: BLOCKED</span>
            <span className="pill mono">Camera: OFF</span>
            <span className="pill mono" data-testid="cu-opensky-status">OpenSky: {openSkyStatus === 'TEMPLATE_ONLY_MISSING_CHECKOUT' ? 'TEMPLATE_ONLY' : openSkyStatus}</span>
          </div>
          <div className="muted mono" style={{ fontSize: 10 }}>
            Step: {currentStep} • Approval: Policy L1–L3 • {paused ? 'PAUSED' : 'ACTIVE'}
          </div>
          {notice && (
            <div className="muted mono" data-testid="cu-notice" style={{ color: 'var(--accent)' }}>
              {notice}
            </div>
          )}
        </div>

        <div className="card" data-testid="cu-app-matrix">
          <strong>Supported Application Matrix (Real vs QA)</strong>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 10 }}>
            {appMatrix.slice(0, 10).map((row) => (
              <div key={row.id} style={{ display: 'flex', justifyContent: 'space-between', gap: 6, borderBottom: '1px solid var(--border)', paddingBottom: 3 }}>
                <span><strong>{row.name}</strong> <span className="muted">({row.tier})</span></span>
                <span className={`pill mono ${row.classification === 'REAL_APP' || row.classification === 'REAL_PUBLIC_READONLY' ? 'pill-ok' : (row.classification === 'BOUNDARY_ONLY' ? 'pill-warn' : '')}`}>
                  {row.classification}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <strong>Approved Target Window</strong>
          <select
            aria-label="Select approved window"
            data-testid="cu-window-select"
            className="select-sm"
            value={selectedHwnd}
            onChange={(e) => {
              setSelectedHwnd(Number(e.target.value));
              setControls([]);
              setA11ySummary(null);
            }}
          >
            <option value={0}>-- Select window --</option>
            {windows.map((w) => (
              <option key={w.hwnd} value={w.hwnd} disabled={w.protected}>
                {w.protected ? '[LOCKED] ' : ''}{w.title} ({w.process_name})
              </option>
            ))}
          </select>
          <div className="toolbar-group" style={{ gap: 5 }}>
            <button type="button" className="btn btn-xs" disabled={busy || !selectedHwnd || Boolean(selectedWin?.protected)} onClick={() => void runWindowAction('focus')}>Focus</button>
            <button type="button" className="btn btn-xs" disabled={busy || !selectedHwnd || Boolean(selectedWin?.protected)} onClick={() => void runWindowAction('minimize')}>Min</button>
            <button type="button" className="btn btn-xs" disabled={busy || !selectedHwnd || Boolean(selectedWin?.protected)} onClick={() => void runWindowAction('maximize')}>Max</button>
            <button type="button" className="btn btn-xs" disabled={busy || !selectedHwnd || Boolean(selectedWin?.protected)} onClick={() => void runWindowAction('restore')}>Restore</button>
            <button type="button" className="btn btn-xs btn-active" disabled={busy || !selectedHwnd || Boolean(selectedWin?.protected)} onClick={() => void inspectControlsAndA11y()}>Controls + A11y</button>
          </div>
          {a11ySummary && (
            <div className="muted mono" style={{ fontSize: 10 }}>{a11ySummary}</div>
          )}
          {controls.length > 0 && (
            <div className="msg-diag mono" data-testid="cu-controls-list">
              {controls.slice(0, 10).map((c) => (
                <div key={c.hwnd}>[{c.role}] {c.name || c.class_name} (enabled={String(c.enabled)})</div>
              ))}
            </div>
          )}
        </div>

        <div className="card" data-testid="screen-vision-card">
          <div className="card-row">
            <strong>Screen Vision (1-Shot Local)</strong>
            <span className="pill mono">NO AUTO UPLOAD</span>
          </div>
          <div className="toolbar-group" style={{ gap: 5 }}>
            <button type="button" className="btn btn-xs btn-active" data-testid="cu-capture-btn" disabled={busy || !selectedHwnd || Boolean(selectedWin?.protected)} onClick={() => void captureOneShot()}>
              Capture 1-Shot
            </button>
            {capture && (
              <>
                <button type="button" className="btn btn-xs" data-testid="cu-crop-btn" onClick={() => void cropPreviewCenter()}>Crop 50%</button>
                <button type="button" className="btn btn-xs btn-danger" data-testid="cu-discard-btn" onClick={() => void discardFrame()}>Discard</button>
              </>
            )}
          </div>
          {capture && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
              <img
                src={`data:image/png;base64,${capture.preview_base64}`}
                alt={`One-shot capture of ${capture.title}`}
                style={{ width: '100%', borderRadius: 6, border: '1px solid var(--border)' }}
              />
              <div className="muted mono" style={{ fontSize: 10 }}>
                {capture.width}×{capture.height} • {capture.timestamp} • sha256: {capture.sha256.slice(0, 12)} • Cloud: {capture.cloud_vision_status}
              </div>
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-row">
            <strong>Real App Workflows (v1.0.0-rc4)</strong>
            {lastWfKey && (
              <button type="button" className="btn btn-xs" disabled={busy} onClick={() => void runWf(lastWfKey.name, lastWfKey.label)}>
                Retry Last
              </button>
            )}
          </div>
          <div className="toolbar-group" style={{ gap: 5 }}>
            <button type="button" className="btn btn-xs btn-active" data-testid="wf-real-notepad-btn" disabled={busy} onClick={() => void runWf('real_notepad', 'Real Notepad')}>Real Notepad</button>
            <button type="button" className="btn btn-xs btn-active" data-testid="wf-real-calc-btn" disabled={busy} onClick={() => void runWf('real_calculator', 'Real Calc GUI')}>Real Calc GUI</button>
            <button type="button" className="btn btn-xs btn-active" data-testid="wf-docs-btn" disabled={busy} onClick={() => void runWf('public_docs_browser', 'Python Docs')}>Docs Browser</button>
          </div>
          <strong style={{ marginTop: 4 }}>Controlled QA Fixtures</strong>
          <div className="toolbar-group" style={{ gap: 5 }}>
            <button type="button" className="btn btn-xs" data-testid="wf-a-btn" disabled={busy} onClick={() => void runWf('workflow_a', 'QA Editor')}>QA Editor</button>
            <button type="button" className="btn btn-xs" data-testid="wf-b-btn" disabled={busy} onClick={() => void runWf('workflow_b', 'QA Math')}>QA Math</button>
            <button type="button" className="btn btn-xs" data-testid="wf-c-btn" disabled={busy} onClick={() => void runWf('workflow_c', 'QA Site')}>QA Site</button>
            <button type="button" className="btn btn-xs" data-testid="wf-d-btn" disabled={busy} onClick={() => void runWf('workflow_d_v2', 'Vision v2')}>Vision v2</button>
            <button type="button" className="btn btn-xs" data-testid="wf-cancel-proof-btn" disabled={busy} onClick={() => void runWf('cancel_proof', 'Cancel Proof')}>Cancel Proof</button>
            <button type="button" className="btn btn-xs" data-testid="wf-e-btn" disabled={busy} onClick={() => void runWf('workflow_e', 'Offline PC')}>Offline PC</button>
          </div>
          {workflowOut && (
            <div className="msg-diag mono" data-testid="cu-workflow-result">
              <div><strong>{String(workflowOut.workflow_id)}</strong> → state: <strong>{String(workflowOut.state).toUpperCase()}</strong> ({String(workflowOut.total_ms)} ms, verify: {String(workflowOut.verification_ms)} ms)</div>
              {Boolean(workflowOut.error_code) && (
                <div style={{ color: 'var(--warn)' }}>reason: {String(workflowOut.error_code)} — {String(workflowOut.message || '')}</div>
              )}
              {wfSteps.map((s, i) => (
                <div key={i}>• {String(s.step_name)}: {String(s.state)} — {String(s.summary)}</div>
              ))}
              {wfEvidence && (
                <div style={{ marginTop: 4, color: wfEvidence.passed ? 'var(--ok)' : 'var(--warn)' }}>
                  evidence[{String(wfEvidence.evidence_type)}]: passed={String(wfEvidence.passed)} • {String(wfEvidence.summary)}
                </div>
              )}
            </div>
          )}
          {lastReport && !workflowOut && (
            <div className="muted mono" style={{ fontSize: 10 }}>
              Last Verified: {String(lastReport.workflow_id)} ({String(lastReport.state)}, passed={String(lastReport.passed)})
            </div>
          )}
        </div>
      </div>
    </>
  );
};
