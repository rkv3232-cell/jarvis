# J.A.R.V.I.S 08 — Modular 3D Avatar Architecture (`v0.7.0`)

## Evaluation: Vanilla `three@0.188.0` vs React Three Fiber
- **Chosen:** **`three@0.188.0`** + `@types/three@0.188.0` (**0 runtime dependencies**, zero React 19 peer friction, **`npm audit`: `0` vulnerabilities**).
- **Code-split lazy chunk:** `Robot3DRenderer-*.js` = `594.77 kB` (`152.03 kB` gzip) loaded strictly on demand via `React.lazy` inside `AvatarHost.tsx`. 2D Orb startup (`index-*.js`, `86.29 kB` gzip) pays **zero** Three.js bundle cost.

## Module Layout (`desktop/src/components/avatar/`)
- `types.ts` — 14-state `AvatarState` enum, priority map, `AvatarRendererPreference` (`auto | robot-3d | canvas-orb-2d`).
- `AvatarStateController.ts` — priority-aware state controller with transient holds (boot/cancelled/attention) and stale-state reset on reconnect.
- `AvatarPerformanceManager.ts` — WebGL + software rasterizer probe, `auto` selector, and laptop FPS throttling (`30` idle / `60` active / `10` unfocused / `6` sleeping / `0` hidden or low-resource).
- `AvatarHost.tsx` — single entry point with `React.lazy`, `Suspense`, and `AvatarErrorBoundary` falling back to `CanvasOrbRenderer` on any WebGL failure or context loss.
- `CanvasOrbRenderer.tsx` — zero-WebGL lightweight 2D J.A.R.V.I.S 08 Vector Orb wrapper (fixed `ResizeObserver` redraw in Low-Resource Mode; single unified caption pill).
- `Robot3DRenderer.tsx` — mounts `WebGLRenderer` (ACESFilmic tone mapping, DPR capped at `1.5`), drag-to-rotate, cursor eye tracking, Close-Up/Full View toggle, Reset Pose, keyboard focus, `webglcontextlost` fallback, and full disposal.
- `robot/` procedural modules (**`97` meshes, `77` distinct geometries**, zero downloaded assets):
  - `RobotMaterials.ts`, `RobotLighting.tsx`, `RobotEyes.ts`, `RobotFace.ts`, `RobotHead.ts`, `RobotCore.ts`, `RobotBody.ts`, `RobotHands.ts`, `RobotArms.ts`, `RobotLegs.ts`, `RobotModel.ts`, `RobotAnimationController.ts`.
