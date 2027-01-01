import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { createRobotCore, type RobotCoreRig } from './RobotCore';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotBodyRig {
  pelvisGroup: THREE.Group;
  torsoPivot: THREE.Group;
  core: RobotCoreRig;
}

/**
 * White ceramic torso shell with circular cyan energy core, graphite waist spine, and pelvic connector.
 */
export function createRobotBody(mats: RobotMaterialSet): RobotBodyRig {
  const pelvisGroup = new THREE.Group();
  pelvisGroup.name = 'RobotPelvis';

  // Pelvic block seated at hip height (y=0.93 in world)
  const pelvisShell = new THREE.Mesh(new RoundedBoxGeometry(0.46, 0.16, 0.30, 5, 0.06), mats.ceramicTrim);
  pelvisShell.position.set(0, 0.93, 0);
  pelvisGroup.add(pelvisShell);

  const pelvisCore = new THREE.Mesh(new RoundedBoxGeometry(0.24, 0.10, 0.32, 3, 0.03), mats.graphite);
  pelvisCore.position.set(0, 0.93, 0);
  pelvisGroup.add(pelvisCore);

  // Waist mechanical spine column
  const torsoPivot = new THREE.Group();
  torsoPivot.name = 'RobotTorsoPivot';
  torsoPivot.position.set(0, 1.03, 0);
  pelvisGroup.add(torsoPivot);

  const waist = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.16, 0.16, 24), mats.graphite);
  waist.position.set(0, 0.04, 0);
  torsoPivot.add(waist);

  const waistRing = new THREE.Mesh(new THREE.TorusGeometry(0.156, 0.014, 8, 28), mats.titanium);
  waistRing.rotation.x = Math.PI / 2;
  waistRing.position.set(0, 0.04, 0);
  torsoPivot.add(waistRing);

  // Sculpted white ceramic upper torso shell (bottom y=0.10, top y=0.60 local -> 1.13..1.63 world)
  const chestShell = new THREE.Mesh(new RoundedBoxGeometry(0.64, 0.50, 0.40, 6, 0.11), mats.ceramic);
  chestShell.position.set(0, 0.34, 0);
  torsoPivot.add(chestShell);

  // Subtle side graphite armor seams
  const seamGeo = new RoundedBoxGeometry(0.035, 0.34, 0.28, 3, 0.014);
  for (const side of [-1, 1]) {
    const seam = new THREE.Mesh(seamGeo, mats.graphite);
    seam.position.set(side * 0.312, 0.32, -0.02);
    torsoPivot.add(seam);
  }

  // Collar connector ring around neck socket
  const collar = new THREE.Mesh(new THREE.TorusGeometry(0.155, 0.022, 10, 28), mats.ceramicTrim);
  collar.rotation.x = Math.PI / 2;
  collar.position.set(0, 0.59, 0);
  torsoPivot.add(collar);

  // Subtle back power pack
  const pack = new THREE.Mesh(new RoundedBoxGeometry(0.36, 0.30, 0.12, 4, 0.04), mats.ceramicTrim);
  pack.position.set(0, 0.36, -0.22);
  torsoPivot.add(pack);
  const packVent = new THREE.Mesh(new RoundedBoxGeometry(0.22, 0.14, 0.03, 3, 0.012), mats.graphite);
  packVent.position.set(0, 0.36, -0.28);
  torsoPivot.add(packVent);

  // Circular chest energy core flush on front chest face (+Z)
  const core = createRobotCore(mats);
  core.group.position.set(0, 0.35, 0.205);
  torsoPivot.add(core.group);

  // Shoulder socket collars (arms attach cleanly outside torso width)
  const socketGeo = new THREE.CylinderGeometry(0.088, 0.088, 0.06, 20);
  socketGeo.rotateZ(Math.PI / 2);
  for (const side of [-1, 1]) {
    const socket = new THREE.Mesh(socketGeo, mats.graphite);
    socket.position.set(side * 0.335, 0.45, 0);
    torsoPivot.add(socket);
  }

  return { pelvisGroup, torsoPivot, core };
}
