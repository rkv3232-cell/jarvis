import React, { useEffect, useRef } from 'react';
import type { OrbState } from '../types';

interface VoiceCoreVisualizerProps {
  orbState: OrbState;
  caption: string;
  lowResourceMode: boolean;
  windowHidden: boolean;
  theme: 'dark' | 'light';
  hideCaption?: boolean;
  onCoreClick?: () => void;
}

const NUM_WAVE_BINS = 72;

function drawSpacedText(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, spacing: number): void {
  const chars = text.split('');
  const widths = chars.map((ch) => ctx.measureText(ch).width);
  const totalW = widths.reduce((a, b) => a + b, 0) + spacing * (chars.length - 1);
  let curX = x - totalW * 0.5;
  for (let i = 0; i < chars.length; i++) {
    ctx.fillText(chars[i], curX + widths[i] * 0.5, y);
    curX += widths[i] + spacing;
  }
}

const STATE_PALETTE: Record<OrbState, { accent: string; ring: string; label: string }> = {
  idle: { accent: '#00e5ff', ring: '#ff3cac', label: 'STATUS : STANDBY' },
  listening: { accent: '#2ef2b8', ring: '#2ef2b8', label: 'STATUS : LISTENING' },
  thinking: { accent: '#fbbf24', ring: '#f59e0b', label: 'STATUS : THINKING' },
  executing: { accent: '#fb923c', ring: '#fbbf24', label: 'STATUS : EXECUTING' },
  speaking: { accent: '#f472b6', ring: '#ff3cac', label: 'STATUS : SPEAKING' },
  success: { accent: '#34d399', ring: '#10b981', label: 'STATUS : VERIFIED OK' },
  error: { accent: '#f87171', ring: '#ef4444', label: 'STATUS : ATTENTION' },
};

/**
 * Reconstructed J.A.R.V.I.S 08 Vector Canvas Orb (preserved from pre-omega/code_snap).
 * Pure zero-dependency 2D canvas — pauses animation cleanly when minimized, hidden, or in Low-Resource Mode.
 */
