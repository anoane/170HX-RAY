# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only interpretation of the GA100 broadcast HBM CFG1 observation.

This is a runtime geometry witness.  The same CMP board is observed with a
stock 0x44 strap and a software-unlocked 0x77 strap, so this value must never
be substituted for evidence of the physical HBM package density.
"""

from __future__ import annotations

from typing import Any

CFG1_BAR0_OFFSET = 0x009A0204
_GIB_PER_STACK_BY_STRAP = {0x44: 2, 0x54: 2, 0x66: 8, 0x70: 8, 0x77: 16}
_KNOWN_FEATURE_BYTES = {0x00, 0x90}


def review_cfg1(raw: int | None, *, enabled_fbps: int | None = None,
                topology_capacity_gib: float | None = None) -> dict[str, Any]:
    """Decode an observed register without promoting it to physical density.

    The per-stack values are the console v2 interpretation.  Multiplication
    by a separately observed enabled-FBP count is a runtime-configured size,
    not a verified addressable-memory result or an unlock ceiling.
    """
    if raw is not None and (isinstance(raw, bool) or not isinstance(raw, int)
                            or not 0 <= raw <= 0xFFFFFFFF):
        raise ValueError("CFG1 must be an unsigned 32-bit integer or None")
    if enabled_fbps is not None and (isinstance(enabled_fbps, bool)
                                     or not isinstance(enabled_fbps, int)
                                     or not 0 <= enabled_fbps <= 12):
        raise ValueError("enabled_fbps must be in 0..12 or None")
    strap = None if raw is None else (raw >> 16) & 0xFF
    feature = None if raw is None else (raw >> 8) & 0xFF
    known = bool(raw is not None and raw != 0
                 and (raw & 0xFFFF0000) != 0xBADF0000
                 and strap in _GIB_PER_STACK_BY_STRAP
                 and feature in _KNOWN_FEATURE_BYTES)
    per_stack = _GIB_PER_STACK_BY_STRAP[strap] if known and strap is not None else None
    per_fbp = per_stack / 2 if per_stack is not None else None
    configured = per_fbp * enabled_fbps if per_fbp is not None and enabled_fbps is not None else None
    if isinstance(configured, float) and configured.is_integer():
        configured = int(configured)
    return {
        "schema": "170hx-xray-hbm-cfg1-review-v1",
        "bar0_offset": "0x009a0204",
        "raw": None if raw is None else f"0x{raw:08x}",
        "strap_byte": None if strap is None else f"0x{strap:02x}",
        "feature_byte": None if feature is None else f"0x{feature:02x}",
        "status": "source-table-match" if known else "unknown-or-unavailable",
        "configured_gib_per_stack": per_stack,
        "configured_gib_per_fbp": per_fbp,
        "observed_enabled_fbps": enabled_fbps,
        "runtime_configured_capacity_gib": configured,
        "topology_capacity_gib": topology_capacity_gib,
        "matches_topology_capacity": (
            None if configured is None or topology_capacity_gib is None
            else configured == topology_capacity_gib
        ),
        "physical_package_density_proven": False,
        "addressability_proven": False,
        "source": "portz3r0/pico-ga100vfi-console@160ae9a:host/ga100vfi/console/service.py:1013-1049",
        "reason": (
            "The CFG1 byte is a mutable runtime geometry setting: retained CMP "
            "observations include 0x02449000 stock and 0x02779000 after software "
            "unlock on the same board. A matching configured size is only a "
            "cross-check; physical density and addressability need separate evidence."
        ),
    }
