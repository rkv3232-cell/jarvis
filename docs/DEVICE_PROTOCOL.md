# Device Registration & Mesh Protocol (`devices/`, v0.4.0)

- **Default Dev Bind:** `127.0.0.1` (`WS /ws/node`, Bearer auth via `Authorization` header).
- **Enrollment & Auth:** Standard `hmac.compare_digest` (`devices/pairing.py`), session-bound identity, fail-closed when `JARVIS_CORE_TOKEN` is missing.
- **Heartbeat / Stale:** `15s` proposed heartbeat, `45s` stale threshold.
- **Remote Dispatch (`CommandDispatcher` + `WebSocketRemoteTransport`):**
  - Strictly correlates `task_id`, `device_id`, `session_id`, freshness, and `evidence.details.device_id`.
  - Disconnecting node fails pending calls immediately (`NODE_DISCONNECTED`) and marks device offline (zero silent cross-device fallback!).
  - Supports duplicate-message protection on node side (`_processed_tasks`) and cancel signals.
- **Node Launchers:** `scripts/start_node.ps1`, `scripts/stop_node.ps1`, `scripts/node_doctor.ps1`.
- **Private Network:** Ready for Tailscale/private LAN later (no firewall/router changes made in Phase 4).
