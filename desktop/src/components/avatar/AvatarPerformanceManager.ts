import type { AvatarRendererId, AvatarRendererPreference, AvatarState } from './types';

export interface PerformanceProfile {
  targetFps: number;
  maxDpr: number;
  antialias: boolean;
  pauseLoop: boolean;
}

const ACTIVE_60_STATES = new Set<AvatarState>(['boot', 'attention', 'streaming', 'speaking', 'executing', 'success', 'cancelled']);

export function detectWebGLSupport(): { supported: boolean; reason: string; softwareRenderer: boolean } {
  try {
    const canvas = document.createElement('canvas');
    const gl = (canvas.getContext('webgl2', { failIfMajorPerformanceCaveat: false }) ||
      canvas.getContext('webgl', { failIfMajorPerformanceCaveat: false })) as WebGLRenderingContext | null;
    if (!gl) {
      return { supported: false, reason: 'WebGL context unavailable.', softwareRenderer: false };
    }
    let rendererStr = '';
    try {
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      if (ext) rendererStr = String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || '');
    } catch {
      rendererStr = '';
    }
    const isSoftware = /swiftshader|llvmpipe|software|basic render driver/i.test(rendererStr);
    // Explicitly release probe context so we never leak a GPU context
    const loseExt = gl.getExtension('WEBGL_lose_context');
    loseExt?.loseContext();
    return { supported: true, reason: rendererStr || 'webgl-ok', softwareRenderer: isSoftware };
  } catch {
    return { supported: false, reason: 'WebGL probe threw an exception.', softwareRenderer: false };
  }
}

export function chooseAvatarRenderer(opts: {
  preference: AvatarRendererPreference;
  lowResourceMode: boolean;
  webglSupported: boolean;
  webglFailed: boolean;
  softwareRenderer: boolean;
}): { renderer: AvatarRendererId; reason: string } {
  if (opts.lowResourceMode) {
    return { renderer: 'canvas-orb-2d', reason: 'Low-Resource Mode active — using 2D Canvas Orb.' };
  }
  if (opts.preference === 'canvas-orb-2d') {
    return { renderer: 'canvas-orb-2d', reason: 'User selected 2D Canvas Orb.' };
  }
  if (!opts.webglSupported || opts.webglFailed) {
    return { renderer: 'canvas-orb-2d', reason: 'WebGL unavailable/failed — graceful fallback to 2D Canvas Orb.' };
  }
  if (opts.preference === 'auto' && opts.softwareRenderer) {
    // Allow 3D in explicit robot-3d mode; auto chooses lean 2D when only software rasterizer exists
    return { renderer: 'canvas-orb-2d', reason: 'Auto mode detected software rasterizer — using 2D Orb.' };
  }
  return { renderer: 'robot-3d', reason: 'Original 3D J.A.R.V.I.S 08 Robot active.' };
}

/**
 * Throttles rendering specifically for 8 GB RAM / GTX 1650 Windows laptops:
 * - Hidden / minimized / sleeping -> pause loop completely (0 FPS).
 * - Unfocused window -> ~10 FPS calm idle.
 * - Idle -> ~30 FPS.
 * - Active interaction / streaming / boot / dragging -> up to 60 FPS.
 */
export function computePerformanceProfile(opts: {
  state: AvatarState;
  windowHidden: boolean;
  windowFocused: boolean;
  interacting: boolean;
  reducedMotion: boolean;
  lowResourceMode: boolean;
}): PerformanceProfile {
  if (opts.windowHidden || opts.lowResourceMode) {
    return { targetFps: 0, maxDpr: 1, antialias: false, pauseLoop: true };
  }
  if (opts.state === 'sleeping') {
    return { targetFps: 6, maxDpr: 1.0, antialias: true, pauseLoop: false };
  }
  if (opts.reducedMotion) {
    return { targetFps: 12, maxDpr: 1.25, antialias: true, pauseLoop: false };
  }
  if (!opts.windowFocused && !opts.interacting && !ACTIVE_60_STATES.has(opts.state)) {
    return { targetFps: 10, maxDpr: 1.25, antialias: true, pauseLoop: false };
  }
  const active = opts.interacting || ACTIVE_60_STATES.has(opts.state);
  return {
    targetFps: active ? 60 : 30,
    maxDpr: Math.min(window.devicePixelRatio || 1, 1.5),
    antialias: true,
    pauseLoop: false,
  };
}
