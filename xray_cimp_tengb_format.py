# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline CiMP/cmpctl 10 GB intake and FF/column plan compatibility.

The producer grammar is pinned to CiMP 00ae1632 (2026-12-26). Coordinates
are producer declarations, not newly qualified silicon descriptors. This
module opens no device, imports no upstream module and grants no execution
authority. Complete row replay and producer feature claims are distinct.
"""

from __future__ import annotations

from collections.abc import Mapping
import re
import hashlib
from typing import Any

from xray_format_ir import (
    DumpIR,
    FormatIRError,
    MAIN_ROWS,
    PlanColumn,
    PlanIR,
    PlanRecord,
    _document_and_bytes,
    _finish_plan,
    _levels,
    _normalize_plan_record,
    _u32,
    replay_ff,
)

CIMP_REVISION = "00ae163296bfd2f23e58e493fc73ee523fb99a0b"
_COMBINED = frozenset(
    (
        "cimp-10g-combined-plan-v3",
        "cimp-10g-combined-plan-v2",
        "cmpctl-combined-plan-v2",
    )
)
_FF_SCHEMA = "cmpctl-ff-plan-v2"
_COLUMN_SCHEMA = "cimp-10g-column-plan-v3"
_BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\Z")
# CiMP ten_gb/constants.py field declarations (chain, absolute bit, width).
_FIELDS = {
    "fbio_disable": (1, 83, 24),
    "fbpa_disable": (1, 107, 24),
    "gpc_disable": (1, 131, 8),
    "nvdec_disable": (1, 139, 5),
    "nvjpg_ofa_bit146": (1, 146, 1),
    "pes_disable": (1, 251, 24),
    "fbp_disable": (1, 307, 12),
    "rop_l2_disable": (1, 319, 24),
    "nvlink_disable": (1, 368, 3),
    "nvjpg_ofa_bit371": (1, 371, 1),
    "sys_pipe_disable": (1, 372, 8),
    "devida": (2, 593, 16),
    "devidb": (2, 609, 16),
    "disable_gen2_speed": (2, 625, 1),
    "disable_gen3_speed": (2, 633, 1),
    "pcie_magic_gen4_b19": (2, 749, 1),
    "pcie_magic_gen4_b22": (2, 752, 1),
    "pcie_magic_gen4_dis": (2, 755, 1),
    "pcie_magic_gen4_b26": (2, 756, 1),
    "pcie_magic_gen4_b28": (2, 758, 1),
    "pcie_boot_gen23_dis": (2, 790, 1),
    "pcie_boot_gen3_dis": (2, 791, 1),
    "sm_speed": (2, 1248, 24),
}
for _gpc in range(8):
    _FIELDS[f"tpc_gpc{_gpc}_disable"] = (1, 187 + 8 * _gpc, 8)
    _FIELDS[f"tpc_gpc{_gpc}_reconfig"] = (1, 392 + 8 * _gpc, 8)
_COLUMNS = {
    "ecc": ((6, 7), 28, "OPT_ECC_EN"),
    "row_remap": ((48, 49), 5, "OPT_ROW_REMAPPER_EN"),
    "fp64": ((6, 7), 27, "OPT_SM_SPEED_SELECT_DP_CONTROL"),
}


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
        raise FormatIRError(f"{label} must be a string-keyed object")
    return value


def _array(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise FormatIRError(f"{label} must be an array")
    return value


def _rows(value: Any, count: int, label: str) -> dict[int, int]:
    entries = _array(value, label)
    if len(entries) != count:
        raise FormatIRError(f"{label} requires exactly {count} words")
    return {i: _u32(word, f"{label}[{i}]") for i, word in enumerate(entries)}


def _iff_lo(document: Mapping[str, Any]) -> int:
    lo = _u32(document.get("iff_lo"), "iff_lo")
    if not 223 <= lo <= 512:
        raise FormatIRError("iff_lo is outside the producer MAIN allocation interval")
    if "iff_record" in document:
        word = _u32(document["iff_record"], "iff_record")
        if word & 0xFFFF != lo or not lo <= (word >> 16) < 512:
            raise FormatIRError("iff_record disagrees with iff_lo or has invalid end")
    return lo


def parse_cimp_10g_intake(value: Any) -> DumpIR:
    """Preserve complete MAIN/RIR and register claims without sensing hardware."""
    document, raw = _document_and_bytes(value)
    if document.get("schema") != "cmpctl-intake-v2":
        raise FormatIRError("unsupported CiMP 10 GB intake schema")
    rows = _rows(document.get("rows_512"), MAIN_ROWS, "rows_512")
    rir = _rows(document.get("rir_rows_8"), 8, "rir_rows_8")
    lo = _iff_lo(document)
    regs = _mapping(document.get("opt_regs", {}), "opt_regs")
    parsed_regs = {key: _u32(word, f"opt_regs.{key}") for key, word in regs.items()}
    for key in ("ecid", "ecid_hex24"):
        if not isinstance(document.get(key), str) or not document[key]:
            raise FormatIRError(f"intake {key} is missing")
    if not isinstance(document.get("bdf"), str) or not _BDF.fullmatch(document["bdf"]):
        raise FormatIRError("intake bdf must be canonical domain:bus:slot.function")
    if _u32(document.get("sku_id"), "sku_id") not in (0x2082, 0x20F1):
        raise FormatIRError("10 GB intake sku_id must be 0x2082 or 0x20f1")
    return DumpIR(
        producer="darkmaniac7-cimp-ten-gb",
        variant="cmpctl-intake-v2",
        rows=rows,
        unknown_rows=(),
        original=document,
        roundtrip_levels=_levels(raw, "B2"),
        projection_losses=(
            "intake identity, cold-boot status, topology and register semantics are unverified producer claims",
        ),
        metadata={
            "rir_rows": rir,
            "iff_lo": lo,
            "live_iff_record_present": "iff_record" in document,
            "opt_regs": parsed_regs,
            "producer_revision": CIMP_REVISION,
            "hardware_access": False,
            "identity_authenticated": False,
        },
        source_bytes=raw,
    )


def _baseline_rows(baseline: DumpIR) -> dict[int, int]:
    if not isinstance(baseline, DumpIR) or not baseline.complete_main:
        raise FormatIRError("CiMP 10 GB plan requires complete baseline MAIN")
    return {r: _u32(baseline.rows[r], f"baseline row {r}") for r in range(MAIN_ROWS)}


def _field_mask(name: str, chain: int, block: int) -> int:
    if name not in _FIELDS:
        raise FormatIRError(f"unknown producer field {name!r}")
    fchain, start, width = _FIELDS[name]
    if fchain != chain:
        return 0
    return sum(1 << (b % 16) for b in range(start, start + width) if b // 16 == block)


def _extract(state: Mapping[tuple[int, int], int], name: str) -> int | None:
    chain, start, width = _FIELDS[name]
    if any((chain, b // 16) not in state for b in range(start, start + width)):
        return None  # Absence never means zero.
    return sum(
        ((state[(chain, b // 16)] >> (b % 16)) & 1) << i
        for i, b in enumerate(range(start, start + width))
    )


def _phase(record: PlanRecord) -> str:
    if record.chain == 2:
        if record.block in (37, 38) or (
            record.block == 39 and ((record.before or 0) ^ record.after) & 1
        ):
            return "identity_last"
        if record.block in (78, 79):
            return "post_column_red"
    return "pre_column"


def _ff_policy_refusals(
    records: list[PlanRecord],
    entries: list[Any],
    rows: Mapping[int, int],
    lo: int,
) -> tuple[list[str], list[str], list[str]]:
    """Check pinned source ordering without mistaking it for physical proof."""
    before_state = replay_ff(rows, 222, lo - 1)
    after_state = dict(before_state)
    for record in records:
        after_state[(record.chain, record.block)] = record.after
    directions: dict[str, tuple[bool, bool]] = {}
    refusals = []
    for field in ("gpc_disable", "fbp_disable"):
        old = _extract(before_state, field)
        new = _extract(after_state, field)
        if old is None or new is None:
            # Missing topology is not zero. Source parity for unaffected
            # PCIe/speed-only records does not depend on that value.
            directions[field] = (False, False)
        else:
            directions[field] = (bool(old & ~new), bool(new & ~old))
            if all(directions[field]):
                refusals.append(
                    f"mixed enable/disable direction for {field}; separate epochs required"
                )
    disabling_gpc = directions["gpc_disable"][1]
    disabling_fbp = directions["fbp_disable"][1]
    actual: list[str] = []
    ranks: list[tuple[int, int, int]] = []
    for record, entry in zip(records, entries):
        phase = _phase(record)
        if not actual or actual[-1] != phase:
            actual.append(phase)
        if (
            record.chain == 2
            and record.block == 39
            and ((record.before or 0) ^ record.after) & 2
        ):
            refusals.append(
                "C2/39 bit 1 (disable_gen2_speed) changed; pinned independent verifier forbids this"
            )
        if phase == "identity_last":
            rank = 290
        elif phase == "post_column_red":
            rank = 175
        elif record.chain == 2:
            rank = 60
        else:
            fields = entry["fields"]
            memory_only8 = (
                record.block == 8
                and "fbpa_disable" in fields
                and "gpc_disable" not in fields
            )
            if record.block == 8 and not memory_only8:
                rank = 10 if disabling_gpc and not disabling_fbp else 20
            elif record.block in (*range(11, 18), *range(24, 29)):
                rank = 10 if not disabling_gpc else 30 if disabling_fbp else 20
            elif record.block == 19:
                rank = 40 if not disabling_fbp else 10 if disabling_gpc else 15
            elif record.block in (5, 6, 7, 20, 21) or memory_only8:
                rank = 40 if disabling_fbp else 30
            else:
                rank = 50
        ranks.append((rank, record.chain, record.block))
    canonical: list[str] = [
        p for p in ("pre_column", "post_column_red", "identity_last") if p in actual
    ]
    if actual != canonical:
        refusals.append(
            "FF phase order differs from pre-column, SM-speed, identity-last source order"
        )
    if ranks != sorted(ranks):
        refusals.append(
            "FF records violate pinned child/parent and within-phase source order"
        )
    return refusals, actual, canonical


def _parse_ff(
    document: Mapping[str, Any], rows: Mapping[int, int], lo: int
) -> tuple[list[PlanRecord], list[str], list[str]]:
    if document.get("schema") != _FF_SCHEMA:
        raise FormatIRError("unsupported 10 GB FF plan schema")
    if _iff_lo(document) != lo:
        raise FormatIRError("FF plan iff_lo differs from baseline")
    entries = _array(document.get("records"), "FF records")
    records = []
    unknown: list[str] = []
    allowed = {
        "chain",
        "offset",
        "old",
        "new",
        "record",
        "supersedes",
        "fields",
        "all_touched_fields",
        "burn_phase",
        "preserved",
        "foreign_mask",
        "row",
    }
    state = replay_ff(rows, 222, lo - 1)
    owners = {}
    for row in range(222, lo):
        word = rows[row]
        if word not in (0, 0xFFFFFFFF) and word & 0x20:
            raise FormatIRError(
                "baseline has an IFF-bit terminator inside producer FF pool"
            )
        if word not in (0, 0xFFFFFFFF) and word & 31 not in (0, 31):
            owners[(word & 31, (word >> 6) & 1023)] = row
    occupied = [row for row in range(222, lo) if rows[row]]
    first = max(occupied) + 1 if occupied else 222
    for index, value in enumerate(entries):
        entry = _mapping(value, f"FF records[{index}]")
        if not allowed <= entry.keys():
            raise FormatIRError("FF record lacks producer metadata")
        unknown.extend(f"ff.records[{index}].{key}" for key in entry.keys() - allowed)
        converted = {**entry, "block": entry["offset"]}
        record = _normalize_plan_record(converted, "ffcalc", f"FF records[{index}]")
        if record.chain not in (1, 2) or record.before is None:
            raise FormatIRError("FF record has unsupported chain or absent old value")
        if record.row != first + index or record.row >= lo:
            raise FormatIRError(
                "FF records must append contiguously below live IFF start"
            )
        fields = _array(entry["fields"], "fields")
        touched = _array(entry["all_touched_fields"], "all_touched_fields")
        if (
            any(not isinstance(n, str) for n in fields + touched)
            or fields != sorted(set(fields))
            or touched != sorted(set(touched))
            or not fields
            or not set(fields) <= set(touched)
        ):
            raise FormatIRError(
                "FF field labels differ from native sorted unique grammar"
            )
        mask = 0
        for name in touched:
            field_mask = _field_mask(name, record.chain, record.block)
            if not field_mask:
                raise FormatIRError(
                    "FF field label does not overlap record coordinates"
                )
            mask |= field_mask
        foreign = (~mask) & 0xFFFF
        if (
            (record.before ^ record.after) & foreign
            or _u32(entry["foreign_mask"], "foreign_mask") != foreign
            or _u32(entry["preserved"], "preserved") != record.before & foreign
        ):
            raise FormatIRError("FF foreign-bit preservation claim is false")
        changed = [
            name
            for name in touched
            if (record.before ^ record.after)
            & _field_mask(name, record.chain, record.block)
        ]
        if fields != (changed or touched):
            raise FormatIRError("FF fields labels differ from actual changed fields")
        if entry["burn_phase"] != _phase(record):
            raise FormatIRError(
                "FF burn_phase label differs from raw coordinate classification"
            )
        if entry["supersedes"] != owners.get((record.chain, record.block)):
            raise FormatIRError("FF supersedes differs from baseline owner")
        records.append(record)
    if records and first + len(records) + 12 > lo:
        raise FormatIRError("FF plan consumes producer 12-row reserve")
    post_state = dict(state)
    for rec in records:
        post_state[(rec.chain, rec.block)] = rec.after
    unresolved = []
    targets = _mapping(document.get("targets"), "FF targets")
    for name, raw_target in targets.items():
        if name not in _FIELDS:
            unknown.append(f"ff.targets.{name}")
            continue
        target = _u32(raw_target, f"target {name}")
        if target >= 1 << _FIELDS[name][2]:
            raise FormatIRError(f"target {name} is outside declared field width")
        actual = _extract(post_state, name)
        if actual is None:
            unresolved.append(name)
        elif target != actual:
            raise FormatIRError(
                f"target {name} differs from independently replayed FF state"
            )
    options = _mapping(document.get("options"), "FF options")
    known_options = {
        "exclude_gpcs",
        "exclude_tpcs",
        "include_shaders",
        "include_pcie",
        "full_gen4_magic_d",
        "include_smspeed",
        "include_nvlink",
        "include_mig_sys_pipe",
        "keep_off_sys_pipe",
        "allow_unmask_defective_fbp",
        "include_nvdec",
        "keep_off_nvdec",
        "include_nvjpg_ofa",
        "keep_off_nvjpg_ofa",
        "fbp_target_mask",
        "rebrand",
        "also_burn_devidb",
        "tpc_exclude_only",
        "disable_only",
        "ignore_saved_exclusions",
        "ignored_saved_gpcs",
        "ignored_saved_tpcs",
    }
    for key in (
        "include_shaders",
        "include_pcie",
        "full_gen4_magic_d",
        "include_smspeed",
        "include_nvlink",
        "include_mig_sys_pipe",
        "allow_unmask_defective_fbp",
        "include_nvdec",
        "include_nvjpg_ofa",
        "also_burn_devidb",
        "tpc_exclude_only",
        "disable_only",
        "ignore_saved_exclusions",
    ):
        if key in options and type(options[key]) is not bool:
            raise FormatIRError(f"FF option {key} must be boolean")
    unknown.extend("ff.options." + key for key in set(options) - known_options)
    return records, unknown, unresolved


def _parse_columns(
    document: Mapping[str, Any], rows: Mapping[int, int]
) -> tuple[list[PlanColumn], list[str], list[str]]:
    if document.get("schema") != _COLUMN_SCHEMA:
        raise FormatIRError("unsupported CiMP 10 GB column plan schema")
    selected = _array(document.get("selected_targets"), "selected_targets")
    order = list(_COLUMNS)
    if any(
        not isinstance(n, str) or n not in _COLUMNS for n in selected
    ) or selected != [n for n in order if n in selected]:
        raise FormatIRError("column selected_targets differ from native order")
    ops = _array(document.get("ops"), "column ops")
    expected = [
        (n, role, row)
        for n in selected
        for role, row in zip(("PRI", "RED"), _COLUMNS[n][0])
    ]
    if len(ops) != len(expected):
        raise FormatIRError("column ops do not cover every selected redundant pair")
    writes = []
    sim_rows = dict(rows)
    unknown: list[str] = []
    allowed = {
        "target",
        "role",
        "row",
        "bit",
        "fields",
        "current",
        "wanted_mask",
        "delta",
        "expected_after",
        "already_satisfied",
        "rir_check",
    }
    for index, (entry_value, (name, role, row)) in enumerate(zip(ops, expected)):
        entry = _mapping(entry_value, f"column ops[{index}]")
        if not allowed <= entry.keys():
            raise FormatIRError("column op lacks producer metadata")
        unknown.extend(f"column.ops[{index}].{key}" for key in entry.keys() - allowed)
        _, bit, label = _COLUMNS[name]
        mask = 1 << bit
        before = sim_rows[row]
        delta = mask & ~before
        if (
            entry["target"] != name
            or entry["role"] != role
            or type(entry["row"]) is not int
            or entry["row"] != row
            or type(entry["bit"]) is not int
            or entry["bit"] != bit
            or entry["fields"] != [f"{name}(b{bit})"]
            or _u32(entry["current"], "column current") != before
            or _u32(entry["wanted_mask"], "wanted_mask") != mask
            or _u32(entry["delta"], "column delta") != delta
            or _u32(entry["expected_after"], "expected_after") != before | delta
            or type(entry["already_satisfied"]) is not bool
            or entry["already_satisfied"] != (not delta)
        ):
            raise FormatIRError(
                "column op differs from exact baseline single-bit delta"
            )
        if delta:
            writes.append(
                PlanColumn(name, label, row, bit, delta, before, before | delta)
            )
        sim_rows[row] = before | delta
    if type(document.get("pending_count")) is not int or document[
        "pending_count"
    ] != len(writes):
        raise FormatIRError("column pending_count differs from exact pending deltas")
    locked = bool((rows[6] | rows[7]) & (1 << 29))
    if (
        type(document.get("ecc_locked_11")) is not bool
        or document["ecc_locked_11"] != locked
    ):
        raise FormatIRError(
            "column ecc_locked_11 differs from conservative redundant OR"
        )
    refusals = []
    if locked and set(selected) & {"ecc", "row_remap"}:
        refusals.append(
            "ECC or remapper selected with primary/redundant ECC control bit 29 set"
        )
    if (
        "row_remap" in selected
        and "ecc" not in selected
        and not all(rows[r] & (1 << 28) for r in (6, 7))
    ):
        refusals.append("remapper lacks ECC enabled in both rows or co-selected ECC")
    if "fp64" in selected and bool(rows[6] & (1 << 27)) != bool(rows[7] & (1 << 27)):
        refusals.append(
            "asymmetric FP64 undo bit 27; external verified interrupted-Pass2 recovery evidence is required and not authenticated by this JSON"
        )
    if "fp64" in selected and not all(rows[r] & (1 << 26) for r in (6, 7)):
        refusals.append("FP64 undo requires original DP throttle bit 26 in both rows")
    problems = _array(document.get("problems"), "column problems")
    if any(not isinstance(v, str) for v in problems):
        raise FormatIRError("column problems must contain text")
    refusals.extend(problems)
    return writes, unknown, refusals


def parse_cimp_10g_plan(
    value: Any, baseline: DumpIR, expected_post: Any = None
) -> PlanIR:
    """Import native combined, FF-only or column-only plans for offline review."""
    document, raw = _document_and_bytes(value)
    rows = _baseline_rows(baseline)
    schema = document.get("schema")
    if schema not in (*_COMBINED, _FF_SCHEMA, _COLUMN_SCHEMA):
        raise FormatIRError("unsupported CiMP 10 GB plan schema")
    lo = _iff_lo(baseline.original)
    combined = schema in _COMBINED
    if combined and document.get("pass_kind") not in (
        "standard",
        "disable_only",
        "pass1_a100_40g_ff",
        "pass2_columns",
    ):
        raise FormatIRError(
            "combined pass_kind differs from supported producer choices"
        )
    ff = (
        _mapping(document.get("ff"), "ff")
        if combined
        else document
        if schema == _FF_SCHEMA
        else None
    )
    col = (
        _mapping(document.get("column"), "column")
        if combined
        else document
        if schema == _COLUMN_SCHEMA
        else None
    )
    bound = [document, *([ff] if combined and ff is not None else [])]
    for obj in bound:
        for key in ("ecid", "ecid_hex24", "bdf", "sku_id"):
            if (
                key in obj
                and key in baseline.original
                and obj[key] != baseline.original[key]
            ):
                raise FormatIRError(
                    f"plan {key} differs from supplied baseline identity claim"
                )
    records, unknown, unresolved = (
        _parse_ff(ff, rows, lo) if ff is not None else ([], [], [])
    )
    ff_refusals, actual_ff_phases, canonical_ff_phases = (
        _ff_policy_refusals(records, list(ff["records"]), rows, lo)
        if ff is not None
        else ([], [], [])
    )
    columns, col_unknown, refusals = (
        _parse_columns(col, rows) if col is not None else ([], [], [])
    )
    unknown += col_unknown
    known_top = {
        "schema",
        "utc",
        "ecid",
        "ecid_hex24",
        "bdf",
        "sku_id",
        "pass_kind",
        "intake_sha256",
        "ff",
        "column",
        "recovery_origin_plan_sha256",
        "recovery_latest_plan_sha256",
        "recovery_ack",
        "plan_path",
        "plan_sha256",
    }
    if combined:
        unknown += sorted(set(document) - known_top)
        claimed = document.get("intake_sha256")
        if claimed and baseline.source_bytes is not None:
            if claimed != hashlib.sha256(baseline.source_bytes).hexdigest():
                raise FormatIRError(
                    "intake_sha256 differs from exact baseline source bytes"
                )
    if ff is not None:
        unknown += [
            "ff." + key
            for key in set(ff)
            - {
                "schema",
                "ecid",
                "ecid_hex24",
                "bdf",
                "sku_id",
                "iff_lo",
                "options",
                "summary",
                "targets",
                "records",
            }
        ]
    if col is not None:
        unknown += [
            "column." + key
            for key in set(col)
            - {
                "schema",
                "ecc_locked_11",
                "selected_targets",
                "skipped",
                "problems",
                "ops",
                "pending_count",
            }
        ]
    losses = [
        "complete expected physical post-image was not supplied",
        "source policy and matched producer identity claims do not authenticate a card or authorize execution",
        "RIR/SW-IFF, electrical pulses, cold persistence and feature health are not established by this format",
    ]
    boundary_observed = "iff_record" in baseline.original
    if not boundary_observed:
        losses.append(
            "live IFF_RECORD boundary is absent; iff_lo is only a producer assertion, so B3/B4 are withheld"
        )
    if ff_refusals:
        losses.append("current FF source policy refuses: " + "; ".join(ff_refusals))
    if unresolved:
        losses.append(
            "target fields have absent FF blocks; values remain unknown: "
            + ", ".join(unresolved)
        )
    pass_kind = document.get("pass_kind") if combined else None
    if pass_kind == "pass1_a100_40g_ff" and columns:
        refusals.append("A100-40GB Pass 1 requires zero column writes")
    if col is not None and col.get("selected_targets"):
        regs = baseline.original.get("opt_regs", {})
        pci = baseline.original.get("pci", {})
        if (
            baseline.original.get("sku_id") != 0x20F1
            or not isinstance(regs, Mapping)
            or _u32(regs.get("gfw_boot", 0), "gfw_boot") != 0x3FF
            or not isinstance(pci, Mapping)
            or _u32(pci.get("subsys_device", 0), "subsystem_device") != 0x145F
        ):
            refusals.append(
                "all 10 GB columns require fresh booted A100-40GB identity, GFW=0x3ff and subsystem 0x145f"
            )
    if refusals:
        losses.append("current producer policy refuses: " + "; ".join(refusals))
    # Report the actual effective sequence instead of sorting an invalid
    # artifact into an apparently correct recipe. Source executor partitions
    # FF into phases, but physical row order must independently be valid.
    actual_sequence = list(actual_ff_phases)
    canonical_sequence = list(canonical_ff_phases)
    if columns:
        insert = 1 if actual_sequence and actual_sequence[0] == "pre_column" else 0
        actual_sequence.insert(insert, "column")
        insert = (
            1 if canonical_sequence and canonical_sequence[0] == "pre_column" else 0
        )
        canonical_sequence.insert(insert, "column")
    return _finish_plan(
        "darkmaniac7-cimp-ten-gb",
        str(schema),
        document,
        raw,
        records,
        rows,
        expected_post,
        tuple(losses),
        {
            "producer_revision": CIMP_REVISION,
            "producer_targets_verified": ff is not None
            and not unresolved
            and not unknown
            and not ff_refusals
            and boundary_observed,
            "replayed_target_values_match": ff is not None
            and not unresolved
            and not unknown,
            "source_ff_policy_compatible": not ff_refusals,
            "source_ff_policy_refusals": ff_refusals,
            "live_iff_record_present": boundary_observed,
            "unresolved_target_fields": unresolved,
            "source_column_policy_refusals": refusals,
            "source_column_policy_compatible": not refusals,
            "native_producer_policy_verified": False,
            "producer_identity_authenticated": False,
            "execution_sequence_model": actual_sequence,
            "canonical_source_sequence": canonical_sequence,
            "actual_physical_ff_phase_order": actual_ff_phases,
            "canonical_source_ff_phase_order": canonical_ff_phases,
            "hardware_access": False,
        },
        column_writes=columns,
        ff_last=lo - 1,
        incomplete=tuple(unknown),
        unknown_operation_grammar=bool(unknown) or not boundary_observed,
    )


def review_cimp_10g_capabilities(
    value: Any,
    *,
    route: str = "keep-cmp",
    exclude_gpcs: list[int] | None = None,
    exclude_tpcs: list[list[int]] | None = None,
    fbp_mask: int | None = None,
    full_magic_d: bool = False,
) -> dict[str, Any]:
    """Produce explicit source-derived feature targets and ordered review stages.

    This is a conservative planning review, with no row allocator and no
    executable artifact. Defective units stay masked, absent registers stay
    unknown, and capacity is a topology bound pending functional validation.
    """
    intake = value if isinstance(value, DumpIR) else parse_cimp_10g_intake(value)
    rows = _baseline_rows(intake)
    if _u32(intake.original.get("sku_id"), "sku_id") not in (0x2082, 0x20F1):
        raise FormatIRError("10 GB review requires 0x2082 or 0x20f1 baseline identity")
    if type(full_magic_d) is not bool:
        raise FormatIRError("full_magic_d must be boolean")
    if route not in ("keep-cmp", "a100-40g"):
        raise FormatIRError("10 GB route must be keep-cmp or a100-40g")
    gpcs = [] if exclude_gpcs is None else exclude_gpcs
    tpcs = [] if exclude_tpcs is None else exclude_tpcs
    if (
        not isinstance(gpcs, list)
        or any(type(g) is not int or not 0 <= g < 8 for g in gpcs)
        or not isinstance(tpcs, list)
        or any(
            not isinstance(p, list)
            or len(p) != 2
            or any(type(n) is not int or not 0 <= n < 8 for n in p)
            for p in tpcs
        )
    ):
        raise FormatIRError(
            "manual exclusions require GPC 0..7 and [GPC,TPC] pairs 0..7"
        )
    regs_raw = _mapping(intake.original.get("opt_regs", {}), "opt_regs")
    regs = {key: _u32(v, f"opt_regs.{key}") for key, v in regs_raw.items()}
    targets: dict[str, int] = {}
    unknown: list[str] = []
    blockers: list[str] = []
    if "iff_record" not in intake.original:
        blockers.append(
            "live IFF_RECORD boundary absent; no safe row-allocation authority"
        )
    needed = [
        "gpc_defective",
        "pes_defective",
        *[f"tpc_gpc{g}_defective" for g in range(8)],
    ]
    sm_bound = None
    if all(key in regs for key in needed):
        gpc_mask = regs["gpc_defective"] & 255
        gpc_mask |= sum(1 << g for g in set(gpcs))
        pes_def = regs["pes_defective"] & 0xFFFFFF
        tpc_masks = []
        for g in range(8):
            mask = regs[f"tpc_gpc{g}_defective"] & 255
            for pidx, group in enumerate(((0, 1, 2), (3, 4, 5), (6, 7))):
                if pes_def & (1 << (3 * g + pidx)):
                    mask |= sum(1 << t for t in group)
            for gp, tp in tpcs:
                if gp == g:
                    mask |= 1 << tp
            if mask == 255:
                gpc_mask |= 1 << g
            tpc_masks.append(mask)
            targets[f"tpc_gpc{g}_disable"] = 255 if gpc_mask & (1 << g) else mask
            if not gpc_mask & (1 << g):
                targets[f"tpc_gpc{g}_reconfig"] = 0
        targets["gpc_disable"] = gpc_mask
        targets["pes_disable"] = pes_def | sum(
            7 << (3 * g) for g in range(8) if gpc_mask & (1 << g)
        )
        sm_bound = sum(
            2 * (8 - bin(mask).count("1"))
            for g, mask in enumerate(tpc_masks)
            if not gpc_mask & (1 << g)
        )
        if gpc_mask == 255:
            blockers.append("all GPCs disabled after preserving defects and exclusions")
    else:
        unknown += [key for key in needed if key not in regs]

    hbm_needed = [
        "fbp_defective",
        "fbpa_defective",
        "fbio_defective",
        "rop_l2_defective",
    ]
    hbm_bound = None
    conservative_fbp = None
    if all(key in regs for key in hbm_needed):
        # Raw row coordinates are CiMP's additional source guard, not an
        # independently electrically qualified defect-recovery mechanism.
        bad = (regs["fbp_defective"] | ((rows[26] | rows[27]) >> 16)) & 0xFFF
        for key in hbm_needed[1:]:
            for fbp in range(12):
                if regs[key] & (3 << (2 * fbp)):
                    bad |= 1 << fbp
        pairs = ((0, 3), (1, 4), (2, 5), (6, 11), (7, 8), (9, 10))
        for a, b in pairs:
            if bad & ((1 << a) | (1 << b)):
                bad |= (1 << a) | (1 << b)
        conservative_fbp = bad
        if fbp_mask is not None:
            if type(fbp_mask) is not int or not 0 <= fbp_mask < 0xFFF:
                raise FormatIRError("fbp_mask must be 12 bits and retain an active FBP")
            if any(
                bool(fbp_mask & (1 << a)) != bool(fbp_mask & (1 << b)) for a, b in pairs
            ):
                raise FormatIRError(
                    "fbp_mask violates producer atomic FBP pair constraints"
                )
            if fbp_mask & bad != bad:
                raise FormatIRError("fbp_mask unmasks a defective FBP or paired child")
            conservative_fbp = fbp_mask
        targets["fbp_disable"] = conservative_fbp
        pair24 = sum(3 << (2 * f) for f in range(12) if conservative_fbp & (1 << f))
        for name in ("fbio_disable", "fbpa_disable", "rop_l2_disable"):
            targets[name] = pair24
        hbm_bound = 4 * (12 - bin(conservative_fbp).count("1"))
        if conservative_fbp == 0xFFF:
            blockers.append(
                "all FBPs disabled after preserving defects and required pairs"
            )
    else:
        unknown += [key for key in hbm_needed if key not in regs]
        if fbp_mask is not None:
            blockers.append(
                "explicit HBM target cannot be checked without every child defect register"
            )

    for name in (
        "disable_gen3_speed",
        "pcie_magic_gen4_dis",
        "pcie_boot_gen23_dis",
        "pcie_boot_gen3_dis",
        "sm_speed",
    ):
        targets[name] = 0
    if full_magic_d:
        for name in (
            "pcie_magic_gen4_b19",
            "pcie_magic_gen4_b22",
            "pcie_magic_gen4_b26",
            "pcie_magic_gen4_b28",
        ):
            targets[name] = 0
    optional: dict[str, Any] = {
        "nvlink": {
            "target": regs["nvlink_defective"] & 7
            if "nvlink_defective" in regs
            else None,
            "field": "nvlink_disable",
            "requirements": [
                "board ICs/passives/routing",
                "per-link training and traffic",
            ],
        },
        "mig": {
            "target": regs["sys_pipe_defective"] & 255
            if "sys_pipe_defective" in regs
            else None,
            "field": "sys_pipe_disable",
            "requirements": [
                "SYS_PIPE0 remains enabled",
                "MIG instance lifecycle workloads",
            ],
        },
        "nvdec": {
            "target": 0,
            "field": "nvdec_disable",
            "requirements": [
                "owner-selected functional sweep keep-off mask",
                "decode workloads",
            ],
        },
        "nvjpg_ofa": {
            "targets": {"nvjpg_ofa_bit146": 0, "nvjpg_ofa_bit371": 0},
            "requirements": [
                "owner-selected functional sweep keep-off mask",
                "JPEG and OFA workloads",
            ],
        },
    }
    if optional["mig"]["target"] is not None and optional["mig"]["target"] & 1:
        optional["mig"]["refused"] = (
            "SYS_PIPE0 defective; source planner refuses primary-pipe disable"
        )
    # A one-sided primary/redundant column cannot establish a finished
    # native state. CiMP's latest intake checks the remapper and FP64 pairs;
    # checking the ECC pair as well is XRAY's conservative read-only extension.
    column_pair_state = {}
    for name, (pair, bit, _label) in _COLUMNS.items():
        primary_set = bool(rows[pair[0]] & (1 << bit))
        redundant_set = bool(rows[pair[1]] & (1 << bit))
        symmetric = primary_set == redundant_set
        column_pair_state[name] = {
            "rows": list(pair),
            "bit": bit,
            "primary_set": primary_set,
            "redundant_set": redundant_set,
            "symmetric": symmetric,
            "both_set": primary_set and redundant_set,
            "authority": "raw source-declared column bits only",
        }
        if not symmetric:
            blockers.append(
                f"{name} primary/redundant raw column bits are asymmetric; "
                "finished native column state cannot be inferred"
            )
    ecc_lock = bool((rows[6] | rows[7]) & (1 << 29))
    columns = []
    for name, (pair, bit, label) in _COLUMNS.items():
        applicable = not (ecc_lock and name in ("ecc", "row_remap"))
        if name == "fp64":
            applicable = all(rows[r] & (1 << 26) for r in pair) and bool(
                rows[6] & (1 << 27)
            ) == bool(rows[7] & (1 << 27))
        columns.append(
            {
                "target": name,
                "field": label,
                "rows": list(pair),
                "bit": bit,
                "source_applicable": applicable,
                "raw_pair_symmetric": column_pair_state[name]["symmetric"],
                "review_applicable": applicable and column_pair_state[name]["symmetric"],
                "certainty_percent": 100,
                "certainty_scope": "exact pinned source coordinate and source policy only; XRAY's pair gate is separate",
                "certainty_reason": "Direct column-target declarations and source preflight agree; the added review gate checks raw symmetry but does not qualify physical effect.",
                "source": "https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/"
                + CIMP_REVISION
                + "/tools/ten_gb/column_plan.py",
                "stage": "pass2_after_a100_40g_boot"
                if route == "a100-40g"
                else "requires_a100_40g_route_under_current_CiMP_policy",
                "dependency": "ECC enabled in both rows or earlier ECC pair"
                if name == "row_remap"
                else None,
            }
        )
    if route == "a100-40g":
        targets.update(devida=0x20F1, devidb=0x20F1)
    coordinates = {
        name: {
            "chain": _FIELDS[name][0],
            "absolute_bit": _FIELDS[name][1],
            "width": _FIELDS[name][2],
            "value": target,
            "certainty_percent": 100,
            "certainty_scope": "exact pinned source coordinate/value model only",
            "certainty_reason": "Direct source field declaration and independently replayed representation; not a new electrical or feature-effect proof.",
            "source": "https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/"
            + CIMP_REVISION
            + "/tools/ten_gb/constants.py",
        }
        for name, target in targets.items()
    }
    stages = [
        {
            "stage": "capture",
            "requires": [
                "same-card complete MAIN/RIR/shadow",
                "stock 10GB identity and clean boot",
                "per-card VBIOS/InfoROM backup",
            ],
        },
        {
            "stage": "rir_dsov",
            "review_only": True,
            "requires": [
                "0x2082 only",
                "blank RIR row0",
                "no conflicting DSOV records",
                "separate qualified PLM opener",
            ],
            "producer_row0_word": "0x00950015",
            "then": "cold power cycle and fresh complete capture",
        },
        {
            "stage": "ff_review",
            "sequence": [
                "child TPC/PES/reconfig before GPC enables",
                "FBIO/FBPA/ROP before FBP enables",
                "PCIe",
                "SM-speed",
                "DEVIDA/DEVIDB last if selected",
            ],
            "requires": [
                "split mixed enable/disable directions into separate epochs",
                "complete existing block values",
                "live IFF boundary and 12-row reserve",
                "independent exact-post review",
            ],
        },
    ]
    if route == "a100-40g":
        stages += [
            {
                "stage": "a100_pass1",
                "requires": [
                    "DEVIDA/DEVIDB 0x20f1 dead last",
                    "zero columns",
                    "cold verification and fresh rebase",
                ],
            },
            {
                "stage": "vbios",
                "requires": [
                    "board-bound verified PCIe 40GB ROM",
                    "external SPI recovery",
                    "cold boot A100 VBIOS before InfoROM",
                    "IMG synchronization with EEN OFF",
                ],
            },
            {
                "stage": "a100_pass2_columns",
                "sequence": ["ECC PRI/RED", "remapper PRI/RED", "FP64 undo PRI/RED"],
                "requires": [
                    "fresh 0x20f1 + subsystem0x145f + GFW0x3ff capture",
                    "same-card earlier-boot Pass1 receipt",
                    "ECC-control guards",
                    "raw ECC/remapper/FP64 primary and redundant columns symmetric before finished-state inference",
                    "cold verify before EEN ON",
                    "skip ECC/remapper on control-bit lock",
                ],
            },
        ]
    stages.append(
        {
            "stage": "qualification",
            "requires": [
                "full VRAM address/data/ECC sweep",
                "per-SM operation-class coverage",
                "PCIe traffic/AER",
                "NVLink/MIG/media workloads when selected",
                "power/clocks/thermal envelope",
                "repeated cold boots",
            ],
        }
    )
    return {
        "schema": "170hx-xray-cimp-10g-review-v1",
        "producer_revision": CIMP_REVISION,
        "status": "review-only",
        "route": route,
        "hardware_access": False,
        "authorization": {
            "execution_eligible": False,
            "authorized": False,
            "correct": False,
        },
        "theoretical_sm_ceiling": sm_bound,
        "theoretical_hbm_gib": hbm_bound,
        "capacity_is_physical_health_proof": False,
        "preserved_fbp_defect_mask": conservative_fbp,
        "missing_defect_registers": sorted(unknown),
        "blockers": blockers,
        "field_targets": coordinates,
        "optional_features": optional,
        "column_targets": columns,
        "column_pair_consistency": {
            "all_symmetric": all(
                state["symmetric"] for state in column_pair_state.values()
            ),
            "per_target": column_pair_state,
            "scope": "read-only raw source-declared coordinates; physical effect unproven",
        },
        "stages": stages,
        "ff_row_allocation": "not performed; requires exact-current complete FF and IFF review",
        "notes": [
            "source-derived coordinates and route policy are not physical qualification",
            "media targets are review candidates requiring functional keep-off masks",
            "FP64 undo and ECC/remapper are separate from SM-speed FF fields",
            "NVENC physical presence and enable path are not established by this map",
        ],
    }
