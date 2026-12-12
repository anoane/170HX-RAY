# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
# ruff: noqa: UP045  # Python 3.9 cannot parse PEP 604 union syntax.
"""Offline review of GA100 rate-select and per-GPC RECONFIG FF fields.

Inputs are already decoded 16-bit FF blocks, keyed by ``(chain, block)``.
Optional live readings are observations, not trusted substitutes for missing
blocks. This module has no hardware access and produces no physical row words,
write targets, or execution eligibility.

The coordinates follow current public ffcalc and CiMP sources. Four RECONFIG
GPC coordinates have direct specimen comparisons; the other four follow the
same byte stride but remain inferred. An exact coordinate or matching readout
does not establish that clearing a bit is safe or functionally beneficial.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Optional

BlockMap = Mapping[tuple[int, int], int]
RATE_READOUT_NAMES = (
    "ss_ffma",
    "ss_fmla16",
    "ss_fmla32",
    "ss_imla0",
    "ss_imla1",
    "ss_imla2",
    "ss_imla3",
    "ss_imla4",
)
RECONFIG_SPECIMEN_SUPPORTED = frozenset((3, 4, 5, 7))


def _uint(value: Any, bits: int, name: str) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not 0 <= value < (1 << bits)
    ):
        raise ValueError(f"{name} must be an unsigned {bits}-bit integer")
    return value


def _block(blocks: BlockMap, chain: int, block: int) -> Optional[int]:
    key = (chain, block)
    if key not in blocks:
        return None
    return _uint(blocks[key], 16, f"FF block {chain}:{block}")


def _live_byte(readings: Mapping[str, Any], key: str, gpc: int) -> Optional[int]:
    if key not in readings or readings[key] is None:
        return None
    return _uint(readings[key], 8, f"GPC{gpc} {key}")


def review_rate_select(
    blocks: BlockMap,
    live_readouts: Optional[Mapping[str, int]] = None,
    dp_readout: Optional[int] = None,
) -> dict[str, Any]:
    """Decode the eight packed selectors without assigning their bit order to names.

    Public specimens with all eight selectors equal to five cannot prove which
    three-bit slot belongs to which named operation. The optional named live
    readings are compared only when both sides are complete and uniform.
    ``ss_dp`` is reported separately because it is not in this FF window.
    """
    o78 = _block(blocks, 2, 78)
    o79 = _block(blocks, 2, 79)
    missing = [f"C2/O{b}" for b, v in ((78, o78), (79, o79)) if v is None]
    out: dict[str, Any] = {
        "feature": "rate_selectors",
        "status": "incomplete" if missing else "decoded",
        "missing": missing,
        "ff_slots_0_to_7": None,
        "slot_to_operation_mapping": "unconfirmed",
        "o79_unassigned_upper_byte": None if o79 is None else (o79 >> 8),
        "dp_readout": None if dp_readout is None else _uint(dp_readout, 1, "ss_dp"),
        "live_readouts": {},
        "uniform_live_agreement": None,
        "physical_writes": [],
        "execution_eligible": False,
    }
    slot_values = None
    if o78 is not None and o79 is not None:
        packed = o78 | ((o79 & 0xFF) << 16)
        slot_values = [(packed >> (3 * i)) & 7 for i in range(8)]
        out["ff_packed_24"] = packed
        out["ff_slots_0_to_7"] = slot_values

    if live_readouts is not None:
        if not isinstance(live_readouts, Mapping):
            raise TypeError("live_readouts must be a mapping")
        unknown = set(live_readouts) - set(RATE_READOUT_NAMES)
        if unknown:
            raise ValueError(
                "unknown rate readout(s): {}".format(", ".join(sorted(unknown)))
            )
        out["live_readouts"] = {
            name: _uint(live_readouts[name], 3, name)
            for name in RATE_READOUT_NAMES
            if name in live_readouts
        }
        if len(out["live_readouts"]) == len(RATE_READOUT_NAMES) and not missing:
            live = list(out["live_readouts"].values())
            if slot_values is not None and len(set(slot_values)) == len(set(live)) == 1:
                out["uniform_live_agreement"] = slot_values[0] == live[0]
    return out


def review_reconfig(
    blocks: BlockMap,
    per_gpc: Optional[Mapping[int, Mapping[str, Any]]] = None,
) -> dict[str, Any]:
    """Review C1 bits 392..455 and optional per-GPC register observations.

    Each reading may contain ``reconfig``, ``tpc_status``, ``tpc_disable``,
    ``tpc_defective``, ``override``, ``latch``, and ``gpc_disabled``. Missing
    values stay unknown. A status witness is reported only when the GPC is
    known enabled, all necessary words are present, and no defective TPC is
    counted as a possible gain. CTRL_OPT remains unmeasured here.
    """
    if per_gpc is None:
        per_gpc = {}
    if not isinstance(per_gpc, Mapping):
        raise TypeError("per_gpc must be a mapping")
    if set(per_gpc) - set(range(8)):
        raise ValueError("per_gpc contains a GPC outside 0..7")
    entries = []
    for gpc in range(8):
        bit = 392 + 8 * gpc
        block, shift = divmod(bit, 16)
        word = _block(blocks, 1, block)
        ff_byte = None if word is None else (word >> shift) & 0xFF
        readings = per_gpc.get(gpc, {})
        if not isinstance(readings, Mapping):
            raise TypeError(f"GPC{gpc} readings must be a mapping")
        accepted = {
            "reconfig",
            "tpc_status",
            "tpc_disable",
            "tpc_defective",
            "override",
            "latch",
            "gpc_disabled",
        }
        if set(readings) - accepted:
            raise ValueError(f"GPC{gpc} has unknown reading(s)")
        live = _live_byte(readings, "reconfig", gpc)
        status = _live_byte(readings, "tpc_status", gpc)
        disable = _live_byte(readings, "tpc_disable", gpc)
        defective = _live_byte(readings, "tpc_defective", gpc)
        override = _live_byte(readings, "override", gpc)
        latch = _live_byte(readings, "latch", gpc)
        gpc_disabled = readings.get("gpc_disabled")
        if gpc_disabled is not None and not isinstance(gpc_disabled, bool):
            raise ValueError(f"GPC{gpc} gpc_disabled must be boolean")

        both = None if ff_byte is None or live is None else ff_byte & live
        excess = (
            None
            if status is None or disable is None or defective is None
            else status & ~(disable | defective) & 0xFF
        )
        defect_backed = None if both is None or defective is None else both & defective
        potentially_effective = (
            None
            if both is None or defective is None or override is None
            else both & ~defective & ~override & 0xFF
        )
        status_witness = (
            None
            if potentially_effective is None
            or excess is None
            or gpc_disabled is not False
            else potentially_effective & excess
        )
        ff_only = None if ff_byte is None or live is None else ff_byte & ~live & 0xFF
        live_only = None if ff_byte is None or live is None else live & ~ff_byte & 0xFF
        entries.append(
            {
                "gpc": gpc,
                "chain": 1,
                "block": block,
                "byte_shift": shift,
                "coordinate_evidence": (
                    "specimen_supported"
                    if gpc in RECONFIG_SPECIMEN_SUPPORTED
                    else "stride_inferred"
                ),
                "ff_byte": ff_byte,
                "live_reconfig": live,
                "ff_live_equal": None if both is None else ff_byte == live,
                "ff_only": ff_only,
                "live_only": live_only,
                "tpc_defective": defective,
                "defect_backed": defect_backed,
                "override": override,
                "latch": latch,
                "status_excess_over_disable_defect": excess,
                "potentially_effective_ff": potentially_effective,
                "status_witness": status_witness,
                "status_witness_scope": "this_boot_only",
                "missing_ff_block": word is None,
            }
        )
    block24 = _block(blocks, 1, 24)
    block28 = _block(blocks, 1, 28)
    return {
        "feature": "reconfig",
        "status": "review_only",
        "gpcs": entries,
        "unassigned_block24_low": None if block24 is None else block24 & 0xFF,
        "unassigned_block28_high": None if block28 is None else block28 >> 8,
        "physical_writes": [],
        "execution_eligible": False,
    }


__all__ = ["RATE_READOUT_NAMES", "review_rate_select", "review_reconfig"]
