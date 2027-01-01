import { AVATAR_STATE_PRIORITY, type AvatarState } from './types';

export interface ResolvedAvatarTransition {
  state: AvatarState;
  changedAtMs: number;
  previousState: AvatarState;
  reason: string;
}

/**
 * Deterministic priority-aware AvatarStateController.
 *
 * Ensures:
 * - No conflicting state flaps or stale animations after backend reconnect.
 * - Boot runs briefly once on startup before settling into idle.
 * - Verified success/cancelled holds long enough to be clearly seen, then returns cleanly.
 * - Real offline/error states immediately preempt lower-priority animations.
 */
export class AvatarStateController {
  private current: AvatarState = 'boot';
  private changedAtMs = performance.now();
  private previous: AvatarState = 'idle';
  private transientState: AvatarState | null = null;
  private transientUntilMs = 0;

  triggerTransient(state: AvatarState, durationMs: number, nowMs = performance.now()): void {
    const curPrio = AVATAR_STATE_PRIORITY[this.current];
    const nextPrio = AVATAR_STATE_PRIORITY[state];
    // Never let a lower-priority transient override offline/error/approval
    if (this.current === 'offline' || (curPrio > nextPrio && this.current === 'error' && state !== 'cancelled')) {
      return;
    }
    this.transientState = state;
    this.transientUntilMs = nowMs + Math.max(250, durationMs);
    this.previous = this.current;
    this.current = state;
    this.changedAtMs = nowMs;
  }

  clearStaleOnReconnect(nowMs = performance.now()): void {
    if (this.current === 'offline') {
      this.transientState = null;
      this.transientUntilMs = 0;
      this.previous = 'offline';
      this.current = 'idle';
      this.changedAtMs = nowMs;
    }
  }

  resolve(baseState: AvatarState, nowMs = performance.now()): ResolvedAvatarTransition {
    // Hard preempts always win immediately
    if (baseState === 'offline' || baseState === 'sleeping') {
      if (this.current !== baseState) {
        this.transientState = null;
        this.previous = this.current;
        this.current = baseState;
        this.changedAtMs = nowMs;
      }
      return { state: this.current, changedAtMs: this.changedAtMs, previousState: this.previous, reason: 'hard_preempt' };
    }

    if (this.transientState !== null) {
      if (nowMs < this.transientUntilMs) {
        const basePrio = AVATAR_STATE_PRIORITY[baseState];
        const transPrio = AVATAR_STATE_PRIORITY[this.transientState];
        if (basePrio > transPrio) {
          this.transientState = null;
        } else {
          return { state: this.transientState, changedAtMs: this.changedAtMs, previousState: this.previous, reason: 'transient_hold' };
        }
      } else {
        this.transientState = null;
      }
    }

    if (this.current !== baseState) {
      this.previous = this.current;
      this.current = baseState;
      this.changedAtMs = nowMs;
    }
    return { state: this.current, changedAtMs: this.changedAtMs, previousState: this.previous, reason: 'sync' };
  }
}
