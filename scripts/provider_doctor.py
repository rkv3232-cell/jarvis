"""Sanitized Cloud Provider Readiness Doctor (NEVER prints keys or auth headers)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from providers.base import ProviderError
from providers.provider_registry import ProviderRegistry


def build_provider_doctor_report(*, probe_discovery: bool = False) -> dict:
    reg = ProviderRegistry()
    rows = []

    async def _probe_all() -> dict[str, dict]:
        out: dict[str, dict] = {}
        try:
            for pid, prov in reg._providers.items():
                if not prov.is_configured():
                    out[pid] = {"auth_test_status": "MISSING_KEY", "discovery": "NOT_RUN", "error_code": None, "sample_models": []}
                    continue
                try:
                    models = await prov.discover_models(timeout_sec=8.0)
                    out[pid] = {
                        "auth_test_status": "OK",
                        "discovery": f"OK ({len(models)} models)",
                        "error_code": None,
                        "sample_models": models[:6],
                    }
                except ProviderError as exc:
                    out[pid] = {
                        "auth_test_status": exc.code.value,
                        "discovery": f"FAILED ({exc.code.value})",
                        "error_code": exc.code.value,
                        "sample_models": [],
                    }
        finally:
            await reg.aclose()
        return out

    probes = asyncio.run(_probe_all()) if probe_discovery else {}

    for item in reg.list_capabilities():
        pid = item["provider_id"]
        health = item["health"]
        pinfo = probes.get(pid)
        rows.append(
            {
                "provider_name": pid,
                "configured": item["configured"],
                "client_available": True,
                "auth_test_status": pinfo["auth_test_status"] if pinfo else ("NOT_RUN_NO_PAID_AUTH" if item["configured"] else "MISSING_KEY"),
                "model_discovery_status": pinfo["discovery"] if pinfo else "NOT_RUN",
                "sample_models": pinfo["sample_models"] if pinfo else [],
                "configured_model": bool(item["model_configured"]),
                "capabilities": {
                    "streaming": item["streaming"],
                    "model_discovery": item["model_discovery"],
                    "vision": item["vision"],
                },
                "cooldown_active": health["cooldown_active"],
                "circuit_state": health["circuit"],
                "paid_usage_allowed": reg.paid_usage_enabled,
                "last_failure_category": (pinfo["error_code"] if pinfo else None) or health["last_error_code"],
            }
        )
    return {
        "no_local_models": True,
        "paid_usage_enabled": reg.paid_usage_enabled,
        "probe_discovery": probe_discovery,
        "providers": rows,
        "note": "Read-only model discovery only when --probe is passed; zero paid generation calls.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sanitized JARVIS cloud provider readiness check")
    parser.add_argument("--probe", action="store_true", help="Run read-only /models discovery probe (zero generation calls).")
    args = parser.parse_args(argv)
    print(json.dumps(build_provider_doctor_report(probe_discovery=args.probe), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
