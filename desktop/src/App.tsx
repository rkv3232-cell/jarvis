import { useCallback, useEffect, useState } from 'react';
import { VoiceCoreVisualizer } from './components/VoiceCoreVisualizer';
import { ChatPanel } from './components/panels/ChatPanel';
import { TasksPanel } from './components/panels/TasksPanel';
import { MemorySkillsPanel } from './components/panels/MemorySkillsPanel';
import { SettingsPanel } from './components/panels/SettingsPanel';
import { jarvisClient } from './services/jarvisClient';
import type {
  ActiveTab,
  ConversationItem,
  ConversationMessage,
  DesktopMeta,
  DesktopPrefs,
  DeviceItem,
  DisplayMode,
  DocumentAttachment,
  OrbState,
  ProviderCapItem,
  SkillsResponse,
  TargetDevice,
  TaskItem,
} from './types';

const DEFAULT_META: DesktopMeta = {
  isElectron: false,
  desktopVersion: '0.6.0',
  brainUrl: 'http://127.0.0.1:8788',
  authConfigured: false,
  qaMode: false,
  privacy: {
    privateCamera: 'OFF',
    voiceCloning: 'ON HOLD',
    localModels: 'DISABLED',
    paidApis: 'DISABLED',
  },
};

const DEFAULT_PREFS: DesktopPrefs = {
  theme: 'dark',
  displayMode: 'hud',
  defaultTarget: 'AUTO',
  lowResourceMode: false,
  petEnabled: false,
};

