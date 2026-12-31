"""Read-only SQLite FTS5 search helper for chatgpt_history.db.

Safety guarantees:
- Explicit DB path required (--db or CHATGPT_HISTORY_DB env var).
- Strictly read-only SQLite URI (`?mode=ro`) — never creates, migrates, or writes.
- Parameterized queries only (SQL-injection safe).
- Bounded result count (1..25).
- Automatic secret/PII redaction on every returned snippet.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.policy_engine import redact_secrets

DEFAULT_LIMIT = 5
MAX_LIMIT = 25
MAX_SNIPPET_CHARS = 280


def _readonly_uri(db_path: Path) -> str:
    resolved = db_path.expanduser().resolve()
    return f"file:{quote(resolved.as_posix())}?mode=ro"


def open_readonly_connection(db_path: Path) -> sqlite3.Connection:
    """Open an existing SQLite DB in strict read-only mode (never creates files)."""
    if not db_path.exists() or not db_path.is_file():
        raise FileNotFoundError(f"Database file not found: {db_path}")
    con = sqlite3.connect(_readonly_uri(db_path), uri=True, timeout=5.0)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only = ON;")
    return con


def _safe_fts_query(raw_query: str) -> str:
    """Quote user tokens safely so FTS5 operators/injection cannot break queries."""
    tokens = [tok.replace('"', ' ').strip() for tok in raw_query.split()]
    cleaned = [tok for tok in tokens if tok]
    if not cleaned:
        return ""
    return " AND ".join(f'"{tok}"' for tok in cleaned[:10])


def search_history(
    db_path: Path,
    query: str,
    *,
    limit: int = DEFAULT_LIMIT,
) -> dict[str, Any]:
    """Search `messages_fts` strictly read-only with secret redaction."""
    if not query or not query.strip():
        return {"ok": False, "error": "EMPTY_QUERY", "results": []}

    bounded_limit = max(1, min(int(limit), MAX_LIMIT))
    fts_expr = _safe_fts_query(query)
    if not fts_expr:
        return {"ok": False, "error": "EMPTY_QUERY", "results": []}

    try:
        con = open_readonly_connection(db_path)
    except FileNotFoundError:
        return {"ok": False, "error": "DB_NOT_FOUND", "results": []}

    try:
        rows = con.execute(
            """
            SELECT conv_id, title, role, created_date, topics,
                   substr(content, 1, ?) AS snippet
            FROM messages_fts
            WHERE messages_fts MATCH ?
            LIMIT ?
            """,
            (MAX_SNIPPET_CHARS, fts_expr, bounded_limit),
        ).fetchall()
    except sqlite3.Error as exc:
        return {"ok": False, "error": f"SQLITE_ERROR: {type(exc).__name__}", "results": []}
    finally:
        con.close()

    results = []
    for row in rows:
        results.append(
            {
                "conv_id": redact_secrets(str(row["conv_id"] or "")),
                "title": redact_secrets(str(row["title"] or "")),
                "role": str(row["role"] or ""),
                "created_date": str(row["created_date"] or ""),
                "topics": redact_secrets(str(row["topics"] or "")),
                "snippet": redact_secrets(str(row["snippet"] or "")),
            }
        )
    return {
        "ok": True,
        "count": len(results),
        "limit": bounded_limit,
        "read_only": True,
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only FTS5 search for chatgpt_history.db")
    parser.add_argument("query", help="Search keywords")
    parser.add_argument(
        "--db",
        default=os.environ.get("CHATGPT_HISTORY_DB", ""),
        help="Explicit path to chatgpt_history.db (defaults to CHATGPT_HISTORY_DB env var)",
    )
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="Max results (1..25)")
    args = parser.parse_args(argv)

    if not args.db or not args.db.strip():
        print(json.dumps({"ok": False, "error": "DB_NOT_CONFIGURED", "results": []}, indent=2))
        return 2

    payload = search_history(Path(args.db), args.query, limit=args.limit)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
