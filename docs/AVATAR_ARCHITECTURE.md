# J.A.R.V.I.S 08 — Extensible Avatar Architecture (Prepared for Phase 06B-4)

> Phase 06B-2 confirmed `0` recoverable `.glb/.gltf/.fbx/.obj` 3D robot meshes in approved backups (`docs/AVATAR_RECOVERY.md`). Phase 06B-3 establishes the clean `AvatarRenderer` contract so Phase 06B-4 can plug in an **original procedural 3D robot** without touching chat, orchestration, or Electron security boundaries.

## File Layout (`desktop/src/components/avatar/`)
- `types.ts` — `AvatarState`, `AvatarRendererId`, `AvatarRendererProps`, `AvatarRendererDescriptor`, `AVATAR_RENDERERS`, `AVATAR_STATE_LABELS`.
- `CanvasOrbRenderer.tsx` — Lightweight 2D HTML5 Canvas J.A.R.V.I.S 08 Vector Orb wrapper (default low-resource fallback; zero WebGL overhead).
- `AvatarHost.tsx` — Renderer selector that automatically falls back to `canvas-orb-2d` when `procedural-3d` is unavailable or `lowResourceMode === true`.

## Synchronized Runtime States (11/11)
| State | Trigger Condition | 2D Orb Mapping |
| :--- | :--- | :--- |
| `idle` | Connected, waiting for input | `idle` (`STANDBY`) |
| `listening` | Voice/input capture active | `listening` |
| `thinking` | Request submitted / planning | `thinking` |
| `streaming` | Live SSE chunk delivery in progress | `speaking` (`STREAMING`) |
| `speaking` | TTS / audio output active | `speaking` |
| `executing` | Native / UIA / remote action executing | `executing` |
| `waiting_approval` | Any task in `awaiting_approval` | `thinking` (`AWAITING APPROVAL`) |
| `success` | Independently verified success | `success` (`VERIFIED OK`) |
| `error` | Error / failed / stopped state | `error` (`ATTENTION`) |
| `offline` | Backend disconnected / unreachable | `error` (`OFFLINE`) |
| `sleeping` | Window minimized / hidden | `idle` (animation paused) |

## Phase 06B-4 Guardrails
- Original procedural geometry ONLY — zero third-party downloaded meshes, zero copyrighted characters.
- Lazy-loaded WebGL/Three component behind a toggle; Low-Resource Mode always stays on `canvas-orb-2d`.
- Keep `contextIsolation: true`, `sandbox: true`, zero camera capture, zero GPU spikes when hidden.
