import * as THREE from 'three';

/**
 * Shared reusable PBR materials for the original J.A.R.V.I.S 08 robot.
 * Zero external textures downloaded — crisp material variation via roughness/metalness/clearcoat.
 */
export interface RobotMaterialSet {
  ceramic: THREE.MeshPhysicalMaterial;
  ceramicTrim: THREE.MeshStandardMaterial;
  graphite: THREE.MeshStandardMaterial;
  titanium: THREE.MeshStandardMaterial;
  bootMetal: THREE.MeshStandardMaterial;
  visorGlass: THREE.MeshPhysicalMaterial;
  eyeGlow: THREE.MeshStandardMaterial;
  browGlow: THREE.MeshStandardMaterial;
  mouthGlow: THREE.MeshStandardMaterial;
  coreGlow: THREE.MeshStandardMaterial;
  coreRing: THREE.MeshStandardMaterial;
  antennaTip: THREE.MeshStandardMaterial;
  accentDot: THREE.MeshStandardMaterial;
  dispose: () => void;
}

export function createRobotMaterials(): RobotMaterialSet {
  const ceramic = new THREE.MeshPhysicalMaterial({
    color: 0xf4f7fb,
    roughness: 0.24,
    metalness: 0.06,
    clearcoat: 0.65,
    clearcoatRoughness: 0.16,
  });

  const ceramicTrim = new THREE.MeshStandardMaterial({
    color: 0xdce4ef,
    roughness: 0.36,
    metalness: 0.14,
  });

  const graphite = new THREE.MeshStandardMaterial({
    color: 0x222c3a,
    roughness: 0.46,
    metalness: 0.68,
  });

  const titanium = new THREE.MeshStandardMaterial({
    color: 0x7b8ea3,
    roughness: 0.28,
    metalness: 0.85,
  });

  const bootMetal = new THREE.MeshStandardMaterial({
    color: 0x1a2330,
    roughness: 0.35,
    metalness: 0.78,
  });

  const visorGlass = new THREE.MeshPhysicalMaterial({
    color: 0x060f1c,
    roughness: 0.08,
    metalness: 0.18,
    clearcoat: 1.0,
    clearcoatRoughness: 0.06,
    reflectivity: 0.9,
  });

  const eyeGlow = new THREE.MeshStandardMaterial({
    color: 0x8ef7ff,
    emissive: 0x00e5ff,
    emissiveIntensity: 1.85,
    roughness: 0.15,
    metalness: 0.05,
  });

  const browGlow = new THREE.MeshStandardMaterial({
    color: 0x6cefff,
    emissive: 0x00cfe8,
    emissiveIntensity: 1.35,
    roughness: 0.2,
    metalness: 0.05,
  });

  const mouthGlow = new THREE.MeshStandardMaterial({
    color: 0x55ebff,
    emissive: 0x00d9f5,
    emissiveIntensity: 1.25,
    roughness: 0.2,
    metalness: 0.05,
  });

  const coreGlow = new THREE.MeshStandardMaterial({
    color: 0xb0fbff,
    emissive: 0x00e5ff,
    emissiveIntensity: 2.1,
    roughness: 0.1,
    metalness: 0.05,
  });

  const coreRing = new THREE.MeshStandardMaterial({
    color: 0x45e8ff,
    emissive: 0x00b8d9,
    emissiveIntensity: 1.2,
    roughness: 0.25,
    metalness: 0.4,
  });

  const antennaTip = new THREE.MeshStandardMaterial({
    color: 0x7ef3ff,
    emissive: 0x00e5ff,
    emissiveIntensity: 1.5,
    roughness: 0.18,
    metalness: 0.1,
  });

  const accentDot = new THREE.MeshStandardMaterial({
    color: 0x4de6ff,
    emissive: 0x00c8e5,
    emissiveIntensity: 1.1,
    roughness: 0.25,
    metalness: 0.2,
  });

  const all: THREE.Material[] = [
    ceramic,
    ceramicTrim,
    graphite,
    titanium,
    bootMetal,
    visorGlass,
    eyeGlow,
    browGlow,
    mouthGlow,
    coreGlow,
    coreRing,
    antennaTip,
    accentDot,
  ];

  return {
    ceramic,
    ceramicTrim,
    graphite,
    titanium,
    bootMetal,
    visorGlass,
    eyeGlow,
    browGlow,
    mouthGlow,
    coreGlow,
    coreRing,
    antennaTip,
    accentDot,
    dispose: () => {
      for (const m of all) m.dispose();
    },
  };
}
