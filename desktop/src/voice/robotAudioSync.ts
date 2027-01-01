/**
 * Smooth RMS amplitude envelope filter driving J.A.R.V.I.S 08 3D robot mouth sync.
 *
 * Guarantees:
 * - Driven strictly by genuine Web Audio AnalyserNode RMS or backend PCM WAV envelope.
 * - Never fabricates oscillation when audioLevel is 0.
 * - Snaps cleanly to 0 below noise floor so the mouth closes naturally during silence.
 */

export class AudioLevelSmoother {
  private value = 0;
  private peak = 0;

  update(rawLevel: number): number {
    const clamped = Number.isFinite(rawLevel) ? Math.max(0, Math.min(1, rawLevel)) : 0;
    const alpha = clamped > this.value ? 0.58 : 0.22;
    this.value = this.value + (clamped - this.value) * alpha;
    if (this.value < 0.008) this.value = 0;
    if (this.value > this.peak) this.peak = this.value;
    return this.value;
  }

  reset(): number {
    this.value = 0;
    return 0;
  }

  resetPeak(): void {
    this.peak = 0;
  }

  get current(): number {
    return this.value;
  }

  get peakObserved(): number {
    return this.peak;
  }
}
