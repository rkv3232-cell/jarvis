import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotHandRig {
  wristPivot: THREE.Group;
  fingerGroup: THREE.Group;
  thumbPivot: THREE.Group;
}

/**
 * Refined mechanical hand with sculpted rounded palm, 4 curved articulated finger pads, and thumb.
 */
export function createRobotHand(side: -1 | 1, mats: RobotMaterialSet): RobotHandRig {
  const wristPivot = new THREE.Group();
  wristPivot.name = side < 0 ? 'LeftWrist' : 'RightWrist';

  const wristJoint = new THREE.Mesh(new THREE.SphereGeometry(0.040, 18, 18), mats.graphite);
  wristPivot.add(wristJoint);

  const palm = new THREE.Mesh(new RoundedBoxGeometry(0.098, 0.102, 0.056, 5, 0.024), mats.ceramic);
  palm.position.set(0, -0.066, 0);
  wristPivot.add(palm);

  const palmPad = new THREE.Mesh(new RoundedBoxGeometry(0.066, 0.056, 0.014, 3, 0.007), mats.graphite);
  palmPad.position.set(0, -0.066, 0.025);
  wristPivot.add(palmPad);

  const fingerGroup = new THREE.Group();
  fingerGroup.position.set(0, -0.114, 0.002);
  wristPivot.add(fingerGroup);

  const fGeo = new THREE.CapsuleGeometry(0.010, 0.044, 5, 10);
  const xs = [-0.033, -0.011, 0.011, 0.033];
  const lens = [0.92, 1.04, 1.0, 0.86];
  for (let i = 0; i < xs.length; i++) {
    const f = new THREE.Mesh(fGeo, mats.titanium);
    f.position.set(xs[i], -0.030 * lens[i], 0.005);
    f.scale.set(1, lens[i], 1);
    f.rotation.x = 0.14;
    fingerGroup.add(f);
  }

  const thumbPivot = new THREE.Group();
  thumbPivot.position.set(-side * 0.053, -0.062, 0.018);
  thumbPivot.rotation.z = side * 0.52;
  const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.012, 0.038, 5, 12), mats.ceramicTrim);
  thumb.position.set(0, -0.026, 0);
  thumbPivot.add(thumb);
  wristPivot.add(thumbPivot);

  return { wristPivot, fingerGroup, thumbPivot };
}
