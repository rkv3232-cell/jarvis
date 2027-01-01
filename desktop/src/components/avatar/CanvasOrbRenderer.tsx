import React from 'react';
import { VoiceCoreVisualizer } from '../VoiceCoreVisualizer';
import type { OrbState } from '../../types';
import { AVATAR_STATE_LABELS, type AvatarRendererProps, type AvatarState } from './types';

function mapAvatarToOrbState(state: AvatarState): OrbState {
  switch (state) {
    case 'listening':
      return 'listening';
    case 'thinking':
    case 'waiting_approval':
      return 'thinking';
    case 'streaming':
    case 'speaking':
      return 'speaking';
    case 'executing':
      return 'executing';
    case 'success':
      return 'success';
    case 'error':
    case 'offline':
      return 'error';
    case 'sleeping':
    case 'idle':
    default:
      return 'idle';
  }
}

export const CanvasOrbRenderer: React.FC<AvatarRendererProps> = ({
  state,
  caption,
  lowResourceMode,
  windowHidden,
  theme,
  onInteract,
}) => {
  const effectiveLowResource = lowResourceMode || state === 'sleeping';
  return (
    <div className="orb-container" data-avatar-renderer="canvas-orb-2d" data-avatar-state={state}>
      <div className="orb-canvas-wrap">
        <VoiceCoreVisualizer
          orbState={mapAvatarToOrbState(state)}
          caption={caption}
          lowResourceMode={effectiveLowResource}
          windowHidden={windowHidden}
          theme={theme}
          onCoreClick={onInteract}
        />
      </div>
      <div className="glass-pill">
        <span className="orb-state-tag">{AVATAR_STATE_LABELS[state]}</span>
        <span className="orb-caption-text">{caption}</span>
      </div>
    </div>
  );
};
