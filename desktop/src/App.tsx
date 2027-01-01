import { useCallback, useEffect, useRef, useState } from 'react';
import { AvatarHost } from './components/avatar/AvatarHost';
import type { AvatarState } from './components/avatar/types';
import { chooseAvatarRenderer, detectWebGLSupport } from './components/avatar/AvatarPerformanceManager';
import { ChatPanel } from './components/panels/ChatPanel';
import { HudOverviewPanel } from './components/panels/HudOverviewPanel';
import { TasksPanel } from './components/panels/TasksPanel';
import { MemorySkillsPanel } from './components/panels/MemorySkillsPanel';
import { SettingsPanel } from './components/panels/SettingsPanel';
import { jarvisClient } from './services/jarvisClient';
import type {
  ActiveTab,
  CapabilityDashboardRow,
  ConversationItem,
  ConversationMessage,
  DesktopMeta,
  DesktopPrefs,
  DeviceItem,
  DisplayMode,
  DocumentAttachment,
  ProviderCapItem,
  SkillsResponse,
  TargetDevice,
  TaskItem,
} from './types';

const DEFAULT_META: DesktopMeta = {
  isElectron: false,
  desktopVersion: '0.8.0',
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
  reducedMotion: false,
  rendererPreference: 'auto',
  petEnabled: false,
  petAlwaysOnTop: true,
  petClickThrough: false,
  petDockEdge: 'none',
};

