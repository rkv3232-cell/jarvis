"""Circular-delegation and bounded call-depth guard for external agent connectors.

Prevents loops such as JARVIS -> Hermes -> OpenClaw -> JARVIS.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class DelegationBlockedError(RuntimeError):
    """Raised when delegation exceeds depth limit or forms a cycle."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class DelegationContext:
    request_id: str
    chain: list[str] = field(default_factory=lambda: ["jarvis-core"])
    max_depth: int = 3

    def descend(self, target_agent: str) -> "DelegationContext":
        agent = target_agent.strip().lower()
        if not agent:
            raise DelegationBlockedError("EMPTY_TARGET_AGENT", "Target agent name cannot be empty.")
        if agent in self.chain:
            raise DelegationBlockedError(
                "DELEGATION_CYCLE_BLOCKED",
                f"Circular delegation blocked: {' -> '.join(self.chain)} -> {agent}",
            )
        if len(self.chain) >= self.max_depth:
            raise DelegationBlockedError(
                "DELEGATION_DEPTH_EXCEEDED",
                f"Delegation depth limit ({self.max_depth}) exceeded for '{agent}'.",
            )
        return DelegationContext(
            request_id=self.request_id,
            chain=[*self.chain, agent],
            max_depth=self.max_depth,
        )