export const VoiceCoreVisualizer: React.FC<VoiceCoreVisualizerProps> = React.memo(({
  orbState,
  caption,
  lowResourceMode,
  windowHidden,
  theme,
  hideCaption = false,
  onCoreClick,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const stateRef = useRef({ orbState, lowResourceMode, windowHidden, theme });
  stateRef.current = { orbState, lowResourceMode, windowHidden, theme };

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d', { alpha: false });
    if (!ctx) return;

    let width = 420;
    let height = 380;
    let cx = 210;
    let cy = 200;
    let baseR = 112;
    const spectrum = new Float32Array(NUM_WAVE_BINS);
    const ptX = new Float32Array(NUM_WAVE_BINS);
    const ptY = new Float32Array(NUM_WAVE_BINS);
    let rafId = 0;
    let simClock = 0;
    let lastTime = performance.now();

    let drawFn: ((now: number) => void) | null = null;
    const resize = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      width = Math.max(240, parent.clientWidth || 420);
      height = Math.max(240, parent.clientHeight || 380);
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      cx = width * 0.5;
      cy = height * 0.54;
      baseR = Math.max(72, Math.min(width * 0.25, height * 0.26, 148));
      // Resize clears HTML5 canvas; redraw immediately when idle loop is paused!
      if (drawFn && (stateRef.current.lowResourceMode || stateRef.current.windowHidden)) {
        drawFn(performance.now());
      }
    };

    resize();
    const ro = new ResizeObserver(resize);
    if (canvas.parentElement) ro.observe(canvas.parentElement);

    const drawFrame = (now: number) => {
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;
      const { orbState: os, theme: th, lowResourceMode: lr } = stateRef.current;
      const isLight = th === 'light';
      const pal = STATE_PALETTE[os] || STATE_PALETTE.idle;
      const energetic = os === 'thinking' || os === 'executing' || os === 'speaking' || os === 'listening';

      simClock += lr ? 0 : dt;

      for (let i = 0; i < NUM_WAVE_BINS; i++) {
        const theta = (i / NUM_WAVE_BINS) * Math.PI * 2;
        const target = energetic
          ? 0.16 + 0.34 * Math.pow(0.5 + 0.5 * Math.sin(theta * 3 - simClock * 4.5), 2)
          : 0.06 + 0.03 * Math.sin(theta * 3 + simClock * 2.0);
        spectrum[i] = lr ? target * 0.6 : spectrum[i] + (target - spectrum[i]) * Math.min(1, dt * 12);
      }

      // 1. Background
      if (isLight) {
        ctx.fillStyle = '#f1f5f9';
      } else {
        const bg = ctx.createRadialGradient(cx, cy, baseR * 0.12, cx, cy, Math.max(width, height) * 0.72);
        bg.addColorStop(0, '#071120');
        bg.addColorStop(0.6, '#040811');
        bg.addColorStop(1, '#020408');
        ctx.fillStyle = bg;
      }
      ctx.fillRect(0, 0, width, height);

      ctx.save();
      ctx.translate(cx, cy);

      // 2. Outer Telemetry Rings + Corner Brackets
      for (const frac of [1.46, 1.31, 1.18]) {
        ctx.beginPath();
        ctx.arc(0, 0, baseR * frac, 0, Math.PI * 2);
        ctx.strokeStyle = isLight ? 'rgba(14, 116, 144, 0.2)' : 'rgba(0, 212, 255, 0.15)';
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      ctx.save();
      ctx.rotate(simClock * 0.09);
      ctx.setLineDash([3, 6]);
      ctx.beginPath();
      ctx.arc(0, 0, baseR * 1.24, 0, Math.PI * 2);
      ctx.strokeStyle = isLight ? 'rgba(15, 118, 110, 0.35)' : 'rgba(0, 212, 255, 0.32)';
      ctx.lineWidth = 1.1;
      ctx.stroke();
      ctx.restore();

      for (const ang of [Math.PI * 0.25, Math.PI * 0.75, Math.PI * 1.25, Math.PI * 1.75]) {
        ctx.beginPath();
        ctx.arc(0, 0, baseR * 1.285, ang - 0.22, ang + 0.22);
        ctx.strokeStyle = pal.accent;
        ctx.lineWidth = 2.6;
        ctx.stroke();
      }

      // 3. Inner 12-Blade Turbine Core
      const coreOuterR = baseR * 0.44;
      const irisInnerR = baseR * 0.2;
      ctx.beginPath();
      ctx.arc(0, 0, coreOuterR, 0, Math.PI * 2);
      ctx.fillStyle = isLight ? '#e2e8f0' : '#081326';
      ctx.fill();

      ctx.save();
      ctx.rotate(simClock * (energetic ? 1.5 : 0.18));
      for (let i = 0; i < 12; i++) {
        const a1 = (i / 12) * Math.PI * 2;
        const a2 = ((i + 0.72) / 12) * Math.PI * 2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a1) * irisInnerR * 1.1, Math.sin(a1) * irisInnerR * 1.1);
        ctx.lineTo(Math.cos(a2) * coreOuterR * 0.94, Math.sin(a2) * coreOuterR * 0.94);
        ctx.lineTo(Math.cos(a1 + 0.48) * coreOuterR * 0.94, Math.sin(a1 + 0.48) * coreOuterR * 0.94);
        ctx.closePath();
        ctx.fillStyle = isLight ? 'rgba(51, 65, 85, 0.22)' : i % 2 === 0 ? 'rgba(13, 28, 52, 0.88)' : 'rgba(9, 20, 38, 0.92)';
        ctx.fill();
        ctx.strokeStyle = isLight ? 'rgba(14, 116, 144, 0.28)' : 'rgba(0, 212, 255, 0.24)';
        ctx.lineWidth = 0.9;
        ctx.stroke();
      }
      ctx.restore();

      // 4. 8-Segment Iris Ring
      const segR = baseR * 0.17;
      const gap = 0.17;
      const segSpan = (Math.PI * 2) / 8 - gap;
      ctx.save();
      ctx.rotate(-simClock * (energetic ? 1.3 : 0.25));
      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = Math.max(2.6, baseR * 0.026);
      for (let s = 0; s < 8; s++) {
        const sa = s * ((Math.PI * 2) / 8) + gap * 0.5;
        ctx.beginPath();
        ctx.arc(0, 0, segR, sa, sa + segSpan);
        ctx.stroke();
      }
      ctx.restore();

      // Center core glow dot
      ctx.beginPath();
      ctx.arc(0, 0, Math.max(2.8, baseR * 0.024), 0, Math.PI * 2);
      ctx.fillStyle = '#ffffff';
      ctx.fill();

      // 5. Liquid Ribbon Waveforms (skipped when lowResourceMode for minimal CPU)
      if (!lr) {
        const outerR = baseR * 0.955;
        const maxDepth = outerR - baseR * 0.46;
        const layers = [
          { stroke: isLight ? 'rgba(2, 132, 199, 0.7)' : 'rgba(59, 130, 246, 0.75)', fill: isLight ? 'rgba(2, 132, 199, 0.18)' : 'rgba(0, 229, 255, 0.2)', shift: 0.35, off: 8 },
          { stroke: pal.accent, fill: isLight ? 'rgba(13, 148, 136, 0.18)' : 'rgba(0, 240, 255, 0.16)', shift: 0.0, off: 0 },
          { stroke: pal.ring, fill: isLight ? 'rgba(219, 39, 119, 0.14)' : 'rgba(232, 121, 249, 0.14)', shift: -0.4, off: 18 },
        ];
        for (const l of layers) {
          for (let i = 0; i < NUM_WAVE_BINS; i++) {
            const amp = spectrum[(i + l.off) % NUM_WAVE_BINS];
            const theta = (i / NUM_WAVE_BINS) * Math.PI * 2 + l.shift;
            const r = outerR - Math.min(maxDepth, amp * maxDepth);
            ptX[i] = Math.cos(theta) * r;
            ptY[i] = Math.sin(theta) * r;
          }
          ctx.beginPath();
          for (let i = 0; i < NUM_WAVE_BINS; i++) {
            const next = (i + 1) % NUM_WAVE_BINS;
            const mx = (ptX[i] + ptX[next]) * 0.5;
            const my = (ptY[i] + ptY[next]) * 0.5;
            if (i === 0) ctx.moveTo(mx, my);
            ctx.quadraticCurveTo(ptX[i], ptY[i], mx, my);
          }
          ctx.closePath();
          ctx.fillStyle = l.fill;
          ctx.fill();
          ctx.strokeStyle = l.stroke;
          ctx.lineWidth = 1.3;
          ctx.stroke();
        }
      }

      // 6. Containment Ring + 72 Ticks
      ctx.beginPath();
      ctx.arc(0, 0, baseR, 0, Math.PI * 2);
      ctx.strokeStyle = pal.ring;
      ctx.lineWidth = 2.4;
      ctx.stroke();

      for (let t = 0; t < 72; t++) {
        const ang = (t / 72) * Math.PI * 2 - Math.PI * 0.5;
        const r1 = t % 6 === 0 ? baseR * 0.90 : baseR * 0.925;
        ctx.beginPath();
        ctx.moveTo(Math.cos(ang) * r1, Math.sin(ang) * r1);
        ctx.lineTo(Math.cos(ang) * baseR * 0.96, Math.sin(ang) * baseR * 0.96);
        ctx.strokeStyle = t % 6 === 0 ? pal.ring : (isLight ? 'rgba(100,116,139,0.35)' : 'rgba(217,70,239,0.32)');
        ctx.lineWidth = t % 6 === 0 ? 1.3 : 0.8;
        ctx.stroke();
      }

      // 7. Bottom Curved Status Arc
      const innerArcR = baseR * 1.13;
      const outerArcR = baseR * 1.36;
      ctx.beginPath();
      ctx.arc(0, 0, outerArcR, Math.PI * 0.22, Math.PI * 0.78, false);
      ctx.arc(0, 0, innerArcR, Math.PI * 0.78, Math.PI * 0.22, true);
      ctx.closePath();
      ctx.fillStyle = isLight ? 'rgba(226, 232, 240, 0.95)' : 'rgba(5, 11, 22, 0.96)';
      ctx.fill();
      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = 1.1;
      ctx.stroke();

      ctx.font = `700 ${Math.max(8, Math.round(baseR * 0.068))}px ui-monospace, Consolas, monospace`;
      ctx.fillStyle = isLight ? '#0f766e' : pal.accent;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(pal.label, 0, innerArcR + (outerArcR - innerArcR) * 0.5);

      ctx.restore();

      // 8. Authentic Header Inside Canvas
      const titleY = Math.max(20, cy - baseR * 1.54);
      const tSize = Math.max(15, Math.round(baseR * 0.16));
      ctx.font = `700 ${tSize}px "Segoe UI", system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = isLight ? '#0f766e' : '#2ef2b8';
      drawSpacedText(ctx, 'J.A.R.V.I.S 08', cx, titleY, 3.8);

      const subSize = Math.max(8, Math.round(baseR * 0.06));
      ctx.font = `600 ${subSize}px "Segoe UI", system-ui, sans-serif`;
      ctx.fillStyle = isLight ? '#475569' : '#5a789a';
      drawSpacedText(ctx, lr ? 'LOW-RESOURCE MODE' : 'PC-FIRST AI CORE', cx, titleY + tSize * 0.95, 2.4);

      if (!lr && !stateRef.current.windowHidden && !document.hidden) {
        rafId = requestAnimationFrame(drawFrame);
      }
    };

    drawFn = drawFrame;
    drawFrame(performance.now());

    const onVis = () => {
      if (!document.hidden && !stateRef.current.lowResourceMode && !stateRef.current.windowHidden) {
        cancelAnimationFrame(rafId);
        lastTime = performance.now();
        rafId = requestAnimationFrame(drawFrame);
      }
    };
    document.addEventListener('visibilitychange', onVis);

    return () => {
      cancelAnimationFrame(rafId);
      document.removeEventListener('visibilitychange', onVis);
      ro.disconnect();
    };
  }, [orbState, lowResourceMode, windowHidden, theme]);

  const pal = STATE_PALETTE[orbState] || STATE_PALETTE.idle;

  return (
    <div className="orb-container">
      <div
        className="orb-canvas-wrap"
        role="button"
        tabIndex={0}
        aria-label={`J.A.R.V.I.S 08 Orb (${orbState})`}
        onClick={onCoreClick}
        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onCoreClick?.()}
      >
        <canvas ref={canvasRef} className="orb-canvas" />
      </div>
      {!hideCaption && (
        <div className="orb-caption glass-pill" style={{ borderColor: pal.accent }}>
          <span className="orb-state-tag" style={{ color: pal.accent }}>
            {orbState.toUpperCase()} {lowResourceMode ? '• LOW-CPU' : ''}
          </span>
          <p className="orb-caption-text">{caption}</p>
        </div>
      )}
    </div>
  );
});
