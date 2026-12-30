#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline, source-pinned review of console 2.0 grouped master-plan JSON.

This module validates the plan's binding and record grammar.  It intentionally
does not convert a UI confidence label into physical evidence or write access.
"""

from __future__ import annotations

import copy
import hashlib
import re
import struct
from collections.abc import Mapping, Sequence
from typing import Any

from xray_console_compat import (
    COLUMN_ALLOWLIST,
    SS0_ADDRESS,
    SS1_ADDRESS,
    SS_OVERRIDE_ROWS,
    strict_json_loads,
)

# The console serializes ColumnField.undo_bit, which is not always the
# adjacent data/control bit in COLUMN_ALLOWLIST. TTU and DP burn their
# declared undo/control bit; RCHK adjacency remains checked separately.
CONSOLE_SOURCE_UNDO_BITS = {
    "OPT_ECC_EN": 29,
    "OPT_ROW_REMAPPER_EN": None,
    "OPT_SM_TTU_EN_CONTROL": 21,
    "OPT_SM_SPEED_SELECT_DP_CONTROL": 27,
    "OPT_OPENGL_EN": 19,
    "OPT_VGX_EN": 20,
}

SOURCE_COMMIT = "160ae9a518e1b96299ed14c429a21f5ecf0de369"
_BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\Z")
_KIND = {
    "fpf-columns": "direct",
    "fpf-extra-opengl": "direct",
    "fpf-extra-vgx": "direct",
    "ff-chain1": "ff",
    "ff-chain2": "ff",
    "iff-ss": "iff",
    "iff-retarget-p2p": "iff_patch",
}
_ORDER = tuple(_KIND)
_REQUIRED = {"fpf-columns", "ff-chain1", "ff-chain2", "iff-ss", "iff-retarget-p2p"}


class MasterPlanError(ValueError):
    """The grouped artifact is malformed or disagrees with its supplied image."""


def _uint(value: object, bits: int, name: str) -> int:
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise MasterPlanError(f"{name} must be an unsigned {bits}-bit integer")
    return value


def _rows(rows: Sequence[int]) -> tuple[int, ...]:
    if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes)) or len(rows) != 512:
        raise MasterPlanError("a complete 512-word MAIN image is required")
    return tuple(_uint(word, 32, f"MAIN row {i}") for i, word in enumerate(rows))


def _trust(trusted_rows: Sequence[bool]) -> tuple[bool, ...]:
    if (not isinstance(trusted_rows, Sequence)
            or isinstance(trusted_rows, (str, bytes)) or len(trusted_rows) != 512):
        raise MasterPlanError("a 512-entry explicit row-trust vector is required")
    if any(type(value) is not bool for value in trusted_rows):
        raise MasterPlanError("row-trust entries must be booleans")
    return tuple(trusted_rows)


def _entry(entry: object, kind: str, baseline: Sequence[int],
           iff_start: int) -> dict[str, Any]:
    if not isinstance(entry, Mapping) or entry.get("kind") != kind:
        raise MasterPlanError("group entry has a missing or mismatched kind")
    row_obj = entry.get("row")
    synthetic = bool(entry.get("synthetic") or entry.get("zero_record"))
    if row_obj is None and not (kind == "ff" and synthetic):
        raise MasterPlanError("only an explicitly synthetic FF entry may lack a row")
    row = None if row_obj is None else _uint(row_obj, 9, "entry row")
    if row is not None and row >= 512:
        raise MasterPlanError("entry row exceeds MAIN")
    result: dict[str, Any] = {
        "kind": kind, "row": row, "synthetic": synthetic,
        "source_metadata": copy.deepcopy({
            key: value for key, value in entry.items()
            if key not in ("kind", "row", "before", "after", "word", "chain",
                           "block", "delta_bit", "rows", "rchk_columns", "undo_bit")
        }),
        "source_confidence_imported_as_evidence": False,
        "execution_eligible": False,
    }
    if kind == "direct":
        assert row is not None
        bit = _uint(entry.get("delta_bit"), 5, "direct delta_bit")
        field = entry.get("field")
        if not isinstance(field, str) or COLUMN_ALLOWLIST.get((row, bit), (None,))[0] != field:
            raise MasterPlanError("direct column is not in the source-pinned allowlist")
        before = _uint(entry.get("before"), 32, "direct before")
        after = _uint(entry.get("after"), 32, "direct after")
        if before != baseline[row] or after != before | 1 << bit or before == after:
            raise MasterPlanError("direct column baseline or single-bit transition differs")
        pair = entry.get("rows")
        if pair != [row, row ^ 1]:
            raise MasterPlanError("direct column mirror-pair rows differ")
        col = row * 32 + bit
        if entry.get("rchk_columns") != [col, col ^ 1]:
            raise MasterPlanError("direct column RCHK adjacency differs")
        expected_undo = CONSOLE_SOURCE_UNDO_BITS[field]
        if entry.get("undo_bit") != expected_undo:
            raise MasterPlanError("direct column adjacent control bit differs")
        result.update(field=field, delta_bit=bit, before=before, after=after)
    elif kind == "ff":
        chain = _uint(entry.get("chain"), 5, "FF chain")
        block = _uint(entry.get("block"), 10, "FF block")
        before = _uint(entry.get("before"), 16, "FF before")
        after = _uint(entry.get("after"), 16, "FF after")
        word = _uint(entry.get("word"), 32, "FF word")
        if word != (after << 16) | (block << 6) | chain:
            raise MasterPlanError("FF packed word differs from chain/block/target")
        if row is not None and (not 222 <= row < iff_start or baseline[row] != 0):
            raise MasterPlanError("FF append row is occupied or outside source window")
        if row is None and (not synthetic or after != 0):
            raise MasterPlanError("unplaced FF entry is not a zero-record proposal")
        result.update(chain=chain, block=block, before=before, after=after, word=word)
    elif kind == "iff":
        assert row is not None
        word = _uint(entry.get("word"), 32, "IFF word")
        if row not in SS_OVERRIDE_ROWS or word != SS_OVERRIDE_ROWS[row]:
            raise MasterPlanError("IFF SS entry differs from conditioned four-word tuple")
        if baseline[row] != 0 or iff_start != 488:
            raise MasterPlanError("IFF SS proposal lacks blank 484-487/start-488 state")
        if entry.get("feature") != "ss_override":
            raise MasterPlanError("IFF SS tuple has wrong feature")
        expected_address = SS0_ADDRESS if row < 486 else SS1_ADDRESS
        expected_role = "WRITE_DW header" if row % 2 == 0 else "data"
        if entry.get("address") != expected_address or entry.get("role") != expected_role:
            raise MasterPlanError("IFF SS tuple address or role differs")
        result.update(word=word, address=entry.get("address"), role=entry.get("role"))
    else:
        assert row is not None
        before = _uint(entry.get("before"), 32, "IFF patch before")
        after = _uint(entry.get("after"), 32, "IFF patch after")
        if row < iff_start or baseline[row] != before or before == after:
            raise MasterPlanError("IFF patch baseline or active window differs")
        result.update(before=before, after=after, physical_effect="unverified")
    return result


def review_master_plan(payload: Mapping[str, Any] | str | bytes,
                       main_rows: Sequence[int], *,
                       trusted_rows: Sequence[bool]) -> dict[str, Any]:
    """Return typed review; reject digest/grammar mismatch, never authorize writes."""
    if isinstance(payload, (str, bytes)):
        payload = strict_json_loads(payload)
    if not isinstance(payload, Mapping):
        raise MasterPlanError("master plan must be a JSON object")
    baseline = _rows(main_rows)
    trust = _trust(trusted_rows)
    bdf = payload.get("bdf")
    if not isinstance(bdf, str) or _BDF.fullmatch(bdf) is None:
        raise MasterPlanError("master plan has no canonical BDF")
    digest = hashlib.sha256(struct.pack("<512I", *baseline)).hexdigest()
    if payload.get("source_sha256") != digest:
        raise MasterPlanError("master plan source digest differs from supplied MAIN")
    iff_start = _uint(payload.get("iff_start"), 10, "IFF start")
    if not 222 < iff_start <= 488:
        raise MasterPlanError("IFF start is outside the source planner window")
    observed_boundary = next(
        (index for index in range(222, 512)
         if baseline[index] != 0xFFFFFFFF and baseline[index] & 0x20), 512,
    )
    if observed_boundary != iff_start:
        raise MasterPlanError("IFF start differs from the physical row image")
    groups = payload.get("groups")
    if not isinstance(groups, list):
        raise MasterPlanError("master plan groups must be a list")
    names = [g.get("id") if isinstance(g, Mapping) else None for g in groups]
    if (any(not isinstance(name, str) for name in names)
            or len(names) != len(set(names)) or not _REQUIRED <= set(names)
            or any(name not in _KIND for name in names)
            or names != sorted(names, key=_ORDER.index)):
        raise MasterPlanError("master plan group IDs, order or coverage differ")
    occupied = [index for index in range(222, iff_start) if baseline[index]]
    free_start = max(occupied, default=221) + 1
    free_count = iff_start - free_start
    if payload.get("free_rows") != free_count:
        raise MasterPlanError("master plan free-row count differs from the MAIN suffix")
    out_groups: list[dict[str, Any]] = []
    referenced: set[int] = set()
    direct_bits: set[tuple[int, int]] = set()
    synthetic: list[dict[str, int]] = []
    for group in groups:
        assert isinstance(group, Mapping)
        group_id = group["id"]
        kind = _KIND[group_id]
        if group.get("kind") != kind:
            raise MasterPlanError("master plan group kind differs")
        entries = group.get("entries")
        if not isinstance(entries, list):
            raise MasterPlanError("master plan group entries must be a list")
        decoded = []
        # Source make_plan rebases selected columns in order within one
        # fpf-columns group. Each optional extra group is generated by its
        # own make_plan call against the unchanged captured MAIN image.
        group_image = list(baseline)
        for entry in entries:
            item = _entry(entry, kind, group_image, iff_start)
            if kind == "direct":
                assert item["row"] is not None
                key = item["row"], item["delta_bit"]
                if key in direct_bits:
                    raise MasterPlanError("master plan repeats a direct column bit")
                direct_bits.add(key)
                group_image[item["row"]] = item["after"]
            decoded.append(item)
        for item in decoded:
            if item["row"] is not None:
                if item["row"] in referenced and kind not in ("direct",):
                    raise MasterPlanError("master plan repeats a physical row")
                referenced.add(item["row"])
            if item["synthetic"]:
                synthetic.append({"chain": item["chain"], "block": item["block"]})
        out_groups.append({
            "id": group_id, "kind": kind, "blocked": group.get("blocked"),
            "reason": group.get("reason"), "refusals": copy.deepcopy(group.get("refusals")),
            "source_metadata": copy.deepcopy({key: value for key, value in group.items()
                                              if key not in ("id", "kind", "entries")}),
            "entries": decoded,
        })
    ss_rows = [item["row"] for group in out_groups if group["id"] == "iff-ss"
               for item in group["entries"]]
    if ss_rows and ss_rows != [484, 485, 486, 487]:
        raise MasterPlanError("IFF SS tuple must contain all four ordered words")
    untrusted = [row for row in sorted(referenced | set(range(iff_start, 512)))
                 if not trust[row]]
    return {
        "schema": "170hx-xray-console-master-plan-review-v1",
        "source_commit": SOURCE_COMMIT,
        "bdf": bdf,
        "source_sha256": digest,
        "iff_start": iff_start,
        "groups": out_groups,
        "source_refusals": copy.deepcopy(payload.get("refusals")),
        "source_features": copy.deepcopy(payload.get("features")),
        "source_selected": copy.deepcopy(payload.get("selected")),
        "source_requested_features": copy.deepcopy(payload.get("requested_features")),
        "untrusted_referenced_or_iff_rows": untrusted,
        "synthetic_whole_block_zero_records": synthetic,
        "exact_current_planning_eligible": False,
        "execution_eligible": False,
        "reason": (
            "This is a digest-bound review of third-party grouping, not a live or "
            "signed native plan. Confidence labels and synthetic zero blocks "
            "are not physical evidence; IFF row trust is retained explicitly."
        ),
    }
