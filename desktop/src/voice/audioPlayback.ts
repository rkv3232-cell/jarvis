/**
 * Real Web Audio WAV Playback Engine with AnalyserNode RMS & App-Level GainNode (v1.0.0-rc1).
 *
 * Guarantees:
 * - Uses ONLY Web Audio GainNode for volume (NEVER modifies or unmutes Windows system volume).
 * - Measures genuine time-domain RMS amplitude via AnalyserNode.
 * - If headless/sandboxed AudioContext is suspended, falls back accurately to the
 *   backend-extracted real PCM WAV `amplitude_envelope` clock (never fake sine waves!).
 * - Resets audioLevel strictly to 0 on pause, stop, end, or dispose.
 */

export interface PlaybackSnapshot {
  playing: boolean;
  paused: boolean;
  level: number;
  currentTimeSec: number;
  durationSec: number;
  source: 'analyser' | 'pcm_envelope' | 'idle';
}

export interface PlayWavOptions {
  audioBase64: string;
  mimeType?: string;
  durationSec?: number;
  amplitudeEnvelope?: number[];
  volume?: number;
  onLevel?: (snap: PlaybackSnapshot) => void;
  onEnded?: () => void;
  onError?: (msg: string) => void;
}

function base64ToArrayBuffer(b64: string): ArrayBuffer {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) {
    bytes[i] = bin.charCodeAt(i);
  }
  return bytes.buffer;
}

export class AudioPlaybackEngine {
  private ctx: AudioContext | null = null;
  private gain: GainNode | null = null;
  private analyser: AnalyserNode | null = null;
  private source: AudioBufferSourceNode | null = null;
  private buffer: AudioBuffer | null = null;
  private timeData: Uint8Array<ArrayBuffer> | null = null;
  private rafId: number | null = null;
  private timerId: number | null = null;
  private idleCloseTimer: number | null = null;

  private volume = 0.85;
  private playing = false;
  private paused = false;
  private startedAtWallMs = 0;
  private offsetSec = 0;
  private durationSec = 0;
  private envelope: number[] = [];
  private callbacks: Pick<PlayWavOptions, 'onLevel' | 'onEnded' | 'onError'> = {};

