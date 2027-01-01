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
 * Dark glossy curved visor display housing expressive eyes and a compact digital mouth bar.
 */
export function createRobotFace(mats: RobotMaterialSet): RobotFaceRig {
  const group = new THREE.Group();
  group.name = 'RobotFace';

  // Inner dark glossy visor screen
  const visorGeo = new RoundedBoxGeometry(0.515, 0.325, 0.045, 5, 0.055);
  const visorMesh = new THREE.Mesh(visorGeo, mats.visorGlass);
  visorMesh.position.set(0, 0, 0);
  group.add(visorMesh);

  // Subtle recessed metallic bezel ring surrounding the display
  const bezelGeo = new RoundedBoxGeometry(0.548, 0.358, 0.036, 4, 0.068);
  const bezelMesh = new THREE.Mesh(bezelGeo, mats.graphite);
  bezelMesh.position.set(0, 0, -0.014);
  group.add(bezelMesh);

  // Eyes mounted cleanly in front of the glossy visor surface (zero z-fighting)
  const eyes = createRobotEyes(mats);
  eyes.group.position.set(0, 0.016, 0.026);
  group.add(eyes.group);

  // Compact 5-segment expressive digital mouth (driven strictly by real audioLevel or subtle smile curve)
  const mouthSegments: THREE.Mesh[] = [];
  const segGeo = new RoundedBoxGeometry(0.026, 0.018, 0.008, 2, 0.006);
  const segXs = [-0.072, -0.036, 0, 0.036, 0.072];
  for (let i = 0; i < segXs.length; i++) {
    const seg = new THREE.Mesh(segGeo, mats.mouthGlow);
    seg.position.set(segXs[i], -0.095, 0.025);
    group.add(seg);
    mouthSegments.push(seg);
  }

  // Subtle cheek accent status micro-dots
  const dotGeo = new THREE.CircleGeometry(0.01, 14);
  const cheekDots: THREE.Mesh[] = [];
  for (const side of [-1, 1]) {
    const dot = new THREE.Mesh(dotGeo, mats.accentDot);
    dot.position.set(side * 0.215, -0.062, 0.025);
    group.add(dot);
    cheekDots.push(dot);
  }

  return { group, eyes, mouthSegments, cheekDots };
}
