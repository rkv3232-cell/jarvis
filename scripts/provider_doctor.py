"""Sanitized Cloud Provider Readiness Doctor (NEVER prints keys or auth headers)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from providers.provider_registry import ProviderRegistry


def build_provider_doctor_report() -> dict:
    reg = ProviderRegistry()
    rows = []
    for item in reg.list_capabilities():
        pid = item["provider_id"]
        health = item["health"]
        rows.append(
            {
                "provider_name": pid,
                "configured": item["configured"],
                "client_available": True,
                "auth_test_status": "NOT_RUN_NO_PAID_AUTH" if item["configured"] else "MISSING_KEY",
                "model_discovery_status": "NOT_RUN",
                "configured_model": bool(item["model_configured"]),
                "capabilities": {
                    "streaming": item["streaming"],
                    "model_discovery": item["model_discovery"],
                    "vision": item["vision"],
                },
                "cooldown_active": health["cooldown_active"],
                "circuit_state": health["circuit"],
                "paid_usage_allowed": reg.paid_usage_enabled,
                "last_failure_category": health["last_error_code"],
            }
        )
    return {
        "no_local_models": True,
        "paid_usage_enabled": reg.paid_usage_enabled,
        "providers": rows,
        "note": "No live API requests sent unless explicitly authorized free-tier testing is enabled.",
    }


def main() -> int:
    print(json.dumps(build_provider_doctor_report(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
