import React from 'react';
import { VoiceCoreVisualizer } from '../VoiceCoreVisualizer';
import type { OrbState } from '../../types';
import { AVATAR_STATE_LABELS, type AvatarRendererProps, type AvatarState } from './types';

function mapAvatarToOrbState(state: AvatarState): OrbState {
  switch (state) {
    case 'listening':
      return 'listening';
    case 'boot':
    case 'attention':
    case 'thinking':
    case 'waiting_approval':
    case 'verifying':
    case 'task_accepted':
      return 'thinking';
    case 'streaming':
    case 'speaking':
      return 'speaking';
    case 'executing':
      return 'executing';
    case 'success':
      return 'success';
    case 'response_ready':
    case 'document_answer_ready':
    case 'sleeping':
    case 'idle':
      return 'idle';
    case 'error':
    case 'failed':
    case 'blocked':
    case 'unverified':
    case 'provider_unavailable':
    case 'offline':
    case 'cancelled':
      return 'error';
    default:
      return 'idle';
  }
}

export const CanvasOrbRenderer: React.FC<AvatarRendererProps> = ({
  state,
  caption,
  lowResourceMode,
  reducedMotion = false,
  windowHidden,
  theme,
  onInteract,
}) => {
  const effectiveLowResource = lowResourceMode || reducedMotion || state === 'sleeping';
  return (
    <div className="orb-container" data-avatar-renderer="canvas-orb-2d" data-avatar-state={state}>
      <VoiceCoreVisualizer
        orbState={mapAvatarToOrbState(state)}
        caption={caption}
        lowResourceMode={effectiveLowResource}
        windowHidden={windowHidden}
        theme={theme}
        hideCaption
        onCoreClick={onInteract}
      />
      <div className="glass-pill">
        <span className={`orb-state-tag state-${state}`}>{AVATAR_STATE_LABELS[state]}{lowResourceMode ? ' • LOW-CPU' : ''}</span>
        <span className="orb-caption-text">{caption}</span>
      </div>
    </div>
  );
};
