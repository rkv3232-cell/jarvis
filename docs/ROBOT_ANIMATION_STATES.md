# J.A.R.V.I.S 08 — 14-State Expressive Animation Engine (`v0.7.0`)

Implemented in `desktop/src/components/avatar/robot/RobotAnimationController.ts` + `AvatarStateController.ts` using smooth exponential damping (`1 - exp(-lambda * dt)`), natural blinking, antenna sway, and grounded stance math (boot soles locked at world `y = 0.000`).

| State | Priority | Visual Expression & Motion | Genuine Trigger |
| :--- | :---: | :--- | :--- |
| `boot` | 3 | Eyes & core power up, head lifts, right-hand greeting wave | Startup (1.5 s) or double-click / Settings wave |
| `idle` | 2 | Calm breathing, natural blinking, subtle head glance | Backend online, standby |
| `attention` | 4 | Focused eyes, slight head turn toward cursor | Pointer/user interaction |
| `listening` | 5 | Attentive head tilt, cyan/emerald core | Only active when real mic session exists |
| `thinking` | 6 | Hand near chin pose, thoughtful brow tilt | Request submitted / planning |
| `streaming` | 7 | Progressive nod + flowing chest core pulse | Live SSE stream chunks arriving |
| `speaking` | 7 | Mouth segments driven **strictly by `audioLevel > 0`** | Real audio playback only (never faked) |
| `executing` | 8 | Focused forward lean, deliberate hand motion, progress-lit core | Real `running` task in `TaskJournal` |
| `waiting_approval` | 9 | Expectant open-palm gesture, amber core | Real `awaiting_approval` task |
| `success` | 10 | Short happy nod + emerald confirmation accent | **Verified completion evidence only** |
| `cancelled` | 10 | Quick polite head shake + amber pulse | `Stop Gen` / Emergency Stop |
| `error` | 11 | Concerned brow tilt + calm amber (zero flashing) | Validation/API/task error |
| `offline` | 12 | Lowered head, dimmed cyan/slate core | Backend unreachable |
| `sleeping` | 1 | Dimmed eyelids, animation paused (`0 FPS` when hidden) | Window minimized/hidden |
