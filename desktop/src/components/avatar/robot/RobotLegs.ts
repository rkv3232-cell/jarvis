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
 * Shorter friendly articulated legs with smooth titanium joint collars & grounded oversized boots.
 * Grounding math:
 * - hipPivot.y = 0.78
 * - kneePivot.y = -0.30 (world 0.48)
 * - anklePivot.y = -0.29 (world 0.19)
 * - bootSole height = 0.06 centered at local y = -0.16 -> bottom = -0.19 -> WORLD Y = 0.000!
 */
export function createRobotLegs(mats: RobotMaterialSet): RobotLegsRig {
  const group = new THREE.Group();
  group.name = 'RobotLegs';

  const makeLeg = (side: -1 | 1): RobotLegRig => {
    const hipPivot = new THREE.Group();
    hipPivot.name = side < 0 ? 'LeftHip' : 'RightHip';
    hipPivot.position.set(side * 0.175, 0.78, 0);
    group.add(hipPivot);

    const hipJoint = new THREE.Mesh(new THREE.SphereGeometry(0.058, 20, 20), mats.graphite);
    hipPivot.add(hipJoint);

    const thigh = new THREE.Mesh(new RoundedBoxGeometry(0.155, 0.24, 0.17, 6, 0.058), mats.ceramic);
    thigh.position.set(0, -0.15, 0);
    hipPivot.add(thigh);

    const kneePivot = new THREE.Group();
    kneePivot.name = side < 0 ? 'LeftKnee' : 'RightKnee';
    kneePivot.position.set(0, -0.30, 0);
    hipPivot.add(kneePivot);

    const kneeBall = new THREE.Mesh(new THREE.SphereGeometry(0.056, 18, 18), mats.graphite);
    kneePivot.add(kneeBall);

    const kneeCollar = new THREE.Mesh(new THREE.TorusGeometry(0.058, 0.008, 8, 22), mats.titanium);
    kneeCollar.rotation.x = Math.PI / 2;
    kneePivot.add(kneeCollar);

    const shin = new THREE.Mesh(new RoundedBoxGeometry(0.166, 0.23, 0.18, 6, 0.058), mats.ceramicTrim);
    shin.position.set(0, -0.145, 0);
    kneePivot.add(shin);

    const anklePivot = new THREE.Group();
    anklePivot.name = side < 0 ? 'LeftAnkle' : 'RightAnkle';
    anklePivot.position.set(0, -0.29, 0);
    kneePivot.add(anklePivot);

    const ankleJoint = new THREE.Mesh(new THREE.CylinderGeometry(0.050, 0.050, 0.075, 18), mats.graphite);
    anklePivot.add(ankleJoint);

    // Oversized stable dark metallic boot — sole bottom lands EXACTLY at world y = 0.000
    const bootUpper = new THREE.Mesh(new RoundedBoxGeometry(0.228, 0.145, 0.305, 6, 0.054), mats.bootMetal);
    bootUpper.position.set(0, -0.065, 0.045);
    anklePivot.add(bootUpper);

    const bootToe = new THREE.Mesh(new RoundedBoxGeometry(0.205, 0.088, 0.125, 5, 0.042), mats.titanium);
    bootToe.position.set(0, -0.092, 0.168);
    anklePivot.add(bootToe);

    const bootSole = new THREE.Mesh(new RoundedBoxGeometry(0.246, 0.06, 0.345, 4, 0.024), mats.graphite);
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
