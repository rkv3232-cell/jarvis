import React, { Component, Suspense, lazy, useEffect, useMemo, useState } from 'react';
import { chooseAvatarRenderer, detectWebGLSupport } from './AvatarPerformanceManager';
import { CanvasOrbRenderer } from './CanvasOrbRenderer';
import type { AvatarRendererPreference, AvatarRendererProps } from './types';

// Lazy-loaded Three.js WebGL chunk so 2D Orb startup & Low-Resource Mode pay ZERO 3D bundle cost
const LazyRobot3DRenderer = lazy(() => import('./Robot3DRenderer'));

interface ErrorBoundaryProps {
  onError: (msg: string) => void;
  fallback: React.ReactNode;
  children: React.ReactNode;
}

class AvatarErrorBoundary extends Component<ErrorBoundaryProps, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError(): { hasError: boolean } {
    return { hasError: true };
  }

  componentDidCatch(error: Error): void {
    this.props.onError(error.message || '3D renderer crashed.');
  }

  render() {
    if (this.state.hasError) return this.props.fallback;
    return this.props.children;
  }
}

interface AvatarHostProps extends AvatarRendererProps {
  rendererPreference?: AvatarRendererPreference;
}

/**
 * Single authoritative AvatarRenderer entry point for J.A.R.V.I.S 08.
 * Seamlessly switches between Original 3D Robot (WebGL) and lightweight 2D Canvas Orb,
 * with automatic error boundary + WebGL context-loss fallback so the app is never blank.
 */
export const AvatarHost: React.FC<AvatarHostProps> = ({
  rendererPreference = 'auto',
  lowResourceMode,
  onWebGLFallback,
  ...props
}) => {
  const [webglFailedReason, setWebglFailedReason] = useState<string | null>(null);
  const probe = useMemo(() => detectWebGLSupport(), []);

  // Reset transient WebGL failure flag if user explicitly switches preference away and back
  useEffect(() => {
    if (rendererPreference === 'canvas-orb-2d') {
      setWebglFailedReason(null);
    }
  }, [rendererPreference]);

  const choice = chooseAvatarRenderer({
    preference: rendererPreference,
    lowResourceMode,
    webglSupported: probe.supported,
    webglFailed: Boolean(webglFailedReason),
    softwareRenderer: probe.softwareRenderer,
  });

  const handleFallback = (reason: string) => {
    setWebglFailedReason(reason);
    onWebGLFallback?.(reason);
  };

  const fallbackNode = (
    <CanvasOrbRenderer lowResourceMode={lowResourceMode} {...props} />
  );

  if (choice.renderer === 'robot-3d') {
    return (
      <AvatarErrorBoundary onError={handleFallback} fallback={fallbackNode}>
        <Suspense fallback={fallbackNode}>
          <LazyRobot3DRenderer
            lowResourceMode={lowResourceMode}
            onWebGLFallback={handleFallback}
            {...props}
          />
        </Suspense>
      </AvatarErrorBoundary>
    );
  }

  return fallbackNode;
};
