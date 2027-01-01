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
 * Larger expressive rounded cyan eyes with dual specular highlights, independent eyelids,
 * and friendly curved eyebrows.
 */
export function createRobotEyes(mats: RobotMaterialSet): RobotEyesRig {
  const group = new THREE.Group();
  group.name = 'RobotEyes';

  const eyeW = 0.142;
  const eyeH = 0.158;
  const lidGeo = new THREE.PlaneGeometry(eyeW + 0.02, eyeH * 0.66);
  const browGeo = new THREE.CapsuleGeometry(0.011, 0.102, 6, 14);
  browGeo.rotateZ(Math.PI / 2);

  // Softer rounded friendly eye silhouette
  const eyeShape = new THREE.Shape();
  const hw = eyeW * 0.5;
  const hh = eyeH * 0.5;
  const r = 0.056;
  eyeShape.moveTo(-hw + r, -hh);
  eyeShape.lineTo(hw - r, -hh);
  eyeShape.quadraticCurveTo(hw, -hh, hw, -hh + r);
  eyeShape.lineTo(hw, hh - r);
  eyeShape.quadraticCurveTo(hw, hh, hw - r, hh);
  eyeShape.lineTo(-hw + r, hh);
  eyeShape.quadraticCurveTo(-hw, hh, -hw, hh - r);
  eyeShape.lineTo(-hw, -hh + r);
  eyeShape.quadraticCurveTo(-hw, -hh, -hw + r, -hh);
  const eyeGeo = new THREE.ShapeGeometry(eyeShape, 14);
  const irisHighlightGeo = new THREE.CircleGeometry(0.022, 18);
  const microHighlightGeo = new THREE.CircleGeometry(0.010, 14);
  const highlightMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.8 });
  const microMat = new THREE.MeshBasicMaterial({ color: 0xdffaff, transparent: true, opacity: 0.55 });

  const makeEye = (side: -1 | 1) => {
    const socket = new THREE.Group();
    socket.position.set(side * 0.146, 0.018, 0);

    const pupilGroup = new THREE.Group();
    pupilGroup.add(new THREE.Mesh(eyeGeo, mats.eyeGlow));

    const hi = new THREE.Mesh(irisHighlightGeo, highlightMat);
    hi.position.set(0.026, 0.036, 0.002);
    pupilGroup.add(hi);

    const hi2 = new THREE.Mesh(microHighlightGeo, microMat);
    hi2.position.set(-0.028, -0.032, 0.002);
    pupilGroup.add(hi2);

    socket.add(pupilGroup);

    const upperLid = new THREE.Mesh(lidGeo, mats.visorGlass);
    upperLid.position.set(0, hh + 0.01, 0.005);
    upperLid.scale.set(1, 0.04, 1);
    socket.add(upperLid);

    const lowerLid = new THREE.Mesh(lidGeo, mats.visorGlass);
    lowerLid.position.set(0, -hh - 0.01, 0.005);
    lowerLid.scale.set(1, 0.04, 1);
    socket.add(lowerLid);

    const brow = new THREE.Mesh(browGeo, mats.browGlow);
    brow.position.set(0, hh + 0.068, 0.004);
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
