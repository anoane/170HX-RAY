#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline GA100 row annotations with explicit evidence and replay limits.

Reconciles Console 2.1.2 rowinfo with XRAY's more cautious logical field map.
It labels observed words and overlaps, never a successful unlock or burn plan.
No device, MMIO, kernel helper, or writer is opened here.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from xray_console_compat import (
    MAIN_ROWS,
    P2P_HEADER,
    P2P_PLM,
    SS0_ADDRESS,
    SS0_VALUE,
    SS1_ADDRESS,
    SS1_VALUE,
    TRAP13_ACTION,
    TRAP13_DATA,
    TRAP13_HEADER,
    ConsoleCompatError,
    decode_iff,
    strict_json_loads,
)

SCHEMA = "170hx-xray-console-rowinfo-v1"
MAX_INPUT_BYTES = 32 * 1024 * 1024
SOURCE = (
    "portz3r0/pico-ga100vfi-console@"
    "d85a3fa92188ac22574c2dece28993acdbb68292:"
    "host/ga100vfi/console/rowinfo.py"
)

# Represented coordinates follow XRAY's catalog. RECONFIG is a lower-confidence
# Console/CiMP candidate. The media pair is not split into NVJPG/OFA.
FIELD_SPECS: tuple[tuple[str, str, int, int, int, int], ...] = (
    ("OPT_FBIO_DISABLE", "hbm", 1, 83, 24, 95),
    ("OPT_FBPA_DISABLE", "hbm", 1, 107, 24, 95),
    ("OPT_GPC_DISABLE", "sm_topology", 1, 131, 8, 97),
    ("OPT_NVDEC_DISABLE", "nvdec_candidate", 1, 139, 5, 90),
    ("NVJPG_OFA_CANDIDATE_BIT146", "nvjpg_ofa_pair", 1, 146, 1, 88),
    ("OPT_PES_DISABLE", "sm_topology", 1, 251, 24, 91),
    ("OPT_FBP_DISABLE", "hbm", 1, 307, 12, 98),
    ("OPT_ROP_L2_DISABLE", "hbm", 1, 319, 24, 95),
    ("OPT_NVLINK_DISABLE", "nvlink_global", 1, 368, 3, 94),
    ("NVJPG_OFA_CANDIDATE_BIT371", "nvjpg_ofa_pair", 1, 371, 1, 88),
    ("OPT_SYS_PIPE_DISABLE", "mig_pipe_candidate", 1, 372, 8, 94),
    ("OPT_PCIE_DEVIDA", "identity", 2, 593, 16, 98),
    ("OPT_PCIE_DEVIDB", "identity", 2, 609, 16, 96),
    ("OPT_DISABLE_GEN3_SPEED", "pcie", 2, 39 * 16 + 9, 1, 99),
    ("PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE", "pcie", 2, 47 * 16 + 3, 1, 97),
    ("OPT_PCIE_BOOT_GEN23_DISABLE", "pcie", 2, 49 * 16 + 6, 1, 96),
    ("OPT_PCIE_BOOT_GEN3_DISABLE", "pcie", 2, 49 * 16 + 7, 1, 96),
) + tuple(
    (f"OPT_TPC_GPC{gpc}_DISABLE", "sm_topology", 1, 187 + 8 * gpc, 8, 93)
    for gpc in range(8)
) + tuple(
    (f"OPT_TPC_GPC{gpc}_RECONFIG", "sm_reconfig_candidate", 1,
     392 + 8 * gpc, 8, 45 if gpc in (3, 4, 5, 7) else 20)
    for gpc in range(8)
)

FPF_COORDINATES = {
    (2, 21): ("OPT_SM_TTU_EN_CONTROL", "sm_ttu"),
    (3, 21): ("OPT_SM_TTU_EN_CONTROL", "sm_ttu"),
    (6, 28): ("OPT_ECC_EN", "ecc_option"),
    (7, 28): ("OPT_ECC_EN", "ecc_option"),
    (6, 27): ("OPT_SM_SPEED_SELECT_DP_CONTROL", "dp_control_candidate"),
    (7, 27): ("OPT_SM_SPEED_SELECT_DP_CONTROL", "dp_control_candidate"),
    (6, 18): ("OPT_OPENGL_EN", "opengl_option"),
    (7, 18): ("OPT_OPENGL_EN", "opengl_option"),
    (22, 19): ("OPT_VGX_EN", "vgx_option"),
    (23, 19): ("OPT_VGX_EN", "vgx_option"),
    (48, 5): ("OPT_ROW_REMAPPER_EN", "hbm_row_remapper_option"),
    (49, 5): ("OPT_ROW_REMAPPER_EN", "hbm_row_remapper_option"),
}

