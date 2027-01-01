import * as THREE from 'three';
import type { AvatarState } from '../types';
import type { RobotRig } from './RobotModel';

export interface AnimationInput {
  state: AvatarState;
  stateElapsedSec: number;
  dtSec: number;
  simTimeSec: number;
  cursorX: number; // -1..1
  cursorY: number; // -1..1
  audioLevel: number; // 0..1 real amplitude only
  micActive: boolean;
  taskProgressPct: number;
  reducedMotion: boolean;
  userYawOffset: number;
}

const COLORS = {
  cyan: new THREE.Color(0x00e5ff),
  cyanSoft: new THREE.Color(0x38bdf8),
  emerald: new THREE.Color(0x10b981),
  emeraldBright: new THREE.Color(0x34d399),
  amber: new THREE.Color(0xf59e0b),
  amberSoft: new THREE.Color(0xfbbf24),
  muted: new THREE.Color(0x475569),
  slate: new THREE.Color(0x334155),
};

function damp(cur: number, target: number, lambda: number, dt: number): number {
  return THREE.MathUtils.lerp(cur, target, 1 - Math.exp(-lambda * dt));
}

/**
 * Smooth blended 14-state procedural animation engine for J.A.R.V.I.S 08.
 * Never fakes speaking mouth movement when audioLevel === 0.
 * Never flashes dramatically in error state.
 */
export class RobotAnimationController {
  private nextBlinkAt = 2.6;
  private blinkTimer = -1;
  private tmpColor = new THREE.Color();

