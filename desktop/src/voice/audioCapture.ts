/**
 * Explicit Opt-In Microphone Capture & PCM WAV Encoder (v1.0.0-rc1).
 *
 * Privacy & safety guarantees:
 * - Microphone starts STRICTLY OFF. Never auto-activates on mount or startup.
 * - Releases hardware stream tracks immediately on stop, cancel, silence, max cap, or error.
 * - Never retains raw recordings to disk (`retain_raw_audio = false`).
 * - Handles permission denied, disconnected devices, and silence honestly.
 */

export interface MicDeviceOption {
  deviceId: string;
  label: string;
}

export interface CaptureResult {
  ok: boolean;
  audioBase64?: string;
  durationSec?: number;
  rmsLevel?: number;
  errorCode?: string;
  message?: string;
}

export interface StartCaptureOptions {
  deviceId?: string;
  maxDurationSec?: number;
  silenceAutoStopMs?: number;
  onLevel?: (rms01: number) => void;
  onMaxReached?: (res: CaptureResult) => void;
}

function encodeWav16kMono(chunks: Float32Array[], inputRate: number, targetRate = 16000): { base64: string; durationSec: number; rms: number } {
  let totalLen = 0;
  for (const c of chunks) totalLen += c.length;
  const merged = new Float32Array(totalLen);
  let off = 0;
  for (const c of chunks) {
    merged.set(c, off);
    off += c.length;
  }

  const ratio = inputRate / targetRate;
  const outLen = Math.max(1, Math.floor(merged.length / ratio));
  const pcm = new Int16Array(outLen);
  let sumSq = 0;
  for (let i = 0; i < outLen; i++) {
    const srcIdx = Math.min(merged.length - 1, Math.floor(i * ratio));
    const s = Math.max(-1, Math.min(1, merged[srcIdx]));
    sumSq += s * s;
    pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  const rms = Math.sqrt(sumSq / outLen);

  const dataBytes = pcm.length * 2;
  const buf = new ArrayBuffer(44 + dataBytes);
  const view = new DataView(buf);
  const writeStr = (pos: number, s: string) => {
    for (let i = 0; i < s.length; i++) view.setUint8(pos + i, s.charCodeAt(i));
  };
  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + dataBytes, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, targetRate, true);
  view.setUint32(28, targetRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, dataBytes, true);
  let p = 44;
  for (let i = 0; i < pcm.length; i++, p += 2) {
    view.setInt16(p, pcm[i], true);
  }

  const bytes = new Uint8Array(buf);
  let bin = '';
  const chunkSz = 0x4000;
  for (let i = 0; i < bytes.length; i += chunkSz) {
    bin += String.fromCharCode(...bytes.subarray(i, i + chunkSz));
  }
  return {
    base64: btoa(bin),
    durationSec: outLen / targetRate,
    rms,
  };
}

export class AudioCaptureEngine {
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private srcNode: MediaStreamAudioSourceNode | null = null;
  private procNode: ScriptProcessorNode | null = null;
  private chunks: Float32Array[] = [];
  private sampleRate = 48000;
  private startedAtMs = 0;
  private lastVoiceMs = 0;
  private maxTimer: number | null = null;
  private active = false;

  async listMicrophones(): Promise<MicDeviceOption[]> {
    if (!navigator.mediaDevices?.enumerateDevices) return [];
    try {
      const all = await navigator.mediaDevices.enumerateDevices();
      return all
        .filter((d) => d.kind === 'audioinput')
        .map((d, idx) => ({
          deviceId: d.deviceId || `mic-${idx}`,
          label: d.label || `Microphone ${idx + 1}`,
        }));
    } catch {
      return [];
    }
  }

  get isRecording(): boolean {
    return this.active;
  }

