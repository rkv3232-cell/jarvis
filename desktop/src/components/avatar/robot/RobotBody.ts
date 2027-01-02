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
 * Compact, friendly sculpted ceramic torso with counter-rotating chest core & smooth collars.
 */
export function createRobotBody(mats: RobotMaterialSet): RobotBodyRig {
  const pelvisGroup = new THREE.Group();
  pelvisGroup.name = 'RobotPelvis';

  // Pelvic block seated smoothly above shorter hips (hip world y=0.78)
  const pelvisShell = new THREE.Mesh(new RoundedBoxGeometry(0.43, 0.14, 0.28, 5, 0.055), mats.ceramicTrim);
  pelvisShell.position.set(0, 0.85, 0);
  pelvisGroup.add(pelvisShell);

  const pelvisCore = new THREE.Mesh(new RoundedBoxGeometry(0.22, 0.09, 0.30, 3, 0.028), mats.graphite);
  pelvisCore.position.set(0, 0.85, 0);
  pelvisGroup.add(pelvisCore);

  const torsoPivot = new THREE.Group();
  torsoPivot.name = 'RobotTorsoPivot';
  torsoPivot.position.set(0, 0.94, 0);
  pelvisGroup.add(torsoPivot);

  const waist = new THREE.Mesh(new THREE.CylinderGeometry(0.132, 0.15, 0.14, 26), mats.graphite);
  waist.position.set(0, 0.035, 0);
  torsoPivot.add(waist);

  const waistRing = new THREE.Mesh(new THREE.TorusGeometry(0.146, 0.014, 10, 30), mats.titanium);
  waistRing.rotation.x = Math.PI / 2;
  waistRing.position.set(0, 0.035, 0);
  torsoPivot.add(waistRing);

  // Compact rounded friendly chest shell (local y=0.09..0.53 -> world 1.03..1.47)
  const chestShell = new THREE.Mesh(new RoundedBoxGeometry(0.66, 0.46, 0.39, 7, 0.125), mats.ceramic);
  chestShell.position.set(0, 0.31, 0);
  torsoPivot.add(chestShell);

  const seamGeo = new RoundedBoxGeometry(0.032, 0.29, 0.25, 3, 0.014);
  for (const side of [-1, 1]) {
    const seam = new THREE.Mesh(seamGeo, mats.graphite);
    seam.position.set(side * 0.325, 0.295, -0.02);
    torsoPivot.add(seam);
  }

  const collar = new THREE.Mesh(new THREE.TorusGeometry(0.145, 0.021, 10, 30), mats.ceramicTrim);
  collar.rotation.x = Math.PI / 2;
  collar.position.set(0, 0.53, 0);
  torsoPivot.add(collar);

  const pack = new THREE.Mesh(new RoundedBoxGeometry(0.32, 0.26, 0.11, 4, 0.04), mats.ceramicTrim);
  pack.position.set(0, 0.325, -0.20);
  torsoPivot.add(pack);
  const packVent = new THREE.Mesh(new RoundedBoxGeometry(0.20, 0.12, 0.028, 3, 0.012), mats.graphite);
  packVent.position.set(0, 0.325, -0.255);
  torsoPivot.add(packVent);

  // Dual-ring circular chest energy core flush on front chest face
  const core = createRobotCore(mats);
  core.group.position.set(0, 0.315, 0.184);
  torsoPivot.add(core.group);

  const socketGeo = new THREE.CylinderGeometry(0.082, 0.082, 0.056, 22);
  socketGeo.rotateZ(Math.PI / 2);
  for (const side of [-1, 1]) {
    const socket = new THREE.Mesh(socketGeo, mats.graphite);
    socket.position.set(side * 0.345, 0.405, 0);
    torsoPivot.add(socket);
  }

  return { pelvisGroup, torsoPivot, core };
}