  update(rig: RobotRig, inp: AnimationInput): void {
    const dt = Math.min(0.08, Math.max(0.001, inp.dtSec));
    const t = inp.reducedMotion ? 0 : inp.simTimeSec;
    const se = inp.stateElapsedSec;
    const { body, head, arms, legs, materials } = rig;
    const { eyes, mouthSegments } = head.face;

    // 1. Default target pose (friendly balanced neutral stance — compact torso sits at y=0.94)
    let torsoPosY = 0.94;
    let torsoRotX = 0;
    let torsoRotY = 0;
    let torsoRotZ = 0;
    let headRotX = 0;
    let headRotY = 0;
    let headRotZ = 0;
    let lShX = 0.04;
    let lShZ = -0.10;
    let lElX = -0.18;
    let rShX = 0.04;
    let rShZ = 0.10;
    let rElX = -0.18;
    let rWristZ = 0;
    let lWristZ = 0;
    let lBrowRot = 0;
    let rBrowRot = 0;
    let browY = 0.156;
    let coreSpeed = 0.55;
    let coreIntensity = 1.85;
    let eyeIntensity = 1.75;
    let targetAccent = COLORS.cyan;
    let lidCloseBase = 0.04;
    let eyeScaleY = 1.0;

    // Subtle breathing (only when not sleeping/offline/reduced)
    const breath = inp.reducedMotion ? 0 : Math.sin(t * 2.1) * 0.012;

    switch (inp.state) {
      case 'boot': {
        const p = Math.min(1, se / 1.4);
        headRotX = THREE.MathUtils.lerp(0.28, -0.02, p);
        eyeIntensity = THREE.MathUtils.lerp(0.15, 1.9, p);
        coreIntensity = THREE.MathUtils.lerp(0.1, 2.2, p);
        lidCloseBase = THREE.MathUtils.lerp(0.95, 0.04, p);
        if (se > 0.45) {
          // Friendly greeting wave!
          rShX = -0.45;
          rShZ = 1.15;
          rElX = -1.15;
          rWristZ = Math.sin(se * 9.0) * 0.28;
        }
        coreSpeed = 1.9;
        break;
      }

      case 'idle':
      case 'private_session': {
        torsoPosY = 0.94 + breath;
        torsoRotX = breath * 0.45;
        headRotY = Math.sin(t * 0.48) * 0.075;
        headRotX = Math.sin(t * 0.36) * 0.03;
        headRotZ = Math.sin(t * 0.27) * 0.035;
        lShZ = -0.11 + breath * 0.8;
        rShZ = 0.11 - breath * 0.8;
        if (inp.state === 'private_session') {
          targetAccent = COLORS.amberSoft;
          coreIntensity = 1.45;
        }
        break;
      }

      case 'attention': {
        torsoPosY = 0.945 + breath;
        torsoRotX = -0.035;
        headRotX = -0.05;
        headRotY = inp.cursorX * 0.2;
        headRotZ = -inp.cursorX * 0.04;
        eyeIntensity = 2.2;
        coreIntensity = 2.3;
        browY = 0.162;
        coreSpeed = 1.35;
        break;
      }

      case 'listening': {
        torsoPosY = 0.94 + breath;
        torsoRotX = -0.045;
        headRotZ = 0.13;
        headRotX = -0.035;
        eyeIntensity = inp.micActive ? 2.25 : 1.85;
        coreIntensity = inp.micActive ? 2.35 + Math.sin(t * 6.5) * 0.4 : 1.95;
        coreSpeed = inp.micActive ? 2.2 : 0.9;
        targetAccent = inp.micActive ? COLORS.emeraldBright : COLORS.cyanSoft;
        break;
      }

      case 'thinking': {
        torsoPosY = 0.94 + breath * 0.7;
        torsoRotY = -0.07;
        headRotX = -0.11;
        headRotY = 0.13 + Math.sin(t * 1.15) * 0.06;
        headRotZ = -0.08;
        rShX = -0.98;
        rShZ = -0.18;
        rElX = -1.28;
        rWristZ = 0.16 + Math.sin(t * 2.2) * 0.06;
        lShZ = -0.14;
        lElX = -0.45;
        lBrowRot = 0.14;
        rBrowRot = -0.09;
        coreSpeed = 2.6;
        coreIntensity = 2.05 + Math.sin(t * 4.2) * 0.35;
        targetAccent = COLORS.cyanSoft;
        break;
      }

      case 'streaming': {
        torsoPosY = 0.94 + breath;
        torsoRotX = -0.025;
        headRotX = Math.sin(t * 3.0) * 0.035;
        headRotY = Math.sin(t * 1.4) * 0.075;
        rShX = -0.36;
        rElX = -0.74 + Math.sin(t * 4.0) * 0.1;
        lShX = -0.2;
        lElX = -0.44;
        coreSpeed = 3.3;
        coreIntensity = 2.4 + Math.sin(t * 8.0) * 0.45;
        eyeIntensity = 2.1;
        break;
      }

      case 'speaking': {
        torsoPosY = 0.94 + breath;
        headRotX = Math.sin(t * 2.5) * 0.04;
        rShX = -0.32;
        rElX = -0.68 + Math.sin(t * 3.5) * 0.08;
        lShX = -0.22;
        lElX = -0.5 + Math.cos(t * 2.8) * 0.06;
        coreSpeed = 2.2;
        coreIntensity = 2.1 + inp.audioLevel * 0.8;
        break;
      }

      case 'executing': {
        const prog = THREE.MathUtils.clamp(inp.taskProgressPct / 100, 0, 1);
        torsoPosY = 0.93 + breath * 0.5;
        torsoRotX = 0.05;
        headRotX = 0.04;
        lShX = -0.55;
        lElX = -0.88 + Math.sin(t * 3.8) * 0.1;
        rShX = -0.55;
        rElX = -0.88 + Math.cos(t * 3.8) * 0.1;
        lBrowRot = -0.1;
        rBrowRot = 0.1;
        coreSpeed = 3.8;
        coreIntensity = 2.0 + prog * 1.0 + Math.sin(t * 5.0) * 0.25;
        targetAccent = COLORS.cyan;
        break;
      }

      case 'waiting_approval': {
        torsoPosY = 0.94 + breath;
        headRotZ = -0.07;
        headRotX = -0.04;
        rShX = -0.78;
        rShZ = 0.35;
        rElX = -0.62;
        rWristZ = -0.25;
        lShZ = -0.12;
        browY = 0.158;
        coreSpeed = 1.2;
        coreIntensity = 1.85 + Math.sin(t * 3.0) * 0.3;
        targetAccent = COLORS.amberSoft;
        break;
      }

      case 'success': {
        torsoPosY = 0.955 + Math.sin(Math.min(se, 0.8) * Math.PI * 2) * 0.018;
        headRotX = Math.sin(Math.min(se, 1.2) * Math.PI * 2.5) * 0.13;
        rShX = -0.38;
        rShZ = 0.58;
        rElX = -1.0;
        lShX = -0.28;
        lShZ = -0.38;
        lElX = -0.74;
        eyeScaleY = 0.74;
        browY = 0.160;
        coreSpeed = 2.0;
        coreIntensity = 2.65;
        eyeIntensity = 2.2;
        targetAccent = COLORS.emerald;
        break;
      }

      case 'response_ready':
      case 'document_answer_ready':
      case 'task_accepted': {
        torsoPosY = 0.945 + breath;
        headRotX = Math.sin(Math.min(se, 0.8) * Math.PI * 1.5) * 0.045;
        eyeIntensity = 2.0;
        coreIntensity = 2.1;
        coreSpeed = 1.05;
        targetAccent = COLORS.cyanSoft;
        break;
      }

      case 'verifying': {
        torsoPosY = 0.94 + breath;
        headRotX = -0.04;
        coreSpeed = 2.9;
        coreIntensity = 2.2;
        targetAccent = COLORS.cyan;
        break;
      }

      case 'failed':
      case 'blocked':
      case 'unverified':
      case 'provider_unavailable':
      case 'error': {
        torsoPosY = 0.925;
        torsoRotX = 0.045;
        headRotX = 0.10;
        headRotZ = -0.06;
        lBrowRot = 0.19;
        rBrowRot = -0.19;
        browY = 0.138;
        lShZ = -0.18;
        rShZ = 0.18;
        lElX = -0.35;
        rElX = -0.35;
        coreSpeed = 0.35;
        coreIntensity = 1.35;
        eyeIntensity = 1.45;
        targetAccent = COLORS.amber;
        break;
      }

      case 'offline': {
        torsoPosY = 0.915;
        torsoRotX = 0.09;
        headRotX = 0.22;
        lidCloseBase = 0.45;
        coreSpeed = 0.0;
        coreIntensity = 0.22;
        eyeIntensity = 0.35;
        targetAccent = COLORS.muted;
        break;
      }

      case 'sleeping': {
        torsoPosY = 0.905;
        torsoRotX = 0.08;
        headRotX = 0.26;
        lidCloseBase = 0.92;
        coreSpeed = 0.08;
        coreIntensity = 0.18;
        eyeIntensity = 0.18;
        targetAccent = COLORS.slate;
        break;
      }

      case 'cancelled': {
        // Quick polite head shake acknowledging cancellation
        headRotY = se < 0.7 ? Math.sin(se * 18.0) * 0.22 * (1 - se / 0.7) : 0;
        targetAccent = COLORS.amberSoft;
        coreIntensity = 1.35;
        coreSpeed = 0.4;
        break;
      }
    }

    // 2. Natural blinking (suppressed when reducedMotion, offline, or sleeping)
    let blinkAmt = 0;
    if (!inp.reducedMotion && inp.state !== 'sleeping' && inp.state !== 'offline' && inp.state !== 'boot') {
      if (this.blinkTimer >= 0) {
        this.blinkTimer += dt;
        const dur = 0.16;
        if (this.blinkTimer >= dur) {
          this.blinkTimer = -1;
          this.nextBlinkAt = t + 2.8 + (Math.sin(t * 7.3) * 0.5 + 0.5) * 2.4;
        } else {
          blinkAmt = Math.sin((this.blinkTimer / dur) * Math.PI);
        }
      } else if (t >= this.nextBlinkAt) {
        this.blinkTimer = 0;
      }
    }
    const lidClose = THREE.MathUtils.clamp(Math.max(lidCloseBase, blinkAmt * 0.96), 0.04, 0.98);

    // 3. Apply damped transforms smoothly
    const k = inp.reducedMotion ? 16 : 7.5;
    rig.root.rotation.y = damp(rig.root.rotation.y, inp.userYawOffset, 8, dt);

    body.torsoPivot.position.y = damp(body.torsoPivot.position.y, torsoPosY, k, dt);
    body.torsoPivot.rotation.x = damp(body.torsoPivot.rotation.x, torsoRotX, k, dt);
    body.torsoPivot.rotation.y = damp(body.torsoPivot.rotation.y, torsoRotY, k, dt);
    body.torsoPivot.rotation.z = damp(body.torsoPivot.rotation.z, torsoRotZ, k, dt);

    // Subtle cursor tracking inside app (disabled when sleeping/offline/reducedMotion)
    const trackOn = !inp.reducedMotion && inp.state !== 'sleeping' && inp.state !== 'offline';
    const lookX = trackOn ? THREE.MathUtils.clamp(inp.cursorX, -1, 1) : 0;
    const lookY = trackOn ? THREE.MathUtils.clamp(inp.cursorY, -1, 1) : 0;

    head.headPivot.rotation.x = damp(head.headPivot.rotation.x, headRotX - lookY * 0.09, k, dt);
    head.headPivot.rotation.y = damp(head.headPivot.rotation.y, headRotY + lookX * 0.16, k, dt);
    head.headPivot.rotation.z = damp(head.headPivot.rotation.z, headRotZ, k, dt);

    // Subtle antenna bounce
    const antSway = inp.reducedMotion ? 0 : Math.sin(t * 2.8) * 0.035;
    head.leftAntenna.rotation.z = 0.14 + antSway;
    head.rightAntenna.rotation.z = -0.14 - antSway;

    // Arms & hands
    arms.left.shoulderPivot.rotation.x = damp(arms.left.shoulderPivot.rotation.x, lShX, k, dt);
    arms.left.shoulderPivot.rotation.z = damp(arms.left.shoulderPivot.rotation.z, lShZ, k, dt);
    arms.left.elbowPivot.rotation.x = damp(arms.left.elbowPivot.rotation.x, lElX, k, dt);
    arms.left.hand.wristPivot.rotation.z = damp(arms.left.hand.wristPivot.rotation.z, lWristZ, k, dt);

    arms.right.shoulderPivot.rotation.x = damp(arms.right.shoulderPivot.rotation.x, rShX, k, dt);
    arms.right.shoulderPivot.rotation.z = damp(arms.right.shoulderPivot.rotation.z, rShZ, k, dt);
    arms.right.elbowPivot.rotation.x = damp(arms.right.elbowPivot.rotation.x, rElX, k, dt);
    arms.right.hand.wristPivot.rotation.z = damp(arms.right.hand.wristPivot.rotation.z, rWristZ, k, dt);

    // Slight planted-stance micro adjustment (boots NEVER leave y = 0)
    legs.left.hipPivot.rotation.y = -0.05;
    legs.right.hipPivot.rotation.y = 0.05;

    // Eyes look-at + eyelids + brows
    const px = lookX * 0.022;
    const py = lookY * 0.016;
    eyes.leftPupilGroup.position.x = damp(eyes.leftPupilGroup.position.x, px, 14, dt);
    eyes.leftPupilGroup.position.y = damp(eyes.leftPupilGroup.position.y, py, 14, dt);
    eyes.rightPupilGroup.position.x = damp(eyes.rightPupilGroup.position.x, px, 14, dt);
    eyes.rightPupilGroup.position.y = damp(eyes.rightPupilGroup.position.y, py, 14, dt);

    eyes.leftPupilGroup.scale.y = damp(eyes.leftPupilGroup.scale.y, eyeScaleY, 12, dt);
    eyes.rightPupilGroup.scale.y = damp(eyes.rightPupilGroup.scale.y, eyeScaleY, 12, dt);

    const lidScale = THREE.MathUtils.clamp(lidClose, 0.04, 1.0);
    eyes.leftUpperLid.scale.y = lidScale;
    eyes.rightUpperLid.scale.y = lidScale;
    eyes.leftLowerLid.scale.y = inp.state === 'success' ? 0.36 : Math.min(0.45, lidScale * 0.45);
    eyes.rightLowerLid.scale.y = inp.state === 'success' ? 0.36 : Math.min(0.45, lidScale * 0.45);

    eyes.leftBrow.rotation.z = damp(eyes.leftBrow.rotation.z, lBrowRot, 10, dt);
    eyes.rightBrow.rotation.z = damp(eyes.rightBrow.rotation.z, rBrowRot, 10, dt);
    eyes.leftBrow.position.y = damp(eyes.leftBrow.position.y, browY, 10, dt);
    eyes.rightBrow.position.y = damp(eyes.rightBrow.position.y, browY, 10, dt);

    // Digital mouth: STRICTLY reflects genuine audioLevel (never fakes talking!)
    const hasAudio = inp.audioLevel > 0.01;
    for (let i = 0; i < mouthSegments.length; i++) {
      const centerWeight = 1 - Math.abs(i - 2) * 0.25;
      let sy = 0.72;
      if (hasAudio && (inp.state === 'speaking' || inp.state === 'streaming')) {
        const wave = 0.55 + 0.45 * Math.sin(t * 20.0 + i * 1.15);
        sy = 0.75 + inp.audioLevel * 2.2 * centerWeight * wave;
      } else if (inp.state === 'success') {
        sy = i === 2 ? 0.55 : i === 1 || i === 3 ? 0.8 : 1.0;
      } else if (inp.state === 'streaming') {
        // Subtle calm data pulse (not fake jaw/speech motion!)
        sy = 0.65 + Math.max(0, Math.sin(t * 8.0 - i * 0.7)) * 0.55;
      } else if (inp.state === 'offline' || inp.state === 'sleeping') {
        sy = 0.35;
      }
      mouthSegments[i].scale.y = damp(mouthSegments[i].scale.y, sy, 14, dt);
    }

    // Chest energy core dual counter-rotating rings + synchronized material accents
    body.core.innerRing.rotation.z += dt * coreSpeed;
    body.core.outerRing.rotation.z -= dt * coreSpeed * 0.55;

    this.tmpColor.copy(targetAccent);
    const colLerp = 1 - Math.exp(-6.0 * dt);
    materials.eyeGlow.emissive.lerp(this.tmpColor, colLerp);
    materials.browGlow.emissive.lerp(this.tmpColor, colLerp);
    materials.mouthGlow.emissive.lerp(this.tmpColor, colLerp);
    materials.coreGlow.emissive.lerp(this.tmpColor, colLerp);
    materials.coreRing.emissive.lerp(this.tmpColor, colLerp);
    materials.antennaTip.emissive.lerp(this.tmpColor, colLerp);

    materials.eyeGlow.emissiveIntensity = damp(materials.eyeGlow.emissiveIntensity, eyeIntensity, 7, dt);
    materials.coreGlow.emissiveIntensity = damp(materials.coreGlow.emissiveIntensity, coreIntensity, 7, dt);
    materials.antennaTip.emissiveIntensity = damp(materials.antennaTip.emissiveIntensity, coreIntensity * 0.75, 7, dt);
  }
}
