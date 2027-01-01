import * as THREE from 'three';

export interface RobotLightingRig {
  group: THREE.Group;
  contactShadow: THREE.Mesh;
  applyTheme: (theme: 'dark' | 'light') => void;
  dispose: () => void;
}

/**
 * Refined 3-point studio lighting + deeper layered radial contact shadow & boot AO discs.
 * Uses zero real-time shadow maps to conserve laptop VRAM and keep idle CPU low.
 */
export function createRobotLighting(): RobotLightingRig {
  const group = new THREE.Group();
  group.name = 'RobotLighting';

  const hemi = new THREE.HemisphereLight(0xe6f7ff, 0x142033, 1.2);
  hemi.position.set(0, 5, 0);
  group.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xffffff, 2.35);
  keyLight.position.set(2.9, 4.4, 3.8);
  group.add(keyLight);

  const fillLight = new THREE.DirectionalLight(0x9bd6ff, 1.05);
  fillLight.position.set(-3.4, 2.1, 2.4);
  group.add(fillLight);

  const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.55);
  rimLight.position.set(-0.6, 3.3, -3.2);
  group.add(rimLight);

  // Subtle cyan bounce directly in front of chest energy core
  const frontAccent = new THREE.PointLight(0x00e5ff, 0.55, 3.2);
  frontAccent.position.set(0, 1.25, 1.25);
  group.add(frontAccent);

  // Soft layered contact shadow canvas texture
  const texCanvas = document.createElement('canvas');
  texCanvas.width = 256;
  texCanvas.height = 256;
  const ctx = texCanvas.getContext('2d');
  if (ctx) {
    const grad = ctx.createRadialGradient(128, 128, 10, 128, 128, 124);
    grad.addColorStop(0, 'rgba(0, 8, 20, 0.72)');
    grad.addColorStop(0.45, 'rgba(0, 10, 24, 0.38)');
    grad.addColorStop(0.8, 'rgba(0, 12, 28, 0.10)');
    grad.addColorStop(1, 'rgba(0, 12, 28, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 256, 256);
  }
  const shadowTex = new THREE.CanvasTexture(texCanvas);
  const shadowGeo = new THREE.CircleGeometry(1.02, 44);
  const shadowMat = new THREE.MeshBasicMaterial({
    map: shadowTex,
    transparent: true,
    depthWrite: false,
    opacity: 0.85,
  });
  const contactShadow = new THREE.Mesh(shadowGeo, shadowMat);
  contactShadow.rotation.x = -Math.PI / 2;
  contactShadow.position.y = 0.002;
  contactShadow.name = 'ContactShadow';
  group.add(contactShadow);

  // Individual soft boot AO pools right under each boot
  const bootAoGeo = new THREE.CircleGeometry(0.24, 24);
  const bootAoMat = new THREE.MeshBasicMaterial({
    map: shadowTex,
    transparent: true,
    depthWrite: false,
    opacity: 0.65,
  });
  for (const sx of [-0.175, 0.175]) {
    const ao = new THREE.Mesh(bootAoGeo, bootAoMat);
    ao.rotation.x = -Math.PI / 2;
    ao.position.set(sx, 0.003, 0.04);
    ao.scale.set(1.0, 1.35, 1);
    group.add(ao);
  }

  const ringGeo = new THREE.RingGeometry(0.68, 0.708, 60);
  const ringMat = new THREE.MeshBasicMaterial({
    color: 0x00e5ff,
    transparent: true,
    opacity: 0.28,
    depthWrite: false,
  });
  const floorRing = new THREE.Mesh(ringGeo, ringMat);
  floorRing.rotation.x = -Math.PI / 2;
  floorRing.position.y = 0.004;
  floorRing.name = 'PlatformRing';
  group.add(floorRing);

  const applyTheme = (theme: 'dark' | 'light') => {
    if (theme === 'light') {
      hemi.color.setHex(0xffffff);
      hemi.groundColor.setHex(0xcbd5e1);
      hemi.intensity = 1.28;
      keyLight.intensity = 2.15;
      fillLight.color.setHex(0xdbeafe);
      fillLight.intensity = 1.1;
      rimLight.color.setHex(0x0ea5e9);
      rimLight.intensity = 1.05;
      shadowMat.opacity = 0.46;
      bootAoMat.opacity = 0.36;
      ringMat.color.setHex(0x0e7490);
      ringMat.opacity = 0.28;
    } else {
      hemi.color.setHex(0xe6f7ff);
      hemi.groundColor.setHex(0x142033);
      hemi.intensity = 1.2;
      keyLight.intensity = 2.35;
      fillLight.color.setHex(0x9bd6ff);
      fillLight.intensity = 1.05;
      rimLight.color.setHex(0x38bdf8);
      rimLight.intensity = 1.55;
      shadowMat.opacity = 0.85;
      bootAoMat.opacity = 0.65;
      ringMat.color.setHex(0x00e5ff);
      ringMat.opacity = 0.28;
    }
  };

  return {
    group,
    contactShadow,
    applyTheme,
    dispose: () => {
      shadowTex.dispose();
      shadowGeo.dispose();
      shadowMat.dispose();
      bootAoGeo.dispose();
      bootAoMat.dispose();
      ringGeo.dispose();
      ringMat.dispose();
    },
  };
}
