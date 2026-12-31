"""Secure device enrollment token verification (standard hmac.compare_digest, zero custom crypto)."""

from __future__ import annotations

import hmac
from datetime import datetime, timezone
from typing import Optional


def verify_node_token(provided: str, expected: str) -> bool:
    p = (provided or "").strip()
    e = (expected or "").strip()
    if not p or not e:
        return False
    return hmac.compare_digest(p, e)


def is_enrollment_expired(expires_at: Optional[datetime], *, now: Optional[datetime] = None) -> bool:
    if expires_at is None:
        return False
    current = now or datetime.now(timezone.utc)
    exp = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
    return current >= exp
