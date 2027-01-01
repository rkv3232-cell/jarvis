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
    color: 0xf6f9fd,
    roughness: 0.19,
    metalness: 0.06,
    clearcoat: 0.78,
    clearcoatRoughness: 0.12,
    reflectivity: 0.92,
  });

  const ceramicTrim = new THREE.MeshStandardMaterial({
    color: 0xdbe5f1,
    roughness: 0.30,
    metalness: 0.18,
  });

  const graphite = new THREE.MeshStandardMaterial({
    color: 0x1f2937,
    roughness: 0.40,
    metalness: 0.72,
  });

  const titanium = new THREE.MeshStandardMaterial({
    color: 0x8ea3b9,
    roughness: 0.22,
    metalness: 0.90,
  });

  const bootMetal = new THREE.MeshStandardMaterial({
    color: 0x17202e,
    roughness: 0.30,
    metalness: 0.82,
  });

  const visorGlass = new THREE.MeshPhysicalMaterial({
    color: 0x050d18,
    roughness: 0.06,
    metalness: 0.20,
    clearcoat: 1.0,
    clearcoatRoughness: 0.04,
    reflectivity: 0.98,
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
