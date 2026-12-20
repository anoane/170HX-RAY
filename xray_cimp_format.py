# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only CiMP fuseplan JSON compatibility.

This parser recognizes the pinned ``fuseplan_export.js`` container.  It
independently checks its physical FF and four known column operations against
a caller-supplied, complete MAIN image.  Producer targets and analysis remain
unverified claims.  No result is write authority.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from xray_format_ir import (
    MAIN_ROWS,
    DumpIR,
    FormatIRError,
    PlanColumn,
    _document_and_bytes,
    _finish_plan,
    _levels,
    _normalize_plan_record,
    _normalize_rows,
    _u32,
)

# Pinned CiMP ea2878da973e through d7a2332a tools/fuseplan/src/core.js
# COLUMN_ALLOWLIST. The December 16 column preflight is reported separately.
# These are producer coordinates, not physical qualification or permission.
_COLUMNS = {
    "col_fp64": ("OPT_SM_SPEED_SELECT_DP_CONTROL", (6, 7), 27),
    "col_ecc": ("OPT_ECC_EN", (6, 7), 28),
    "col_row_remap": ("OPT_ROW_REMAPPER_EN", (48, 49), 5),
    "col_opengl": ("OPT_OPENGL_EN", (6, 7), 18),
}
_GROUP_ORDER = (
    "compute",
    "memory",
    "pcie",
    "nvdec",
    "nvjpg_ofa",
    "sys_pipe",
    "speed_select",
    "reconfig",
    "nvlink",
    "a100_devid",
    "col_fp64",
    "col_ecc",
    "col_row_remap",
    "col_opengl",
)
_BURN_KEYS = {"row", "chain", "block", "old", "new", "record", "fields"}
_COLUMN_KEYS = {"group", "name", "row", "bit", "delta_mask", "before", "after"}
_ORDERS = (
    "compute (chain 1 block 8 last), memory (chain 1 block 19 last), PCIe, NVLink, SYS_PIPE",
    "compute (chain 1 block 8 last), memory (chain 1 block 19 last), PCIe, NVDEC, NVJPG/OFA, SYS_PIPE, NVLink",
    "compute (chain 1 block 8 last), memory (chain 1 block 19 last), PCIe, NVDEC, NVJPG/OFA, SYS_PIPE, speed_select, reconfig, NVLink, a100_devid (+ one-shot column_writes)",
)
_TARGET_HEX = re.compile(r"0x(?:0|[1-9a-f][0-9a-f]*)\Z")
_HEX64 = re.compile(r"[0-9a-f]{64}\Z")
_EXTENDED_GROUPS = frozenset(("sys_pipe", "nvdec", "nvjpg_ofa"))
_MEDIA_GROUPS = frozenset(("nvdec", "nvjpg_ofa"))
_RED_GROUPS = frozenset(("speed_select", "reconfig", "nvlink", "a100_devid", *_COLUMNS))


def _validate_selected_groups(document: Mapping[str, Any], groups: list[str]) -> None:
    """Check the native exporter's group order, opt-ins and ID metadata."""
    for key, selected in (
        ("allow_extended_groups", sorted(_EXTENDED_GROUPS.intersection(groups))),
        ("allow_red_groups", sorted(_RED_GROUPS.intersection(groups))),
    ):
        if selected:
            if document.get(key) != selected:
                raise FormatIRError(f"CiMP {key} differs from selected native groups")
        elif key in document:
            raise FormatIRError(f"CiMP {key} is present without selected groups")
    expected_order = _ORDERS[
        2
        if _RED_GROUPS.intersection(groups)
        else 1
        if _EXTENDED_GROUPS.intersection(groups)
        else 0
    ]
    if document.get("order") != expected_order:
        raise FormatIRError("CiMP order label contradicts selected groups")
    if "a100_devid" in groups:
        if document.get("devid_target") not in ("0x20b5", "0x20c2"):
            raise FormatIRError(
                "CiMP devid_target is missing or outside native choices"
            )
        if "include_devidb" in document and document["include_devidb"] is not False:
            raise FormatIRError(
                "CiMP include_devidb differs from native omission grammar"
            )
    elif "devid_target" in document or "include_devidb" in document:
        raise FormatIRError("CiMP identity metadata is present without a100_devid")


def _clean_line(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.strip()
        and "\n" not in value
        and "\r" not in value
    )


