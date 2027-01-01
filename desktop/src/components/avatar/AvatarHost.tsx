import React, { Component, Suspense, lazy, useEffect, useMemo, useRef, useState } from 'react';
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
 *
 * GPU memory fix (v0.8.0):
 * - Once the 3D WebGL robot is mounted, switching to 2D Canvas Orb hides & pauses it (0 FPS)
 *   instead of destroying & recreating Chromium ANGLE/WebGL contexts on every toggle!
 * - Real unmount or WebGL context loss still disposes + calls forceContextLoss() cleanly.
 */
export const AvatarHost: React.FC<AvatarHostProps> = ({
  rendererPreference = 'auto',
  lowResourceMode,
  onWebGLFallback,
  ...props
}) => {
  const [webglFailedReason, setWebglFailedReason] = useState<string | null>(null);
  const hasMounted3DRef = useRef(false);
  const probe = useMemo(() => detectWebGLSupport(), []);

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

  const is3DActive = choice.renderer === 'robot-3d';
  if (is3DActive && !webglFailedReason) {
    hasMounted3DRef.current = true;
  }

  const handleFallback = (reason: string) => {
    hasMounted3DRef.current = false;
    setWebglFailedReason(reason);
    onWebGLFallback?.(reason);
  };

  const orbNode = (
    <CanvasOrbRenderer lowResourceMode={lowResourceMode} {...props} />
  );

  // Keep 3D renderer alive (hidden + paused) after first mount unless WebGL failed,
  // eliminating Chromium gpu-process growth across repeated 3D <-> 2D toggles!
  const keep3DMounted = hasMounted3DRef.current && !webglFailedReason;

  if (!keep3DMounted) {
    return orbNode;
  }

  return (
    <>
      <AvatarErrorBoundary onError={handleFallback} fallback={is3DActive ? orbNode : null}>
        <Suspense fallback={is3DActive ? orbNode : null}>
          <LazyRobot3DRenderer
            active={is3DActive}
            lowResourceMode={lowResourceMode}
            onWebGLFallback={handleFallback}
            {...props}
          />
        </Suspense>
      </AvatarErrorBoundary>
      {!is3DActive && orbNode}
    </>
  );
};
