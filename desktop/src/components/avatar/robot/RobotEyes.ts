import * as THREE from 'three';
import type { RobotMaterialSet } from './RobotMaterials';

export interface RobotEyesRig {
  group: THREE.Group;
  leftPupilGroup: THREE.Group;
  rightPupilGroup: THREE.Group;
  leftUpperLid: THREE.Mesh;
  rightUpperLid: THREE.Mesh;
  leftLowerLid: THREE.Mesh;
  rightLowerLid: THREE.Mesh;
  leftBrow: THREE.Mesh;
  rightBrow: THREE.Mesh;
}

/**
 * Large expressive cyan illuminated eyes with independent eyelids, subtle eyebrows,
 * and smooth cursor-based look-at offsets.
 */
export function createRobotEyes(mats: RobotMaterialSet): RobotEyesRig {
  const group = new THREE.Group();
  group.name = 'RobotEyes';

  const eyeW = 0.118;
  const eyeH = 0.132;
  const lidGeo = new THREE.PlaneGeometry(eyeW + 0.018, eyeH * 0.65);
  const browGeo = new THREE.CapsuleGeometry(0.010, 0.088, 6, 12);
  browGeo.rotateZ(Math.PI / 2);

  // Rounded glowing eye capsule shape
  const eyeShape = new THREE.Shape();
  const hw = eyeW * 0.5;
  const hh = eyeH * 0.5;
  const r = 0.042;
  eyeShape.moveTo(-hw + r, -hh);
  eyeShape.lineTo(hw - r, -hh);
  eyeShape.quadraticCurveTo(hw, -hh, hw, -hh + r);
  eyeShape.lineTo(hw, hh - r);
  eyeShape.quadraticCurveTo(hw, hh, hw - r, hh);
  eyeShape.lineTo(-hw + r, hh);
  eyeShape.quadraticCurveTo(-hw, hh, -hw, hh - r);
  eyeShape.lineTo(-hw, -hh + r);
  eyeShape.quadraticCurveTo(-hw, -hh, -hw + r, -hh);
  const eyeGeo = new THREE.ShapeGeometry(eyeShape, 12);
  const irisHighlightGeo = new THREE.CircleGeometry(0.018, 16);
  const highlightMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.72 });

  const makeEye = (side: -1 | 1) => {
    const socket = new THREE.Group();
    socket.position.set(side * 0.128, 0.018, 0);

    const pupilGroup = new THREE.Group();
    const eyeMesh = new THREE.Mesh(eyeGeo, mats.eyeGlow);
    pupilGroup.add(eyeMesh);

    const hi = new THREE.Mesh(irisHighlightGeo, highlightMat);
    hi.position.set(0.022, 0.032, 0.002);
    pupilGroup.add(hi);

    socket.add(pupilGroup);

    // Independent upper & lower visor-matched eyelids (closed cleanly by scaling Y / moving Y)
    const upperLid = new THREE.Mesh(lidGeo, mats.visorGlass);
    upperLid.position.set(0, hh + 0.01, 0.005);
    upperLid.scale.set(1, 0.05, 1);
    socket.add(upperLid);

    const lowerLid = new THREE.Mesh(lidGeo, mats.visorGlass);
    lowerLid.position.set(0, -hh - 0.01, 0.005);
    lowerLid.scale.set(1, 0.05, 1);
    socket.add(lowerLid);

    const brow = new THREE.Mesh(browGeo, mats.browGlow);
    brow.position.set(0, hh + 0.066, 0.004);
    socket.add(brow);

    group.add(socket);
    return { pupilGroup, upperLid, lowerLid, brow };
  };

  const left = makeEye(-1);
  const right = makeEye(1);

  return {
    group,
    leftPupilGroup: left.pupilGroup,
    rightPupilGroup: right.pupilGroup,
    leftUpperLid: left.upperLid,
    rightUpperLid: right.upperLid,
    leftLowerLid: left.lowerLid,
    rightLowerLid: right.lowerLid,
    leftBrow: left.brow,
    rightBrow: right.brow,
  };
}
