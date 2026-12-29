# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pure, hardware-inert review of the pinned Pico PMBus command schedule.

This calculates when firmware *requests* VOUT changes relative to its
scheduled PEX_RST release. It cannot infer when NVVDD actually moves, whether
the reset edge was on time, or whether a glitch succeeds.
"""

from __future__ import annotations

from typing import Any, Optional


SCHEMA = "170hx-xray-pico-timing-review-v1"
CONSOLE_REVISION = "5575e2d93bf345bb3051f6797f1a42cdd97b3e6c"
CIMP_POLICY_REVISION = "5ae5a44484dd4b721f9660a2c71a3113aabe2a2a"
VID_STEP_UV = 6250


class PicoTimingReviewError(ValueError):
    """The requested source parameters cannot be reviewed unambiguously."""


def _bounded(value: int, name: str, lower: int, upper: int) -> int:
    if type(value) is not int or not lower <= value <= upper:
        raise PicoTimingReviewError(
            "%s must be an integer in %d..%d" % (name, lower, upper)
        )
    return value


def _vid(millivolts: int) -> dict[str, Any]:
    code = (millivolts * 1000 + VID_STEP_UV // 2) // VID_STEP_UV
    nominal_uv = code * VID_STEP_UV
    return {
        "requested_mv": millivolts,
        "vid_code": code,
        "nominal_uv": nominal_uv,
        "nominal_mv": nominal_uv / 1000,
        "status": "nominal VID encoding, not measured NVVDD",
    }


def review_pico_timing(
    *,
    pulses: int,
    t_dip_us: int,
    delay_us: int,
    pw_us: int,
    v_dip_mv: int,
    gap_us: Optional[int] = None,
    v_restore_mv: Optional[int] = None,
) -> dict[str, Any]:
    """Reproduce the source's bounded nominal dip/restore command starts.

    The host policy accepts up to five pulses. The firmware's first dip write
    is scheduled for ``t_dip - delay`` and each restore write ``pw`` later;
    later pulses start ``pw + gap`` after the previous dip. These are command
    schedule times, never rail-edge measurements or an executable waveform.
    """
    pulses = _bounded(pulses, "pulses", 1, 5)
    t_dip_us = _bounded(t_dip_us, "t_dip_us", -1000, 1000)
    delay_us = _bounded(delay_us, "delay_us", 0, 400)
    pw_us = _bounded(pw_us, "pw_us", 36, 400)
    v_dip_mv = _bounded(v_dip_mv, "v_dip_mv", 280, 400)
    if gap_us is not None:
        gap_us = _bounded(gap_us, "gap_us", 36, 400)
    if pulses > 1 and gap_us is None:
        raise PicoTimingReviewError(
            "gap_us is required for pulses>1; no inter-pulse gap is inferred"
        )
    if v_restore_mv is not None:
        v_restore_mv = _bounded(v_restore_mv, "v_restore_mv", 550, 800)

    command_starts = []
    for pulse_index in range(pulses):
        pulse_offset = pulse_index * (pw_us + (gap_us or 0))
        low_us = t_dip_us - delay_us + pulse_offset
        restore_us = low_us + pw_us
        command_starts.append({
            "pulse_index": pulse_index + 1,
            "dip_vout_command_scheduled_us": low_us,
            "restore_vout_command_scheduled_us": restore_us,
            "command_start_separation_us": pw_us,
        })

    missing_profile = [
        "exact card and board identity", "firmware image digest",
        "VRM profile digest", "measured PEX_RST release edge",
        "measured NVVDD trace",
        "t_restore_us, t_revert_us, fast, hold_ms and revert Pico fields",
    ]
    if gap_us is None:
        missing_profile.append("gap_us for the complete Pico command")
    if v_restore_mv is None:
        missing_profile.append("v_restore_mv")
    return {
        "schema": SCHEMA,
        "source": {
            "firmware_schedule": (
                "https://github.com/portz3r0/pico-ga100vfi-console/blob/"
                + CONSOLE_REVISION + "/firmware/pwmvid.c"
            ),
            "host_bounds": (
                "https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/"
                + CIMP_POLICY_REVISION + "/tools/vfi_common.py"
            ),
            "confidence_scope": "exact pinned source command arithmetic only",
        },
        "reference_edge": "scheduled PEX_RST release at t=0 us",
        "schedule_scope": (
            "standard non-dither dip/restore command starts only; setup, stock "
            "restore, hand-back and firmware runtime collision checks are not replayed"
        ),
        "requested": {
            "pulses": pulses,
            "t_dip_us": t_dip_us,
            "delay_us": delay_us,
            "pw_us": pw_us,
            "gap_us": gap_us,
            "v_dip_mv": v_dip_mv,
            "v_restore_mv": v_restore_mv,
        },
        "nominal_vid": {
            "dip": _vid(v_dip_mv),
            "restore": _vid(v_restore_mv) if v_restore_mv is not None else None,
        },
        "vout_command_schedule": command_starts,
        "first_dip_command_precedes_scheduled_release": (
            command_starts[0]["dip_vout_command_scheduled_us"] < 0
        ),
        "measured_rail_edges": None,
        "measured_reset_release_us": None,
        "profile_complete": False,
        "missing_profile_evidence": missing_profile,
        "hardware_transport": False,
        "pulses_issued": 0,
        "eligible_to_burn": False,
        "warning": (
            "Scheduled PMBus command starts are not measured NVVDD edges. "
            "This offline review emits no live Pico or PMBus command."
        ),
    }
