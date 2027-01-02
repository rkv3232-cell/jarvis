import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { createRobotFace, type RobotFaceRig } from './RobotFace';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotHeadRig {
  neckPivot: THREE.Group;
  headPivot: THREE.Group;
  face: RobotFaceRig;
  leftAntenna: THREE.Group;
  rightAntenna: THREE.Group;
}

/**
 * Slightly larger rounded white ceramic head shell, acoustic side pods, dual antennas, and smooth neck.
 */
export function createRobotHead(mats: RobotMaterialSet): RobotHeadRig {
  const neckPivot = new THREE.Group();
  neckPivot.name = 'RobotNeckPivot';

  const neckCore = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.115, 0.145, 24), mats.graphite);
  neckCore.position.set(0, 0.05, 0);
  neckPivot.add(neckCore);

  for (const ry of [0.02, 0.055, 0.09]) {
    const rib = new THREE.Mesh(new THREE.TorusGeometry(0.106, 0.012, 8, 28), mats.titanium);
    rib.rotation.x = Math.PI / 2;
    rib.position.set(0, ry, 0);
    neckPivot.add(rib);
  }

  const headPivot = new THREE.Group();
  headPivot.name = 'RobotHeadPivot';
  headPivot.position.set(0, 0.11, 0);
  neckPivot.add(headPivot);

  // Larger, rounder, friendlier ceramic head shell
  const shellGeo = new RoundedBoxGeometry(0.82, 0.60, 0.50, 7, 0.16);
  const shellMesh = new THREE.Mesh(shellGeo, mats.ceramic);
  shellMesh.position.set(0, 0.285, 0);
  headPivot.add(shellMesh);

  const crownGeo = new RoundedBoxGeometry(0.46, 0.036, 0.30, 4, 0.018);
  const crownMesh = new THREE.Mesh(crownGeo, mats.ceramicTrim);
  crownMesh.position.set(0, 0.595, -0.01);
  headPivot.add(crownMesh);

  const backVentGeo = new RoundedBoxGeometry(0.36, 0.15, 0.036, 3, 0.016);
  const backVent = new THREE.Mesh(backVentGeo, mats.graphite);
  backVent.position.set(0, 0.285, -0.246);
  headPivot.add(backVent);

  const podOuterGeo = new THREE.CylinderGeometry(0.102, 0.102, 0.078, 26);
  podOuterGeo.rotateZ(Math.PI / 2);
  const podInnerGeo = new THREE.CylinderGeometry(0.064, 0.064, 0.092, 22);
  podInnerGeo.rotateZ(Math.PI / 2);
  const podRingGeo = new THREE.TorusGeometry(0.074, 0.008, 8, 26);
  podRingGeo.rotateY(Math.PI / 2);

  for (const side of [-1, 1]) {
    const pod = new THREE.Group();
    pod.position.set(side * 0.422, 0.285, -0.01);
    pod.add(new THREE.Mesh(podOuterGeo, mats.ceramicTrim));
    pod.add(new THREE.Mesh(podInnerGeo, mats.graphite));
    const ring = new THREE.Mesh(podRingGeo, mats.coreRing);
    ring.position.set(side * 0.04, 0, 0);
    pod.add(ring);
    headPivot.add(pod);
  }

  const makeAntenna = (side: -1 | 1) => {
    const ant = new THREE.Group();
    ant.position.set(side * 0.235, 0.59, -0.03);
    ant.rotation.z = side * -0.15;

    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.036, 0.04, 18), mats.graphite);
    base.position.set(0, 0.02, 0);
    ant.add(base);

    const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.016, 0.165, 14), mats.titanium);
    mast.position.set(0, 0.118, 0);
    ant.add(mast);

    const tip = new THREE.Mesh(new THREE.SphereGeometry(0.030, 18, 18), mats.antennaTip);
    tip.position.set(0, 0.212, 0);
    ant.add(tip);

    headPivot.add(ant);
    return ant;
  };
  const leftAntenna = makeAntenna(-1);
  const rightAntenna = makeAntenna(1);

  const face = createRobotFace(mats);
  face.group.scale.setScalar(1.08);
  face.group.position.set(0, 0.285, 0.245);
  headPivot.add(face.group);

  return { neckPivot, headPivot, face, leftAntenna, rightAntenna };
}
