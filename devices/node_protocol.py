"""Typed node protocol messages and strict response validation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from core.contracts import TargetDevice


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DeviceTelemetry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cpu_percent: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    ram_percent: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    ram_used_gb: Optional[float] = Field(default=None, ge=0.0)
    ram_total_gb: Optional[float] = Field(default=None, ge=0.0)
    disk_free_gb: Optional[float] = Field(default=None, ge=0.0)
    battery_percent: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    power_plugged: Optional[bool] = None
    captured_at: datetime = Field(default_factory=_utc_now)


class DeviceRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(..., min_length=1, max_length=64)
    device_class: TargetDevice
    display_name: str = Field(..., min_length=1, max_length=80)
    session_id: str = Field(..., min_length=1, max_length=128)
    capabilities: list[str] = Field(default_factory=list)
    supported_actions: list[str] = Field(default_factory=list)
    interactive_desktop: bool = False
    node_version: str = Field(default="0.2.0", min_length=1, max_length=32)


class HeartbeatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(..., min_length=1, max_length=64)
    session_id: str = Field(..., min_length=1, max_length=128)
    interactive_desktop: bool = False
    telemetry: Optional[DeviceTelemetry] = None
    sent_at: datetime = Field(default_factory=_utc_now)


class TaskResponseEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(..., min_length=1)
    device_id: str = Field(..., min_length=1)
    session_id: str = Field(..., min_length=1)
    ok: bool
    result: dict[str, Any] = Field(default_factory=dict)
    error_code: Optional[str] = None
    received_at: datetime = Field(default_factory=_utc_now)


def validate_task_response(
    envelope: TaskResponseEnvelope,
    *,
    expected_task_id: str,
    expected_device_id: str,
    expected_session_id: str,
    max_age_sec: float = 120.0,
    now: Optional[datetime] = None,
) -> tuple[bool, str]:
    """Verify a tool response matches the exact outstanding task, device, session, and freshness."""
    current = now or datetime.now(timezone.utc)
    if envelope.task_id != expected_task_id:
        return False, "TASK_ID_MISMATCH"
    if envelope.device_id != expected_device_id:
        return False, "DEVICE_ID_MISMATCH"
    if envelope.session_id != expected_session_id:
        return False, "SESSION_ID_MISMATCH"
    ts = envelope.received_at if envelope.received_at.tzinfo else envelope.received_at.replace(tzinfo=timezone.utc)
    if (current - ts).total_seconds() > max_age_sec:
        return False, "STALE_RESPONSE"
    return True, "OK"
