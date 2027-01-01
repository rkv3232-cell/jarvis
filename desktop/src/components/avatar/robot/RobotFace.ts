import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { createRobotEyes, type RobotEyesRig } from './RobotEyes';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotFaceRig {
  group: THREE.Group;
  eyes: RobotEyesRig;
  mouthSegments: THREE.Mesh[];
  cheekDots: THREE.Mesh[];
}

/**
 * Larger glossy curved visor display scaled for the refined friendly J.A.R.V.I.S 08 head.
 */
export function createRobotFace(mats: RobotMaterialSet): RobotFaceRig {
  const group = new THREE.Group();
  group.name = 'RobotFace';

  const visorGeo = new RoundedBoxGeometry(0.585, 0.375, 0.048, 6, 0.072);
  const visorMesh = new THREE.Mesh(visorGeo, mats.visorGlass);
  group.add(visorMesh);

  const bezelGeo = new RoundedBoxGeometry(0.620, 0.410, 0.038, 5, 0.084);
  const bezelMesh = new THREE.Mesh(bezelGeo, mats.graphite);
  bezelMesh.position.set(0, 0, -0.015);
  group.add(bezelMesh);

  const eyes = createRobotEyes(mats);
  eyes.group.position.set(0, 0.02, 0.028);
  group.add(eyes.group);

  const mouthSegments: THREE.Mesh[] = [];
  const segGeo = new RoundedBoxGeometry(0.029, 0.019, 0.008, 2, 0.007);
  const segXs = [-0.080, -0.040, 0, 0.040, 0.080];
  for (let i = 0; i < segXs.length; i++) {
    const seg = new THREE.Mesh(segGeo, mats.mouthGlow);
    seg.position.set(segXs[i], -0.112, 0.027);
    group.add(seg);
    mouthSegments.push(seg);
  }

  const dotGeo = new THREE.CircleGeometry(0.012, 16);
  const cheekDots: THREE.Mesh[] = [];
  for (const side of [-1, 1]) {
    const dot = new THREE.Mesh(dotGeo, mats.accentDot);
    dot.position.set(side * 0.242, -0.072, 0.027);
    group.add(dot);
    cheekDots.push(dot);
  }

  return { group, eyes, mouthSegments, cheekDots };
}
