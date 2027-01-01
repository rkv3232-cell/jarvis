import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { computePerformanceProfile } from './AvatarPerformanceManager';
import { AvatarStateController } from './AvatarStateController';
import { RobotAnimationController } from './robot/RobotAnimationController';
import { createRobotLighting } from './robot/RobotLighting';
import { buildJarvisRobot } from './robot/RobotModel';
import { AVATAR_STATE_LABELS, type AvatarRendererProps } from './types';

declare global {
  interface Window {
    __jarvisAvatarDebug?: {
      renderer: string;
      webglReady: boolean;
      meshCount: number;
      geometryCount: number;
      contextCount: number;
      state: string;
      fps: number;
      audioLevel: number;
      micActive: boolean;
    };
  }
}

let _globalWebglContextsCreated = 0;

interface Robot3DProps extends AvatarRendererProps {
  active?: boolean;
}

/**
 * Genuine interactive Three.js WebGL renderer for the original J.A.R.V.I.S 08 3D robot.
 *
 * - Lazy-loaded via React.lazy inside AvatarHost.
 * - Throttled (~30 FPS idle, ~60 FPS active, ~10 FPS unfocused, 0 FPS hidden).
 * - Full disposal of geometries, materials, textures, listeners, and WebGL context.
 * - Drag-to-rotate inspection, cursor eye tracking, click to focus input, double-click wave.
 */
