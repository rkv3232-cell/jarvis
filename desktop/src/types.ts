export type OrbState =
  | 'idle'
  | 'listening'
  | 'thinking'
  | 'executing'
  | 'speaking'
  | 'success'
  | 'error';

export type TargetDevice = 'AUTO' | 'LAPTOP' | 'PC' | 'MOBILE';
export type DisplayMode = 'hud' | 'focus' | 'cockpit' | 'minimal' | 'conversation' | 'companion';
export type ActiveTab = 'hud' | 'chat' | 'control' | 'tasks' | 'memory' | 'skills' | 'settings';
export type RendererPreference = 'auto' | 'robot-3d' | 'canvas-orb-2d';
export type PrivacyMode = 'local_only' | 'cloud_chat' | 'private_session';
export type TTSOutputMode = 'text_only' | 'voice_commands_only' | 'short_summary' | 'speak_all';

export interface DesktopPrefs {
  theme: 'dark' | 'light';
  displayMode: DisplayMode;
  defaultTarget: TargetDevice;
  lowResourceMode: boolean;
  reducedMotion: boolean;
  rendererPreference: RendererPreference;
  privacyMode?: PrivacyMode;
  includeSafeHistory?: boolean;
  manualModel?: string;
  voiceEnabled?: boolean;
  ttsOutputMode?: TTSOutputMode;
  ttsVoiceId?: string;
  ttsRate?: number;
  ttsVolume?: number;
  explicitAudioConsent?: boolean;
  petEnabled: boolean;
  petAlwaysOnTop?: boolean;
  petClickThrough?: boolean;
  petDockEdge?: 'none' | 'left' | 'right';
}

export interface DesktopMeta {
  isElectron: boolean;
  desktopVersion: string;
  brainUrl: string;
  authConfigured: boolean;
  wsStatus?: string;
  qaMode: boolean;
  privacy: {
    privateCamera: string;
    voiceCloning: string;
    localModels: string;
    paidApis: string;
  };
}

export interface ApiEnvelope<T = Record<string, unknown>> {
  ok: boolean;
  status: number;
  errorCode?: string;
  message?: string;
  requestId?: string;
  data?: T;
}

export interface HealthInfo {
  ok: boolean;
  service: string;
  version: string;
  uptime_sec: number;
}

export interface ReadyInfo {
  ready: boolean;
  checks: Record<string, boolean>;
}

export interface TaskItem {
  task_id: string;
  request_id: string;
  action: string;
  target_resource: string;
  requested_target: string;
  resolved_device_id: string | null;
  state: string;
  error_code: string | null;
  message: string;
  evidence: {
    evidence_type: string | null;
    verified_by: string | null;
    passed: boolean | null;
    summary: string | null;
    verified_at: string | null;
  } | null;
  created_at: string;
  updated_at: string;
}

export interface TaskEvent {
  event_id: number;
  event_type: string;
  from_state: string | null;
  to_state: string | null;
  reason_code: string | null;
  summary: string;
  created_at: string;
}

export interface DeviceItem {
  device_id: string;
  device_class: string;
  display_name: string;
  connection_state: string;
  interactive_desktop: boolean;
  last_heartbeat: string | null;
  telemetry?: {
    cpu_percent?: number;
    ram_percent?: number;
    ram_available_gb?: number;
    disk_free_gb?: number;
  };
}

export interface SkillStatusItem {
  name: string;
  installed: boolean;
  metadata_valid: boolean;
  handler_registered: boolean;
  local_verified: boolean;
  external_dependency_required: boolean;
  external_dependency_configured: boolean;
  full_capability_ready: boolean;
  blocked: boolean;
  scope: string;
  supported_operations: string[];
  missing_capabilities: string[];
  notes: string;
}

export interface SkillsResponse {
  total: number;
  handler_registered_count: number;
  runtime_ready_count: number;
  local_ready_count: number;
  full_capability_ready_count: number;
  skills: SkillStatusItem[];
}

export interface ChatResult {
  ok: boolean;
  conversation_id: string;
  route: string;
  provenance: string;
  semantic_state?: string;
  source_kind?: string;
  reply: string;
  task?: TaskItem | null;
  data?: Record<string, unknown>;
}