export default function App() {
  const [meta, setMeta] = useState<DesktopMeta>(DEFAULT_META);
  const [prefs, setPrefs] = useState<DesktopPrefs>(DEFAULT_PREFS);
  const [activeTab, setActiveTab] = useState<ActiveTab>('chat');
  const [avatarState, setAvatarState] = useState<AvatarState>('idle');
  const [caption, setCaption] = useState('Standing by, Sir. Backend check ho raha hai...');
  const [windowHidden, setWindowHidden] = useState(false);
  const [windowFocused, setWindowFocused] = useState(true);
  const [fps, setFps] = useState<number>(0);
  const [webglFallbackReason, setWebglFallbackReason] = useState<string | null>(null);
  const [greetNonce, setGreetNonce] = useState(0);
  const [resetPoseNonce, setResetPoseNonce] = useState(0);
  const [cancelFlash, setCancelFlash] = useState(false);
  const [bootDone, setBootDone] = useState(false);

  const [connected, setConnected] = useState(false);
  const [backendVersion, setBackendVersion] = useState<string | null>(null);
  const [connError, setConnError] = useState<string | null>(null);
  const [telemetry, setTelemetry] = useState<{ cpu?: number; ram?: number; availGb?: number }>({});
  const [telemetryRaw, setTelemetryRaw] = useState<Record<string, Record<string, number>> | null>(null);
  const [schedulerInfo, setSchedulerInfo] = useState<Record<string, unknown> | null>(null);

  const [devices, setDevices] = useState<DeviceItem[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [skillsResp, setSkillsResp] = useState<SkillsResponse | null>(null);
  const [capabilityRows, setCapabilityRows] = useState<CapabilityDashboardRow[]>([]);
  const [providers, setProviders] = useState<ProviderCapItem[]>([]);
  const [channels, setChannels] = useState<Array<Record<string, unknown>>>([]);
  const [adapters, setAdapters] = useState<Record<string, unknown> | null>(null);

  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [attachment, setAttachment] = useState<DocumentAttachment | null>(null);
  const [allowCloudChat, setAllowCloudChat] = useState(false);
  const [sending, setSending] = useState(false);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [processingAttachment, setProcessingAttachment] = useState(false);
  const [lastResponseAt, setLastResponseAt] = useState<string | null>(null);
  const [lastPromptText, setLastPromptText] = useState<string | null>(null);
  const [wsStatus, setWsStatus] = useState<string>('disconnected');
  const [chatError, setChatError] = useState<string | null>(null);
  const activeStreamIdRef = useRef<string | null>(null);
  const cloudAutoEnabledRef = useRef(false);
  const streamMetaRef = useRef<{ convId?: string; prov?: string; sourceKind?: string; buffered?: boolean; startAt?: number; ttftMs?: number }>({});

  const updatePrefs = useCallback(async (partial: Partial<DesktopPrefs>) => {
    const next = await jarvisClient.savePrefs(partial);
    setPrefs(next);
    if (
      partial.petAlwaysOnTop !== undefined ||
      partial.petClickThrough !== undefined ||
      partial.petDockEdge !== undefined
    ) {
      await jarvisClient.setPetOptions({
        alwaysOnTop: next.petAlwaysOnTop,
        clickThrough: next.petClickThrough,
        dockEdge: next.petDockEdge,
      });
    }
  }, []);

  const refreshAll = useCallback(async () => {
    const h = await jarvisClient.health();
    if (!h.ok || !h.data?.ok) {
      setConnected(false);
      setBackendVersion(null);
      setConnError(h.message || h.errorCode || 'JARVIS Core backend offline.');
      setAvatarState('offline');
      setCaption('Backend offline ya unreachable hai. Reconnect try karein.');
      return;
    }
    setConnected(true);
    setBackendVersion(h.data.version);
    setConnError(null);

    const [devR, taskR, skillR, capDashR, provR, chR, adR, convR, sysR, schR] = await Promise.all([
      jarvisClient.devices(),
      jarvisClient.listTasks(30),
      jarvisClient.skills(),
      jarvisClient.capabilitiesDashboard(),
      jarvisClient.providersCaps(),
      jarvisClient.channelsStatus(),
      jarvisClient.adaptersStatus(),
      jarvisClient.listConversations(20),
      jarvisClient.systemStatus(),
      jarvisClient.schedulerStatus(),
    ]);

    if (devR.ok && devR.data) setDevices(devR.data.devices || []);
    if (taskR.ok && taskR.data) setTasks(taskR.data.tasks || []);
    if (skillR.ok && skillR.data) setSkillsResp(skillR.data);
    if (capDashR.ok && capDashR.data) setCapabilityRows(capDashR.data.capabilities || []);
    if (provR.ok && provR.data) {
      const plist = provR.data.providers || [];
      setProviders(plist);
      const hasLiveReady = plist.some(
        (p) =>
          p.source_kind === 'live_cloud' &&
          p.enabled !== false &&
          p.configured &&
          p.model_configured &&
          p.model_eligibility === 'verified_free' &&
          p.last_error_code !== 'INVALID_CREDENTIALS',
      );
      if (hasLiveReady && !cloudAutoEnabledRef.current) {
        cloudAutoEnabledRef.current = true;
        setAllowCloudChat(true);
      }
    }
    if (chR.ok && chR.data) setChannels(chR.data.channels || []);
    if (adR.ok && adR.data) setAdapters(adR.data);
    if (convR.ok && convR.data) setConversations(convR.data.conversations || []);
    if (schR.ok && schR.data) setSchedulerInfo(schR.data);
    if (sysR.ok && sysR.data?.status?.telemetry) {
      const tel = sysR.data.status.telemetry;
      setTelemetryRaw(tel);
      setTelemetry({
        cpu: tel.cpu?.cpu_percent,
        ram: tel.ram?.ram_percent,
        availGb: tel.ram?.available_gb,
      });
    }
    setAvatarState((prev) => (prev === 'error' || prev === 'offline' ? 'idle' : prev));
    setCaption((prev) => (prev.includes('offline') || prev.includes('check ho raha') ? `Connected to JARVIS Core v${h.data?.version}. Ready, Sir.` : prev));
  }, []);

  useEffect(() => {
    void (async () => {
      const [m, p] = await Promise.all([jarvisClient.getMeta(), jarvisClient.loadPrefs()]);
      setMeta(m);
      setPrefs(p);
      if (m.wsStatus) setWsStatus(m.wsStatus);
      await refreshAll();
    })();
  }, [refreshAll]);

  useEffect(() => {
    document.documentElement.classList.toggle('theme-light', prefs.theme === 'light');
  }, [prefs.theme]);

  useEffect(() => {
    const t = setTimeout(() => setBootDone(true), 1500);
    const onFocus = () => setWindowFocused(true);
    const onBlur = () => setWindowFocused(false);
    window.addEventListener('focus', onFocus);
    window.addEventListener('blur', onBlur);
    return () => {
      clearTimeout(t);
      window.removeEventListener('focus', onFocus);
      window.removeEventListener('blur', onBlur);
    };
  }, []);

  useEffect(() => {
    void jarvisClient.setPetState(
      !connected ? 'offline' : avatarState,
      prefs.displayMode.toUpperCase(),
      caption,
      tasks.some((t) => t.state === 'running') ? 55 : 0,
    );
  }, [connected, avatarState, prefs.displayMode, caption, tasks]);

  useEffect(() => {
    const unsubVis = window.jarvisApi?.onVisibilityChange?.((hidden) => setWindowHidden(hidden));
    const unsubStop = window.jarvisApi?.onEmergencyStopRequested?.(() => {
      void handleEmergencyStop();
    });
    const unsubPetCmd = window.jarvisApi?.onPetCommand?.((txt) => {
      if (txt.trim()) {
        setActiveTab('chat');
        void handleSendChat(txt.trim());
      }
    });
    const unsubWsStatus = window.jarvisApi?.onWsStatus?.((st) => {
      setWsStatus(st);
      if (st === 'connected') {
        void jarvisClient.listTasks(30).then((r) => {
          if (r.ok && r.data) setTasks(r.data.tasks || []);
        });
      }
    });
    const unsubTaskEv = window.jarvisApi?.onTaskEvent?.(() => {
      void jarvisClient.listTasks(30).then((r) => {
        if (r.ok && r.data) setTasks(r.data.tasks || []);
      });
    });
    const unsubStream = window.jarvisApi?.onStreamEvent?.((ev) => {
      if (!activeStreamIdRef.current || ev.streamId !== activeStreamIdRef.current) return;
      const d = ev.data || {};
      if (ev.event === 'meta') {
        streamMetaRef.current.convId = String(d.conversation_id || '');
        streamMetaRef.current.prov = String(d.provenance || 'model_generated');
        streamMetaRef.current.sourceKind = String(d.source_kind || '');
        streamMetaRef.current.buffered = Boolean(d.buffered);
        if (d.conversation_id) setActiveConversationId(String(d.conversation_id));
        setStreamStatus(d.buffered ? 'Buffered...' : 'Streaming...');
      } else if (ev.event === 'delta') {
        const chunk = String(d.text || '');
        if (streamMetaRef.current.ttftMs === undefined && streamMetaRef.current.startAt) {
          streamMetaRef.current.ttftMs = Math.round(performance.now() - streamMetaRef.current.startAt);
        }
        setMessages((prev) => {
          if (prev.length === 0 || prev[prev.length - 1].role !== 'assistant' || prev[prev.length - 1].message_id !== -999) {
            return [...prev, { message_id: -999, role: 'assistant', content: chunk, provenance: streamMetaRef.current.prov || 'streaming' }];
          }
          const copy = [...prev];
          copy[copy.length - 1] = { ...copy[copy.length - 1], content: copy[copy.length - 1].content + chunk };
          return copy;
        });
      } else if (ev.event === 'done') {
        activeStreamIdRef.current = null;
        setSending(false);
        setStreamStatus(null);
        // TRUTHFUL SEMANTIC STATE: NEVER set 'success' (VERIFIED COMPLETE) for ordinary chat!
        const sem = String(d.semantic_state || 'RESPONSE_READY').toUpperCase();
        if (sem === 'VERIFIED_COMPLETE') setAvatarState('success');
        else if (sem === 'DOCUMENT_ANSWER_READY') setAvatarState('document_answer_ready');
        else if (sem === 'PROVIDER_UNAVAILABLE') setAvatarState('provider_unavailable');
        else if (sem === 'BLOCKED') setAvatarState('blocked');
        else if (sem === 'FAILED') setAvatarState('failed');
        else if (sem === 'UNVERIFIED') setAvatarState('unverified');
        else if (sem === 'CANCELLED') setAvatarState('cancelled');
        else setAvatarState('response_ready');
        if (d.ok !== false) setLastResponseAt(new Date().toLocaleTimeString());
        setCaption(
          sem === 'VERIFIED_COMPLETE'
            ? 'Verified complete with independent evidence.'
            : sem === 'PROVIDER_UNAVAILABLE'
              ? 'Cloud provider unavailable.'
              : sem === 'DOCUMENT_ANSWER_READY'
                ? 'Document answer ready.'
                : sem === 'BLOCKED'
                  ? 'Action blocked by safety/device policy.'
                  : sem === 'FAILED'
                    ? 'Request failed — check details.'
                    : 'Response ready.',
        );
        const srcTag = streamMetaRef.current.sourceKind && streamMetaRef.current.sourceKind !== 'local_deterministic' && streamMetaRef.current.sourceKind !== 'live_cloud'
          ? ` • ${streamMetaRef.current.sourceKind}`
          : '';
        setMessages((prev) =>
          prev.map((m) =>
            m.message_id === -999
              ? {
                  ...m,
                  message_id: Date.now(),
                  provenance: `${String(d.provenance || streamMetaRef.current.prov || 'jarvis')}${srcTag}${streamMetaRef.current.ttftMs ? ` • TTFT ${streamMetaRef.current.ttftMs}ms` : ''}${streamMetaRef.current.buffered ? ' • buffered' : ' • stream'}`,
                }
              : m,
          ),
        );
        void refreshAll();
      } else if (ev.event === 'cancelled') {
        activeStreamIdRef.current = null;
        setSending(false);
        setStreamStatus(null);
        setAvatarState('cancelled');
        setCaption('Generation stopped by user.');
        setMessages((prev) =>
          prev.map((m) =>
            m.message_id === -999 ? { ...m, message_id: Date.now(), provenance: 'cancelled_partial' } : m,
          ),
        );
      } else if (ev.event === 'error') {
        activeStreamIdRef.current = null;
        setSending(false);
        setStreamStatus(null);
        const msg = String(d.message || d.code || 'Stream error');
        setChatError(msg);
        setAvatarState('provider_unavailable');
        setCaption(msg);
        setMessages((prev) => [
          ...prev.map((m) => (m.message_id === -999 ? { ...m, message_id: Date.now(), provenance: 'partial_error' } : m)),
          { role: 'assistant', content: `Sir, provider error (${String(d.code || 'ERR')}): ${msg}`, provenance: 'provider_error' },
        ]);
      }
    });
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey && !e.altKey && !e.shiftKey) {
        if (e.key === '1') setActiveTab('chat');
        else if (e.key === '2') setActiveTab('tasks');
        else if (e.key === '3') setActiveTab('memory');
        else if (e.key === '4') setActiveTab('skills');
        else if (e.key === '5') setActiveTab('settings');
        else if (e.key === '6') setActiveTab('hud');
      } else if (e.key === 'Escape' && prefs.displayMode === 'focus') {
        void updatePrefs({ displayMode: 'hud' });
      }
    };
    window.addEventListener('keydown', onKey);
    return () => {
      unsubVis?.();
      unsubStop?.();
      unsubPetCmd?.();
      unsubWsStatus?.();
      unsubTaskEv?.();
      unsubStream?.();
      window.removeEventListener('keydown', onKey);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prefs.displayMode, updatePrefs]);

  // Polling fallback ONLY when real-time WS /ws/tasks is disconnected
  useEffect(() => {
    if (windowHidden || wsStatus === 'connected') return;
    const timer = setInterval(() => {
      if (connected) {
        void jarvisClient.listTasks(30).then((r) => {
          if (r.ok && r.data) setTasks(r.data.tasks || []);
        });
      }
    }, 15000);
    return () => clearInterval(timer);
  }, [connected, windowHidden, wsStatus]);

  const handleEmergencyStop = async () => {
    setAvatarState('cancelled');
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
    setAvatarState('thinking');
    setCaption(attachment ? `Reading ${attachment.filename}...` : `Processing (${prefs.defaultTarget})...`);
    if (!attachment) setLastPromptText(text);

    const userMsg: ConversationMessage = {
      role: 'user',
      content: attachment ? `[${attachment.filename}] ${text}` : text,
      provenance: 'current_request',
    };
    setMessages((prev) => [...prev, userMsg]);

    try {
      if (attachment) {
        setProcessingAttachment(true);
        const docRes = await jarvisClient.analyzeDocument(attachment.filename, attachment.contentBase64, text);
        setProcessingAttachment(false);
        if (!docRes.ok || !docRes.data) {
          const msg = docRes.message || docRes.errorCode || 'Document analysis failed.';
          setChatError(msg);
          setAvatarState('failed');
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
        // DOCUMENT_ANSWER_READY — NEVER VERIFIED COMPLETE!
        setAvatarState(d.found === false ? 'idle' : 'document_answer_ready');
        setLastResponseAt(new Date().toLocaleTimeString());
        setCaption(`Document '${d.filename}' answer ready (${d.retrieval_method || 'deterministic'}).`);
        setMessages((prev) => [...prev, { role: 'assistant', content: replyText, provenance: 'document_content' }]);
        return;
      }

      // Prefer genuine progressive SSE streaming through Electron IPC when available
      if (!attachment && window.jarvisApi?.startChatStream) {
        const sid = jarvisClient.makeReqId('stream');
        activeStreamIdRef.current = sid;
        streamMetaRef.current = { startAt: performance.now() };
        setStreamStatus('Connecting...');
        const startRes = await window.jarvisApi.startChatStream({
          streamId: sid,
          text,
          conversation_id: activeConversationId || undefined,
          target: prefs.defaultTarget,
          allow_cloud_chat: allowCloudChat,
        });
        if (!startRes.ok) {
          activeStreamIdRef.current = null;
          setSending(false);
          setStreamStatus(null);
          setChatError(startRes.errorCode || 'STREAM_START_FAILED');
          setAvatarState('failed');
        }
        return;
      }

      const res = await jarvisClient.sendChat(text, prefs.defaultTarget, activeConversationId, allowCloudChat);
      if (!res.ok || !res.data) {
        const msg = res.message || res.errorCode || 'Backend request failed.';
        setChatError(msg);
        if (res.errorCode === 'OFFLINE') setConnected(false);
        setAvatarState(res.errorCode === 'OFFLINE' ? 'offline' : 'failed');
        setCaption(msg);
        setMessages((prev) => [...prev, { role: 'assistant', content: `Sir, request fail hua (${res.errorCode || 'ERR'}): ${msg}`, provenance: 'error' }]);
        return;
      }

      const data = res.data;
      setActiveConversationId(data.conversation_id);
      setMessages((prev) => [...prev, { role: 'assistant', content: data.reply, provenance: data.provenance }]);
      setAvatarState(data.semantic_state === 'VERIFIED_COMPLETE' ? 'success' : (data.ok ? 'response_ready' : 'failed'));
      if (data.ok) setLastResponseAt(new Date().toLocaleTimeString());
      setCaption(data.reply.slice(0, 120));
      void refreshAll();
    } finally {
      setProcessingAttachment(false);
      if (!activeStreamIdRef.current) setSending(false);
    }
  };

  const handleRenameConversation = async (convId: string, title: string): Promise<boolean> => {
    const res = await jarvisClient.renameConversation(convId, title);
    if (!res.ok) {
      setChatError(res.message || 'Rename failed.');
      return false;
    }
    await refreshAll();
    return true;
  };

  const handleRetryLast = async () => {
    if (lastPromptText && !sending) {
      await handleSendChat(lastPromptText);
    }
  };

  const webglProbe = useRef(detectWebGLSupport());
  const rendererChoice = chooseAvatarRenderer({
    preference: prefs.rendererPreference,
    lowResourceMode: prefs.lowResourceMode,
    webglSupported: webglProbe.current.supported,
    webglFailed: Boolean(webglFallbackReason),
    softwareRenderer: webglProbe.current.softwareRenderer,
  });

  const effectiveAvatarState: AvatarState = !connected
    ? 'offline'
    : windowHidden
      ? 'sleeping'
      : cancelFlash
        ? 'cancelled'
        : sending && streamStatus
          ? 'streaming'
          : tasks.some((t) => t.state === 'awaiting_approval')
            ? 'waiting_approval'
            : tasks.some((t) => t.state === 'running')
              ? 'executing'
              : !bootDone && avatarState === 'idle'
                ? 'boot'
                : avatarState;

  const handleStopStream = async () => {
    const sid = activeStreamIdRef.current;
    if (sid && window.jarvisApi?.stopChatStream) {
      await window.jarvisApi.stopChatStream(sid);
    }
    setCancelFlash(true);
    setTimeout(() => setCancelFlash(false), 1200);
  };

  const handleRunQuickCommand = async (text: string, label: string) => {
    setAvatarState('executing');
    setCaption(`Executing ${label} on ${prefs.defaultTarget}...`);
    const res = await jarvisClient.sendCommand(text, prefs.defaultTarget);
    if (!res.ok || !res.data) {
      setAvatarState('failed');
      setCaption(`${label} failed: ${res.message || res.errorCode}`);
      return;
    }
    const ev = res.data.task?.evidence;
    const isVerified = res.data.task?.state === 'completed' && ev?.passed === true;
    setAvatarState(isVerified ? 'success' : (res.data.task?.state === 'blocked' ? 'blocked' : (res.data.ok ? 'response_ready' : 'unverified')));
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
          <span className={`pill mono ${wsStatus === 'connected' ? 'pill-ok' : ''}`} data-testid="ws-badge">
            WS: {wsStatus.toUpperCase()}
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
            data-testid="layout-mode-select"
            className="select-sm"
            value={prefs.displayMode}
            onChange={(e) => void updatePrefs({ displayMode: e.target.value as DisplayMode })}
          >
            <option value="hud">HUD</option>
            <option value="focus">Focus</option>
            <option value="cockpit">Cockpit</option>
            <option value="minimal">Minimal</option>
            <option value="conversation">Conversation</option>
            <option value="companion">Companion</option>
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
            ['hud', 'HUD'],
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
          <AvatarHost
            rendererPreference={prefs.rendererPreference}
            state={effectiveAvatarState}
            caption={caption}
            lowResourceMode={prefs.lowResourceMode}
            reducedMotion={Boolean(prefs.reducedMotion)}
            windowHidden={windowHidden}
            windowFocused={windowFocused}
            theme={prefs.theme}
            audioLevel={0}
            micActive={false}
            taskProgressPct={tasks.some((t) => t.state === 'running') ? 55 : 0}
            greetNonce={greetNonce}
            resetPoseNonce={resetPoseNonce}
            onWebGLFallback={(reason) => setWebglFallbackReason(reason)}
            onFpsSample={setFps}
            onInteract={() => {
              if (!connected) void refreshAll();
              else if (prefs.displayMode === 'focus') void updatePrefs({ displayMode: 'hud' });
              else {
                setActiveTab('chat');
                setTimeout(() => {
                  const el = document.querySelector('[data-testid="chat-input"]') as HTMLTextAreaElement | null;
                  el?.focus();
                }, 40);
              }
            }}
          />
          <div className="telemetry-strip">
            <span className="pill mono" data-testid="renderer-badge">
              {rendererChoice.renderer === 'robot-3d' ? '3D Robot' : '2D Orb'}
            </span>
            <span className="pill mono">Target: {prefs.defaultTarget}</span>
            <span className="pill mono">Mode: {prefs.displayMode.toUpperCase()}</span>
            <span className="pill mono">Camera: {meta.privacy.privateCamera}</span>
            {fps > 0 && rendererChoice.renderer === 'robot-3d' && (
              <span className="pill mono" data-testid="fps-badge">{fps} FPS</span>
            )}
            {skillsResp && (
              <span className="pill mono">
                Skills: {skillsResp.full_capability_ready_count}/{skillsResp.total} Full
              </span>
            )}
          </div>
        </main>

        <aside className="right-panel">
          {activeTab === 'hud' && (
            <HudOverviewPanel
              meta={meta}
              connected={connected}
              telemetryRaw={telemetryRaw}
              devices={devices}
              tasks={tasks}
              providers={providers}
              schedulerInfo={schedulerInfo}
              onRefresh={refreshAll}
              onOpenConfig={() => setActiveTab('settings')}
              onEmergencyStop={handleEmergencyStop}
            />
          )}
          {activeTab === 'chat' && (
            <ChatPanel
              messages={messages}
              conversations={conversations}
              activeConversationId={activeConversationId}
              target={prefs.defaultTarget}
              sending={sending}
              processingAttachment={processingAttachment}
              errorBanner={chatError}
              attachment={attachment}
              allowCloudChat={allowCloudChat}
              providers={providers}
              lastResponseAt={lastResponseAt}
              onToggleCloudChat={setAllowCloudChat}
              onAttach={setAttachment}
              onSend={handleSendChat}
              onRetryLast={handleRetryLast}
              onStopStream={handleStopStream}
              streamStatus={streamStatus}
              onSelectConversation={handleSelectConversation}
              onRenameConversation={handleRenameConversation}
              onNewConversation={() => {
                setActiveConversationId(null);
                setMessages([]);
                setChatError(null);
              }}
              onValidationError={(msg) => {
                setChatError(msg);
                setAvatarState('error');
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
              capabilityRows={capabilityRows}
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
              activeRendererLabel={rendererChoice.renderer === 'robot-3d' ? 'Original 3D Robot (Three.js)' : '2D Canvas Orb (Fallback)'}
              fps={fps}
              webglFallbackReason={webglFallbackReason}
              onUpdatePrefs={updatePrefs}
              onTogglePet={handleTogglePet}
              onReconnect={refreshAll}
              onEmergencyStop={handleEmergencyStop}
              onResetPose={() => setResetPoseNonce((n) => n + 1)}
              onGreetRobot={() => setGreetNonce((n) => n + 1)}
            />
          )}
        </aside>
      </div>
    </div>
  );
}
