import type {
  ApiEnvelope,
  CapabilityDashboardResponse,
  ChatResult,
  ConversationItem,
  ConversationMessage,
  DesktopMeta,
  DesktopPrefs,
  DeviceItem,
  DocumentQAResult,
  FreeModelsResponse,
  HealthInfo,
  MemorySearchItem,
  ModelRegistryResponse,
  PrivacyMode,
  ProviderCapItem,
  TTSOutputMode,
  VoiceSpeakResponse,
  VoiceStatusResponse,
  ProviderConfigResponse,
  ReadyInfo,
  SkillsResponse,
  TargetDevice,
  TaskEvent,
  TaskItem,
} from '../types';

function makeReqId(prefix = 'ui'): string {
  const rand = Math.random().toString(16).slice(2, 10);
  return `${prefix}-${Date.now().toString(36)}-${rand}`;
}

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
  privacyMode: 'local_only',
  includeSafeHistory: false,
  manualModel: '',
  petEnabled: false,
  petAlwaysOnTop: true,
  petClickThrough: false,
  petDockEdge: 'none',
};

async function callApi<T = Record<string, unknown>>(
  method: 'GET' | 'POST',
  apiPath: string,
  body?: unknown,
  opts?: { timeoutMs?: number; requestId?: string },
): Promise<ApiEnvelope<T>> {
  const requestId = opts?.requestId || makeReqId('req');
  if (window.jarvisApi?.isElectron) {
    return window.jarvisApi.apiRequest<T>({
      method,
      apiPath,
      body,
      timeoutMs: opts?.timeoutMs ?? 15000,
      requestId,
    });
  }
  // Browser-only fallback (no secrets ever stored in renderer)
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), opts?.timeoutMs ?? 12000);
  try {
    const resp = await fetch(`${DEFAULT_META.brainUrl}${apiPath}`, {
      method,
      headers: {
        'X-Request-ID': requestId,
        ...(body !== undefined && method !== 'GET' ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body !== undefined && method !== 'GET' ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
    const text = await resp.text();
    let data: T | undefined;
    try {
      data = text ? (JSON.parse(text) as T) : undefined;
    } catch {
      data = undefined;
    }
    if (!resp.ok) {
      return {
        ok: false,
        status: resp.status,
        errorCode: resp.status === 401 ? 'AUTH_FAILED' : resp.status === 503 ? 'AUTH_REQUIRED' : 'HTTP_ERROR',
        requestId,
        data,
        message: `HTTP ${resp.status}`,
      };
    }
    return { ok: true, status: resp.status, requestId, data };
  } catch {
    return { ok: false, status: 0, errorCode: 'OFFLINE', requestId, message: 'Backend offline.' };
  } finally {
    clearTimeout(timer);
  }
}

export const jarvisClient = {
  makeReqId,

  async getMeta(): Promise<DesktopMeta> {
    if (window.jarvisApi?.isElectron) return window.jarvisApi.getMeta();
    return DEFAULT_META;
  },

  async loadPrefs(): Promise<DesktopPrefs> {
    if (window.jarvisApi?.isElectron) return window.jarvisApi.loadPrefs();
    try {
      const raw = localStorage.getItem('jarvis_v06_prefs');
      if (!raw) return DEFAULT_PREFS;
      const p = JSON.parse(raw) as Partial<DesktopPrefs>;
      return { ...DEFAULT_PREFS, ...p };
    } catch {
      return DEFAULT_PREFS;
    }
  },

  async savePrefs(partial: Partial<DesktopPrefs>): Promise<DesktopPrefs> {
    if (window.jarvisApi?.isElectron) return window.jarvisApi.savePrefs(partial);
    const cur = await this.loadPrefs();
    const next = { ...cur, ...partial };
    try {
      localStorage.setItem('jarvis_v06_prefs', JSON.stringify(next));
    } catch {
      // ignore storage quota errors
    }
    return next;
  },

  togglePet(show: boolean) {
    if (window.jarvisApi?.isElectron) return window.jarvisApi.togglePet(show);
    return Promise.resolve({ ok: false, open: false });
  },

  setPetState(state: string, mode: string, caption?: string, progressPct?: number) {
    if (window.jarvisApi?.isElectron) return window.jarvisApi.setPetState({ state, mode, caption, progressPct });
    return Promise.resolve({ ok: false });
  },

  setPetOptions(opts: { alwaysOnTop?: boolean; clickThrough?: boolean; dockEdge?: 'none' | 'left' | 'right' }) {
    if (window.jarvisApi?.setPetOptions) return window.jarvisApi.setPetOptions(opts);
    return Promise.resolve({ ok: false });
  },

  pickDocument(): Promise<{
    ok: boolean;
    cancelled?: boolean;
    filename?: string;
    sizeBytes?: number;
    contentBase64?: string;
    errorCode?: string;
    message?: string;
  }> {
    if (window.jarvisApi?.isElectron) return window.jarvisApi.pickDocument();
    return Promise.resolve({ ok: false, cancelled: true });
  },

  emergencyStop(): Promise<{ ok: boolean; cancelledCount: number; errorCode?: string; message?: string }> {
    if (window.jarvisApi?.isElectron) return window.jarvisApi.emergencyStop();
    return Promise.resolve({ ok: false, cancelledCount: 0, message: 'Electron required for emergency stop IPC.' });
  },

  health: () => callApi<HealthInfo>('GET', '/health', undefined, { timeoutMs: 4000 }),
  ready: () => callApi<ReadyInfo>('GET', '/ready', undefined, { timeoutMs: 5000 }),
  version: () => callApi<{ version: string; prd: string; no_local_models: boolean }>('GET', '/api/version'),
  systemStatus: () => callApi<{ ok: boolean; status?: { telemetry?: Record<string, Record<string, number>> } }>('GET', '/api/system/status'),
  devices: () => callApi<{ count: number; devices: DeviceItem[] }>('GET', '/api/devices'),
  skills: () => callApi<SkillsResponse>('GET', '/api/skills'),
  providersCaps: () => callApi<{ paid_usage_enabled: boolean; secret_storage_backend?: string; providers: ProviderCapItem[] }>('GET', '/api/providers/capabilities'),
  providersConfig: () => callApi<ProviderConfigResponse>('GET', '/api/providers/config'),
  configureProvider: (payload: {
    provider_id: string;
    api_key?: string;
    model?: string;
    model_eligibility?: 'verified_free' | 'unknown' | 'paid';
    enabled?: boolean;
    priority?: number;
    free_tier_only?: boolean;
  }) => callApi<{ ok: boolean; provider_id: string; key_updated: boolean; secret_storage_backend: string; providers: ProviderCapItem[] }>('POST', '/api/providers/configure', payload),
  removeProviderKey: (providerId: string, confirmed: boolean) =>
    callApi<{ ok: boolean; provider_id: string; deleted: boolean }>('POST', `/api/providers/${encodeURIComponent(providerId)}/remove-key`, { confirmed }),
  discoverProviderModels: (providerId: string) =>
    callApi<{ ok: boolean; provider_id: string; models: string[]; latency_ms?: number; error_code?: string; message?: string }>('POST', `/api/providers/${encodeURIComponent(providerId)}/discover`),
  testProviderConnection: (providerId: string) =>
    callApi<{ ok: boolean; provider_id: string; latency_ms?: number; model_count?: number; source_kind?: string; error_code?: string; message?: string }>('POST', `/api/providers/${encodeURIComponent(providerId)}/test-connection`),
  testProviderGeneration: (providerId: string) =>
    callApi<{ ok: boolean; provider_id: string; model?: string; source_kind?: string; latency_ms?: number; last_success_at?: string; sample_reply?: string; error_code?: string; message?: string }>('POST', `/api/providers/${encodeURIComponent(providerId)}/test-generation`),
  capabilitiesDashboard: () => callApi<CapabilityDashboardResponse>('GET', '/api/capabilities/dashboard'),
  freeModels: (providerId = 'openrouter_cloud') =>
    callApi<FreeModelsResponse>('GET', `/api/providers/free-models?provider_id=${encodeURIComponent(providerId)}`),
  modelRegistry: () => callApi<ModelRegistryResponse>('GET', '/api/models/registry'),
  voiceStatus: () => callApi<VoiceStatusResponse>('GET', '/api/voice/status'),
  voiceSpeak: (payload: {
    text: string;
    tts_provider_id?: string;
    voice_id?: string;
    rate?: number;
    output_mode?: TTSOutputMode;
    is_voice_command?: boolean;
    privacy_mode?: PrivacyMode;
    explicit_audio_consent?: boolean;
  }) => callApi<VoiceSpeakResponse>('POST', '/api/voice/speak', payload, { timeoutMs: 25000 }),
  voiceTranscribe: (payload: {
    audio_base64: string;
    stt_provider_id?: string;
    language_hint?: string;
    privacy_mode?: PrivacyMode;
    explicit_audio_consent?: boolean;
    one_shot_private_approval?: boolean;
  }) => callApi<{ ok: boolean; error_code?: string; message?: string; stt?: { text?: string; normalized_text?: string } }>('POST', '/api/voice/transcribe', payload, { timeoutMs: 25000 }),
  voiceCancel: () => callApi<{ ok: boolean; cancelled_turn_id: number }>('POST', '/api/voice/cancel'),
  computerStatus: () => callApi<Record<string, unknown>>('GET', '/api/computer/status'),
  computerWindows: () => callApi<{ count: number; windows: Array<{ hwnd: number; pid: number; process_name: string; title: string; class_name: string; width: number; height: number; protected: boolean; protection_reason?: string; is_minimized: boolean }> }>('GET', '/api/computer/windows'),
  computerWindowControls: (hwnd: number) => callApi<{ ok: boolean; hwnd: number; title: string; count: number; error_code?: string; controls: Array<{ hwnd: number; role: string; name: string; class_name: string; enabled: boolean }> }>('GET', `/api/computer/windows/${hwnd}/controls`),
  computerWindowA11y: (hwnd: number) => callApi<{ ok: boolean; title?: string; source?: string; is_visual_understanding?: boolean; summary?: string; error_code?: string }>('GET', `/api/computer/windows/${hwnd}/a11y`),
  computerWindowAction: (hwnd: number, action: 'focus' | 'minimize' | 'maximize' | 'restore') => callApi<{ ok: boolean; action?: string; error_code?: string; message?: string }>('POST', '/api/computer/window-action', { hwnd, action }),
  computerTelemetry: () => callApi<Record<string, unknown>>('GET', '/api/computer/telemetry'),
  computerCaptureWindow: (hwnd: number) => callApi<{ ok: boolean; frame_id?: string; title?: string; width?: number; height?: number; sha256?: string; timestamp?: string; preview_base64?: string; cloud_vision_status?: string; error_code?: string; message?: string }>('POST', '/api/computer/capture', { hwnd, explicit_window_selected: true, one_shot_only: true }, { timeoutMs: 20000 }),
  computerCropFrame: (frameId: string, x: number, y: number, width: number, height: number) => callApi<{ ok: boolean; frame_id?: string; width?: number; height?: number; sha256?: string; preview_base64?: string; error_code?: string }>('POST', '/api/computer/capture/crop', { frame_id: frameId, x, y, width, height }),
  computerDiscardFrame: (frameId: string) => callApi<{ ok: boolean; discarded: boolean }>('POST', `/api/computer/capture/${encodeURIComponent(frameId)}/discard`),
  computerPause: () => callApi<{ ok: boolean; paused: boolean }>('POST', '/api/computer/pause'),
  computerResume: () => callApi<{ ok: boolean; paused: boolean }>('POST', '/api/computer/resume'),
  computerRunWorkflow: (name: string, markerText?: string) => callApi<Record<string, unknown>>('POST', '/api/computer/workflows/run', { name, ...(markerText ? { marker_text: markerText } : {}) }, { timeoutMs: 30000 }),
  computerCancelAll: () => callApi<{ ok: boolean; signal_latency_ms: number; discarded_frames?: number }>('POST', '/api/computer/cancel'),
  channelsStatus: () => callApi<{ channels: Array<Record<string, unknown>> }>('GET', '/api/channels/status'),
  adaptersStatus: () => callApi<Record<string, unknown>>('GET', '/api/adapters/status'),
  schedulerStatus: () => callApi<Record<string, unknown>>('GET', '/api/scheduler/status'),

  sendChat: (
    text: string,
    target: TargetDevice,
    conversationId: string | null,
    allowCloudChat = false,
    requestId?: string,
    opts?: { privacyMode?: PrivacyMode; includeSafeHistory?: boolean; explicitOutboundApproval?: boolean; manualModel?: string },
  ) =>
    callApi<ChatResult>('POST', '/api/chat', {
      text,
      target,
      conversation_id: conversationId || undefined,
      allow_cloud_chat: allowCloudChat,
      privacy_mode: opts?.privacyMode,
      include_safe_history: Boolean(opts?.includeSafeHistory),
      explicit_outbound_approval: Boolean(opts?.explicitOutboundApproval),
      manual_model: opts?.manualModel?.trim() || undefined,
      request_id: requestId || makeReqId('chat'),
    }),

  sendCommand: (text: string, target: TargetDevice, idempotencyKey?: string) => {
    const key = idempotencyKey || makeReqId('cmd');
    return callApi<{ ok: boolean; reply: string; task?: TaskItem; error_code?: string }>('POST', '/api/commands', {
      text,
      target,
      request_id: key,
      idempotency_key: key,
      channel: 'desktop_hud',
    });
  },

  listTasks: (limit = 30) => callApi<{ count: number; tasks: TaskItem[] }>('GET', `/api/tasks?limit=${limit}`),
  taskEvents: (taskId: string) => callApi<{ task_id: string; events: TaskEvent[] }>('GET', `/api/tasks/${encodeURIComponent(taskId)}/events`),
  cancelTask: (taskId: string) => callApi<{ ok: boolean; task: TaskItem }>('POST', `/api/tasks/${encodeURIComponent(taskId)}/cancel`),

  listConversations: (limit = 20) => callApi<{ count: number; conversations: ConversationItem[] }>('GET', `/api/conversations?limit=${limit}`),
  getConversation: (id: string, limit = 50) => callApi<{ conversation_id: string; messages: ConversationMessage[] }>('GET', `/api/conversations/${encodeURIComponent(id)}?limit=${limit}`),
  renameConversation: (id: string, title: string) =>
    callApi<{ ok: boolean; conversation: ConversationItem }>('POST', `/api/conversations/${encodeURIComponent(id)}/rename`, { title }),

  memorySearch: (q: string, limit = 8) => callApi<{ count?: number; items?: MemorySearchItem[] }>('GET', `/api/memory/search?q=${encodeURIComponent(q)}&limit=${limit}`),
  memoryWrite: (category: 'fact' | 'preference' | 'project', key: string, content: string, projectId?: string) =>
    callApi<{ ok: boolean; memory: Record<string, unknown> }>('POST', '/api/memory', {
      category,
      key,
      content,
      project_id: projectId,
    }),

  analyzeDocument: (filename: string, contentBase64: string, question: string) =>
    callApi<DocumentQAResult>('POST', '/api/documents/analyze', {
      filename,
      content_base64: contentBase64,
      question,
    }, { timeoutMs: 20000 }),
};
