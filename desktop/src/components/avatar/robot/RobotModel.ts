import * as THREE from 'three';
import { createRobotArms, type RobotArmsRig } from './RobotArms';
import { createRobotBody, type RobotBodyRig } from './RobotBody';
import { createRobotHead, type RobotHeadRig } from './RobotHead';
import { createRobotLegs, type RobotLegsRig } from './RobotLegs';
import { createRobotMaterials, type RobotMaterialSet } from './RobotMaterials';

export interface RobotRig {
  root: THREE.Group;
  body: RobotBodyRig;
  head: RobotHeadRig;
  arms: RobotArmsRig;
  legs: RobotLegsRig;
  materials: RobotMaterialSet;
  meshCount: number;
  geometryCount: number;
  dispose: () => void;
}

/**
 * Assembles the original articulated J.A.R.V.I.S 08 procedural 3D robot.
 * Exact grounding: boot soles sit at world Y = 0.000; antenna tips at ~2.50.
 */
export function buildJarvisRobot(): RobotRig {
  const root = new THREE.Group();
  root.name = 'JARVIS_08_RobotRoot';

  const materials = createRobotMaterials();
  const body = createRobotBody(materials);
  const head = createRobotHead(materials);
  const arms = createRobotArms(materials);
  const legs = createRobotLegs(materials);

  // Connect articulated hierarchy cleanly (compact torso top at local y=0.53)
  head.neckPivot.position.set(0, 0.53, 0);
  body.torsoPivot.add(head.neckPivot);

  body.torsoPivot.add(arms.left.shoulderPivot);
  body.torsoPivot.add(arms.right.shoulderPivot);

  root.add(legs.group);
  root.add(body.pelvisGroup);

  // Count geometries & meshes for transparent E2E verification (zero mocked geometry)
  const uniqueGeos = new Set<THREE.BufferGeometry>();
  const extraMats = new Set<THREE.Material>();
  let meshCount = 0;

  root.traverse((obj) => {
    if (obj instanceof THREE.Mesh) {
      meshCount += 1;
      uniqueGeos.add(obj.geometry);
      const matsArr = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const m of matsArr) {
        extraMats.add(m);
      }
    }
  });

  const dispose = () => {
    for (const g of uniqueGeos) g.dispose();
    for (const m of extraMats) m.dispose();
    materials.dispose();
  };

  return {
    root,
    body,
    head,
    arms,
    legs,
    materials,
    meshCount,
    geometryCount: uniqueGeos.size,
    dispose,
  };
}
