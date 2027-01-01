import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotHandRig {
  wristPivot: THREE.Group;
  fingerGroup: THREE.Group;
  thumbPivot: THREE.Group;
}

/**
 * Compact articulated mechanical hand with rounded palm, grouped curved fingers, and thumb.
 */
export function createRobotHand(side: -1 | 1, mats: RobotMaterialSet): RobotHandRig {
  const wristPivot = new THREE.Group();
  wristPivot.name = side < 0 ? 'LeftWrist' : 'RightWrist';

  const wristJoint = new THREE.Mesh(new THREE.SphereGeometry(0.042, 16, 16), mats.graphite);
  wristPivot.add(wristJoint);

  const palm = new THREE.Mesh(new RoundedBoxGeometry(0.095, 0.105, 0.056, 4, 0.02), mats.ceramic);
  palm.position.set(0, -0.068, 0);
  wristPivot.add(palm);

  const palmPad = new THREE.Mesh(new RoundedBoxGeometry(0.062, 0.058, 0.015, 2, 0.006), mats.graphite);
  palmPad.position.set(0, -0.068, 0.026);
  wristPivot.add(palmPad);

  const fingerGroup = new THREE.Group();
  fingerGroup.position.set(0, -0.118, 0);
  wristPivot.add(fingerGroup);

  const fGeo = new THREE.CapsuleGeometry(0.012, 0.048, 4, 10);
  for (const fx of [-0.03, 0, 0.03]) {
    const f = new THREE.Mesh(fGeo, mats.graphite);
    f.position.set(fx, -0.034, 0.004);
    fingerGroup.add(f);
  }

  const thumbPivot = new THREE.Group();
  thumbPivot.position.set(-side * 0.052, -0.068, 0.018);
  thumbPivot.rotation.z = side * 0.55;
  const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.013, 0.042, 4, 10), mats.ceramicTrim);
  thumb.position.set(0, -0.028, 0);
  thumbPivot.add(thumb);
  wristPivot.add(thumbPivot);

  return { wristPivot, fingerGroup, thumbPivot };
}
