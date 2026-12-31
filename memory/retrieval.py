"""Unified bounded memory retrieval with explicit provenance labels."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from memory.app_memory import AppMemoryStore
from memory.conversation_store import ConversationStore
from memory.historical_search import search_historical_readonly
from memory.memory_policy import DEFAULT_MAX_CONTEXT_CHARS, bound_limit
from memory.preference_store import PreferenceStore
from memory.project_memory import ProjectMemoryStore


class UnifiedMemoryRetriever:
    """Retrieves actor-scoped facts/preferences/projects/conversations with provenance."""

    def __init__(
        self,
        *,
        app_memory: AppMemoryStore,
        preferences: PreferenceStore,
        projects: ProjectMemoryStore,
        conversations: ConversationStore,
        historical_db_path: Optional[Path] = None,
    ) -> None:
        self.app_memory = app_memory
        self.preferences = preferences
        self.projects = projects
        self.conversations = conversations
        self.historical_db_path = historical_db_path

    def retrieve(
        self,
        *,
        actor_ref: str,
        query: str,
        project_id: Optional[str] = None,
        limit: int = 5,
        include_historical: bool = False,
        max_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    ) -> dict[str, Any]:
        bounded = bound_limit(limit)
        items: list[dict[str, Any]] = []
        used_chars = 0

        def _add(item: dict[str, Any]) -> None:
            nonlocal used_chars
            text_len = len(str(item.get("content", "")))
            if used_chars + text_len > max_chars and items:
                return
            items.append(item)
            used_chars += text_len

        for pref in self.preferences.list_preferences(actor_ref=actor_ref)[:bounded]:
            _add(
                {
                    "provenance": "memory_preference",
                    "key": pref["pref_key"],
                    "content": f"{pref['pref_key']} = {pref['pref_value']}",
                    "updated_at": pref["updated_at"],
                }
            )

        if project_id:
            for fact in self.projects.list_facts(actor_ref=actor_ref, project_id=project_id, limit=bounded):
                _add(
                    {
                        "provenance": "memory_project",
                        "key": fact["fact_key"],
                        "content": fact["fact_value"],
                        "updated_at": fact["updated_at"],
                    }
                )

        if query.strip():
            for hit in self.app_memory.search(query, scope=actor_ref, limit=bounded):
                _add(
                    {
                        "provenance": "memory_fact",
                        "key": hit["key"],
                        "content": hit["content"],
                        "updated_at": hit["created_at"],
                    }
                )

            if include_historical:
                hist = search_historical_readonly(query, db_path=self.historical_db_path, limit=min(bounded, 3))
                if hist.get("ok"):
                    for h in hist.get("results", []):
                        _add(
                            {
                                "provenance": "historical_chatgpt",
                                "key": h.get("title", ""),
                                "content": h.get("snippet", ""),
                                "updated_at": h.get("created_date", ""),
                            }
                        )

        return {
            "count": len(items),
            "chars_used": used_chars,
            "items": items,
        }
