import React, { useState } from 'react';
import type { MemorySearchItem, ProviderCapItem, SkillsResponse } from '../../types';
import { jarvisClient } from '../../services/jarvisClient';

interface MemorySkillsPanelProps {
  mode: 'memory' | 'skills';
  skillsResp: SkillsResponse | null;
  providers: ProviderCapItem[];
  channels: Array<Record<string, unknown>>;
  adapters: Record<string, unknown> | null;
  onRefreshSkills: () => Promise<void>;
}

export const MemorySkillsPanel: React.FC<MemorySkillsPanelProps> = ({
  mode,
  skillsResp,
  providers,
  channels,
  adapters,
  onRefreshSkills,
}) => {
  const [memQuery, setMemQuery] = useState('');
  const [memKey, setMemKey] = useState('');
  const [memVal, setMemVal] = useState('');
  const [memResults, setMemResults] = useState<MemorySearchItem[]>([]);
  const [memStatus, setMemStatus] = useState('');

  const handleSearch = async () => {
    const q = memQuery.trim();
    if (!q) {
      setMemStatus('Please enter a search keyword.');
      return;
    }
    const res = await jarvisClient.memorySearch(q, 8);
    if (!res.ok) {
      setMemStatus(`Search failed: ${res.errorCode || res.message}`);
      return;
    }
    const items = res.data?.items || [];
    setMemResults(items);
    setMemStatus(items.length === 0 ? 'No matching memory records found.' : `Found ${items.length} record(s).`);
  };

  const handleSave = async () => {
    if (!memKey.trim() || !memVal.trim()) {
      setMemStatus('Both key and value are required.');
      return;
    }
    const res = await jarvisClient.memoryWrite('fact', memKey.trim(), memVal.trim());
    if (res.ok) {
      setMemStatus(`Saved fact '${memKey.trim()}' to SQLite memory.`);
      setMemKey('');
      setMemVal('');
    } else {
      setMemStatus(`Save failed: ${res.errorCode || res.message}`);
    }
  };

  if (mode === 'memory') {
    return (
      <>
        <div className="panel-header">
          <span className="panel-title">Scoped Memory</span>
        </div>
        <div className="panel-scroll">
          <div className="card">
            <strong>Save New Fact</strong>
            <input className="input" aria-label="Memory key" placeholder="Key (e.g. studio_city)" value={memKey} onChange={(e) => setMemKey(e.target.value)} />
            <input className="input" aria-label="Memory value" placeholder="Value..." value={memVal} onChange={(e) => setMemVal(e.target.value)} />
            <button type="button" className="btn btn-active" data-testid="memory-save-btn" onClick={() => void handleSave()}>
              Save Memory
            </button>
          </div>
          <div className="card">
            <strong>Search Memory</strong>
            <div className="card-row">
              <input
                className="input"
                aria-label="Memory search"
                placeholder="Search keyword..."
                value={memQuery}
                onChange={(e) => setMemQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && void handleSearch()}
              />
              <button type="button" className="btn" data-testid="memory-search-btn" onClick={() => void handleSearch()}>
                Search
              </button>
            </div>
            {memStatus && <span className="muted" data-testid="memory-status">{memStatus}</span>}
          </div>
          {memResults.map((item, i) => (
            <div key={i} className="card">
              <span className="pill">{item.provenance}</span>
              <div style={{ fontSize: 13 }}>{item.content}</div>
            </div>
          ))}
        </div>
      </>
    );
  }

  return (
    <>
      <div className="panel-header">
        <span className="panel-title">Skills &amp; Capabilities</span>
        <button type="button" className="btn" onClick={() => void onRefreshSkills()}>
          Refresh
        </button>
      </div>
      <div className="panel-scroll" data-testid="skills-panel">
        <div className="card">
          <strong>Honest Rollup</strong>
          {skillsResp ? (
            <div className="muted">
              Total: {skillsResp.total} • Handlers: {skillsResp.handler_registered_count} • Local Verified: {skillsResp.local_ready_count} •{' '}
              <strong>Full Capability Ready: {skillsResp.full_capability_ready_count}/{skillsResp.total}</strong>
            </div>
          ) : (
            <span className="muted">Backend offline ya skills load nahi hue.</span>
          )}
        </div>

        {(skillsResp?.skills || []).map((s) => (
          <div key={s.name} className="card">
            <div className="card-row">
              <strong>{s.name}</strong>
              <span className={`pill ${s.full_capability_ready ? 'pill-ok' : 'pill-warn'}`}>
                {s.full_capability_ready ? 'FULL READY' : 'PARTIAL / EXT REQ'}
              </span>
            </div>
            <div className="muted mono">scope: {s.scope}</div>
            <div className="muted">Ops: {s.supported_operations.join(', ')}</div>
            {s.missing_capabilities.length > 0 && (
              <div className="muted" style={{ color: 'var(--warn)' }}>
                Missing: {s.missing_capabilities.join(', ')}
              </div>
            )}
          </div>
        ))}

        <div className="card">
          <strong>Cloud Providers (Keys Hidden)</strong>
          {providers.length === 0 ? (
            <span className="muted">No provider info loaded.</span>
          ) : (
            providers.map((p) => (
              <div key={p.provider_id} className="card-row muted">
                <span className="mono">{p.provider_id}</span>
                <span className={`pill ${p.configured ? 'pill-ok' : ''}`}>
                  {p.configured ? 'KEY PRESENT' : 'UNCONFIGURED'}
                </span>
              </div>
            ))
          )}
        </div>

        <div className="card">
          <strong>Channels &amp; External Adapters</strong>
          {channels.map((ch, idx) => (
            <div key={idx} className="muted mono">
              telegram: state={String(ch.state || 'unknown')} • polling={String(Boolean(ch.polling_active))}
            </div>
          ))}
          {adapters && (
            <div className="muted mono">
              hermes installed={String((adapters.hermes as Record<string, unknown> | undefined)?.installed ?? false)} • openclaw installed=
              {String((adapters.openclaw as Record<string, unknown> | undefined)?.installed ?? false)}
            </div>
          )}
        </div>
      </div>
    </>
  );
};
