import React, { useEffect, useState } from 'react';
import { jarvisClient } from '../../services/jarvisClient';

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
  onStateHint?: (state: 'executing' | 'verifying' | 'success' | 'blocked' | 'failed' | 'cancelled' | 'idle', caption: string) => void;
}

export const ComputerControlPanel: React.FC<ComputerControlPanelProps> = ({ connected, onStateHint }) => {
  const [windows, setWindows] = useState<SafeWindowRow[]>([]);
  const [selectedHwnd, setSelectedHwnd] = useState<number>(0);
  const [controls, setControls] = useState<ControlRow[]>([]);
  const [capture, setCapture] = useState<CapturePreview | null>(null);
  const [workflowOut, setWorkflowOut] = useState<Record<string, unknown> | null>(null);
  const [statusMeta, setStatusMeta] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const loadStatusAndWindows = async () => {
    if (!connected) return;
    const [st, ws] = await Promise.all([jarvisClient.computerStatus(), jarvisClient.computerWindows()]);
    if (st.ok && st.data) setStatusMeta(st.data);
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
    setNotice(null);
    onStateHint?.('executing', `Window ${act} executing...`);
    const r = await jarvisClient.computerWindowAction(selectedHwnd, act);
    setBusy(false);
    if (!r.ok || !r.data?.ok) {
      setNotice(r.data?.message || r.data?.error_code || r.message || 'Window action failed.');
      onStateHint?.(r.data?.error_code === 'PROTECTED_TARGET_BLOCKED' ? 'blocked' : 'failed', 'Window action blocked/failed.');
      return;
    }
    setNotice(`Window action '${act}' executed.`);
    onStateHint?.('success', `Window '${act}' verified.`);
  };

  const inspectControls = async () => {
    if (!selectedHwnd || selectedWin?.protected) return;
    setBusy(true);
    setNotice(null);
    onStateHint?.('verifying', 'Enumerating safe controls...');
    const r = await jarvisClient.computerWindowControls(selectedHwnd);
    setBusy(false);
    if (!r.ok || !r.data?.ok) {
      setControls([]);
      setNotice(r.data?.error_code || r.message || 'Control inspection failed.');
      onStateHint?.('blocked', 'Control inspection blocked.');
      return;
    }
    setControls(r.data.controls || []);
    setNotice(`Found ${r.data.count} safe control(s). Password fields redacted.`);
    onStateHint?.('idle', `Inspected ${r.data.count} controls.`);
  };

  const captureOneShot = async () => {
    if (!selectedHwnd || selectedWin?.protected) return;
    setBusy(true);
    setNotice(null);
    onStateHint?.('executing', 'One-shot local window capture...');
    const r = await jarvisClient.computerCaptureWindow(selectedHwnd);
    setBusy(false);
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

  const discardFrame = async () => {
    if (!capture) return;
    await jarvisClient.computerDiscardFrame(capture.frame_id);
    setCapture(null);
    setNotice('Temporary frame discarded from RAM.');
  };

  const runWf = async (name: string, label: string) => {
    setBusy(true);
    setNotice(null);
    onStateHint?.('executing', `Running ${label}...`);
    const r = await jarvisClient.computerRunWorkflow(name);
    setBusy(false);
    if (!r.ok || !r.data) {
      setNotice(r.message || r.errorCode || 'Workflow failed.');
      onStateHint?.('failed', `${label} failed.`);
      return;
    }
    setWorkflowOut(r.data);
    const st = String(r.data.state || 'unverified');
    if (st === 'completed') onStateHint?.('success', `${label} verified complete.`);
    else if (st === 'cancelled') onStateHint?.('cancelled', `${label} cancelled.`);
    else if (st === 'blocked') onStateHint?.('blocked', `${label} blocked.`);
    else onStateHint?.('failed', `${label}: ${st}.`);
  };

  const handleCancelAll = async () => {
    const r = await jarvisClient.computerCancelAll();
    setCapture(null);
    setNotice(`Cancel signal sent (${r.data?.signal_latency_ms ?? '?'} ms).`);
    onStateHint?.('cancelled', 'Computer-use actions cancelled.');
  };

  const ext = (statusMeta?.external || {}) as Record<string, unknown>;
  const openSkyStatus = String(ext.opensky_runtime_status || 'TEMPLATE_ONLY_MISSING_CHECKOUT');
  const wfEvidence = (workflowOut?.evidence || null) as Record<string, unknown> | null;
  const wfSteps = Array.isArray(workflowOut?.steps) ? (workflowOut.steps as Array<Record<string, unknown>>) : [];

  return (
    <>
      <div className="panel-header">
        <span className="panel-title">Computer Control &amp; Vision</span>
        <div className="toolbar-group">
          <button type="button" className="btn btn-xs" onClick={() => void loadStatusAndWindows()}>
            Refresh
          </button>
          <button type="button" className="btn btn-xs btn-danger" data-testid="cu-cancel-btn" onClick={() => void handleCancelAll()}>
            Cancel All
          </button>
        </div>
      </div>

      <div className="panel-scroll" data-testid="computer-control-panel">
        <div className="card">
          <strong>Safety &amp; Tier Locks</strong>
          <div className="toolbar-group" style={{ gap: 5 }}>
            <span className="pill mono pill-ok">Continuous Capture: OFF</span>
            <span className="pill mono pill-warn" data-testid="cu-vision-status">Cloud Vision: BLOCKED</span>
            <span className="pill mono">Camera: OFF</span>
            <span className="pill mono" data-testid="cu-opensky-status">OpenSky: {openSkyStatus === 'TEMPLATE_ONLY_MISSING_CHECKOUT' ? 'TEMPLATE_ONLY' : openSkyStatus}</span>
          </div>
          {notice && (
            <div className="muted mono" data-testid="cu-notice" style={{ color: 'var(--accent)' }}>
              {notice}
            </div>
          )}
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
            <button type="button" className="btn btn-xs btn-active" disabled={busy || !selectedHwnd || Boolean(selectedWin?.protected)} onClick={() => void inspectControls()}>Controls</button>
          </div>
          {controls.length > 0 && (
            <div className="msg-diag mono" data-testid="cu-controls-list">
              {controls.slice(0, 12).map((c) => (
                <div key={c.hwnd}>[{c.role}] {c.name || c.class_name} (enabled={String(c.enabled)})</div>
              ))}
            </div>
          )}
        </div>

        <div className="card" data-testid="screen-vision-card">
          <div className="card-row">
            <strong>Screen Vision (One-Shot Local)</strong>
            <span className="pill mono">NO AUTO UPLOAD</span>
          </div>
          <div className="toolbar-group" style={{ gap: 5 }}>
            <button type="button" className="btn btn-xs btn-active" data-testid="cu-capture-btn" disabled={busy || !selectedHwnd || Boolean(selectedWin?.protected)} onClick={() => void captureOneShot()}>
              Capture 1-Shot Preview
            </button>
            {capture && (
              <button type="button" className="btn btn-xs btn-danger" data-testid="cu-discard-btn" onClick={() => void discardFrame()}>
                Discard Frame
              </button>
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
          <strong>Verified Multi-Step Workflows (A–E)</strong>
          <div className="toolbar-group" style={{ gap: 5 }}>
            <button type="button" className="btn btn-xs" data-testid="wf-a-btn" disabled={busy} onClick={() => void runWf('workflow_a', 'Workflow A (QA Editor)')}>WF-A Editor</button>
            <button type="button" className="btn btn-xs" data-testid="wf-b-btn" disabled={busy} onClick={() => void runWf('workflow_b', 'Workflow B (Calc 458×24)')}>WF-B Calc</button>
            <button type="button" className="btn btn-xs" data-testid="wf-c-btn" disabled={busy} onClick={() => void runWf('workflow_c', 'Workflow C (Browser QA)')}>WF-C Browser</button>
            <button type="button" className="btn btn-xs" data-testid="wf-d-btn" disabled={busy} onClick={() => void runWf('workflow_d', 'Workflow D (Screen Vision)')}>WF-D Vision</button>
            <button type="button" className="btn btn-xs" data-testid="wf-e-btn" disabled={busy} onClick={() => void runWf('workflow_e', 'Workflow E (Offline PC)')}>WF-E Offline PC</button>
          </div>
          {workflowOut && (
            <div className="msg-diag mono" data-testid="cu-workflow-result">
              <div><strong>{String(workflowOut.workflow_id)}</strong> → state: <strong>{String(workflowOut.state).toUpperCase()}</strong> ({String(workflowOut.total_ms)} ms, verify: {String(workflowOut.verification_ms)} ms)</div>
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
        </div>
      </div>
    </>
  );
};