  async start(opts: StartCaptureOptions = {}): Promise<{ ok: boolean; errorCode?: string; message?: string }> {
    this.cancel();
    if (!navigator.mediaDevices?.getUserMedia) {
      return { ok: false, errorCode: 'MIC_UNAVAILABLE', message: 'Microphone API is unavailable in this environment.' };
    }
    try {
      const audioConstraint: MediaTrackConstraints | boolean = opts.deviceId
        ? { deviceId: { exact: opts.deviceId }, echoCancellation: true, noiseSuppression: true }
        : { echoCancellation: true, noiseSuppression: true };
      const stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraint, video: false });
      this.stream = stream;

      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AC();
      this.ctx = ctx;
      this.sampleRate = ctx.sampleRate || 48000;
      const src = ctx.createMediaStreamSource(stream);
      this.srcNode = src;
      const proc = ctx.createScriptProcessor(2048, 1, 1);
      this.procNode = proc;
      this.chunks = [];
      this.active = true;
      this.startedAtMs = performance.now();
      this.lastVoiceMs = this.startedAtMs;

      const maxMs = Math.min(30, Math.max(2, opts.maxDurationSec ?? 25)) * 1000;
      const silenceMs = opts.silenceAutoStopMs ?? 0;

      proc.onaudioprocess = (ev) => {
        if (!this.active) return;
        const ch = ev.inputBuffer.getChannelData(0);
        this.chunks.push(new Float32Array(ch));
        let sumSq = 0;
        for (let i = 0; i < ch.length; i++) sumSq += ch[i] * ch[i];
        const rms = Math.min(1, Math.sqrt(sumSq / Math.max(1, ch.length)) * 4.0);
        opts.onLevel?.(rms);
        if (rms > 0.04) this.lastVoiceMs = performance.now();
        if (silenceMs > 0 && performance.now() - this.startedAtMs > 1500 && performance.now() - this.lastVoiceMs > silenceMs) {
          const res = this.stop();
          opts.onMaxReached?.(res);
        }
      };

      src.connect(proc);
      proc.connect(ctx.destination);

      this.maxTimer = window.setTimeout(() => {
        if (this.active) {
          const res = this.stop();
          opts.onMaxReached?.(res);
        }
      }, maxMs);

      return { ok: true };
    } catch (err) {
      this.release();
      const name = err instanceof DOMException ? err.name : '';
      if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
        return { ok: false, errorCode: 'MIC_PERMISSION_DENIED', message: 'Microphone permission denied by user or OS.' };
      }
      if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
        return { ok: false, errorCode: 'MIC_NOT_FOUND', message: 'No microphone device found or mic disconnected.' };
      }
      return { ok: false, errorCode: 'MIC_OPEN_FAILED', message: `Could not start microphone: ${String(err)}` };
    }
  }

  stop(): CaptureResult {
    if (!this.active) {
      return { ok: false, errorCode: 'NOT_RECORDING', message: 'Microphone is not active.' };
    }
    const collected = this.chunks;
    const rate = this.sampleRate;
    this.release();
    if (!collected.length) {
      return { ok: false, errorCode: 'EMPTY_AUDIO', message: 'No audio frames captured.' };
    }
    const encoded = encodeWav16kMono(collected, rate, 16000);
    if (encoded.durationSec < 0.25) {
      return { ok: false, errorCode: 'AUDIO_TOO_SHORT', message: 'Recording too short (<0.25s). Please hold and speak clearly.' };
    }
    if (encoded.rms < 0.008) {
      return { ok: false, errorCode: 'SILENT_AUDIO', message: 'Audio looks silent — check microphone input.' };
    }
    return {
      ok: true,
      audioBase64: encoded.base64,
      durationSec: Number(encoded.durationSec.toFixed(2)),
      rmsLevel: Number(encoded.rms.toFixed(4)),
    };
  }

  cancel(): void {
    this.release();
  }

  private release(): void {
    this.active = false;
    if (this.maxTimer !== null) {
      clearTimeout(this.maxTimer);
      this.maxTimer = null;
    }
    if (this.procNode) {
      try {
        this.procNode.onaudioprocess = null;
        this.procNode.disconnect();
      } catch {
        // ignore
      }
      this.procNode = null;
    }
    if (this.srcNode) {
      try {
        this.srcNode.disconnect();
      } catch {
        // ignore
      }
      this.srcNode = null;
    }
    if (this.stream) {
      // IMMEDIATELY release mic hardware!
      for (const t of this.stream.getTracks()) {
        try {
          t.stop();
        } catch {
          // ignore
        }
      }
      this.stream = null;
    }
    if (this.ctx) {
      void this.ctx.close().catch(() => {});
      this.ctx = null;
    }
    this.chunks = [];
  }
}
