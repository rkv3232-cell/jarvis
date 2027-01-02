import { useCallback, useEffect, useRef, useState } from 'react';
import { AvatarHost } from './components/avatar/AvatarHost';
import type { AvatarState } from './components/avatar/types';
import { chooseAvatarRenderer, detectWebGLSupport } from './components/avatar/AvatarPerformanceManager';
import { ChatPanel } from './components/panels/ChatPanel';
import { HudOverviewPanel } from './components/panels/HudOverviewPanel';
import { TasksPanel } from './components/panels/TasksPanel';
import { MemorySkillsPanel } from './components/panels/MemorySkillsPanel';
import { SettingsPanel } from './components/panels/SettingsPanel';
import { ComputerControlPanel } from './components/panels/ComputerControlPanel';
import { useVoiceController } from './voice/voiceController';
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
  PrivacyMode,
  ProviderCapItem,
  SkillsResponse,
  TargetDevice,
  TaskItem,
} from './types';

const DEFAULT_META: DesktopMeta = {
  isElectron: false,
  desktopVersion: '1.0.0-rc4',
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
  privacyMode: 'local_only', // NEVER auto-enabled by cloud provider availability!
  includeSafeHistory: false,
  manualModel: '',
  voiceEnabled: false,
  ttsOutputMode: 'short_summary',
  ttsVoiceId: '',
  ttsRate: 0,
  ttsVolume: 0.85,
  explicitAudioConsent: false,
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
  const [caption, setCaption] = useState('Standing by. Backend check ho raha hai...');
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
  const [sending, setSending] = useState(false);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [processingAttachment, setProcessingAttachment] = useState(false);
  const [lastResponseAt, setLastResponseAt] = useState<string | null>(null);
  const [lastPromptText, setLastPromptText] = useState<string | null>(null);
  const [wsStatus, setWsStatus] = useState<string>('disconnected');
  const [chatError, setChatError] = useState<string | null>(null);
  const activeStreamIdRef = useRef<string | null>(null);
  const streamMetaRef = useRef<{
    convId?: string;
    prov?: string;
    sourceKind?: string;
    providerId?: string;
    model?: string;
    buffered?: boolean;
    startAt?: number;
    ttftMs?: number;
    privacyMode?: string;
    sentCount?: number;
    excludedSources?: string[];
    routeReason?: string;
  }>({});

  const privacyMode: PrivacyMode = prefs.privacyMode || 'local_only';
  const includeSafeHistory = Boolean(prefs.includeSafeHistory);
  const manualModel = prefs.manualModel || '';

  const voice = useVoiceController({
    connected,
    privacyMode,
    ttsOutputMode: prefs.ttsOutputMode || 'short_summary',
    ttsVoiceId: prefs.ttsVoiceId || '',
    ttsRate: prefs.ttsRate ?? 0,
    ttsVolume: prefs.ttsVolume ?? 0.85,
    explicitAudioConsent: Boolean(prefs.explicitAudioConsent),
  });
  const autoSpeakRef = useRef({ enabled: false, mode: 'short_summary' as string, speak: voice.speakText });
  autoSpeakRef.current = {
    enabled: Boolean(prefs.voiceEnabled),
    mode: prefs.ttsOutputMode || 'short_summary',
    speak: voice.speakText,
  };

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
    // PRIVACY FIX (v0.9.0): NEVER auto-enable Cloud AI when a live provider is detected!
    if (provR.ok && provR.data) setProviders(provR.data.providers || []);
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
    setCaption((prev) => (prev.includes('offline') || prev.includes('check ho raha') ? `Connected to JARVIS Core v${h.data?.version}. Ready.` : prev));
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
        const pa = (d.privacy_audit || {}) as Record<string, unknown>;
        const rd = (d.routing_decision || {}) as Record<string, unknown>;
        streamMetaRef.current.convId = String(d.conversation_id || '');
        streamMetaRef.current.prov = String(d.provenance || 'model_generated');
        streamMetaRef.current.sourceKind = String(d.source_kind || '');
        streamMetaRef.current.providerId = d.provider_id ? String(d.provider_id) : (pa.target_provider ? String(pa.target_provider) : undefined);
        streamMetaRef.current.model = d.model ? String(d.model) : (rd.selected_model ? String(rd.selected_model) : undefined);
        streamMetaRef.current.buffered = Boolean(d.buffered);
        streamMetaRef.current.privacyMode = pa.privacy_mode ? String(pa.privacy_mode) : undefined;
        streamMetaRef.current.sentCount = typeof pa.sent_message_count === 'number' ? pa.sent_message_count : undefined;
        streamMetaRef.current.excludedSources = Array.isArray(pa.excluded_sources) ? pa.excluded_sources.map(String) : undefined;
        streamMetaRef.current.routeReason = rd.reason ? String(rd.reason) : undefined;
        if (d.conversation_id) setActiveConversationId(String(d.conversation_id));
        setStreamStatus(d.buffered ? 'Processing...' : 'Streaming...');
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
                  ? 'Blocked by privacy or safety policy.'
                  : sem === 'FAILED'
                    ? 'Request failed — check details.'
                    : 'Response ready.',
        );
        const sm = streamMetaRef.current;
        let finalReplyText = '';
        setMessages((prev) =>
          prev.map((m) => {
            if (m.message_id === -999) {
              finalReplyText = m.content;
              return {
                ...m,
                message_id: Date.now(),
                provenance: String(d.provenance || sm.prov || 'jarvis_core'),
                sourceKind: String(d.source_kind || sm.sourceKind || ''),
                providerId: d.provider_id ? String(d.provider_id) : sm.providerId,
                model: d.model ? String(d.model) : sm.model,
                ttftMs: sm.ttftMs,
                buffered: sm.buffered,
                privacyMode: sm.privacyMode,
                sentCount: sm.sentCount,
                excludedSources: sm.excludedSources,
                routeReason: sm.routeReason,
              };
            }
            return m;
          }),
        );
        if (d.ok !== false && finalReplyText && autoSpeakRef.current.enabled && autoSpeakRef.current.mode !== 'text_only') {
          void autoSpeakRef.current.speak(finalReplyText, { isVoiceCommand: false });
        }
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
          {
            role: 'assistant',
            content: `Cloud provider error (${String(d.code || 'ERR')}): ${msg}`,
            provenance: 'provider_error',
            providerId: d.provider_id ? String(d.provider_id) : undefined,
          },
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
    setCaption('Emergency stop triggered — cancelling active JARVIS tasks, voice & computer actions...');
    await Promise.allSettled([voice.interruptAndReset(), jarvisClient.computerCancelAll()]);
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
    setCaption(attachment ? `Reading ${attachment.filename} locally...` : `Processing (${privacyMode})...`);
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
          setMessages((prev) => [...prev, { role: 'assistant', content: `Document error: ${msg}`, provenance: 'error' }]);
          return;
        }
        const d = docRes.data;
        const replyLines = [d.answer || 'No matching answer found in document.'];
        if (d.evidence_ref) replyLines.push(`(ref: ${d.evidence_ref})`);
        if (d.injection_detected) replyLines.push('[Note: untrusted prompt-injection text ignored]');
        setAttachment(null);
        setAvatarState(d.found === false ? 'idle' : 'document_answer_ready');
        setLastResponseAt(new Date().toLocaleTimeString());
        setCaption(`Document '${d.filename}' answer ready.`);
        setMessages((prev) => [...prev, { role: 'assistant', content: replyLines.join('\n'), provenance: 'document_content' }]);
        return;
      }

      const allowCloud = privacyMode === 'cloud_chat';
      if (window.jarvisApi?.startChatStream) {
        const sid = jarvisClient.makeReqId('stream');
        activeStreamIdRef.current = sid;
        streamMetaRef.current = { startAt: performance.now(), privacyMode };
        setStreamStatus('Connecting...');
        const startRes = await window.jarvisApi.startChatStream({
          streamId: sid,
          text,
          conversation_id: activeConversationId || undefined,
          target: prefs.defaultTarget,
          allow_cloud_chat: allowCloud,
          privacy_mode: privacyMode,
          include_safe_history: includeSafeHistory,
          manual_model: manualModel || undefined,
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

      const res = await jarvisClient.sendChat(text, prefs.defaultTarget, activeConversationId, allowCloud, undefined, {
        privacyMode,
        includeSafeHistory,
        manualModel: manualModel || undefined,
      });
      if (!res.ok || !res.data) {
        const msg = res.message || res.errorCode || 'Backend request failed.';
        setChatError(msg);
        if (res.errorCode === 'OFFLINE') setConnected(false);
        setAvatarState(res.errorCode === 'OFFLINE' ? 'offline' : 'failed');
        setCaption(msg);
        setMessages((prev) => [...prev, { role: 'assistant', content: `Request fail hua (${res.errorCode || 'ERR'}): ${msg}`, provenance: 'error' }]);
        return;
      }

      const data = res.data;
      setActiveConversationId(data.conversation_id);
      setMessages((prev) => [...prev, { role: 'assistant', content: data.reply, provenance: data.provenance, privacyMode }]);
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
    if (lastPromptText && !sending) await handleSendChat(lastPromptText);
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
        : voice.micActive
          ? 'listening'
          : voice.playbackActive && !voice.playbackPaused
            ? 'speaking'
            : sending && streamStatus
              ? 'streaming'
              : tasks.some((t) => t.state === 'awaiting_approval')
                ? 'waiting_approval'
                : tasks.some((t) => t.state === 'running')
                  ? 'executing'
                  : !bootDone && avatarState === 'idle'
                    ? 'boot'
                    : privacyMode === 'private_session' && avatarState === 'idle'
                      ? 'private_session'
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
            ['control', 'Ctrl'],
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
            audioLevel={voice.audioLevel}
            micActive={voice.micActive}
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
            <span className="pill mono">Privacy: {privacyMode.toUpperCase()}</span>
            <span className="pill mono">Camera: {meta.privacy.privateCamera}</span>
            {fps > 0 && rendererChoice.renderer === 'robot-3d' && (
              <span className="pill mono" data-testid="fps-badge">{fps} FPS</span>
            )}
          </div>
        </main>

        <aside className="right-panel">
          {activeTab === 'hud' && (
            <HudOverviewPanel
              meta={meta}
              connected={connected}
              privacyMode={privacyMode}
              manualModel={manualModel}
              telemetryRaw={telemetryRaw}
              devices={devices}
              tasks={tasks}
              providers={providers}
              schedulerInfo={schedulerInfo}
              onChangeManualModel={(m) => void updatePrefs({ manualModel: m })}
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
              privacyMode={privacyMode}
              includeSafeHistory={includeSafeHistory}
              manualModel={manualModel}
              providers={providers}
              lastResponseAt={lastResponseAt}
              onChangePrivacyMode={(mode) => {
                void updatePrefs({ privacyMode: mode });
                if (mode === 'private_session') {
                  setAvatarState('private_session');
                  setCaption('Private Session active — content local hi rahega.');
                } else if (avatarState === 'private_session') {
                  setAvatarState('idle');
                  setCaption(`Privacy mode: ${mode}. Ready.`);
                }
              }}
              onToggleSafeHistory={(next) => void updatePrefs({ includeSafeHistory: next })}
              onAttach={setAttachment}
              onSend={handleSendChat}
              onRetryLast={handleRetryLast}
              onRegenerateLast={handleRetryLast}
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
              voiceState={voice.voiceState}
              micActive={voice.micActive}
              micLevel={voice.micLevel}
              audioLevel={voice.audioLevel}
              playbackActive={voice.playbackActive}
              playbackPaused={voice.playbackPaused}
              explicitAudioConsent={Boolean(prefs.explicitAudioConsent)}
              transcriptDraft={voice.transcriptDraft}
              voiceError={voice.voiceError}
              onChangeTranscriptDraft={voice.setTranscriptDraft}
              onClearTranscript={voice.clearTranscript}
              onStartMic={voice.startMic}
              onStopMic={voice.stopMic}
              onCancelMic={voice.cancelMic}
              onSpeakMessage={(txt) => voice.speakText(txt, { forceSpeak: true, isVoiceCommand: true }).then(() => undefined)}
              onStopPlayback={voice.stopPlayback}
              onTogglePausePlayback={voice.togglePausePlayback}
              micPermissionDenied={voice.micPermissionDenied}
              sttReady={voice.voiceStatus?.live_stt_status === 'READY'}
              ttsReady={voice.voiceStatus?.tts_status === 'SYSTEM_NATIVE_READY'}
            />
          )}
          {activeTab === 'control' && (
            <ComputerControlPanel
              connected={connected}
              targetDevice={prefs.defaultTarget}
              onStateHint={(st, cap) => {
                setAvatarState(st);
                setCaption(cap);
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
              voiceState={voice.voiceState}
              voiceStatus={voice.voiceStatus}
              mics={voice.mics}
              selectedMicId={voice.selectedMicId}
              playbackActive={voice.playbackActive}
              lastAudioMeta={voice.lastAudioMeta}
              voiceError={voice.voiceError}
              onSelectMic={voice.setSelectedMicId}
              onRefreshMics={voice.refreshMics}
              onRefreshVoiceStatus={voice.refreshVoiceStatus}
              onTestVoice={() =>
                voice
                  .speakText('Namaste Sir, main JARVIS hoon. OS-native voice playback aur 3D audio sync kaam kar raha hai.', {
                    forceSpeak: true,
                    isVoiceCommand: true,
                  })
                  .then(() => undefined)
              }
              onStopPlayback={voice.stopPlayback}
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
