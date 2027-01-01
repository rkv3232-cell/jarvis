import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { createRobotHand, type RobotHandRig } from './RobotHands';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotArmRig {
  shoulderPivot: THREE.Group;
  elbowPivot: THREE.Group;
  hand: RobotHandRig;
}

export interface RobotArmsRig {
  left: RobotArmRig;
  right: RobotArmRig;
}

/**
 * Rounded white shoulder armor, graphite sockets, articulated elbows, wrists, and hands.
 */
export function createRobotArms(mats: RobotMaterialSet): RobotArmsRig {
  const makeArm = (side: -1 | 1): RobotArmRig => {
    const shoulderPivot = new THREE.Group();
    shoulderPivot.name = side < 0 ? 'LeftShoulder' : 'RightShoulder';
    // Seated cleanly outside chest shell (chest half-width = 0.32 -> arm pivot at ±0.415)
    shoulderPivot.position.set(side * 0.415, 0.45, 0);

    // Shoulder ball joint
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.068, 18, 18), mats.graphite);
    shoulderPivot.add(ball);

    // Rounded white shoulder armor pauldron
    const pauldron = new THREE.Mesh(new RoundedBoxGeometry(0.145, 0.145, 0.19, 5, 0.055), mats.ceramic);
    pauldron.position.set(side * 0.022, 0.028, 0);
    pauldron.rotation.z = side * -0.18;
    shoulderPivot.add(pauldron);

    // Upper arm cylinder
    const upper = new THREE.Mesh(new THREE.CapsuleGeometry(0.055, 0.17, 6, 16), mats.ceramicTrim);
    upper.position.set(side * 0.01, -0.155, 0);
    shoulderPivot.add(upper);

    // Elbow joint + forearm
    const elbowPivot = new THREE.Group();
    elbowPivot.name = side < 0 ? 'LeftElbow' : 'RightElbow';
    elbowPivot.position.set(side * 0.01, -0.285, 0);
    shoulderPivot.add(elbowPivot);

    const elbowBall = new THREE.Mesh(new THREE.SphereGeometry(0.052, 16, 16), mats.graphite);
    elbowPivot.add(elbowBall);

    const forearm = new THREE.Mesh(new RoundedBoxGeometry(0.125, 0.22, 0.13, 5, 0.045), mats.ceramic);
    forearm.position.set(0, -0.135, 0);
    elbowPivot.add(forearm);

    const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.056, 0.01, 8, 20), mats.titanium);
    cuff.rotation.x = Math.PI / 2;
    cuff.position.set(0, -0.225, 0);
    elbowPivot.add(cuff);

    const hand = createRobotHand(side, mats);
    hand.wristPivot.position.set(0, -0.265, 0);
    elbowPivot.add(hand.wristPivot);

    return { shoulderPivot, elbowPivot, hand };
  };

  return {
    left: makeArm(-1),
    right: makeArm(1),
  };
}
