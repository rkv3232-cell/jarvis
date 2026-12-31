import React, { useMemo, useState } from 'react';
import type { TargetDevice, TaskEvent, TaskItem } from '../../types';
import { jarvisClient } from '../../services/jarvisClient';

interface TasksPanelProps {
  tasks: TaskItem[];
  target: TargetDevice;
  onRefresh: () => Promise<void>;
  onRunQuickCommand: (text: string, label: string) => Promise<void>;
}

const STATE_BADGE: Record<string, string> = {
  completed: 'pill-ok',
  running: 'pill-warn',
  verifying: 'pill-warn',
  ready: 'pill-warn',
  awaiting_approval: 'pill-warn',
  waiting_for_device: 'pill-warn',
  failed: 'pill-err',
  blocked: 'pill-err',
  cancelled: 'pill-err',
  expired: 'pill-err',
  unverified: 'pill-err',
};

export const TasksPanel: React.FC<TasksPanelProps> = ({ tasks, target, onRefresh, onRunQuickCommand }) => {
  const [filter, setFilter] = useState<'all' | 'active' | 'completed' | 'failed'>('all');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [events, setEvents] = useState<TaskEvent[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);

  const filtered = useMemo(() => {
    return tasks.filter((t) => {
      if (filter === 'all') return true;
      if (filter === 'completed') return t.state === 'completed';
      if (filter === 'failed') return ['failed', 'blocked', 'cancelled', 'expired', 'unverified'].includes(t.state);
      return ['received', 'validating', 'planning', 'ready', 'running', 'verifying', 'awaiting_approval', 'waiting_for_device'].includes(t.state);
    });
  }, [tasks, filter]);

  const inspectEvents = async (taskId: string) => {
    setSelectedId(taskId);
    const res = await jarvisClient.taskEvents(taskId);
    setEvents(res.ok && res.data ? res.data.events : []);
  };

  const handleCancel = async (taskId: string) => {
    setBusyId(taskId);
    try {
      await jarvisClient.cancelTask(taskId);
      await onRefresh();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      <div className="panel-header">
        <span className="panel-title">Task Center ({tasks.length})</span>
        <button type="button" className="btn" onClick={() => void onRefresh()}>
          Refresh
        </button>
      </div>

      <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: 6 }}>
        <div className="toolbar-group">
          {(['all', 'active', 'completed', 'failed'] as const).map((f) => (
            <button
              key={f}
              type="button"
              className={`btn ${filter === f ? 'btn-active' : ''}`}
              onClick={() => setFilter(f)}
            >
              {f.toUpperCase()}
            </button>
          ))}
        </div>
        <div className="toolbar-group">
          <button type="button" className="btn" onClick={() => void onRunQuickCommand('RAM kitni use ho rahi hai?', 'RAM Telemetry')}>
            Check RAM ({target})
          </button>
          <button type="button" className="btn" onClick={() => void onRunQuickCommand('CPU usage batao', 'CPU Telemetry')}>
            Check CPU ({target})
          </button>
          <button type="button" className="btn" onClick={() => void onRunQuickCommand('Calculator kholo', 'Verified Calculator')}>
            Launch Calc ({target})
          </button>
          <button
            type="button"
            className="btn btn-active"
            data-testid="run-qa-editor-btn"
            onClick={() => void onRunQuickCommand('QA editor test chalao', 'Safe Win32 UIA QA Editor')}
          >
            QA Editor UIA ({target})
          </button>
        </div>
      </div>

      <div className="panel-scroll" data-testid="tasks-list">
        {filtered.length === 0 ? (
          <div className="card">
            <span className="muted">Is filter mein koi task nahi mila.</span>
          </div>
        ) : (
          filtered.map((t) => {
            const canCancel = !['completed', 'failed', 'blocked', 'cancelled', 'expired'].includes(t.state);
            return (
              <div key={t.task_id} className="card">
                <div className="card-row">
                  <span className="mono">{t.task_id}</span>
                  <span className={`pill ${STATE_BADGE[t.state] || ''}`}>{t.state.toUpperCase()}</span>
                </div>
                <div style={{ fontSize: 13, fontWeight: 600 }}>
                  {t.action} {t.target_resource ? `→ ${t.target_resource}` : ''}
                </div>
                <div className="muted">
                  Target: {t.requested_target} {t.resolved_device_id ? `• Device: ${t.resolved_device_id}` : ''}
                </div>
                {t.message && <div className="muted">{t.message}</div>}
                {t.evidence?.summary && (
                  <div className="muted mono" style={{ color: t.evidence.passed ? 'var(--ok)' : 'var(--warn)' }}>
                    Verifier ({t.evidence.verified_by || 'unknown'}): {t.evidence.summary}
                  </div>
                )}
                {t.error_code && (
                  <div className="muted mono" style={{ color: 'var(--danger)' }}>
                    Error: {t.error_code}
                  </div>
                )}
                <div className="toolbar-group">
                  <button type="button" className="btn" onClick={() => void inspectEvents(t.task_id)}>
                    Events
                  </button>
                  {canCancel && (
                    <button
                      type="button"
                      className="btn btn-danger"
                      disabled={busyId === t.task_id}
                      onClick={() => void handleCancel(t.task_id)}
                    >
                      Cancel
                    </button>
                  )}
                </div>
                {selectedId === t.task_id && (
                  <div className="card" style={{ marginTop: 4 }}>
                    <span className="mono muted">Timeline ({events.length})</span>
                    {events.map((ev) => (
                      <div key={ev.event_id} className="mono muted">
                        [{ev.to_state || ev.event_type}] {ev.summary}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </>
  );
};
