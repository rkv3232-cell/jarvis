"""In-memory per-provider token & request usage tracker (no secrets)."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from providers.base import TokenUsage


@dataclass
class _Bucket:
    requests: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class UsageTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, _Bucket] = {}

    def record(self, provider_id: str, usage: TokenUsage) -> None:
        with self._lock:
            b = self._buckets.setdefault(provider_id, _Bucket())
            b.requests += 1
            b.prompt_tokens += max(0, int(usage.prompt_tokens))
            b.completion_tokens += max(0, int(usage.completion_tokens))
            b.total_tokens += max(0, int(usage.total_tokens))

    def snapshot(self) -> dict[str, dict[str, int]]:
        with self._lock:
            return {
                pid: {
                    "requests": b.requests,
                    "prompt_tokens": b.prompt_tokens,
                    "completion_tokens": b.completion_tokens,
                    "total_tokens": b.total_tokens,
                }
                for pid, b in self._buckets.items()
            }
