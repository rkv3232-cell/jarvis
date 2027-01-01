import * as THREE from 'three';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotCoreRig {
  group: THREE.Group;
  innerRing: THREE.Mesh;
  nucleus: THREE.Mesh;
}

/**
 * Circular chest energy core with recessed bezel, segmented inner iris ring, and glowing nucleus.
 */
export function createRobotCore(mats: RobotMaterialSet): RobotCoreRig {
  const group = new THREE.Group();
  group.name = 'RobotCore';

  const housing = new THREE.Mesh(new THREE.TorusGeometry(0.118, 0.022, 12, 32), mats.graphite);
  group.add(housing);

  const trim = new THREE.Mesh(new THREE.TorusGeometry(0.138, 0.008, 8, 36), mats.titanium);
  trim.position.set(0, 0, -0.004);
  group.add(trim);

  const backing = new THREE.Mesh(new THREE.CircleGeometry(0.106, 28), mats.visorGlass);
  backing.position.set(0, 0, -0.01);
  group.add(backing);

  const innerRing = new THREE.Mesh(new THREE.TorusGeometry(0.072, 0.011, 8, 6), mats.coreRing);
  innerRing.position.set(0, 0, 0.004);
  group.add(innerRing);

  const nucleus = new THREE.Mesh(new THREE.CylinderGeometry(0.044, 0.044, 0.022, 24), mats.coreGlow);
  nucleus.rotation.x = Math.PI / 2;
  nucleus.position.set(0, 0, 0.006);
  group.add(nucleus);

  return { group, innerRing, nucleus };
}
