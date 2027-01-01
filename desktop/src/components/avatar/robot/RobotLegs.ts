import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotLegRig {
  hipPivot: THREE.Group;
  kneePivot: THREE.Group;
  anklePivot: THREE.Group;
}

export interface RobotLegsRig {
  group: THREE.Group;
  left: RobotLegRig;
  right: RobotLegRig;
}

/**
 * Compact articulated legs and stable oversized dark metallic boots.
 * Grounding math:
 * - hipPivot.y = 0.86
 * - kneePivot.y = -0.34 (world 0.52)
 * - anklePivot.y = -0.33 (world 0.19)
 * - bootSole height = 0.06 centered at local y = -0.16 -> bottom = -0.19 -> WORLD Y = 0.000!
 */
export function createRobotLegs(mats: RobotMaterialSet): RobotLegsRig {
  const group = new THREE.Group();
  group.name = 'RobotLegs';

  const makeLeg = (side: -1 | 1): RobotLegRig => {
    const hipPivot = new THREE.Group();
    hipPivot.name = side < 0 ? 'LeftHip' : 'RightHip';
    hipPivot.position.set(side * 0.165, 0.86, 0);
    group.add(hipPivot);

    const hipJoint = new THREE.Mesh(new THREE.SphereGeometry(0.062, 18, 18), mats.graphite);
    hipPivot.add(hipJoint);

    const thigh = new THREE.Mesh(new RoundedBoxGeometry(0.155, 0.28, 0.17, 5, 0.055), mats.ceramic);
    thigh.position.set(0, -0.17, 0);
    hipPivot.add(thigh);

    const kneePivot = new THREE.Group();
    kneePivot.name = side < 0 ? 'LeftKnee' : 'RightKnee';
    kneePivot.position.set(0, -0.34, 0);
    hipPivot.add(kneePivot);

    const kneeBall = new THREE.Mesh(new THREE.SphereGeometry(0.058, 16, 16), mats.graphite);
    kneePivot.add(kneeBall);

    const shin = new THREE.Mesh(new RoundedBoxGeometry(0.165, 0.27, 0.18, 5, 0.055), mats.ceramicTrim);
    shin.position.set(0, -0.165, 0);
    kneePivot.add(shin);

    const anklePivot = new THREE.Group();
    anklePivot.name = side < 0 ? 'LeftAnkle' : 'RightAnkle';
    anklePivot.position.set(0, -0.33, 0);
    kneePivot.add(anklePivot);

    const ankleJoint = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.052, 0.08, 16), mats.graphite);
    anklePivot.add(ankleJoint);

    // Oversized stable dark metallic boot — sole bottom lands EXACTLY at world y = 0.000
    const bootUpper = new THREE.Mesh(new RoundedBoxGeometry(0.22, 0.145, 0.30, 5, 0.05), mats.bootMetal);
    bootUpper.position.set(0, -0.065, 0.045);
    anklePivot.add(bootUpper);

    const bootToe = new THREE.Mesh(new RoundedBoxGeometry(0.20, 0.085, 0.12, 4, 0.038), mats.titanium);
    bootToe.position.set(0, -0.092, 0.165);
    anklePivot.add(bootToe);

    const bootSole = new THREE.Mesh(new RoundedBoxGeometry(0.24, 0.06, 0.34, 3, 0.022), mats.graphite);
    bootSole.position.set(0, -0.16, 0.05);
    anklePivot.add(bootSole);

    return { hipPivot, kneePivot, anklePivot };
  };

  return {
    group,
    left: makeLeg(-1),
    right: makeLeg(1),
  };
}
