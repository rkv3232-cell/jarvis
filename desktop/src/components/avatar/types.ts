/**
 * Extensible AvatarRenderer contract for J.A.R.V.I.S 08 (v0.7.0).
 *
 * Guarantees:
 * - Zero third-party downloaded robot models or copyrighted characters.
 * - Supports Original Procedural 3D Robot (lazy-loaded WebGL), 2D Canvas Orb fallback,
 *   and Automatic performance selection.
 * - All 14 runtime states map deterministically across every renderer.
 */

export type AvatarState =
  | 'boot'
  | 'idle'
  | 'attention'
  | 'listening'
  | 'thinking'
  | 'streaming'
  | 'speaking'
  | 'executing'
  | 'waiting_approval'
  | 'verifying'
  | 'response_ready'
  | 'document_answer_ready'
  | 'task_accepted'
  | 'success'
  | 'error'
  | 'failed'
  | 'blocked'
  | 'unverified'
  | 'provider_unavailable'
  | 'private_session'
  | 'offline'
  | 'sleeping'
  | 'cancelled';

export type AvatarRendererId = 'robot-3d' | 'canvas-orb-2d';
export type AvatarRendererPreference = 'auto' | 'robot-3d' | 'canvas-orb-2d';

export interface AvatarRendererProps {
  state: AvatarState;
  caption: string;
  lowResourceMode: boolean;
  reducedMotion?: boolean;
  windowHidden: boolean;
  windowFocused?: boolean;
  theme: 'dark' | 'light';
  /** Normalized 0..1 genuine audio amplitude (0 when no audio is actually playing). */
  audioLevel?: number;
  /** True only when an authorized microphone capture session is actually active. */
  micActive?: boolean;
  /** Optional active task progress hint (0..100) for core illumination. */
  taskProgressPct?: number;
  /** Monotonic counter incremented when user explicitly double-clicks or requests a wave. */
  greetNonce?: number;
  /** Monotonic counter incremented to reset drag-to-rotate camera/pose. */
  resetPoseNonce?: number;
  /** True when user clicks robot to focus command input. */
  onInteract?: () => void;
  /** Callback fired if WebGL initialization fails or context is lost so host falls back. */
  onWebGLFallback?: (reason: string) => void;
  /** Optional FPS telemetry callback (throttled ~1x/sec for diagnostics). */
  onFpsSample?: (fps: number) => void;
}

export interface AvatarRendererDescriptor {
  id: AvatarRendererId;
  label: string;
  available: boolean;
  requiresWebGL: boolean;
  statusNote: string;
}

export const AVATAR_RENDERERS: readonly AvatarRendererDescriptor[] = [
  {
    id: 'robot-3d',
    label: 'J.A.R.V.I.S 08 Original 3D Robot',
    available: true,
    requiresWebGL: true,
    statusNote: 'Original articulated procedural Three.js WebGL geometry (zero external assets).',
  },
  {
    id: 'canvas-orb-2d',
    label: 'J.A.R.V.I.S 08 Canvas Orb (2D)',
    available: true,
    requiresWebGL: false,
    statusNote: 'Ultra-lightweight 2D fallback renderer (zero WebGL overhead).',
  },
] as const;

export const AVATAR_STATE_LABELS: Record<AvatarState, string> = {
  boot: 'INITIALIZING',
  idle: 'STANDBY',
  attention: 'ATTENTION',
  listening: 'LISTENING',
  thinking: 'THINKING',
  streaming: 'STREAMING',
  speaking: 'SPEAKING',
  executing: 'EXECUTING',
  waiting_approval: 'AWAITING APPROVAL',
  verifying: 'VERIFYING',
  response_ready: 'RESPONSE READY',
  document_answer_ready: 'DOCUMENT ANSWER',
  task_accepted: 'TASK ACCEPTED',
  success: 'VERIFIED COMPLETE',
  error: 'ATTENTION • CHECK',
  failed: 'FAILED',
  blocked: 'BLOCKED',
  unverified: 'UNVERIFIED',
  provider_unavailable: 'PROVIDER UNAVAILABLE',
  private_session: 'PRIVATE SESSION • LOCAL',
  offline: 'BACKEND OFFLINE',
  sleeping: 'SLEEPING',
  cancelled: 'CANCELLED',
};

export const AVATAR_STATE_PRIORITY: Record<AvatarState, number> = {
  sleeping: 1,
  idle: 2,
  boot: 3,
  attention: 4,
  response_ready: 4,
  document_answer_ready: 4,
  listening: 5,
  task_accepted: 5,
  thinking: 6,
  streaming: 7,
  speaking: 7,
  executing: 8,
  verifying: 8,
  waiting_approval: 9,
  unverified: 9,
  cancelled: 10,
  success: 10,
  blocked: 10,
  provider_unavailable: 10,
  private_session: 3,
  failed: 11,
  error: 11,
  offline: 12,
};
