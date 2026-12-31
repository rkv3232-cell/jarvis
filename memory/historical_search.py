"""Strictly read-only wrapper over scripts/memory_search.py for chatgpt_history.db."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from memory.memory_policy import bound_limit
from scripts.memory_search import search_history


def search_historical_readonly(
    query: str,
    *,
    db_path: Optional[Path] = None,
    limit: int = 3,
) -> dict[str, Any]:
    """Retrieve smallest relevant snippet from historical DB strictly read-only."""
    raw_path = str(db_path) if db_path else os.environ.get("CHATGPT_HISTORY_DB", "").strip()
    if not raw_path:
        return {
            "ok": False,
            "error": "HISTORICAL_DB_NOT_CONFIGURED",
            "provenance": "historical_chatgpt",
            "results": [],
        }
    res = search_history(Path(raw_path), query, limit=min(bound_limit(limit), 5))
    res["provenance"] = "historical_chatgpt"
    return res
