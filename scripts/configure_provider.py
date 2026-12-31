"""Secure interactive cloud provider configuration helper (zero secrets on argv/logs).

Safety guarantees:
- Uses hidden `getpass.getpass()` input (never echoes API keys or accepts keys on argv).
- Never copies historical `.env` files automatically.
- Writes ONLY explicit owner-entered values into a local user-specified env file
  (outside Git tracking by default: `~/.jarvis/providers.env`).
- Paid usage stays DISABLED by default.
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path

_SUPPORTED_PROVIDERS = {
    "groq": ("GROQ_API_KEY", "GROQ_MODEL"),
    "openrouter": ("OPENROUTER_API_KEY", "OPENROUTER_MODEL"),
    "gemini": ("GEMINI_API_KEY", "GEMINI_MODEL"),
}


def default_env_path() -> Path:
    return Path.home() / ".jarvis" / "providers.env"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Secure interactive JARVIS cloud provider configurator")
    parser.add_argument("--provider", choices=sorted(_SUPPORTED_PROVIDERS.keys()), required=True)
    parser.add_argument("--target-file", default=str(default_env_path()))
    parser.add_argument("--dry-run", action="store_true", help="Show what env vars would be written without writing.")
    args = parser.parse_args(argv)

    key_env, model_env = _SUPPORTED_PROVIDERS[args.provider]
    target = Path(args.target_file).expanduser().resolve()

    if args.dry_run:
        print(
            json.dumps(
                {
                    "ok": True,
                    "dry_run": True,
                    "provider": args.provider,
                    "env_vars": [key_env, model_env],
                    "target_file": str(target),
                    "paid_usage_enabled": False,
                },
                indent=2,
            )
        )
        return 0

    api_key = getpass.getpass(f"Enter {key_env} (hidden input): ").strip()
    if not api_key:
        print(json.dumps({"ok": False, "error": "EMPTY_KEY_ABORTED"}))
        return 2
    model_id = input(f"Enter verified free-tier {model_env} (leave blank to skip): ").strip()

    target.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, str] = {}
    if target.exists():
        for line in target.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                existing[k.strip()] = v.strip()
    existing[key_env] = api_key
    if model_id:
        existing[model_env] = model_id
    existing.setdefault("JARVIS_PAID_USAGE_ENABLED", "0")

    lines = [f"{k}={v}" for k, v in sorted(existing.items())]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "provider": args.provider,
                "saved_env_vars": [key_env] + ([model_env] if model_id else []),
                "target_file": str(target),
                "values_printed": False,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
