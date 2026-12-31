# Device Registration & Mesh Protocol (`devices/`)

## Supported Device Classes
- `AUTO` (resolves to source device for local HUD, configured `PC` default for Telegram)
- `PC` (paired RAJ PC)
- `LAPTOP` (paired Laptop)
- `MOBILE` (Telegram client only — does **NOT** imply phone-OS control!)

## Timing Constants (`devices/heartbeat.py`)
- **Proposed heartbeat interval:** `15 seconds`
- **Stale threshold:** `45 seconds` (`online` → `stale` when heartbeat age > 45s)

## Safety & Targeting Rules
1. **No Silent Cross-Device Fallback:** Explicit `PC` offline/unregistered → `waiting_for_device` or `blocked`. Never runs silently on `LAPTOP`.
2. **Session Validation:** Heartbeats and `TaskResponseEnvelope` responses must match the registered `device_id`, active `session_id`, expected `task_id`, and freshness window (`max_age_sec=120`).
3. **Interactive Desktop Check:** GUI actions (`app.launch_calculator`) require `interactive_desktop=True`.
4. **Minimal Laptop Node:** `devices/laptop_node.py` registers once via Bearer auth and sends read-only telemetry (`cpu`, `ram`, `disk`, `battery`) with zero inbound ports opened.