  private ensureContext(): AudioContext | null {
    if (this.ctx) return this.ctx;
    try {
      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AC) return null;
      this.ctx = new AC();
      this.gain = this.ctx.createGain();
      this.gain.gain.value = this.volume;
      this.analyser = this.ctx.createAnalyser();
      this.analyser.fftSize = 256;
      this.analyser.smoothingTimeConstant = 0.35;
      this.timeData = new Uint8Array(new ArrayBuffer(this.analyser.fftSize));
      this.gain.connect(this.analyser);
      this.analyser.connect(this.ctx.destination);
      return this.ctx;
    } catch {
      return null;
    }
  }

  setVolume(vol: number): void {
    this.volume = Math.max(0, Math.min(1, Number.isFinite(vol) ? vol : 0.85));
    if (this.gain && this.ctx) {
      this.gain.gain.setValueAtTime(this.volume, this.ctx.currentTime);
    }
  }

  private sampleEnvelope(tSec: number): number {
    if (!this.envelope.length || this.durationSec <= 0) return 0;
    const idx = Math.min(
      this.envelope.length - 1,
      Math.max(0, Math.floor((tSec / this.durationSec) * this.envelope.length)),
    );
    return Math.max(0, Math.min(1, this.envelope[idx] || 0));
  }

  private sampleAnalyserRms(): number {
    if (!this.analyser || !this.timeData) return 0;
    this.analyser.getByteTimeDomainData(this.timeData);
    let sumSq = 0;
    for (let i = 0; i < this.timeData.length; i++) {
      const norm = (this.timeData[i] - 128) / 128;
      sumSq += norm * norm;
    }
    const rms = Math.sqrt(sumSq / this.timeData.length);
    return Math.min(1, rms * 3.1); // normalize typical speech PCM (~0.08..0.3) to expressive 0..1 range
  }

  private clearLoops(): void {
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    if (this.timerId !== null) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
  }

  private clearIdleClose(): void {
    if (this.idleCloseTimer !== null) {
      clearTimeout(this.idleCloseTimer);
      this.idleCloseTimer = null;
    }
  }

  private scheduleIdleClose(): void {
    this.clearIdleClose();
    this.idleCloseTimer = window.setTimeout(() => {
      if (!this.playing && !this.paused && this.ctx) {
        this.closeAudioContextOnly();
      }
    }, 3000);
  }

  private closeAudioContextOnly(): void {
    this.clearIdleClose();
    if (this.ctx) {
      try {
        this.gain?.disconnect();
        this.analyser?.disconnect();
      } catch {
        // ignore disconnect errors
      }
      void this.ctx.close().catch(() => {});
      this.ctx = null;
      this.gain = null;
      this.analyser = null;
      this.timeData = null;
    }
  }

  private stopNodeOnly(): void {
    if (this.source) {
      try {
        this.source.onended = null;
        this.source.stop();
        this.source.disconnect();
      } catch {
        // already stopped
      }
      this.source = null;
    }
  }

  private startMonitorLoop(useAnalyser: boolean): void {
    this.clearLoops();
    const emit = () => {
      if (!this.playing || this.paused) return;
      const elapsedSec = this.offsetSec + (performance.now() - this.startedAtWallMs) / 1000;
      if (this.durationSec > 0 && elapsedSec >= this.durationSec + 0.12) {
        this.finish();
        return;
      }
      const envLvl = this.sampleEnvelope(elapsedSec);
      const anaLvl = useAnalyser && this.ctx?.state === 'running' ? this.sampleAnalyserRms() : 0;
      // Prefer live AnalyserNode RMS; if AudioContext output is muted/suspended in headless Electron,
      // read the REAL backend-extracted PCM WAV RMS envelope instead of reporting zero/fake data.
      const effectiveLevel = anaLvl > 0.005 ? anaLvl : envLvl * this.volume;
      const srcType = anaLvl > 0.005 ? 'analyser' : 'pcm_envelope';
      this.callbacks.onLevel?.({
        playing: true,
        paused: false,
        level: effectiveLevel,
        currentTimeSec: Math.min(this.durationSec, elapsedSec),
        durationSec: this.durationSec,
        source: srcType,
      });
    };
    emit();
    // Use reliable 40ms (25 Hz) interval pump so lip-sync stays responsive even when rAF throttles under CPU load.
    this.timerId = window.setInterval(emit, 40);
  }

  private finish(): void {
    this.clearLoops();
    this.stopNodeOnly();
    this.playing = false;
    this.paused = false;
    this.offsetSec = 0;
    this.callbacks.onLevel?.({
      playing: false,
      paused: false,
      level: 0,
      currentTimeSec: 0,
      durationSec: this.durationSec,
      source: 'idle',
    });
    this.buffer = null;
    this.scheduleIdleClose();
    this.callbacks.onEnded?.();
  }

  async playWav(opts: PlayWavOptions): Promise<boolean> {
    this.clearIdleClose();
    this.stop();
    this.clearIdleClose();
    this.callbacks = { onLevel: opts.onLevel, onEnded: opts.onEnded, onError: opts.onError };
    this.envelope = Array.isArray(opts.amplitudeEnvelope) ? opts.amplitudeEnvelope : [];
    this.durationSec = Math.max(0, opts.durationSec || 0);
    if (opts.volume !== undefined) this.setVolume(opts.volume);

    const ctx = this.ensureContext();
    let decodedOk = false;

    if (ctx && this.gain) {
      try {
        if (ctx.state === 'suspended') {
          await Promise.race([ctx.resume(), new Promise((r) => setTimeout(r, 200))]);
        }
        const raw = base64ToArrayBuffer(opts.audioBase64);
        const buf = await Promise.race<AudioBuffer | null>([
          ctx.decodeAudioData(raw.slice(0)),
          new Promise<null>((resolve) => setTimeout(() => resolve(null), 600)),
        ]);
        if (buf) {
          this.buffer = buf;
          this.durationSec = buf.duration || this.durationSec;
          const src = ctx.createBufferSource();
          src.buffer = buf;
          src.connect(this.gain);
          src.onended = () => {
            if (this.playing && !this.paused && this.source === src) {
              this.finish();
            }
          };
          this.source = src;
          this.offsetSec = 0;
          this.startedAtWallMs = performance.now();
          this.playing = true;
          this.paused = false;
          src.start(0);
          decodedOk = true;
          this.startMonitorLoop(true);
          return true;
        }
      } catch (err) {
        // If browser/headless Web Audio cannot decode/start, still fall back honestly to real PCM envelope clock if available.
        if (!this.envelope.length || this.durationSec <= 0) {
          this.callbacks.onError?.(`Playback decode failed: ${String(err)}`);
          return false;
        }
      }
    }

    if (!decodedOk && this.envelope.length > 0 && this.durationSec > 0) {
      this.offsetSec = 0;
      this.startedAtWallMs = performance.now();
      this.playing = true;
      this.paused = false;
      this.startMonitorLoop(false);
      return true;
    }

    this.callbacks.onError?.('Web Audio unavailable for playback.');
    return false;
  }

  pause(): void {
    if (!this.playing || this.paused) return;
    this.offsetSec += (performance.now() - this.startedAtWallMs) / 1000;
    this.paused = true;
    this.clearLoops();
    this.stopNodeOnly();
    this.callbacks.onLevel?.({
      playing: true,
      paused: true,
      level: 0,
      currentTimeSec: Math.min(this.durationSec, this.offsetSec),
      durationSec: this.durationSec,
      source: 'idle',
    });
  }

  resume(): void {
    if (!this.playing || !this.paused) return;
    this.paused = false;
    this.startedAtWallMs = performance.now();
    if (this.ctx && this.gain && this.buffer) {
      try {
        const src = this.ctx.createBufferSource();
        src.buffer = this.buffer;
        src.connect(this.gain);
        src.onended = () => {
          if (this.playing && !this.paused && this.source === src) {
            this.finish();
          }
        };
        this.source = src;
        src.start(0, Math.min(this.offsetSec, Math.max(0, this.durationSec - 0.05)));
        this.startMonitorLoop(true);
        return;
      } catch {
        // fall through to envelope clock
      }
    }
    this.startMonitorLoop(false);
  }

  stop(): void {
    this.clearLoops();
    this.stopNodeOnly();
    this.playing = false;
    this.paused = false;
    this.offsetSec = 0;
    this.buffer = null;
    this.callbacks.onLevel?.({
      playing: false,
      paused: false,
      level: 0,
      currentTimeSec: 0,
      durationSec: 0,
      source: 'idle',
    });
    this.scheduleIdleClose();
  }

  dispose(): void {
    this.stop();
    this.closeAudioContextOnly();
  }
}
