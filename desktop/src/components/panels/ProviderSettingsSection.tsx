import React, { useEffect, useState } from 'react';
import type { ProviderCapItem, ProviderConfigResponse } from '../../types';
import { jarvisClient } from '../../services/jarvisClient';

interface ProviderSettingsSectionProps {
  onConfigChanged: () => Promise<void>;
}

/**
 * Secure AI Providers Settings UI (v0.7.1).
 *
 * Security rules:
 * - Masked key input cleared immediately after saving into Windows DPAPI vault via backend.
 * - NEVER stores API keys in localStorage, logs, or React state longer than form submission.
 * - Clearly labels LIVE CLOUD vs QA FIXTURE vs unconfigured providers.
 */
export const ProviderSettingsSection: React.FC<ProviderSettingsSectionProps> = ({ onConfigChanged }) => {
  const [cfg, setCfg] = useState<ProviderConfigResponse | null>(null);
  const [selectedId, setSelectedId] = useState<string>('groq_cloud');
  const [keyInput, setKeyInput] = useState('');
  const [modelInput, setModelInput] = useState('');
  const [discovered, setDiscovered] = useState<string[]>([]);
  const [statusMsg, setStatusMsg] = useState<string>('');
  const [busy, setBusy] = useState(false);

  const load = async (autoPickBest = false) => {
    const r = await jarvisClient.providersConfig();
    if (r.ok && r.data) {
      setCfg(r.data);
      const best = autoPickBest
        ? r.data.providers.find((p) => p.configured && p.enabled !== false) || r.data.providers[0]
        : r.data.providers.find((p) => p.provider_id === selectedId) || r.data.providers[0];
      if (best) {
        if (autoPickBest) setSelectedId(best.provider_id);
        setModelInput(best.model || '');
      }
    }
  };

  useEffect(() => {
    void load(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selected: ProviderCapItem | undefined = cfg?.providers.find((p) => p.provider_id === selectedId);

  const handleSelect = (pid: string) => {
    setSelectedId(pid);
    setKeyInput('');
    setDiscovered([]);
    setStatusMsg('');
    const p = cfg?.providers.find((x) => x.provider_id === pid);
    setModelInput(p?.model || '');
  };

  const handleSave = async () => {
    setBusy(true);
    try {
      const res = await jarvisClient.configureProvider({
        provider_id: selectedId,
        api_key: keyInput.trim() ? keyInput.trim() : undefined,
        model: modelInput.trim(),
      });
      // Immediately clear masked key from React memory!
      setKeyInput('');
      if (res.ok && res.data) {
        setStatusMsg(
          `Saved (${res.data.secret_storage_backend})${res.data.key_updated ? ' — encrypted key stored.' : ' — model updated.'}`,
        );
        await load();
        await onConfigChanged();
      } else {
        setStatusMsg(`Save failed: ${res.message || res.errorCode}`);
      }
    } finally {
      setBusy(false);
    }
  };

  const handleDiscover = async () => {
    setBusy(true);
    try {
      const res = await jarvisClient.discoverProviderModels(selectedId);
      if (res.ok && res.data?.ok) {
        const list = res.data.models || [];
        setDiscovered(list);
        setStatusMsg(`Discovered ${list.length} model(s) in ${res.data.latency_ms} ms.`);
      } else {
        setStatusMsg(`Discovery failed: ${res.data?.error_code || res.errorCode} ${res.data?.message || ''}`.trim());
      }
      await load();
    } finally {
      setBusy(false);
    }
  };

  const handleTestConn = async () => {
    setBusy(true);
    try {
      const res = await jarvisClient.testProviderConnection(selectedId);
      if (res.ok && res.data?.ok) {
        setStatusMsg(`Connection OK (${res.data.source_kind || 'live_cloud'}) • ${res.data.latency_ms} ms • ${res.data.model_count} models.`);
      } else {
        setStatusMsg(`Test failed: ${res.data?.error_code || res.errorCode} ${res.data?.message || ''}`.trim());
      }
      await load();
    } finally {
      setBusy(false);
    }
  };

  const handleTestGen = async () => {
    setBusy(true);
    try {
      const res = await jarvisClient.testProviderGeneration(selectedId);
      if (res.ok && res.data?.ok) {
        setStatusMsg(`Generation OK (${res.data.source_kind}) • ${res.data.model} • ${res.data.latency_ms} ms`);
      } else {
        setStatusMsg(`Generation blocked/failed: ${res.data?.error_code || res.errorCode} ${res.data?.message || ''}`.trim());
      }
      await load();
      await onConfigChanged();
    } finally {
      setBusy(false);
    }
  };

  const handleToggle = async (field: 'enabled' | 'free_tier_only', val: boolean) => {
    if (!selected) return;
    await jarvisClient.configureProvider({ provider_id: selectedId, [field]: val });
    await load();
    await onConfigChanged();
  };

  const handlePriority = async (priority: number) => {
    await jarvisClient.configureProvider({ provider_id: selectedId, priority });
    await load();
  };

  const handleRemoveKey = async () => {
    const ok = window.confirm(`Remove stored encrypted key for ${selectedId}?`);
    if (!ok) return;
    const res = await jarvisClient.removeProviderKey(selectedId, true);
    if (res.ok) {
      setStatusMsg(`Stored key removed for ${selectedId}.`);
      await load();
      await onConfigChanged();
    } else {
      setStatusMsg(`Remove failed: ${res.message || res.errorCode}`);
    }
  };

  return (
    <div className="card" data-testid="ai-provider-settings">
      <div className="card-row">
        <strong>AI Providers (Secure Vault)</strong>
        <span className={`pill mono ${cfg && !cfg.ai_configuration_required ? 'pill-ok' : 'pill-warn'}`} data-testid="ai-cfg-badge">
          {cfg ? (cfg.ai_configuration_required ? 'CONFIG REQUIRED' : `LIVE READY: ${cfg.live_ready_count}`) : 'LOADING'}
        </span>
      </div>

      {cfg && cfg.ai_configuration_required && (
        <div className="muted" style={{ color: 'var(--warn)', fontSize: 11 }} data-testid="first-run-ai-notice">
          First-run setup: valid free-tier API key paste karein (chat mein nahi), Discover Models chalayein, phir Model Eligibility confirm karke Test Gen run karein.
        </div>
      )}

      {cfg && (
        <div className="muted mono">
          Storage: {cfg.secret_storage_backend} • Paid fallback: {cfg.paid_usage_enabled ? 'ON' : 'DISABLED'}
          {cfg.budget ? ` • Budget: ${cfg.budget.requests_used}/${cfg.budget.max_requests} req, ${cfg.budget.tokens_used}/${cfg.budget.max_tokens} tok` : ''}
        </div>
      )}

      <div className="card-row">
        <span>Provider</span>
        <select
          aria-label="Select AI provider"
          data-testid="provider-select"
          className="select-sm"
          value={selectedId}
          onChange={(e) => handleSelect(e.target.value)}
        >
          {(cfg?.providers || []).map((p) => (
            <option key={p.provider_id} value={p.provider_id}>
              {p.display_name || p.provider_id} ({p.source_kind === 'live_cloud' ? 'LIVE CLOUD' : String(p.source_kind || '').toUpperCase()})
            </option>
          ))}
        </select>
      </div>

      {selected && (
        <>
          <div className="muted mono">
            Source: <strong>{selected.source_kind === 'live_cloud' ? 'LIVE CLOUD' : String(selected.source_kind || '').toUpperCase()}</strong> • Key: {selected.configured ? `SET (${selected.key_source})` : 'MISSING'} • Stream: {String(selected.streaming)}
          </div>
          <div className="muted mono">
            Cooldown: {selected.health?.cooldown_active ? 'ACTIVE' : 'OFF'} • Last Latency: {selected.last_latency_ms ?? '—'} ms • Last OK: {selected.last_success_at ? selected.last_success_at.slice(0, 19) : 'Never'}
          </div>
          {selected.last_error_code && (
            <div className="muted mono" style={{ color: 'var(--warn)' }}>
              Last Error: {selected.last_error_code}
            </div>
          )}

          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Enable Provider</span>
            <input
              type="checkbox"
              checked={selected.enabled !== false}
              onChange={(e) => void handleToggle('enabled', e.target.checked)}
            />
          </label>

          <label className="card-row" style={{ cursor: 'pointer' }}>
            <span>Free-Tier Only Guard</span>
            <input
              type="checkbox"
              checked={selected.free_tier_only !== false}
              onChange={(e) => void handleToggle('free_tier_only', e.target.checked)}
            />
          </label>

          <div className="card-row">
            <span>Priority (1 = highest)</span>
            <select
              aria-label="Provider priority"
              className="select-sm"
              value={String(selected.priority ?? 1)}
              onChange={(e) => void handlePriority(Number(e.target.value))}
            >
              {[1, 2, 3, 4, 5].map((n) => (
                <option key={n} value={String(n)}>{n}</option>
              ))}
            </select>
          </div>

          <div className="card-row">
            <span>Model Eligibility</span>
            <select
              aria-label="Model eligibility"
              data-testid="model-eligibility-select"
              className="select-sm"
              value={selected.model_eligibility || 'unknown'}
              onChange={(e) => {
                void jarvisClient
                  .configureProvider({
                    provider_id: selectedId,
                    model_eligibility: e.target.value as 'verified_free' | 'unknown' | 'paid',
                  })
                  .then(() => Promise.all([load(), onConfigChanged()]));
              }}
            >
              <option value="unknown">unknown (Blocked)</option>
              <option value="verified_free">verified_free (Allowed)</option>
              <option value="paid">paid (Blocked by Guard)</option>
            </select>
          </div>

          <input
            type="password"
            className="input"
            autoComplete="off"
            aria-label="API Key masked input"
            data-testid="provider-key-input"
            placeholder={`Enter ${selected.api_key_env} (encrypted via ${cfg?.secret_storage_backend || 'vault'})`}
            value={keyInput}
            onChange={(e) => setKeyInput(e.target.value)}
          />

          <input
            type="text"
            className="input"
            aria-label="Model ID"
            data-testid="provider-model-input"
            placeholder={`Verified free-tier ${selected.model_env} (never guessed)`}
            value={modelInput}
            onChange={(e) => setModelInput(e.target.value)}
          />

          {discovered.length > 0 && (
            <select
              aria-label="Discovered models"
              className="select-sm"
              value=""
              onChange={(e) => {
                if (e.target.value) setModelInput(e.target.value);
              }}
            >
              <option value="">Pick discovered model ({discovered.length})...</option>
              {discovered.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          )}

          <div className="toolbar-group">
            <button type="button" className="btn btn-active" disabled={busy} data-testid="provider-save-btn" onClick={() => void handleSave()}>
              Save Securely
            </button>
            <button type="button" className="btn" disabled={busy} onClick={() => void handleDiscover()}>
              Discover Models
            </button>
            <button type="button" className="btn" disabled={busy} data-testid="provider-test-conn-btn" onClick={() => void handleTestConn()}>
              Test Conn
            </button>
            <button type="button" className="btn" disabled={busy} onClick={() => void handleTestGen()}>
              Test Gen
            </button>
            {selected.key_source === 'dpapi_vault' && (
              <button type="button" className="btn btn-danger" disabled={busy} onClick={() => void handleRemoveKey()}>
                Remove Key
              </button>
            )}
          </div>
        </>
      )}

      {statusMsg && (
        <div className="muted mono" data-testid="provider-settings-status">
          {statusMsg}
        </div>
      )}
    </div>
  );
};
