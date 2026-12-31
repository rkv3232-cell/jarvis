"""Structured read-only health check for the JARVIS foundation repository.

Validates:
- Routing configuration (and no-local-models rule)
- Skill metadata discovery (`executable=False` honestly reported)
- Planned adapter statuses
- Optional memory DB existence check (does NOT read private rows or create DB)
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from adapters.base import get_planned_adapter_registry
from core.model_router import ModelRouter, load_routing_config
from core.skill_loader import discover_skills


def run_health_check(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Return structured JSON-serializable health report."""
    errors: list[str] = []
    routing_path = repo_root / "config" / "model_routing.yaml"
    providers_summary: dict[str, Any] = {}
    no_local_models = False

    try:
        cfg = load_routing_config(routing_path)
        no_local_models = cfg.no_local_models
        router = ModelRouter(cfg)
        providers_summary = router.summarize_health()
    except Exception as exc:
        errors.append(f"model_routing_invalid: {exc}")

    skills = discover_skills(repo_root / "skills")
    invalid_skills = [s.skill_dir for s in skills if not s.valid]
    if invalid_skills:
        errors.append(f"invalid_skills: {', '.join(invalid_skills)}")

    required_docs = [
        "config/SOUL.md",
        "config/safety_policy.md",
        "config/model_routing.yaml",
        ".env.example",
    ]
    missing_files = [rel for rel in required_docs if not (repo_root / rel).exists()]
    if missing_files:
        errors.append(f"missing_files: {', '.join(missing_files)}")

    db_env = os.environ.get("CHATGPT_HISTORY_DB", "").strip()
    db_status = {
        "env_var": "CHATGPT_HISTORY_DB",
        "configured": bool(db_env),
        "exists": bool(db_env) and Path(db_env).is_file(),
        "mode": "read_only_check_only",
    }

    adapters = [
        {
            "adapter_id": a.adapter_id,
            "display_name": a.display_name,
            "status": a.status.value,
        }
        for a in get_planned_adapter_registry()
    ]

    return {
        "ok": len(errors) == 0,
        "repo_root_name": repo_root.name,
        "no_local_models": no_local_models,
        "skills": {
            "total": len(skills),
            "valid": sum(1 for s in skills if s.valid),
            "invalid": invalid_skills,
            "executable_runtime_bound": sum(1 for s in skills if s.executable),
        },
        "providers": providers_summary,
        "adapters": adapters,
        "memory_db": db_status,
        "errors": errors,
    }


def main() -> int:
    report = run_health_check()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
