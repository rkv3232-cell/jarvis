/**
 * Voice UI State Machine (v1.0.0-rc1).
 *
 * Guarantees:
 * - Starts strictly in 'idle' (microphone OFF, playback OFF).
 * - Monotonic turn IDs prevent stale TTS/STT responses from speaking after interruption.
 */

export type VoiceUIState =
  | 'idle'
  | 'recording'
  | 'transcribing'
  | 'reviewing'
  | 'synthesizing'
  | 'speaking'
  | 'paused'
  | 'interrupted'
  | 'error'
  | 'unavailable';

export const VOICE_STATE_LABELS: Record<VoiceUIState, string> = {
  idle: 'VOICE IDLE',
  recording: 'MIC RECORDING',
  transcribing: 'TRANSCRIBING',
  reviewing: 'REVIEW TRANSCRIPT',
  synthesizing: 'PREPARING VOICE',
  speaking: 'SPEAKING',
  paused: 'PAUSED',
  interrupted: 'INTERRUPTED',
  error: 'VOICE ERROR',
  unavailable: 'UNAVAILABLE',
};

export class TurnGuard {
  private currentTurn = 0;

  next(): number {
    this.currentTurn += 1;
    return this.currentTurn;
  }

  invalidate(): number {
    this.currentTurn += 1;
    return this.currentTurn;
  }

  isCurrent(turnId: number): boolean {
    return turnId === this.currentTurn;
  }

  get active(): number {
    return this.currentTurn;
  }
}