export const Robot3DRenderer: React.FC<Robot3DProps> = ({
  active = true,
  state,
  caption,
  lowResourceMode,
  reducedMotion = false,
  windowHidden,
  windowFocused = true,
  theme,
  audioLevel = 0,
  micActive = false,
  taskProgressPct = 0,
  greetNonce = 0,
  resetPoseNonce = 0,
  onInteract,
  onWebGLFallback,
  onFpsSample,
}) => {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [hovering, setHovering] = useState(false);
  const [zoomed, setZoomed] = useState(false);
  const stateCtrlRef = useRef(new AvatarStateController());
  const userYawRef = useRef(0);
  const zoomTargetRef = useRef(3.85);
  const snapZoomRef = useRef<(() => void) | null>(null);
  const cursorRef = useRef({ x: 0, y: 0 });
  const dragRef = useRef<{ active: boolean; startX: number; startYaw: number; moved: boolean }>({
    active: false,
    startX: 0,
    startYaw: 0,
    moved: false,
  });

  const liveRef = useRef({
    active,
    state,
    lowResourceMode,
    reducedMotion,
    windowHidden,
    windowFocused,
    theme,
    audioLevel,
    micActive,
    taskProgressPct,
    onWebGLFallback,
    onFpsSample,
  });
  liveRef.current = {
    active,
    state,
    lowResourceMode,
    reducedMotion,
    windowHidden,
    windowFocused,
    theme,
    audioLevel,
    micActive,
    taskProgressPct,
    onWebGLFallback,
    onFpsSample,
  };

  useEffect(() => {
    if (greetNonce > 0) {
      stateCtrlRef.current.triggerTransient('boot', 1600);
    }
  }, [greetNonce]);

  useEffect(() => {
    if (resetPoseNonce > 0) {
      userYawRef.current = 0;
      zoomTargetRef.current = 4.15;
      setZoomed(false);
    }
  }, [resetPoseNonce]);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: 'default',
      });
    } catch (err) {
      liveRef.current.onWebGLFallback?.(`WebGL init failed: ${String(err)}`);
      return;
    }

    _globalWebglContextsCreated += 1;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;
    renderer.setClearColor(0x000000, 0);

    const canvas = renderer.domElement;
    canvas.style.width = '100%';
    canvas.style.height = '100%';
    canvas.style.display = 'block';
    canvas.setAttribute('aria-hidden', 'true');
    mount.appendChild(canvas);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 30);
    camera.position.set(0, 1.24, 3.85);
    camera.lookAt(0, 1.10, 0);

    const lighting = createRobotLighting();
    lighting.applyTheme(liveRef.current.theme);
    scene.add(lighting.group);

    const rig = buildJarvisRobot();
    scene.add(rig.root);

    const animator = new RobotAnimationController();

    // Handle GPU context loss cleanly (fallback to 2D Canvas Orb)
    const onContextLost = (e: Event) => {
      e.preventDefault();
      liveRef.current.onWebGLFallback?.('WebGL context lost.');
    };
    canvas.addEventListener('webglcontextlost', onContextLost, false);

    const resize = () => {
      const w = Math.max(200, mount.clientWidth || 420);
      const h = Math.max(200, mount.clientHeight || 360);
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      renderer.setPixelRatio(dpr);
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(mount);

    let rafId = 0;
    let disposed = false;
    let simTime = 0;
    let lastDrawMs = performance.now();
    let fpsFrames = 0;
    let fpsWindowStart = performance.now();
    let currentFps = 0;
    let lastTheme = liveRef.current.theme;
    let prevBaseState = liveRef.current.state;

    // Expose safe non-sensitive geometry/FPS/context diagnostics for automated E2E & soak verification
    window.__jarvisAvatarDebug = {
      renderer: 'robot-3d',
      webglReady: true,
      meshCount: rig.meshCount,
      geometryCount: rig.geometryCount,
      contextCount: _globalWebglContextsCreated,
      state: liveRef.current.state,
      fps: 0,
      audioLevel: liveRef.current.audioLevel,
      micActive: liveRef.current.micActive,
    };

    const tick = (nowMs: number) => {
      if (disposed) return;
      rafId = requestAnimationFrame(tick);

      const cur = liveRef.current;
      if (!cur.active) return;
      if (cur.theme !== lastTheme) {
        lastTheme = cur.theme;
        lighting.applyTheme(cur.theme);
      }
      if (prevBaseState === 'offline' && cur.state !== 'offline') {
        stateCtrlRef.current.clearStaleOnReconnect(nowMs);
      }
      prevBaseState = cur.state;

      const resolved = stateCtrlRef.current.resolve(cur.state, nowMs);
      const prof = computePerformanceProfile({
        state: resolved.state,
        windowHidden: cur.windowHidden || document.hidden,
        windowFocused: cur.windowFocused,
        interacting: dragRef.current.active,
        reducedMotion: cur.reducedMotion,
        lowResourceMode: cur.lowResourceMode,
      });

      if (prof.pauseLoop) return;
      const minIntervalMs = prof.targetFps > 0 ? 1000 / prof.targetFps : 1000;
      const elapsedMs = nowMs - lastDrawMs;
      if (elapsedMs < minIntervalMs - 1.5) return;

      const dtSec = Math.min(0.08, Math.max(0.008, elapsedMs / 1000));
      lastDrawMs = nowMs;
      simTime += cur.reducedMotion ? 0 : dtSec;

      // Smooth camera zoom (normal full-body vs close-up head/face inspection)
      camera.position.z = THREE.MathUtils.lerp(camera.position.z, zoomTargetRef.current, 1 - Math.exp(-16 * dtSec));
      const zoomFrac = THREE.MathUtils.clamp((3.85 - camera.position.z) / 1.9, 0, 1);
      const lookY = THREE.MathUtils.lerp(1.10, 1.80, zoomFrac);
      camera.position.y = THREE.MathUtils.lerp(camera.position.y, THREE.MathUtils.lerp(1.24, 1.86, zoomFrac), 1 - Math.exp(-16 * dtSec));
      camera.lookAt(0, lookY, 0);

      animator.update(rig, {
        state: resolved.state,
        stateElapsedSec: (nowMs - resolved.changedAtMs) / 1000,
        dtSec,
        simTimeSec: simTime,
        cursorX: cursorRef.current.x,
        cursorY: cursorRef.current.y,
        audioLevel: cur.audioLevel,
        micActive: cur.micActive,
        taskProgressPct: cur.taskProgressPct,
        reducedMotion: cur.reducedMotion,
        userYawOffset: userYawRef.current,
      });

      renderer.render(scene, camera);

      fpsFrames += 1;
      if (nowMs - fpsWindowStart >= 1000) {
        currentFps = Math.round((fpsFrames * 1000) / (nowMs - fpsWindowStart));
        fpsFrames = 0;
        fpsWindowStart = nowMs;
        cur.onFpsSample?.(currentFps);
        if (window.__jarvisAvatarDebug) {
          window.__jarvisAvatarDebug.fps = currentFps;
          window.__jarvisAvatarDebug.state = resolved.state;
        }
      } else if (window.__jarvisAvatarDebug) {
        window.__jarvisAvatarDebug.state = resolved.state;
      }
      if (window.__jarvisAvatarDebug) {
        window.__jarvisAvatarDebug.state = resolved.state;
        window.__jarvisAvatarDebug.audioLevel = Number(cur.audioLevel.toFixed(4));
        window.__jarvisAvatarDebug.micActive = Boolean(cur.micActive);
        (window.__jarvisAvatarDebug as Record<string, unknown>).cameraZ = Number(camera.position.z.toFixed(2));
      }
    };

    // Draw initial frame synchronously so first screenshot/paint is never blank
    animator.update(rig, {
      state: liveRef.current.state,
      stateElapsedSec: 0.9,
      dtSec: 0.016,
      simTimeSec: 0.9,
      cursorX: 0,
      cursorY: 0,
      audioLevel: 0,
      micActive: false,
      taskProgressPct: 0,
      reducedMotion: liveRef.current.reducedMotion,
      userYawOffset: 0,
    });
    renderer.render(scene, camera);
    rafId = requestAnimationFrame(tick);

    snapZoomRef.current = () => {
      if (disposed) return;
      camera.position.z = zoomTargetRef.current;
      const zf = THREE.MathUtils.clamp((3.85 - camera.position.z) / 1.9, 0, 1);
      camera.position.y = THREE.MathUtils.lerp(1.24, 1.86, zf);
      camera.lookAt(0, THREE.MathUtils.lerp(1.10, 1.80, zf), 0);
      if (window.__jarvisAvatarDebug) {
        (window.__jarvisAvatarDebug as Record<string, unknown>).cameraZ = Number(camera.position.z.toFixed(2));
      }
      renderer.render(scene, camera);
    };

    return () => {
      snapZoomRef.current = null;
      disposed = true;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      canvas.removeEventListener('webglcontextlost', onContextLost, false);
      lighting.dispose();
      rig.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      if (canvas.parentElement === mount) mount.removeChild(canvas);
      if (window.__jarvisAvatarDebug?.renderer === 'robot-3d') {
        window.__jarvisAvatarDebug.webglReady = false;
      }
    };
  }, []);

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      cursorRef.current.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      cursorRef.current.y = -(((e.clientY - rect.top) / rect.height) * 2 - 1);
    }
    if (dragRef.current.active) {
      const dx = e.clientX - dragRef.current.startX;
      if (Math.abs(dx) > 4) dragRef.current.moved = true;
      userYawRef.current = THREE.MathUtils.clamp(dragRef.current.startYaw + dx * 0.012, -1.65, 1.65);
    }
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    dragRef.current = { active: true, startX: e.clientX, startYaw: userYawRef.current, moved: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handlePointerUp = () => {
    const wasClick = dragRef.current.active && !dragRef.current.moved;
    dragRef.current.active = false;
    if (wasClick) onInteract?.();
  };

  const toggleZoom = (e: React.MouseEvent) => {
    e.stopPropagation();
    const next = !zoomed;
    setZoomed(next);
    zoomTargetRef.current = next ? 1.95 : 3.85;
    snapZoomRef.current?.();
  };

  const resetView = (e: React.MouseEvent) => {
    e.stopPropagation();
    userYawRef.current = 0;
    zoomTargetRef.current = 3.85;
    setZoomed(false);
    snapZoomRef.current?.();
  };

  return (
    <div
      className={`orb-container robot-stage ${hovering ? 'robot-hover' : ''}`}
      data-avatar-renderer="robot-3d"
      data-avatar-state={state}
      style={active ? undefined : { display: 'none' }}
    >
      <div
        ref={mountRef}
        className="robot-canvas-wrap"
        role="button"
        tabIndex={0}
        aria-label="J.A.R.V.I.S 08 interactive 3D robot — drag to rotate, click to focus command bar, double-click to greet"
        data-testid="robot-3d-stage"
        onPointerMove={handlePointerMove}
        onPointerDown={handlePointerDown}
        onPointerUp={handlePointerUp}
        onPointerLeave={() => {
          setHovering(false);
          dragRef.current.active = false;
          cursorRef.current = { x: 0, y: 0 };
        }}
        onPointerEnter={() => setHovering(true)}
        onDoubleClick={() => stateCtrlRef.current.triggerTransient('boot', 1600)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onInteract?.();
          }
        }}
      />

      <div className="robot-controls-overlay">
        <button type="button" className="btn btn-xs" data-testid="robot-zoom-btn" onClick={toggleZoom}>
          {zoomed ? 'Full View' : 'Close-Up'}
        </button>
        <button type="button" className="btn btn-xs" data-testid="robot-reset-btn" onClick={resetView}>
          Reset Pose
        </button>
      </div>

      <div className="glass-pill">
        <span className={`orb-state-tag state-${state}`}>{AVATAR_STATE_LABELS[state]}</span>
        <span className="orb-caption-text">{caption}</span>
      </div>
    </div>
  );
};

export default Robot3DRenderer;