export interface ConversationItem {
  conversation_id: string;
  title: string;
  updated_at: string;
}

export interface ConversationMessage {
  message_id?: number;
  role: 'user' | 'assistant';
  content: string;
  provenance?: string;
  sourceKind?: string;
  model?: string;
  providerId?: string;
  ttftMs?: number;
  buffered?: boolean;
  privacyMode?: string;
  sentCount?: number;
  excludedSources?: string[];
  routeReason?: string;
  created_at?: string;
}

export interface ModelCapabilityRecord {
  model_id: string;
  provider_id: string;
  display_name: string;
  pricing_eligibility: string;
  context_length: number;
  input_modalities: string[];
  streaming_supported: boolean;
  tool_calling_supported: boolean;
  structured_output_supported: boolean;
  reasoning_model: boolean;
  max_completion_tokens?: number | null;
  lifecycle_stage: string;
  observed_latency_ms?: number | null;
  rate_limit_hits: number;
  reliability_note: string;
  last_success_at?: string | null;
  last_verified_at?: string | null;
  score_100?: number | null;
  categories: string[];
}

export interface ModelRegistryResponse {
  provider_id: string;
  configured_default_model: string;
  recommended_alt_model: string;
  privacy_default: PrivacyMode;
  paid_fallback: boolean;
  cooldown_active: boolean;
  last_success_at?: string | null;
  last_latency_ms?: number | null;
  models: ModelCapabilityRecord[];
}

export interface VoiceVoiceInfo {
  voice_id: string;
  name: string;
  culture: string;
  gender: string;
  provider_id: string;
  enabled: boolean;
}

export interface VoiceProviderRow {
  provider_id: string;
  display_name: string;
  configured?: boolean;
  available?: boolean;
  is_cloud_provider: boolean;
  readiness: string;
  note?: string;
}

export interface VoiceStatusResponse {
  mic_default: string;
  retain_raw_audio: boolean;
  voice_cloning: string;
  wake_word: string;
  live_stt_status: string;
  default_stt_provider?: string;
  tts_status: string;
  cloud_tts_ready?: boolean;
  hindi_voices_installed?: number;
  readiness_flags?: string[];
  default_tts_provider: string;
  active_turn_id: number;
  stt_providers: VoiceProviderRow[];
  tts_providers: VoiceProviderRow[];
  voices: VoiceVoiceInfo[];
}

export interface VoiceSpeakResponse {
  ok: boolean;
  skipped?: boolean;
  reason?: string;
  turn_id?: number;
  error_code?: string;
  message?: string;
  tts?: {
    ok: boolean;
    provider_id: string;
    voice_id: string;
    spoken_text: string;
    mime_type: string;
    duration_sec: number;
    amplitude_envelope: number[];
    supports_real_waveform: boolean;
    redacted_sensitive: boolean;
    audio_base64?: string;
    latency_ms: number;
  };
}

export interface DocumentAttachment {
  filename: string;
  sizeBytes: number;
  contentBase64: string;
}

export interface DocumentQAResult {
  ok: boolean;
  found?: boolean;
  filename?: string;
  parser?: string;
  answer?: string;
  evidence_ref?: string | null;
  exact_quote?: string;
  conflict_detected?: boolean;
  injection_detected?: boolean;
  retrieval_method?: string;
  error_code?: string;
  message?: string;
}

export interface ProviderCapItem {
  provider_id: string;
  display_name?: string;
  configured: boolean;
  key_source?: string;
  model_configured: boolean;
  model?: string;
  enabled?: boolean;
  priority?: number;
  free_tier_only?: boolean;
  model_eligibility?: 'verified_free' | 'unknown' | 'paid';
  streaming: boolean;
  model_discovery?: boolean;
  vision?: boolean;
  free_tier: boolean;
  source_kind?: string; // 'live_cloud' | 'qa_fixture' | 'mocked'
  context_window?: number | null;
  last_success_at?: string | null;
  last_latency_ms?: number | null;
  last_error_code?: string | null;
  api_key_env: string;
  model_env: string;
  health?: {
    state?: string;
    circuit?: string;
    cooldown_active?: boolean;
    consecutive_failures?: number;
  };
}

