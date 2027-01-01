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
 * Compact rounded arms with smooth titanium joint collars attached cleanly outside the chest.
 */
export function createRobotArms(mats: RobotMaterialSet): RobotArmsRig {
  const makeArm = (side: -1 | 1): RobotArmRig => {
    const shoulderPivot = new THREE.Group();
    shoulderPivot.name = side < 0 ? 'LeftShoulder' : 'RightShoulder';
    shoulderPivot.position.set(side * 0.382, 0.405, 0);

    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.064, 20, 20), mats.graphite);
    shoulderPivot.add(ball);

    const shCollar = new THREE.Mesh(new THREE.TorusGeometry(0.066, 0.008, 8, 22), mats.titanium);
    shCollar.rotation.y = Math.PI / 2;
    shCollar.position.set(side * -0.02, 0, 0);
    shoulderPivot.add(shCollar);

    const pauldron = new THREE.Mesh(new RoundedBoxGeometry(0.14, 0.14, 0.18, 6, 0.058), mats.ceramic);
    pauldron.position.set(side * 0.022, 0.026, 0);
    pauldron.rotation.z = side * -0.18;
    shoulderPivot.add(pauldron);

    const upper = new THREE.Mesh(new THREE.CapsuleGeometry(0.053, 0.145, 6, 18), mats.ceramicTrim);
    upper.position.set(side * 0.01, -0.14, 0);
    shoulderPivot.add(upper);

    const elbowPivot = new THREE.Group();
    elbowPivot.name = side < 0 ? 'LeftElbow' : 'RightElbow';
    elbowPivot.position.set(side * 0.01, -0.255, 0);
    shoulderPivot.add(elbowPivot);

    const elbowBall = new THREE.Mesh(new THREE.SphereGeometry(0.050, 18, 18), mats.graphite);
    elbowPivot.add(elbowBall);

    const elbowRing = new THREE.Mesh(new THREE.TorusGeometry(0.052, 0.007, 8, 20), mats.titanium);
    elbowRing.rotation.x = Math.PI / 2;
    elbowPivot.add(elbowRing);

    const forearm = new THREE.Mesh(new RoundedBoxGeometry(0.12, 0.195, 0.125, 6, 0.048), mats.ceramic);
    forearm.position.set(0, -0.12, 0);
    elbowPivot.add(forearm);

    const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.054, 0.009, 8, 22), mats.accentDot);
    cuff.rotation.x = Math.PI / 2;
    cuff.position.set(0, -0.205, 0);
    elbowPivot.add(cuff);

    const hand = createRobotHand(side, mats);
    hand.wristPivot.position.set(0, -0.242, 0);
    elbowPivot.add(hand.wristPivot);

    return { shoulderPivot, elbowPivot, hand };
  };

  return {
    left: makeArm(-1),
    right: makeArm(1),
  };
}