def _validate_media_claims(
    document: Mapping[str, Any],
    groups: list[str],
    rows: Mapping[int, int],
    baseline: DumpIR,
) -> None:
    """Validate producer media metadata shape and available snapshot binding.

    This does not authenticate a functional sweep or an owner's attestation.
    """
    selected = set(groups).intersection(_MEDIA_GROUPS)
    if not selected:
        if "media_keep_off" in document or "media_sweep" in document:
            raise FormatIRError("CiMP media metadata is present without media groups")
        return
    keep = document.get("media_keep_off")
    if not isinstance(keep, Mapping) or set(keep) != selected:
        raise FormatIRError("CiMP media_keep_off does not match selected groups")
    for group, value in keep.items():
        ceiling = 31 if group == "nvdec" else 1
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 0 <= value <= ceiling
        ):
            raise FormatIRError(f"CiMP media_keep_off.{group} is outside native range")
    sweep = document.get("media_sweep")
    if not isinstance(sweep, Mapping):
        raise FormatIRError("CiMP media_sweep is missing for selected media groups")
    mode = sweep.get("mode")
    if mode not in ("log", "owner_attestation"):
        raise FormatIRError("CiMP media_sweep.mode differs from native choices")
    keys = {"sha256", "die_id", "snapshot_sha256", "utc", "tool", "mode"}
    keys.add("log_sha256" if mode == "log" else "attested_card")
    if "nvdec" in selected:
        keys.add("nvdec_mask")
    if "nvjpg_ofa" in selected:
        keys.add("nvjpg_ofa")
    if set(sweep) != keys:
        raise FormatIRError("CiMP media_sweep members differ from pinned plan grammar")
    for key in ("sha256", "die_id", "snapshot_sha256"):
        if not isinstance(sweep[key], str) or _HEX64.fullmatch(sweep[key]) is None:
            raise FormatIRError(f"CiMP media_sweep.{key} is not lowercase SHA/ID hex")
    if sweep["die_id"] == "0" * 64 or "ffffffff" in [
        sweep["die_id"][i : i + 8] for i in range(0, 64, 8)
    ]:
        raise FormatIRError("CiMP media_sweep.die_id is invalid")
    expected_die = "".join(f"{rows[row]:08x}" for row in range(8, 16))
    if sweep["die_id"] != expected_die:
        raise FormatIRError("CiMP media_sweep.die_id differs from baseline MAIN")
    if (
        baseline.source_bytes is not None
        and sweep["snapshot_sha256"]
        != hashlib.sha256(baseline.source_bytes).hexdigest()
    ):
        raise FormatIRError(
            "CiMP media_sweep.snapshot_sha256 differs from baseline bytes"
        )
    if not _clean_line(sweep["tool"]):
        raise FormatIRError("CiMP media_sweep.tool is not a clean source label")
    if mode == "log":
        if (
            not isinstance(sweep["log_sha256"], str)
            or _HEX64.fullmatch(sweep["log_sha256"]) is None
        ):
            raise FormatIRError("CiMP media_sweep.log_sha256 is not lowercase hex")
    elif not _clean_line(sweep["attested_card"]):
        raise FormatIRError("CiMP media_sweep.attested_card is not a clean label")
    try:
        parsed_utc = datetime.strptime(sweep["utc"], "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError) as exc:
        raise FormatIRError("CiMP media_sweep.utc is not ISO-8601 UTC") from exc
    if parsed_utc.strftime("%Y-%m-%dT%H:%M:%SZ") != sweep["utc"]:
        raise FormatIRError("CiMP media_sweep.utc is not canonical UTC")
    for group, field in (("nvdec", "nvdec_mask"), ("nvjpg_ofa", "nvjpg_ofa")):
        if group in selected and sweep[field] != keep[group]:
            raise FormatIRError(f"CiMP media_sweep.{field} differs from keep-off mask")


def _complete_main(baseline: DumpIR) -> dict[int, int]:
    if not isinstance(baseline, DumpIR):
        raise FormatIRError("CiMP plan requires a typed DumpIR baseline")
    rows, unknown = _normalize_rows(baseline.rows, "CiMP baseline MAIN")
    if unknown or set(rows) != set(range(MAIN_ROWS)) or baseline.unknown_rows:
        raise FormatIRError("CiMP plan requires a complete exact 512-row MAIN")
    return rows


def parse_cimp_snapshot(value: Any) -> DumpIR:
    """Import a stable, complete CiMP ``vfi_snap.py --rows`` MAIN capture.

    This checks the source's row-consistency flags, not its asserted card
    identity, register semantics, or a same-die plan binding.
    """
    document, source_bytes = _document_and_bytes(value)
    raw_rows = document.get("rows")
    if not isinstance(raw_rows, list) or len(raw_rows) != MAIN_ROWS:
        raise FormatIRError("CiMP snapshot needs exactly 512 MAIN row values")
    if document.get("rows_error") or document.get("rows_match") is not True:
        raise FormatIRError("CiMP snapshot has failed or unmatched MAIN passes")
    if document.get("state_unchanged_by_row_read") is not True:
        raise FormatIRError("CiMP snapshot lacks affirmative state-stability evidence")
    if document.get("die_id_match") is False or document.get("die_id_error"):
        raise FormatIRError("CiMP snapshot reports a die-ID read mismatch/error")
    rows, unknown = _normalize_rows(raw_rows, "CiMP snapshot rows")
    if unknown or len(rows) != MAIN_ROWS:
        raise FormatIRError("CiMP snapshot MAIN is incomplete")
    if "rows_nonzero" in document and _u32(
        document["rows_nonzero"], "CiMP rows_nonzero"
    ) != sum(bool(value) for value in rows.values()):
        raise FormatIRError("CiMP rows_nonzero contradicts the captured MAIN")
    return DumpIR(
        producer="darkmaniac7-cimp",
        variant="cimp-vfi-snap-json-ea2878d",
        rows=rows,
        unknown_rows=(),
        original=document,
        roundtrip_levels=_levels(source_bytes, "B2"),
        projection_losses=(
            "producer card identity and register meanings are unverified",
            "matching MAIN passes do not prove a same-die plan binding",
            "no RIR image or feature effect is inferred from this MAIN-only import",
        ),
        metadata={
            "rows_match": True,
            "state_unchanged_by_row_read": True,
            "producer_die_id_match_claim": document.get("die_id_match"),
        },
        source_bytes=source_bytes,
    )


def _word(entry: Mapping[str, Any], key: str, label: str) -> int:
    if key not in entry:
        raise FormatIRError(f"{label} lacks {key}")
    return _u32(entry[key], f"{label}.{key}")


def _parse_columns(raw: Any, rows: Mapping[int, int]) -> tuple[PlanColumn, ...]:
    if not isinstance(raw, list):
        raise FormatIRError("CiMP column_writes must be an array")
    current = dict(rows)
    seen: set[tuple[int, int]] = set()
    result = []
    for index, entry in enumerate(raw):
        label = f"CiMP column_writes[{index}]"
        if not isinstance(entry, Mapping):
            raise FormatIRError(f"{label} must be an object")
        group, name = entry.get("group"), entry.get("name")
        if (
            not isinstance(group, str)
            or group not in _COLUMNS
            or not isinstance(name, str)
        ):
            raise FormatIRError(f"{label} has no pinned typed column group")
        expected_name, allowed_rows, expected_bit = _COLUMNS[group]
        row = _word(entry, "row", label)
        bit = _word(entry, "bit", label)
        delta = _word(entry, "delta_mask", label)
        before = _word(entry, "before", label)
        after = _word(entry, "after", label)
        if (
            name != expected_name
            or row not in allowed_rows
            or bit != expected_bit
            or delta != 1 << bit
        ):
            raise FormatIRError(f"{label} differs from pinned CiMP column grammar")
        if (row, bit) in seen:
            raise FormatIRError(f"{label} repeats a physical column bit")
        seen.add((row, bit))
        if before != current[row] or before & delta or after != before | delta:
            raise FormatIRError(f"{label} does not set exactly its claimed blank bit")
        current[row] = after
        result.append(PlanColumn(group, name, row, bit, delta, before, after))
    return tuple(result)


def _expected_columns(
    rows: Mapping[int, int], groups: list[str]
) -> tuple[PlanColumn, ...]:
    """Recreate pinned CiMP's ordered, delta-only column emission shape."""
    current = dict(rows)
    result = []
    for group, (name, allowed_rows, bit) in _COLUMNS.items():
        if group not in groups:
            continue
        delta = 1 << bit
        for row in allowed_rows:
            before = current[row]
            if before & delta:
                continue
            after = before | delta
            result.append(PlanColumn(group, name, row, bit, delta, before, after))
            current[row] = after
    return tuple(result)


def _current_column_policy_refusals(
    rows: Mapping[int, int], groups: list[str]
) -> tuple[str, ...]:
    """Report CiMP d7a2332's column preflight as source policy, not physics.

    Older producer artifacts may have used a different policy. A mismatch does
    not erase byte identity or physical-row replay; it prevents a claim that
    the plan would pass the current producer's own preflight.
    """
    selected = set(groups)
    if not selected.intersection(_COLUMNS):
        return ()
    r6, r7, r48, r49 = (rows[row] for row in (6, 7, 48, 49))
    control_set = bool((r6 | r7) & (1 << 29))
    remap_already_both = bool((r48 & r49) & (1 << 5))
    refusals = []
    if "col_ecc" in selected and control_set:
        refusals.append("col_ecc: ECC control bit 29 is set on row 6 or 7")
    if "col_row_remap" in selected and not remap_already_both:
        if control_set:
            refusals.append(
                "col_row_remap: ECC control bit 29 is set on row 6 or 7"
            )
        elif not ((r6 & r7) & (1 << 28)) and "col_ecc" not in selected:
            refusals.append(
                "col_row_remap: ECC enable bit 28 is not set on both rows "
                "and col_ecc is absent"
            )
    if "col_fp64" in selected:
        if not ((r6 & r7) & (1 << 26)):
            refusals.append("col_fp64: baseline DP selector bit 26 is incomplete")
        if (r6 ^ r7) & (1 << 27):
            refusals.append("col_fp64: DP control bit 27 is asymmetric")
    if "col_opengl" in selected and (r6 | r7) & (1 << 19):
        refusals.append("col_opengl: OpenGL control bit 19 is set")
    return tuple(refusals)


def parse_cimp_fuseplan(value: Any, baseline: DumpIR, expected_post: Any = None):
    """Parse and replay CiMP's native plan with no device or execution access.

    ``B4`` is awarded only when the independently replayed complete image
    equals a separately supplied complete expected post image.  A matching
    physical image does not validate field effects or authorize a burn.
    """
    document, source_bytes = _document_and_bytes(value)
    base_rows = _complete_main(baseline)
    # CiMP's native replay rejects every bit-5 word in its fixed FF interval,
    # including 0xffffffff.  The shared generic replay has a different
    # invalidated-row rule, so this producer-specific boundary is mandatory.
    bit5_rows = [row for row in range(222, 487) if base_rows[row] & 0x20]
    if bit5_rows:
        raise FormatIRError(
            f"CiMP baseline FF row {bit5_rows[0]} has bit 5 set; native replay refuses it"
        )
    raw_burn = document.get("burn")
    if not isinstance(raw_burn, list):
        raise FormatIRError("CiMP burn must be an array")
    targets = document.get("targets")
    if not isinstance(targets, Mapping):
        raise FormatIRError("CiMP targets must be an object of producer claims")
    if any(
        not isinstance(key, str)
        or not key
        or not isinstance(raw, str)
        or _TARGET_HEX.fullmatch(raw) is None
        for key, raw in targets.items()
    ):
        raise FormatIRError("CiMP targets differ from pinned producer hex grammar")
    analysis = document.get("analysis")
    if not isinstance(analysis, Mapping) or set(analysis) != {
        "usable_fbp",
        "fb_gib",
        "sm_count",
        "sm_per_gpc",
    }:
        raise FormatIRError("CiMP analysis differs from pinned producer shape")
    if (
        any(
            value is not None
            and (isinstance(value, bool) or not isinstance(value, (int, float)))
            for value in (
                analysis["usable_fbp"],
                analysis["fb_gib"],
                analysis["sm_count"],
            )
        )
        or not isinstance(analysis["sm_per_gpc"], list)
        or any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            for value in analysis["sm_per_gpc"]
        )
    ):
        raise FormatIRError("CiMP analysis contains non-native numeric values")
    if (
        "warnings" not in document
        or not isinstance(document["warnings"], list)
        or any(not isinstance(warning, str) for warning in document["warnings"])
    ):
        raise FormatIRError("CiMP warnings differ from pinned producer shape")
    if any(
        name not in document
        or (
            document[name] is not None
            and (not isinstance(document[name], str) or not document[name])
        )
        for name in ("uuid", "fingerprint")
    ):
        raise FormatIRError("CiMP identity claims differ from pinned producer shape")
    if document.get("sku") not in ("8gb", "10gb"):
        raise FormatIRError("CiMP sku is outside pinned source choices")
    if not isinstance(document.get("source"), str) or not document["source"]:
        raise FormatIRError("CiMP source label is missing")
    if document.get("order") not in _ORDERS:
        raise FormatIRError("CiMP order label differs from pinned producer grammar")
    groups = document.get("groups")
    if (
        not isinstance(groups, list)
        or any(
            not isinstance(group, str) or group not in _GROUP_ORDER for group in groups
        )
        or len(set(groups)) != len(groups)
    ):
        raise FormatIRError("CiMP groups differ from pinned source choices")
    # core.js exports selected groups by filtering its fixed
    # ALL_GROUP_ORDER + COLUMN_ORDER sequence. A valid-looking permutation is
    # not a native producer artifact, even if its physical rows replay.
    if groups != [group for group in _GROUP_ORDER if group in groups]:
        raise FormatIRError("CiMP groups are not in native producer order")
    _validate_selected_groups(document, groups)
    _validate_media_claims(document, groups, base_rows, baseline)
    unknown_members: list[str] = []
    records = []
    for index, entry in enumerate(raw_burn):
        label = f"CiMP burn[{index}]"
        if not isinstance(entry, Mapping) or not _BURN_KEYS <= entry.keys():
            raise FormatIRError(f"{label} lacks pinned FF record members")
        unknown_members.extend(f"{label}.{key}" for key in set(entry) - _BURN_KEYS)
        if not isinstance(entry["fields"], list) or any(
            not isinstance(item, str) or not item for item in entry["fields"]
        ):
            raise FormatIRError(f"{label} fields must be nonempty names")
        record = _normalize_plan_record(entry, "ffcalc", label)
        if record.chain not in (1, 2) or record.before is None:
            raise FormatIRError(f"{label} has non-native chain or absent old value")
        records.append(record)
    columns = _parse_columns(document.get("column_writes", []), base_rows)
    if columns != _expected_columns(base_rows, groups):
        raise FormatIRError(
            "CiMP column_writes differ from selected-group delta-only emission"
        )
    current_column_refusals = _current_column_policy_refusals(base_rows, groups)
    for index, entry in enumerate(document.get("column_writes", [])):
        unknown_members.extend(
            f"CiMP column_writes[{index}].{key}" for key in set(entry) - _COLUMN_KEYS
        )
    if not records and not columns:
        raise FormatIRError("CiMP plan has no physical operations")
    pinned_keys = {
        "sku",
        "source",
        "uuid",
        "fingerprint",
        "order",
        "groups",
        "burn",
        "targets",
        "analysis",
        "warnings",
        "allow_extended_groups",
        "allow_red_groups",
        "devid_target",
        "include_devidb",
        "column_writes",
        "media_keep_off",
        "media_sweep",
    }
    unknown_keys = sorted(set(document) - pinned_keys)
    unknown_members.extend(unknown_keys)
    unknown_members.sort()
    losses = [
        "complete expected physical post-image was not supplied",
        "CiMP targets, analysis, identity and feature effects are producer claims",
        "CiMP source identity and native policy have not been authenticated",
        "physical and electrical safety remain unverified",
    ]
    if unknown_members:
        losses.append(f"unrecognized CiMP members: {unknown_members}")
    if current_column_refusals:
        losses.append(
            "CiMP d7a2332 column preflight would refuse: "
            + "; ".join(current_column_refusals)
        )
    return _finish_plan(
        "darkmaniac7-cimp",
        "cimp-fuseplan-json-ea2878d",
        document,
        source_bytes,
        records,
        base_rows,
        expected_post,
        tuple(losses),
        {
            "complete_baseline_main": True,
            "known_operation_grammar": True,
            "native_producer_policy_verified": False,
            "cimp_d7a2332_column_policy_compatible": not current_column_refusals,
            "cimp_d7a2332_column_policy_refusals": list(current_column_refusals),
            "producer_targets_verified": False,
            "producer_identity_authenticated": False,
        },
        column_writes=columns,
        incomplete=tuple(unknown_members),
        ff_last=486,
        unknown_operation_grammar=bool(unknown_members),
    )