export default function App() {
  const [meta, setMeta] = useState<DesktopMeta>(DEFAULT_META);
  const [prefs, setPrefs] = useState<DesktopPrefs>(DEFAULT_PREFS);
  const [activeTab, setActiveTab] = useState<ActiveTab>('chat');
  const [orbState, setOrbState] = useState<OrbState>('idle');
  const [caption, setCaption] = useState('Standing by, Sir. Backend check ho raha hai...');
  const [windowHidden, setWindowHidden] = useState(false);

  const [connected, setConnected] = useState(false);
  const [backendVersion, setBackendVersion] = useState<string | null>(null);
  const [connError, setConnError] = useState<string | null>(null);
  const [telemetry, setTelemetry] = useState<{ cpu?: number; ram?: number; availGb?: number }>({});

  const [devices, setDevices] = useState<DeviceItem[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [skillsResp, setSkillsResp] = useState<SkillsResponse | null>(null);
  const [providers, setProviders] = useState<ProviderCapItem[]>([]);
  const [channels, setChannels] = useState<Array<Record<string, unknown>>>([]);
  const [adapters, setAdapters] = useState<Record<string, unknown> | null>(null);

  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [attachment, setAttachment] = useState<DocumentAttachment | null>(null);
  const [allowCloudChat, setAllowCloudChat] = useState(false);
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  const updatePrefs = useCallback(async (partial: Partial<DesktopPrefs>) => {
    const next = await jarvisClient.savePrefs(partial);
    setPrefs(next);
  }, []);

  const refreshAll = useCallback(async () => {
    const h = await jarvisClient.health();
    if (!h.ok || !h.data?.ok) {
      setConnected(false);
      setBackendVersion(null);
      setConnError(h.message || h.errorCode || 'JARVIS Core backend offline.');
      setOrbState('error');
      setCaption('Backend offline ya unreachable hai. Reconnect try karein.');
      return;
    }
    setConnected(true);
    setBackendVersion(h.data.version);
    setConnError(null);

    const [devR, taskR, skillR, provR, chR, adR, convR, sysR] = await Promise.all([
      jarvisClient.devices(),
      jarvisClient.listTasks(30),
      jarvisClient.skills(),
      jarvisClient.providersCaps(),
      jarvisClient.channelsStatus(),
      jarvisClient.adaptersStatus(),
      jarvisClient.listConversations(20),
      jarvisClient.systemStatus(),
    ]);

    if (devR.ok && devR.data) setDevices(devR.data.devices || []);
    if (taskR.ok && taskR.data) setTasks(taskR.data.tasks || []);
    if (skillR.ok && skillR.data) setSkillsResp(skillR.data);
    if (provR.ok && provR.data) setProviders(provR.data.providers || []);
    if (chR.ok && chR.data) setChannels(chR.data.channels || []);
    if (adR.ok && adR.data) setAdapters(adR.data);
    if (convR.ok && convR.data) setConversations(convR.data.conversations || []);
    if (sysR.ok && sysR.data?.status?.telemetry) {
      const tel = sysR.data.status.telemetry;
      setTelemetry({
        cpu: tel.cpu?.cpu_percent,
        ram: tel.ram?.ram_percent,
        availGb: tel.ram?.available_gb,
      });
    }
    setOrbState((prev) => (prev === 'error' ? 'idle' : prev));
    setCaption((prev) => (prev.includes('offline') || prev.includes('check ho raha') ? `Connected to JARVIS Core v${h.data?.version}. Ready, Sir.` : prev));
  }, []);

  useEffect(() => {
    void (async () => {
      const [m, p] = await Promise.all([jarvisClient.getMeta(), jarvisClient.loadPrefs()]);
      setMeta(m);
      setPrefs(p);
      await refreshAll();
    })();
  }, [refreshAll]);

  useEffect(() => {
    document.documentElement.classList.toggle('theme-light', prefs.theme === 'light');
  }, [prefs.theme]);

  useEffect(() => {
    void jarvisClient.setPetState(orbState, prefs.displayMode.toUpperCase(), caption);
  }, [orbState, prefs.displayMode, caption]);

  useEffect(() => {
    const unsubVis = window.jarvisApi?.onVisibilityChange?.((hidden) => setWindowHidden(hidden));
    const unsubStop = window.jarvisApi?.onEmergencyStopRequested?.(() => {
      void handleEmergencyStop();
    });
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey && !e.altKey && !e.shiftKey) {
        if (e.key === '1') setActiveTab('chat');
        else if (e.key === '2') setActiveTab('tasks');
        else if (e.key === '3') setActiveTab('memory');
        else if (e.key === '4') setActiveTab('skills');
        else if (e.key === '5') setActiveTab('settings');
      } else if (e.key === 'Escape' && prefs.displayMode === 'focus') {
        void updatePrefs({ displayMode: 'hud' });
      }
    };
    window.addEventListener('keydown', onKey);
    return () => {
      unsubVis?.();
      unsubStop?.();
      window.removeEventListener('keydown', onKey);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prefs.displayMode, updatePrefs]);

  // Lightweight polling only when visible & connected (15s interval, zero thrashing)
  useEffect(() => {
    if (windowHidden) return;
    const timer = setInterval(() => {
      if (connected) {
        void jarvisClient.listTasks(30).then((r) => {
          if (r.ok && r.data) setTasks(r.data.tasks || []);
        });
      }
    }, 15000);
    return () => clearInterval(timer);
  }, [connected, windowHidden]);

  const handleEmergencyStop = async () => {
    setOrbState('error');
    setCaption('Emergency stop triggered — cancelling active JARVIS tasks...');
    const res = await jarvisClient.emergencyStop();
    if (res.ok) {
      setCaption(`Emergency stop complete — ${res.cancelledCount} active task(s) cancelled.`);
      await refreshAll();
    } else {
      setCaption(`Emergency stop status: ${res.message || res.errorCode || 'failed'}`);
    }
  };

  const handleTogglePet = async (show: boolean) => {
    const res = await jarvisClient.togglePet(show);
    setPrefs((prev) => ({ ...prev, petEnabled: Boolean(res.open) }));
  };

  const handleSelectConversation = async (convId: string) => {
    const res = await jarvisClient.getConversation(convId, 60);
    if (res.ok && res.data) {
      setActiveConversationId(convId);
      setMessages(res.data.messages || []);
    }
  };

  const handleSendChat = async (text: string) => {
    if (sending) return;
    setSending(true);
    setChatError(null);
    setOrbState('thinking');
    setCaption(attachment ? `Reading ${attachment.filename}...` : `Processing (${prefs.defaultTarget})...`);

    const userMsg: ConversationMessage = {
      role: 'user',
      content: attachment ? `[${attachment.filename}] ${text}` : text,
      provenance: 'current_request',
    };
    setMessages((prev) => [...prev, userMsg]);

    try {
      if (attachment) {
        const docRes = await jarvisClient.analyzeDocument(attachment.filename, attachment.contentBase64, text);
        if (!docRes.ok || !docRes.data) {
          const msg = docRes.message || docRes.errorCode || 'Document analysis failed.';
          setChatError(msg);
          setOrbState('error');
          setCaption(msg);
          setMessages((prev) => [...prev, { role: 'assistant', content: `Sir, document error: ${msg}`, provenance: 'error' }]);
          return;
        }
        const d = docRes.data;
        const replyLines = [d.answer || 'No matching answer found in document.'];
        if (d.evidence_ref) replyLines.push(`(ref: ${d.evidence_ref})`);
        if (d.injection_detected) replyLines.push('[Note: untrusted prompt-injection text ignored]');
        const replyText = replyLines.join('\n');
        setAttachment(null);
        setOrbState(d.found === false ? 'idle' : 'success');
        setCaption(`Document '${d.filename}' processed (${d.retrieval_method || 'deterministic'}).`);
        setMessages((prev) => [...prev, { role: 'assistant', content: replyText, provenance: 'document_content' }]);
        return;
      }

      const res = await jarvisClient.sendChat(text, prefs.defaultTarget, activeConversationId, allowCloudChat);
      if (!res.ok || !res.data) {
        const msg = res.message || res.errorCode || 'Backend request failed.';
        setChatError(msg);
        if (res.errorCode === 'OFFLINE') setConnected(false);
        setOrbState('error');
        setCaption(msg);
        setMessages((prev) => [...prev, { role: 'assistant', content: `Sir, request fail hua (${res.errorCode || 'ERR'}): ${msg}`, provenance: 'error' }]);
        return;
      }

      const data = res.data;
      setActiveConversationId(data.conversation_id);
      setMessages((prev) => [...prev, { role: 'assistant', content: data.reply, provenance: data.provenance }]);
      setOrbState(data.ok ? 'success' : 'idle');
      setCaption(data.reply.slice(0, 120));
      void refreshAll();
    } finally {
      setSending(false);
    }
  };

  const handleRunQuickCommand = async (text: string, label: string) => {
    setOrbState('executing');
    setCaption(`Executing ${label} on ${prefs.defaultTarget}...`);
    const res = await jarvisClient.sendCommand(text, prefs.defaultTarget);
    if (!res.ok || !res.data) {
      setOrbState('error');
      setCaption(`${label} failed: ${res.message || res.errorCode}`);
      return;
    }
    setOrbState(res.data.ok ? 'success' : 'error');
    setCaption(res.data.reply);
    await refreshAll();
  };

  const selectedDevice = devices.find((d) => d.device_class === prefs.defaultTarget);
  const pcOfflineWarning =
    prefs.defaultTarget === 'PC' && (!selectedDevice || selectedDevice.connection_state !== 'online');

  return (
    <div className={`app-shell mode-${prefs.displayMode}`}>
      <header className="topbar">
        <div className="brand-row">
          <span className="brand-title">J.A.R.V.I.S 08</span>
          <span className={`pill ${connected ? 'pill-ok' : 'pill-err'}`} data-testid="conn-badge">
            {connected ? `ONLINE v${backendVersion || '?'}` : 'OFFLINE'}
          </span>
          {telemetry.ram !== undefined && (
            <span className="pill mono">RAM {telemetry.ram}% • CPU {telemetry.cpu ?? 0}%</span>
          )}
        </div>

        <div className="toolbar-group">
          <select
            aria-label="Target device"
            data-testid="target-selector"
            className="select-sm"
            value={prefs.defaultTarget}
            onChange={(e) => void updatePrefs({ defaultTarget: e.target.value as TargetDevice })}
          >
            <option value="AUTO">AUTO</option>
            <option value="LAPTOP">LAPTOP</option>
            <option value="PC">PC (RAJ PC)</option>
            <option value="MOBILE">MOBILE</option>
          </select>

          <select
            aria-label="Layout mode"
            className="select-sm"
            value={prefs.displayMode}
            onChange={(e) => void updatePrefs({ displayMode: e.target.value as DisplayMode })}
          >
            <option value="hud">HUD</option>
            <option value="dock">Dock</option>
            <option value="focus">Focus</option>
            <option value="cockpit">Cockpit</option>
          </select>

          <button
            type="button"
            className="btn"
            aria-label="Toggle theme"
            data-testid="theme-toggle-btn"
            onClick={() => void updatePrefs({ theme: prefs.theme === 'dark' ? 'light' : 'dark' })}
          >
            {prefs.theme === 'dark' ? 'Light' : 'Dark'}
          </button>

          <button
            type="button"
            className="btn btn-danger"
            data-testid="emergency-stop-btn"
            onClick={() => void handleEmergencyStop()}
          >
            STOP
          </button>
        </div>
      </header>

      {connError && (
        <div className="banner" data-testid="offline-banner" role="alert">
          <span>{connError} — PC/Laptop action execute nahi hoga jab tak backend online na ho.</span>
          <button type="button" className="btn" onClick={() => void refreshAll()}>
            Reconnect
          </button>
        </div>
      )}

      {!connError && pcOfflineWarning && (
        <div className="banner banner-info" data-testid="pc-offline-banner">
          <span>RAJ PC offline hai — PC-targeted command silently Laptop par nahi chalega.</span>
        </div>
      )}

      <div className="main-area">
        <nav className="left-dock" aria-label="Primary navigation">
          {([
            ['chat', 'Chat'],
            ['tasks', 'Tasks'],
            ['memory', 'Mem'],
            ['skills', 'Skills'],
            ['settings', 'Config'],
          ] as const).map(([id, label]) => (
            <button
              key={id}
              type="button"
              data-testid={`tab-${id}`}
              className={`dock-btn ${activeTab === id ? 'dock-btn-active' : ''}`}
              onClick={() => setActiveTab(id)}
            >
              {label}
            </button>
          ))}
        </nav>

        <main className="center-stage">
          <VoiceCoreVisualizer
            orbState={orbState}
            caption={caption}
            lowResourceMode={prefs.lowResourceMode}
            windowHidden={windowHidden}
            theme={prefs.theme}
            onCoreClick={() => {
              if (!connected) void refreshAll();
              else if (prefs.displayMode === 'focus') void updatePrefs({ displayMode: 'hud' });
              else setActiveTab('chat');
            }}
          />
          <div className="telemetry-strip">
            <span className="pill mono">Target: {prefs.defaultTarget}</span>
            <span className="pill mono">Mode: {prefs.displayMode.toUpperCase()}</span>
            <span className="pill mono">Camera: {meta.privacy.privateCamera}</span>
            {skillsResp && (
              <span className="pill mono">
                Skills: {skillsResp.full_capability_ready_count}/{skillsResp.total} Full
              </span>
            )}
          </div>
        </main>

        <aside className="right-panel">
          {activeTab === 'chat' && (
            <ChatPanel
              messages={messages}
              conversations={conversations}
              activeConversationId={activeConversationId}
              target={prefs.defaultTarget}
              sending={sending}
              errorBanner={chatError}
              attachment={attachment}
              allowCloudChat={allowCloudChat}
              onToggleCloudChat={setAllowCloudChat}
              onAttach={setAttachment}
              onSend={handleSendChat}
              onSelectConversation={handleSelectConversation}
              onNewConversation={() => {
                setActiveConversationId(null);
                setMessages([]);
                setChatError(null);
              }}
              onValidationError={(msg) => {
                setChatError(msg);
                setOrbState('error');
                setCaption(msg);
              }}
            />
          )}
          {activeTab === 'tasks' && (
            <TasksPanel
              tasks={tasks}
              target={prefs.defaultTarget}
              onRefresh={refreshAll}
              onRunQuickCommand={handleRunQuickCommand}
            />
          )}
          {(activeTab === 'memory' || activeTab === 'skills') && (
            <MemorySkillsPanel
              mode={activeTab}
              skillsResp={skillsResp}
              providers={providers}
              channels={channels}
              adapters={adapters}
              onRefreshSkills={refreshAll}
            />
          )}
          {activeTab === 'settings' && (
            <SettingsPanel
              meta={meta}
              prefs={prefs}
              backendVersion={backendVersion}
              connected={connected}
              devices={devices}
              onUpdatePrefs={updatePrefs}
              onTogglePet={handleTogglePet}
              onReconnect={refreshAll}
              onEmergencyStop={handleEmergencyStop}
            />
          )}
        </aside>
      </div>
    </div>
  );
}
