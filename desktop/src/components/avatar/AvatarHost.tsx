import React from 'react';
import { CanvasOrbRenderer } from './CanvasOrbRenderer';
import { AVATAR_RENDERERS, type AvatarRendererId, type AvatarRendererProps } from './types';

interface AvatarHostProps extends AvatarRendererProps {
  preferredRenderer?: AvatarRendererId;
}

/**
 * Selects the active AvatarRenderer cleanly.
 * Automatically falls back to lightweight CanvasOrbRenderer when 3D slot is unavailable
 * or when Low-Resource Mode is enabled.
 */
export const AvatarHost: React.FC<AvatarHostProps> = ({
  preferredRenderer = 'canvas-orb-2d',
  lowResourceMode,
  ...props
}) => {
  const chosen = AVATAR_RENDERERS.find((r) => r.id === preferredRenderer && r.available);
  const useFallback = !chosen || lowResourceMode || chosen.id === 'canvas-orb-2d';
  if (useFallback) {
    return <CanvasOrbRenderer lowResourceMode={lowResourceMode} {...props} />;
  }
  return <CanvasOrbRenderer lowResourceMode={lowResourceMode} {...props} />;
};
