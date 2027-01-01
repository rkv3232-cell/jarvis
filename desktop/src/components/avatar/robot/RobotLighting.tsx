import * as THREE from 'three';

export interface RobotLightingRig {
  group: THREE.Group;
  contactShadow: THREE.Mesh;
  applyTheme: (theme: 'dark' | 'light') => void;
  dispose: () => void;
}

/**
 * Lightweight 3-point studio lighting + procedural radial contact shadow disc.
 * Uses zero real-time shadow maps to conserve GTX 1650 VRAM and keep CPU idle low.
 */
export function createRobotLighting(): RobotLightingRig {
  const group = new THREE.Group();
  group.name = 'RobotLighting';

  const hemi = new THREE.HemisphereLight(0xdff4ff, 0x162235, 1.15);
  hemi.position.set(0, 5, 0);
  group.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xffffff, 2.25);
  keyLight.position.set(2.8, 4.2, 3.6);
  group.add(keyLight);

  const fillLight = new THREE.DirectionalLight(0x9bd6ff, 0.95);
  fillLight.position.set(-3.2, 2.0, 2.2);
  group.add(fillLight);

  const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.35);
  rimLight.position.set(-0.5, 3.1, -3.2);
  group.add(rimLight);

  // Subtle cyan bounce directly in front of chest core
  const frontAccent = new THREE.PointLight(0x00e5ff, 0.45, 3.0);
  frontAccent.position.set(0, 1.4, 1.2);
  group.add(frontAccent);

  // Procedural soft contact shadow canvas texture (zero external image files!)
  const texCanvas = document.createElement('canvas');
  texCanvas.width = 256;
  texCanvas.height = 256;
  const ctx = texCanvas.getContext('2d');
  if (ctx) {
    const grad = ctx.createRadialGradient(128, 128, 12, 128, 128, 122);
    grad.addColorStop(0, 'rgba(0, 10, 22, 0.62)');
    grad.addColorStop(0.55, 'rgba(0, 12, 28, 0.28)');
    grad.addColorStop(1, 'rgba(0, 12, 28, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 256, 256);
  }
  const shadowTex = new THREE.CanvasTexture(texCanvas);
  const shadowGeo = new THREE.CircleGeometry(0.95, 40);
  const shadowMat = new THREE.MeshBasicMaterial({
    map: shadowTex,
    transparent: true,
    depthWrite: false,
    opacity: 0.78,
  });
  const contactShadow = new THREE.Mesh(shadowGeo, shadowMat);
  contactShadow.rotation.x = -Math.PI / 2;
  contactShadow.position.y = 0.002;
  contactShadow.name = 'ContactShadow';
  group.add(contactShadow);

  const ringGeo = new THREE.RingGeometry(0.68, 0.705, 56);
  const ringMat = new THREE.MeshBasicMaterial({
    color: 0x00e5ff,
    transparent: true,
    opacity: 0.22,
    depthWrite: false,
  });
  const floorRing = new THREE.Mesh(ringGeo, ringMat);
  floorRing.rotation.x = -Math.PI / 2;
  floorRing.position.y = 0.003;
  floorRing.name = 'PlatformRing';
  group.add(floorRing);

  const applyTheme = (theme: 'dark' | 'light') => {
    if (theme === 'light') {
      hemi.color.setHex(0xffffff);
      hemi.groundColor.setHex(0xcbd5e1);
      hemi.intensity = 1.25;
      keyLight.intensity = 2.05;
      fillLight.color.setHex(0xdbeafe);
      fillLight.intensity = 1.05;
      rimLight.color.setHex(0x0ea5e9);
      rimLight.intensity = 0.9;
      shadowMat.opacity = 0.42;
      ringMat.color.setHex(0x0e7490);
      ringMat.opacity = 0.25;
    } else {
      hemi.color.setHex(0xdff4ff);
      hemi.groundColor.setHex(0x162235);
      hemi.intensity = 1.15;
      keyLight.intensity = 2.25;
      fillLight.color.setHex(0x9bd6ff);
      fillLight.intensity = 0.95;
      rimLight.color.setHex(0x38bdf8);
      rimLight.intensity = 1.35;
      shadowMat.opacity = 0.78;
      ringMat.color.setHex(0x00e5ff);
      ringMat.opacity = 0.22;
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
      ringGeo.dispose();
      ringMat.dispose();
    },
  };
}
