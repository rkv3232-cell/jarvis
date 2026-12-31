"""Minimal executable Laptop Node registering locally with read-only telemetry.

Does NOT modify any system settings or open inbound network ports.
Requires JARVIS_CORE_TOKEN in env (or --token).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from adapters.native_windows import NativeWindowsAdapter
from core.contracts import TargetDevice
from devices.node_protocol import DeviceRegisterRequest, DeviceTelemetry, HeartbeatRequest


def collect_readonly_telemetry(adapter: NativeWindowsAdapter) -> DeviceTelemetry:
    cpu = adapter.get_cpu_usage()
    ram = adapter.get_ram_usage()
    disk = adapter.get_disk_summary()
    batt = adapter.get_battery_state()
    first_free = disk["drives"][0]["free_gb"] if disk.get("drives") else None
    return DeviceTelemetry(
        cpu_percent=cpu.get("cpu_percent"),
        ram_percent=ram.get("ram_percent"),
        ram_used_gb=ram.get("used_gb"),
        ram_total_gb=ram.get("total_gb"),
        disk_free_gb=first_free,
        battery_percent=batt.get("percent"),
        power_plugged=batt.get("power_plugged"),
    )


def register_and_heartbeat_once(
    base_url: str,
    token: str,
    *,
    device_id: str = "raj-laptop-node",
    display_name: str = "RAJ Laptop",
) -> dict:
    adapter = NativeWindowsAdapter(device_id=device_id)
    session_id = f"sess-{uuid.uuid4().hex[:10]}"
    headers = {"Authorization": f"Bearer {token}"}

    reg = DeviceRegisterRequest(
        device_id=device_id,
        device_class=TargetDevice.LAPTOP,
        display_name=display_name,
        session_id=session_id,
        capabilities=["hud.desktop", "native_windows", "telemetry"],
        supported_actions=["device.status", "app.launch", "health.check", "file.qa"],
        interactive_desktop=(os.name == "nt"),
        node_version="0.2.0",
    )
    telemetry = collect_readonly_telemetry(adapter)
    hb = HeartbeatRequest(
        device_id=device_id,
        session_id=session_id,
        interactive_desktop=(os.name == "nt"),
        telemetry=telemetry,
    )

    from urllib.parse import urlparse

    parsed = urlparse(base_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid JARVIS Core base_url (only clean http/https URLs allowed).")
    safe_base_url = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")

    with httpx.Client(base_url=safe_base_url, timeout=10.0) as client:
        r1 = client.post("/api/devices/register", json=reg.model_dump(mode="json"), headers=headers)
        r1.raise_for_status()
        r2 = client.post("/api/devices/heartbeat", json=hb.model_dump(mode="json"), headers=headers)
        r2.raise_for_status()
        return {"register_status": r1.status_code, "heartbeat_status": r2.status_code, "device": r2.json().get("device")}


def main() -> int:
    parser = argparse.ArgumentParser(description="Register Laptop node once and send read-only telemetry.")
    parser.add_argument("--url", default="http://127.0.0.1:8788")
    parser.add_argument("--token", default=os.environ.get("JARVIS_CORE_TOKEN", ""))
    parser.add_argument("--device-id", default="raj-laptop-node")
    args = parser.parse_args()

    if not args.token.strip():
        print(json.dumps({"ok": False, "error": "JARVIS_CORE_TOKEN_REQUIRED"}))
        return 2

    out = register_and_heartbeat_once(args.url, args.token.strip(), device_id=args.device_id)
    print(json.dumps({"ok": True, **out}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
