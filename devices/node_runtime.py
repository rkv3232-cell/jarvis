"""Executable CLI entrypoint for a persistent Laptop or PC JARVIS device node."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import signal
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from devices.node_connection import DeviceNodeClient


async def _amain() -> int:
    parser = argparse.ArgumentParser(description="Run JARVIS authenticated outbound device node.")
    parser.add_argument("--ws-url", default="ws://127.0.0.1:8788/ws/node")
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--device-class", choices=["LAPTOP", "PC"], default="LAPTOP")
    parser.add_argument("--display-name", default="")
    parser.add_argument("--qa-dir", default="")
    parser.add_argument("--heartbeat-sec", type=float, default=15.0)
    args = parser.parse_args()

    token = os.environ.get("JARVIS_CORE_TOKEN", "").strip()
    if not token:
        token = getpass.getpass("Enter JARVIS_CORE_TOKEN (hidden): ").strip()
    if not token:
        print("JARVIS_CORE_TOKEN required.", file=sys.stderr)
        return 2

    qa_dir = Path(args.qa_dir) if args.qa_dir else (REPO_ROOT / "data" / f"node_{args.device_id}")
    client = DeviceNodeClient(
        server_ws_url=args.ws_url,
        auth_token=token,
        device_id=args.device_id,
        device_class=args.device_class,
        display_name=args.display_name or args.device_id,
        qa_dir=qa_dir,
        heartbeat_interval_sec=args.heartbeat_sec,
    )
    stop_ev = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_ev.set)
        except NotImplementedError:
            pass
    await client.run(stop_ev)
    return 0


def main() -> int:
    return asyncio.run(_amain())


if __name__ == "__main__":
    raise SystemExit(main())