IFF_TARGETS = {
    SS0_ADDRESS: ("ss0_override", SS0_VALUE),
    SS1_ADDRESS: ("ss1_override", SS1_VALUE),
    P2P_PLM: ("p2p_plm", 0xFFFFFFFF),
    TRAP13_ACTION: ("factory_trap13", TRAP13_DATA),
}


class RowInfoError(ValueError):
    """Malformed or conflicting row image; no annotation is inferred."""


def _u32(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise RowInfoError(f"{label} must be a u32")
    try:
        number = int(value, 0) if isinstance(value, str) else value
    except ValueError as exc:
        raise RowInfoError(f"{label} is not an integer") from exc
    if not 0 <= number <= 0xFFFFFFFF:
        raise RowInfoError(f"{label} is outside u32")
    return number


def _rows(source: Any) -> dict[int, int]:
    pairs: Iterable[tuple[Any, Any]]
    if isinstance(source, Mapping):
        pairs = source.items()
    elif isinstance(source, Sequence) and not isinstance(source, (str, bytes)):
        pairs = enumerate(source)
    else:
        raise RowInfoError("rows must be a map or sequence")
    out: dict[int, int] = {}
    for key, raw in pairs:
        if isinstance(key, bool):
            raise RowInfoError("boolean row keys are forbidden")
        try:
            row = int(key)
        except (TypeError, ValueError) as exc:
            raise RowInfoError("row key is not a decimal index") from exc
        if not 0 <= row < MAIN_ROWS or row in out:
            raise RowInfoError(f"row {row} is outside MAIN or duplicated")
        out[row] = _u32(raw, f"row {row}")
    return out


def _capture_rows(source: Any) -> tuple[dict[int, int], str, bool]:
    if isinstance(source, Sequence) and not isinstance(source, (str, bytes)):
        return _rows(source), "caller-vector", False
    if not isinstance(source, Mapping):
        raise RowInfoError("capture must be a JSON object or row vector")
    if "cards" in source:
        raise RowInfoError("multi-card envelope requires explicit card selection")
    physical = source.get("physical_rows")
    if isinstance(physical, Mapping):
        rows = _rows(physical.get("rows"))
        passes = physical.get("passes")
        if (len(rows) != MAIN_ROWS or not isinstance(passes, list)
                or len(passes) != 2 or any(
                    len(parsed := _rows(p)) != MAIN_ROWS or parsed != rows
                    for p in passes
                )
        ):
            raise RowInfoError(
                "serialized MAIN requires exactly two complete agreeing 512-row passes"
            )
        cert = physical.get("certification")
        qualified = bool(
            physical.get("available") is True
            and physical.get("coherent") is True
            and isinstance(cert, Mapping)
            and cert.get("available") is True
            and cert.get("software_iff_redirection_excluded") is True
        )
        return rows, "xray-serialized-main", qualified
    rows = _rows(source.get("rows", {}))
    tail = _rows(source.get("tail_rows", {}))
    for row, word in tail.items():
        if row in rows and rows[row] != word:
            raise RowInfoError(f"MAIN and tail disagree at row {row}")
        rows[row] = word
    return rows, "console-split-main", False


def _field_slices(chain: int, block: int, data: int) -> list[dict[str, Any]]:
    out = []
    for name, feature, field_chain, start, width, confidence in FIELD_SPECS:
        if chain != field_chain:
            continue
        bits = [offset for offset in range(width) if (start + offset) // 16 == block]
        if not bits:
            continue
        if "RECONFIG" in name:
            gpc = int(name.split("GPC", 1)[1].split("_", 1)[0])
            confidence_reason = (
                "Console/CiMP candidate with some specimen support; exact "
                "post-reset semantics and execution remain unproven"
                if gpc in (3, 4, 5, 7) else
                "Console/CiMP stride extrapolation without a direct specimen "
                "coordinate proof; review-only"
            )
        else:
            confidence_reason = (
                "XRAY logical field map; row payload still needs live shadow replay"
            )
        out.append({
            "field": name, "feature_family": feature,
            "logical_bit_positions": bits,
            "record_bit_values": [
                (data >> ((start + offset) % 16)) & 1 for offset in bits
            ],
            "field_width": width, "full_field_in_this_row": len(bits) == width,
            "coordinate_confidence_percent": confidence,
            "confidence_reason": confidence_reason,
            "meaning": "record payload slice; not final feature state",
        })
    return out


def _delta(before: int | None, after: int) -> str:
    if before is None:
        return "baseline-absent"
    if before == after:
        return "same-word"
    if before & after == before:
        return "monotonic-bits-added-observed"
    return "nonmonotonic-view-difference"


def review_rows(source: Any, *, ff_start: int, baseline: Any = None) -> dict[str, Any]:
    """Describe complete or partial MAIN evidence without claiming effects."""
    if type(ff_start) is not int or not 0 <= ff_start < MAIN_ROWS:
        raise RowInfoError("explicit specimen FF start is required in 0..511")
    rows, source_kind, certified = _capture_rows(source)
    earlier = {} if baseline is None else _capture_rows(baseline)[0]
    full = len(rows) == MAIN_ROWS
    result: dict[str, Any] = {
        "schema": SCHEMA, "source": SOURCE,
        "input_kind": source_kind, "certified_physical_view": certified,
        "ff_start_supplied": ff_start,
        "rows_present": len(rows), "complete_main": full,
        "iff_start_observed": None, "iff_decode": "not-attempted",
        "rows": [], "feature_family_rows": {},
        "history_overlay_applied": False,
        "source_claims_functionality": False, "execution_authorized": False,
        "limitations": [
            "row words alone do not prove feature function or card health",
            "baseline, if supplied, is not same-die authenticated here",
            "the FF start is a caller-supplied specimen boundary, not a universal constant",
            "RIR corrections and software-IFF views are not replayed by this row annotation",
        ],
    }
    if not full:
        result["limitations"].append("partial MAIN: FF/IFF boundary and last-record replay unavailable")
    image = [rows[row] for row in range(MAIN_ROWS)] if full else None
    boundary = next((row for row in range(ff_start, MAIN_ROWS)
                     if image[row] != 0xFFFFFFFF and image[row] & 0x20),
                    MAIN_ROWS) if image is not None else None
    result["iff_start_observed"] = boundary
    command_by_row: dict[int, Any] = {}
    operand_by_row: dict[int, Any] = {}
    if image is not None and boundary is not None:
        try:
            commands = decode_iff(image, boundary)
            result["iff_decode"] = "complete"
            for command in commands:
                command_by_row[command.row] = command
                for row in range(command.row + 1, command.row + len(command.words)):
                    operand_by_row[row] = command
        except ConsoleCompatError as exc:
            result["iff_decode"] = "invalid"
            result["limitations"].append(f"IFF decoder refused: {exc}")

    prior_by_block: dict[tuple[int, int], dict[str, Any]] = {}
    for row in sorted(rows):
        word = rows[row]
        item: dict[str, Any] = {
            "row": row, "word": f"0x{word:08x}",
            "baseline_word": f"0x{earlier[row]:08x}" if row in earlier else None,
            "delta": _delta(earlier.get(row), word),
            "kind": "unclassified", "plane": "unknown",
            "feature_families_touched": [],
        }
        if row < ff_start:
            item.update(plane="conventional", kind="fixed-row-observation")
            columns = []
            for (at, bit), (name, family) in FPF_COORDINATES.items():
                if at != row or not word & (1 << bit):
                    continue
                was_set = bool(earlier[row] & (1 << bit)) if row in earlier else None
                columns.append({"field": name, "bit": bit,
                                "copy": "primary" if row % 2 == 0 else "redundant",
                                "state": "newly-set-observed" if was_set is False else
                                         "already-set" if was_set else "set-baseline-unknown",
                                "feature_family": family,
                                "functionality_proven": False})
            item["named_columns"] = columns
            item["feature_families_touched"] = sorted({c["feature_family"] for c in columns})
        elif boundary is None:
            item.update(plane="unknown-ff-or-iff", kind="partial-image-unclassified")
        elif row < boundary:
            item["plane"] = "ff"
            if word == 0:
                item["kind"] = "blank"
            elif word == 0xFFFFFFFF:
                item["kind"] = "invalidated"
            elif word & 0x20:
                item["kind"] = "unexpected-iff-bit"
            else:
                chain, block, data = word & 0x1F, (word >> 6) & 0x3FF, word >> 16
                item.update(chain=chain, block=block, data16=f"0x{data:04x}")
                item["kind"] = "record" if chain not in (0, 31) else "null-or-invalid-chain"
                if item["kind"] == "record":
                    slices = _field_slices(chain, block, data)
                    item["field_slices"] = slices
                    item["feature_families_touched"] = sorted({
                        field["feature_family"] for field in slices
                    })
                    old = prior_by_block.get((chain, block))
                    if old is not None:
                        old["superseded_by_row"] = row
                    prior_by_block[(chain, block)] = item
        elif row in command_by_row:
            command = command_by_row[row]
            item.update(plane="iff", kind="instruction",
                        opcode=f"0x{command.opcode:02x}",
                        address=f"0x{command.address:08x}" if command.address is not None else None,
                        operand_rows=list(range(row + 1, row + len(command.words))))
            if command.address in IFF_TARGETS and command.opcode == 0x1D:
                family, expected = IFF_TARGETS[command.address]
                item["known_target"] = family
                item["known_value_pattern"] = command.words[1] == expected
                item["feature_families_touched"] = [family]
                if command.address == TRAP13_ACTION:
                    item["factory_pattern"] = command.words == (TRAP13_HEADER, TRAP13_DATA)
                elif command.address == P2P_PLM:
                    item["p2p_pattern"] = command.words == (P2P_HEADER, 0xFFFFFFFF)
        elif row in operand_by_row:
            item.update(plane="iff", kind="operand",
                        instruction_row=operand_by_row[row].row)
        else:
            item.update(plane="iff", kind="unparsed-instruction-region")
        result["rows"].append(item)

    by_feature: dict[str, list[int]] = {}
    for item in result["rows"]:
        for family in item["feature_families_touched"]:
            by_feature.setdefault(family, []).append(item["row"])
    result["feature_family_rows"] = by_feature
    return result


def _write_new_output(path: Path, rendered: str, inputs: Sequence[Path]) -> None:
    """Create one private report without replacing any evidence path."""
    if path.is_symlink():
        raise RowInfoError("output must be a new regular path, not a symlink")
    target = path.resolve(strict=False)
    if any(target == source.resolve(strict=True) for source in inputs):
        raise RowInfoError("output aliases an input or baseline evidence file")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(rendered)
        stream.flush()
        os.fsync(stream.fileno())


def _read_document(path: Path) -> Any:
    """Admit one bounded, stable regular JSON file without following a link."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) |
                 getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_INPUT_BYTES:
            raise RowInfoError("input must be a bounded regular file")
        data = os.read(fd, MAX_INPUT_BYTES + 1)
        after = os.fstat(fd)
        if (len(data) > MAX_INPUT_BYTES or len(data) != before.st_size or
                (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) !=
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
            raise RowInfoError("input changed or exceeded its byte bound")
    finally:
        os.close(fd)
    try:
        return strict_json_loads(data.decode("utf-8"))
    except UnicodeError as exc:
        raise RowInfoError("input is not UTF-8 JSON") from exc


def _selected_identity(capture: Any) -> dict[str, Any]:
    if not isinstance(capture, Mapping):
        return {}
    raw = capture.get("card")
    if not isinstance(raw, Mapping):
        return {}
    keys = ("domain_bdf", "uuid", "serial", "device", "subsystem_device")
    return {key: raw[key] for key in keys
            if key in raw and isinstance(raw[key], (str, int))
            and not isinstance(raw[key], bool)}


def _select_card(payload: Any, index: int | None, label: str) -> tuple[Any, int | None]:
    if isinstance(payload, Mapping) and "cards" in payload:
        cards = payload["cards"]
        if not isinstance(cards, list):
            raise RowInfoError(f"{label}.cards must be a list")
        if index is None:
            raise RowInfoError(f"{label} multi-card envelope requires explicit card index")
        if not 0 <= index < len(cards):
            raise RowInfoError(f"{label} card index is outside the envelope")
        if not isinstance(cards[index], Mapping):
            raise RowInfoError(f"{label} selected card is not an object")
        return cards[index], index
    if index is not None:
        raise RowInfoError(f"{label} card index was given for a single-card artifact")
    return payload, None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--card-index", type=int,
                        help="required zero-based card index for an XRAY cards[] envelope")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--baseline-card-index", type=int,
                        help="required separate index if baseline is a cards[] envelope")
    parser.add_argument("--ff-start", type=int, required=True,
                        help="specimen-specific FF start, never a universal allocation claim")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        source = _read_document(args.input)
        baseline = (_read_document(args.baseline)
                    if args.baseline else None)
        selected, source_index = _select_card(source, args.card_index, "input")
        baseline_selected, baseline_index = (
            _select_card(baseline, args.baseline_card_index, "baseline")
            if args.baseline else (None, None)
        )
        source_identity = _selected_identity(selected)
        baseline_identity = _selected_identity(baseline_selected)
        for key in source_identity.keys() & baseline_identity.keys():
            if source_identity[key] != baseline_identity[key]:
                raise RowInfoError(f"baseline {key} differs from selected input card")
        report = review_rows(selected, ff_start=args.ff_start,
                             baseline=baseline_selected)
        report["evidence_selection"] = {
            "card_index": source_index,
            "card_identity_claim": source_identity,
            "baseline_card_index": baseline_index,
            "baseline_identity_claim": baseline_identity,
            "identity_authenticated_by_this_review": False,
        }
        rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.output:
            inputs = [args.input] + ([args.baseline] if args.baseline else [])
            _write_new_output(args.output, rendered, inputs)
        else:
            print(rendered, end="")
    except (RowInfoError, ConsoleCompatError, OSError) as exc:
        parser.exit(2, f"refused: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