export interface ProviderConfigResponse {
  paid_usage_enabled: boolean;
  secret_storage_backend: string;
  budget?: {
    requests_used: number;
    max_requests: number;
    tokens_used: number;
    max_tokens: number;
  };
  live_ready_count: number;
  ai_configuration_required: boolean;
  providers: ProviderCapItem[];
}

export interface CapabilityDashboardRow {
  id: string;
  name: string;
  status: string;
  evidence_level: string;
  detail: string;
}

export interface CapabilityDashboardResponse {
  checked_at: string;
  capabilities: CapabilityDashboardRow[];
}

export interface FreeModelEntry {
  model_id: string;
  name: string;
  context_length: number;
  modality: string;
  streaming: boolean;
  supports_vision: boolean;
  supports_audio: boolean;
  verified_status: string;
  categories: string[];
  notes: string;
}

export interface FreeModelsResponse {
  ok: boolean;
  provider_id?: string;
  eligible_count?: number;
  configured_default?: string;
  default_changed?: boolean;
  paid_fallback?: boolean;
  routes?: Record<string, string[]>;
  models: FreeModelEntry[];
  error_code?: string;
  message?: string;
}

export interface MemorySearchItem {
  provenance: string;
  key?: string;
  content: string;
  created_at?: string;
}

export interface JarvisApiBridge {
  isElectron: boolean;
  getMeta: () => Promise<DesktopMeta>;
  apiRequest: <T = Record<string, unknown>>(req: {
    method: 'GET' | 'POST';
    apiPath: string;
    body?: unknown;
    timeoutMs?: number;
    requestId?: string;
  }) => Promise<ApiEnvelope<T>>;
  loadPrefs: () => Promise<DesktopPrefs>;
  savePrefs: (partial: Partial<DesktopPrefs>) => Promise<DesktopPrefs>;
  togglePet: (show: boolean) => Promise<{ ok: boolean; open: boolean }>;
  setPetState: (state: { state: string; mode: string; caption?: string; progressPct?: number }) => Promise<{ ok: boolean }>;
  setPetOptions?: (opts: { alwaysOnTop?: boolean; clickThrough?: boolean; dockEdge?: 'none' | 'left' | 'right'; x?: number; y?: number }) => Promise<{ ok: boolean }>;
  inspectPet?: () => Promise<{ open: boolean; count: number; bounds?: { x: number; y: number; width: number; height: number }; alwaysOnTop?: boolean; clickThrough?: boolean; visible?: boolean; muted?: boolean }>;
  windowAction?: (action: 'minimize' | 'restore') => Promise<{ ok: boolean; minimized?: boolean }>;
  onPetCommand?: (cb: (text: string) => void) => () => void;
  pickDocument: () => Promise<{
    ok: boolean;
    cancelled?: boolean;
    filename?: string;
    sizeBytes?: number;
    contentBase64?: string;
    errorCode?: string;
    message?: string;
  }>;
  emergencyStop: () => Promise<{ ok: boolean; cancelledCount: number; errorCode?: string; message?: string }>;
  startChatStream?: (payload: {
    streamId: string;
    text: string;
    conversation_id?: string;
    target: TargetDevice;
    allow_cloud_chat: boolean;
    privacy_mode?: PrivacyMode;
    include_safe_history?: boolean;
    explicit_outbound_approval?: boolean;
    manual_model?: string;
  }) => Promise<{ ok: boolean; streamId?: string; errorCode?: string }>;
  stopChatStream?: (streamId: string) => Promise<{ ok: boolean; stopped: boolean }>;
  onStreamEvent?: (cb: (ev: { streamId: string; event: string; data: Record<string, unknown> }) => void) => () => void;
  onTaskEvent?: (cb: (ev: { task_id: string; state: string; reply?: string; updated_at?: string }) => void) => () => void;
  onWsStatus?: (cb: (status: string) => void) => () => void;
  quitApp: () => Promise<void>;
  onVisibilityChange: (cb: (hidden: boolean) => void) => () => void;
  onEmergencyStopRequested: (cb: () => void) => () => void;
  onMutedChange: (cb: (muted: boolean) => void) => () => void;
}

declare global {
  interface Window {
    jarvisApi?: JarvisApiBridge;
  }
}
