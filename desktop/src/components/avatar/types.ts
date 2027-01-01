/**
 * Extensible AvatarRenderer contract prepared for Phase 06B-4 original procedural 3D robot.
 *
 * Guarantees:
 * - Zero third-party robot models or copyrighted characters bundled.
 * - Lightweight 2D Canvas J.A.R.V.I.S 08 Orb remains the default low-resource fallback.
 * - All 11 runtime states map deterministically across any renderer implementation.
 */

export type AvatarState =
  | 'idle'
  | 'listening'
  | 'thinking'
  | 'streaming'
  | 'speaking'
  | 'executing'
  | 'waiting_approval'
  | 'success'
  | 'error'
  | 'offline'
  | 'sleeping';

export type AvatarRendererId = 'canvas-orb-2d' | 'procedural-3d';

export interface AvatarRendererProps {
  state: AvatarState;
  caption: string;
  lowResourceMode: boolean;
  windowHidden: boolean;
  theme: 'dark' | 'light';
  onInteract?: () => void;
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
    id: 'canvas-orb-2d',
    label: 'J.A.R.V.I.S 08 Canvas Orb (2D)',
    available: true,
    requiresWebGL: false,
    statusNote: 'Active low-resource default renderer.',
  },
  {
    id: 'procedural-3d',
    label: 'Original Procedural 3D Robot (Phase 06B-4)',
    available: false,
    requiresWebGL: true,
    statusNote: 'Interface ready — original procedural geometry reserved for Phase 06B-4 (falls back to 2D Orb).',
  },
] as const;

export const AVATAR_STATE_LABELS: Record<AvatarState, string> = {
  idle: 'STANDBY',
  listening: 'LISTENING',
  thinking: 'THINKING',
  streaming: 'STREAMING',
  speaking: 'SPEAKING',
  executing: 'EXECUTING',
  waiting_approval: 'AWAITING APPROVAL',
  success: 'VERIFIED OK',
  error: 'ATTENTION',
  offline: 'OFFLINE',
  sleeping: 'SLEEPING',
};
