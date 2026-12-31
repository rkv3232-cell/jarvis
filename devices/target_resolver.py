"""Strict device target resolver with zero silent cross-device fallback."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from core.contracts import TargetDevice
from devices.device_registry import DeviceRecord
from devices.heartbeat import ConnectionState


@dataclass(frozen=True)
class TargetResolution:
    resolved: bool
    device: Optional[DeviceRecord]
    state: str  # "READY" | "WAITING_FOR_DEVICE" | "BLOCKED" | "NEEDS_INPUT"
    error_code: Optional[str]
    message: str


def resolve_device_target(
    requested_target: TargetDevice,
    devices: list[DeviceRecord],
    *,
    required_action: Optional[str] = None,
    requires_interactive_desktop: bool = False,
    source_role: TargetDevice = TargetDevice.LAPTOP,
    now: Optional[datetime] = None,
) -> TargetResolution:
    """Resolve exact target device without silent cross-device fallback."""
    desired_class = source_role if requested_target == TargetDevice.AUTO else requested_target
    candidates = [d for d in devices if d.device_class == desired_class]

    if not candidates:
        return TargetResolution(
            resolved=False,
            device=None,
            state="BLOCKED",
            error_code="TARGET_NOT_REGISTERED",
            message=f"Target '{desired_class.value}' registered nahi hai. Silent fallback blocked.",
        )

    if len(candidates) > 1:
        return TargetResolution(
            resolved=False,
            device=None,
            state="NEEDS_INPUT",
            error_code="AMBIGUOUS_TARGET",
            message=f"Multiple '{desired_class.value}' devices mile; exact device chuno.",
        )

    dev = candidates[0]
    conn_state = dev.connection_state(now=now)
    if conn_state != ConnectionState.ONLINE:
        code = "TARGET_STALE" if conn_state == ConnectionState.STALE else "TARGET_OFFLINE"
        return TargetResolution(
            resolved=False,
            device=dev,
            state="WAITING_FOR_DEVICE",
            error_code=code,
            message=f"{dev.display_name} {conn_state.value} hai. Doosre device par silent run nahi hoga.",
        )

    if desired_class == TargetDevice.MOBILE and required_action:
        if required_action not in dev.supported_actions:
            return TargetResolution(
                resolved=False,
                device=dev,
                state="BLOCKED",
                error_code="MOBILE_CAPABILITY_UNAVAILABLE",
                message="Telegram chat connected hone se phone-OS control automatically available nahi hota.",
            )

    if required_action and dev.supported_actions and required_action not in dev.supported_actions:
        return TargetResolution(
            resolved=False,
            device=dev,
            state="BLOCKED",
            error_code="ACTION_NOT_SUPPORTED_ON_DEVICE",
            message=f"Action '{required_action}' device '{dev.display_name}' par supported nahi hai.",
        )

    if requires_interactive_desktop and not dev.interactive_desktop:
        return TargetResolution(
            resolved=False,
            device=dev,
            state="BLOCKED",
            error_code="NO_INTERACTIVE_DESKTOP",
            message=f"{dev.display_name} par interactive desktop session available nahi hai.",
        )

    return TargetResolution(
        resolved=True,
        device=dev,
        state="READY",
        error_code=None,
        message=f"Target resolved: {dev.display_name}",
    )
