import * as THREE from 'three';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotCoreRig {
  group: THREE.Group;
  innerRing: THREE.Mesh;
  outerRing: THREE.Mesh;
  nucleus: THREE.Mesh;
}

/**
 * Improved circular chest energy core with recessed bezel, counter-rotating dual iris rings,
 * titanium lip, and bright glowing nucleus.
 */
export function createRobotCore(mats: RobotMaterialSet): RobotCoreRig {
  const group = new THREE.Group();
  group.name = 'RobotCore';

  const housing = new THREE.Mesh(new THREE.TorusGeometry(0.116, 0.022, 14, 36), mats.graphite);
  group.add(housing);

  const trim = new THREE.Mesh(new THREE.TorusGeometry(0.136, 0.008, 10, 40), mats.titanium);
  trim.position.set(0, 0, -0.003);
  group.add(trim);

  const backing = new THREE.Mesh(new THREE.CircleGeometry(0.105, 32), mats.visorGlass);
  backing.position.set(0, 0, -0.01);
  group.add(backing);

  const outerRing = new THREE.Mesh(new THREE.TorusGeometry(0.088, 0.007, 8, 28), mats.accentDot);
  outerRing.position.set(0, 0, 0.002);
  group.add(outerRing);

  const innerRing = new THREE.Mesh(new THREE.TorusGeometry(0.064, 0.011, 8, 6), mats.coreRing);
  innerRing.position.set(0, 0, 0.005);
  group.add(innerRing);

  const nucleus = new THREE.Mesh(new THREE.CylinderGeometry(0.041, 0.041, 0.022, 28), mats.coreGlow);
  nucleus.rotation.x = Math.PI / 2;
  nucleus.position.set(0, 0, 0.007);
  group.add(nucleus);

  return { group, innerRing, outerRing, nucleus };
}
