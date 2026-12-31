"""Local authenticated CLI chat client for JARVIS Core (no credentials on argv)."""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from urllib.parse import urlparse

import httpx


def _validate_core_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only valid http:// or https:// JARVIS Core URLs are allowed.")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in URL are not allowed.")
    return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive CLI client for JARVIS Core v0.5.0")
    parser.add_argument("--url", default="http://127.0.0.1:8788")
    parser.add_argument("--target", default="AUTO", choices=["AUTO", "LAPTOP", "PC", "MOBILE"])
    args = parser.parse_args()

    try:
        base_url = _validate_core_url(args.url)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    token = os.environ.get("JARVIS_CORE_TOKEN", "").strip()
    if not token:
        token = getpass.getpass("Enter JARVIS_CORE_TOKEN (hidden): ").strip()
    if not token:
        print("Token required (fail-closed).", file=sys.stderr)
        return 2

    headers = {"Authorization": f"Bearer {token}"}
    conversation_id = None
    print("J.A.R.V.I.S. CLI connected. Type 'exit' to quit.")
    with httpx.Client(base_url=base_url, timeout=20.0) as client:
        while True:
            try:
                user_text = input("\nSir> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nBye, Sir.")
                break
            if not user_text:
                continue
            if user_text.lower() in {"exit", "quit"}:
                print("Standing by, Sir.")
                break
            try:
                resp = client.post(
                    "/api/chat",
                    json={"text": user_text, "conversation_id": conversation_id, "target": args.target},
                    headers=headers,
                )
                if resp.status_code != 200:
                    print(f"JARVIS [HTTP {resp.status_code}]> Request rejected.")
                    continue
                body = resp.json()
                conversation_id = body.get("conversation_id", conversation_id)
                print(f"JARVIS [{body.get('provenance', 'core')}]> {body.get('reply', '')}")
            except httpx.RequestError as exc:
                print(f"JARVIS> Connection error: {type(exc).__name__}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
