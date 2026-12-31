"""Bounded conversation context & safe multi-turn task continuity resolver."""

from __future__ import annotations

from typing import Any, Optional

from memory.conversation_store import ConversationStore
from memory.session_store import SessionStore


class ContextManager:
    def __init__(
        self,
        *,
        conversations: ConversationStore,
        sessions: SessionStore,
    ) -> None:
        self.conversations = conversations
        self.sessions = sessions

    def get_previous_user_message(self, *, actor_ref: str, conversation_id: str) -> Optional[dict[str, Any]]:
        msgs = self.conversations.get_messages(actor_ref=actor_ref, conversation_id=conversation_id, limit=10)
        user_msgs = [m for m in msgs if m["role"] == "user"]
        if len(user_msgs) >= 2:
            return user_msgs[-2]
        if len(user_msgs) == 1:
            return user_msgs[0]
        return None

    def record_task_context(
        self,
        *,
        actor_ref: str,
        session_key: str,
        task_id: str,
        action: str,
        target_resource: str = "",
        device_id: Optional[str] = None,
        already_open: bool = False,
        state: str = "",
    ) -> dict[str, Any]:
        return self.sessions.update(
            actor_ref=actor_ref,
            session_key=session_key,
            last_task_id=task_id,
            last_action=action,
            last_target_resource=target_resource,
            last_device_id=device_id,
            last_app_already_open=already_open,
            last_task_state=state,
        )

    def get_task_context(self, *, actor_ref: str, session_key: str) -> dict[str, Any]:
        return self.sessions.get(actor_ref=actor_ref, session_key=session_key)
