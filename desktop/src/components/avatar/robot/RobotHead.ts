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
 * Rounded white ceramic head shell, acoustic side pods, dual antennas, and ribbed mechanical neck.
 */
export function createRobotHead(mats: RobotMaterialSet): RobotHeadRig {
  const neckPivot = new THREE.Group();
  neckPivot.name = 'RobotNeckPivot';

  // Mechanical neck column + ribbed titanium rings
  const neckCore = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.115, 0.17, 24), mats.graphite);
  neckCore.position.set(0, 0.055, 0);
  neckPivot.add(neckCore);

  for (const ry of [0.02, 0.06, 0.10]) {
    const rib = new THREE.Mesh(new THREE.TorusGeometry(0.106, 0.012, 8, 28), mats.titanium);
    rib.rotation.x = Math.PI / 2;
    rib.position.set(0, ry, 0);
    neckPivot.add(rib);
  }

  const headPivot = new THREE.Group();
  headPivot.name = 'RobotHeadPivot';
  headPivot.position.set(0, 0.125, 0);
  neckPivot.add(headPivot);

  // Rounded rectangular white ceramic head shell
  const shellGeo = new RoundedBoxGeometry(0.66, 0.47, 0.45, 6, 0.115);
  const shellMesh = new THREE.Mesh(shellGeo, mats.ceramic);
  shellMesh.position.set(0, 0.245, 0);
  headPivot.add(shellMesh);

  // Subtle top crown seam panel
  const crownGeo = new RoundedBoxGeometry(0.42, 0.036, 0.28, 4, 0.018);
  const crownMesh = new THREE.Mesh(crownGeo, mats.ceramicTrim);
  crownMesh.position.set(0, 0.472, -0.01);
  headPivot.add(crownMesh);

  // Back-of-head graphite cooling vent band
  const backVentGeo = new RoundedBoxGeometry(0.32, 0.14, 0.035, 3, 0.014);
  const backVent = new THREE.Mesh(backVentGeo, mats.graphite);
  backVent.position.set(0, 0.245, -0.22);
  headPivot.add(backVent);

  // Side acoustic ear pods with subtle cyan ring accent
  const podOuterGeo = new THREE.CylinderGeometry(0.092, 0.092, 0.075, 24);
  podOuterGeo.rotateZ(Math.PI / 2);
  const podInnerGeo = new THREE.CylinderGeometry(0.058, 0.058, 0.088, 20);
  podInnerGeo.rotateZ(Math.PI / 2);
  const podRingGeo = new THREE.TorusGeometry(0.068, 0.008, 8, 24);
  podRingGeo.rotateY(Math.PI / 2);

  for (const side of [-1, 1]) {
    const pod = new THREE.Group();
    pod.position.set(side * 0.34, 0.245, -0.01);
    pod.add(new THREE.Mesh(podOuterGeo, mats.ceramicTrim));
    pod.add(new THREE.Mesh(podInnerGeo, mats.graphite));
    const ring = new THREE.Mesh(podRingGeo, mats.coreRing);
    ring.position.set(side * 0.038, 0, 0);
    pod.add(ring);
    headPivot.add(pod);
  }

  // Dual compact articulated antennas
  const makeAntenna = (side: -1 | 1) => {
    const ant = new THREE.Group();
    ant.position.set(side * 0.195, 0.468, -0.035);
    ant.rotation.z = side * -0.14;

    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.036, 0.04, 16), mats.graphite);
    base.position.set(0, 0.02, 0);
    ant.add(base);

    const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.016, 0.16, 12), mats.titanium);
    mast.position.set(0, 0.115, 0);
    ant.add(mast);

    const tip = new THREE.Mesh(new THREE.SphereGeometry(0.027, 16, 16), mats.antennaTip);
    tip.position.set(0, 0.205, 0);
    ant.add(tip);

    headPivot.add(ant);
    return ant;
  };
  const leftAntenna = makeAntenna(-1);
  const rightAntenna = makeAntenna(1);

  // Face display mounted cleanly on front +Z face
  const face = createRobotFace(mats);
  face.group.position.set(0, 0.245, 0.214);
  headPivot.add(face.group);

  return { neckPivot, headPivot, face, leftAntenna, rightAntenna };
}
