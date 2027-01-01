#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline GA100 startup, P2P and runtime topology observation.

This module never opens a device. In particular, FBPA I1500 DATA is a
read-to-advance latch in XRAY's register catalog; supplied samples must be
labelled as stateful maintenance evidence and are never gathered by this code.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from xray_console_compat import (
    MAIN_ROWS,
    P2P_HEADER,
    P2P_PLM,
    TRAP13_ACTION,
    TRAP13_DATA,
    TRAP13_HEADER,
    ConsoleCompatError,
    decode_iff,
    iff_boundary,
)

SCHEMA = "170hx-xray-console-observation-v1"
STACKS = (
    ("A", (0, 2)), ("B", (3, 5)), ("C", (7, 9)),
    ("D", (8, 10)), ("E", (1, 4)), ("F", (6, 11)),
)
FBPA_BASE = 0x00900000
FBPA_STRIDE = 0x4000
FBPA_CFG1 = 0x204
FBPA_DATA = 0x3CBC


def _u32(value: Any) -> int | None:
    if isinstance(value, (bool, float)):
        return None
    try:
        number = int(value, 0) if isinstance(value, str) else int(value)
    except (TypeError, ValueError):
        return None
    return number if 0 <= number <= 0xFFFFFFFF else None


def _row_map(source: Any) -> dict[int, int]:
    pairs: Iterable[tuple[Any, Any]]
    if isinstance(source, Mapping):
        pairs = source.items()
    elif isinstance(source, (list, tuple)):
        pairs = enumerate(source)
    else:
        return {}
    result: dict[int, int] = {}
    for key, raw in pairs:
        try:
            row = int(key)
        except (TypeError, ValueError):
            continue
        word = _u32(raw)
        if 0 <= row < MAIN_ROWS and word is not None:
            result[row] = word
    return result


def _complete_main_source(source: Any) -> bool:
    """Require every physical row once, with no discarded source entries."""
    return (isinstance(source, (Mapping, list, tuple))
            and len(source) == MAIN_ROWS
            and len(_row_map(source)) == MAIN_ROWS)


def _main_image(capture: Mapping[str, Any]) -> tuple[dict[int, int], str, list[str]]:
    physical = capture.get("physical_rows")
    if isinstance(physical, Mapping):
        source_rows = physical.get("rows")
        rows = _row_map(source_rows)
        reasons = []
        if physical.get("available") is not True or physical.get("coherent") is not True:
            reasons.append("physical MAIN capture is unavailable or incoherent")
        if not _complete_main_source(source_rows):
            reasons.append("complete 512-row MAIN source is absent or ambiguous")
        passes = physical.get("passes")
        if (not isinstance(passes, list) or len(passes) != 2
                or any(not _complete_main_source(item) for item in passes)):
            reasons.append("two complete row passes are absent")
        elif any(_row_map(item) != rows for item in passes):
            reasons.append("row passes disagree")
        cert = physical.get("certification")
        if not isinstance(cert, Mapping) or not (
            cert.get("available") is True
            and cert.get("two_passes_in_one_helper_serialized_ioctl_transaction") is True
            and cert.get("software_iff_redirection_excluded") is True
        ):
            reasons.append("serialized two-pass physical-view certification is incomplete")
        return rows, "xray-serialized-main", reasons

    rows = _row_map(capture.get("rows"))
    tail = _row_map(capture.get("tail_rows"))
    if tail:
        # Console stores the startup suffix separately. A conflicting duplicate
        # is ambiguous rather than silently replaced.
        conflict = [row for row, word in tail.items() if row in rows and rows[row] != word]
        if conflict:
            return rows, "console-split-main", ["MAIN/tail duplicate rows disagree"]
        rows.update(tail)
    return rows, "console-split-main", ["source has no XRAY serialized two-pass certification"]


def review_startup_p2p(capture: Mapping[str, Any]) -> dict[str, Any]:
    """Classify exact P2P IFF pairs in a complete observed 512-row image.

    This classification is descriptive. It never grants programming authority.
    """
    rows, source, reasons = _main_image(capture)
    startup_present = sum(row in rows for row in range(488, MAIN_ROWS))
    result: dict[str, Any] = {
        "source": source,
        "rows_present": len(rows),
        "startup_rows_present": startup_present,
        "startup_rows_expected": 24,
        "complete_main": len(rows) == MAIN_ROWS,
        "certified_two_pass_physical_view": not reasons,
        "p2p_state": "undetermined",
        "p2p_rows": [],
        "iff_start": None,
        "reasons": list(reasons),
        "write_authority": False,
    }
    if source == "xray-serialized-main" and any(
        reason in reasons for reason in (
            "physical MAIN capture is unavailable or incoherent",
            "complete 512-row MAIN source is absent or ambiguous",
            "two complete row passes are absent",
            "row passes disagree",
        )
    ):
        return result
    if len(rows) != MAIN_ROWS:
        result["reasons"].append("complete 512-row MAIN image is required for IFF replay")
        return result
    image = [rows[row] for row in range(MAIN_ROWS)]
    try:
        start = iff_boundary(image)
        commands = decode_iff(image, start)
    except ConsoleCompatError as exc:
        result["reasons"].append(f"IFF decode refused: {exc}")
        return result
    result["iff_start"] = start
    hit = [command for command in commands
           if command.address in (P2P_PLM, TRAP13_ACTION)]
    if not hit:
        result["p2p_state"] = "absent"
    elif len(hit) != 1:
        result["p2p_state"] = "ambiguous"
        result["reasons"].append("multiple P2P/TRAP13 IFF commands")
    else:
        command = hit[0]
        result["p2p_rows"] = list(range(command.row, command.row + len(command.words)))
        if command.words == (P2P_HEADER, 0xFFFFFFFF):
            result["p2p_state"] = "burned-pattern-observed"
        elif command.words == (TRAP13_HEADER, TRAP13_DATA):
            result["p2p_state"] = "factory-pattern-observed"
        else:
            result["p2p_state"] = "other"
    return result


def _registers(capture: Mapping[str, Any]) -> Mapping[str, Any]:
    registers = capture.get("registers")
    return registers if isinstance(registers, Mapping) else {}


def _register_u32(registers: Mapping[str, Any], name: str) -> int | None:
    entry = registers.get(name)
    if isinstance(entry, Mapping):
        if entry.get("status") not in (None, "ok"):
            return None
        entry = entry.get("raw", entry.get("value"))
    return _u32(entry)


def review_sm_count(capture: Mapping[str, Any]) -> dict[str, Any]:
    """Cross-check effective TPC status with the effective GPC disable mask."""
    registers = _registers(capture)
    words = [_register_u32(registers, f"STATUS_OPT_TPC_GPC{index}")
             for index in range(8)]
    gpc = _register_u32(registers, "STATUS_OPT_GPC")
    result: dict[str, Any] = {
        "status": "unavailable", "effective_sm_count": None,
        "raw_tpc_only_sm_count": None, "effective_gpc_mask": None,
        "per_gpc": [], "matches_xray_topology": None,
        "reason": "complete effective GPC and TPC status is required",
    }
    if gpc is None or gpc > 0xFF or any(word is None or word > 0xFF for word in words):
        return result
    tpc_words = [int(word) for word in words if word is not None]
    per_gpc: list[dict[str, Any]] = []
    for index, word in enumerate(tpc_words):
        enabled = not bool(gpc & (1 << index))
        per_gpc.append({"gpc": index, "enabled": enabled,
                        "disabled_tpc_mask": f"0x{word:02x}",
                        "effective_sms": (8 - bin(word).count("1")) * 2 if enabled else 0})
    count = sum(item["effective_sms"] for item in per_gpc)
    result.update(status="tpc-gpc-estimate", effective_sm_count=count,
                  raw_tpc_only_sm_count=sum((8 - bin(word).count("1")) * 2
                                            for word in tpc_words),
                  effective_gpc_mask=f"0x{gpc:02x}", per_gpc=per_gpc,
                  reason="GPC/TPC effective status omits PES closure and per-SM health")
    topology = capture.get("ga100_topology_analysis")
    if isinstance(topology, Mapping):
        compute = topology.get("compute")
        if isinstance(compute, Mapping):
            layers = compute.get("layers")
            effective = layers.get("effective") if isinstance(layers, Mapping) else None
            if isinstance(effective, Mapping):
                expected = effective.get("sms")
                if (effective.get("assessable") is True
                        and not topology.get("invariant_violations")
                        and isinstance(expected, int)
                        and not isinstance(expected, bool)):
                    result["matches_xray_topology"] = expected == count
                    if expected == count:
                        result["status"] = "cross-checked-effective-count"
                        result["reason"] = (
                            "GPC/TPC estimate agrees with full XRAY PES closure; "
                            "per-SM health remains unproven"
                        )
                    else:
                        result["status"] = "disagreement"
                        result["reason"] = "effective status count disagrees with XRAY topology analysis"
    return result


def review_stack_temperatures(
    capture: Mapping[str, Any], samples: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Decode supplied I1500 latch samples only; no MMIO or ioctl operations."""
    if not isinstance(samples, Mapping) or samples.get("access_level") != "stateful-maintenance":
        return {"status": "not-sampled", "stacks": [],
                "reason": "FBPA I1500 DATA is read-to-advance; explicit maintenance-level samples required"}
    card = capture.get("card")
    bdf = card.get("domain_bdf") if isinstance(card, Mapping) else capture.get("bdf")
    if not isinstance(bdf, str) or samples.get("domain_bdf") != bdf:
        return {"status": "identity-mismatch", "stacks": [],
                "reason": "maintenance samples require the capture's exact domain BDF"}
    raw = samples.get("registers")
    if not isinstance(raw, Mapping):
        return {"status": "invalid-samples", "stacks": [],
                "reason": "maintenance samples have no register map"}
    observed = _registers(capture)
    stacks = []
    for letter, (f0, f1) in STACKS:
        candidate = None
        for index in sorted((2 * f0, 2 * f0 + 1, 2 * f1, 2 * f1 + 1)):
            cfg1 = _register_u32(observed, f"FBPA{index:02d}_CFG1")
            if cfg1 is None or cfg1 & 0xFFFF0000 == 0xBADF0000:
                continue
            data = _register_u32(raw, f"FBPA{index:02d}_I1500_DATA")
            if data is None:
                continue
            hi = data >> 24
            candidate = {"fbpa": index,
                         "temperature_c_candidate": hi if 0 < hi < 128 else None,
                         "raw": f"0x{data:08x}",
                         "status": "candidate" if 0 < hi < 128 else "invalid-latch-byte"}
            break
        stacks.append({"stack": letter, "sample": candidate})
    return {"status": "maintenance-samples-reviewed", "stacks": stacks,
            "reason": "latched values can be stale; no refresh or sensor calibration is proven"}


def review_card(capture: Mapping[str, Any], *,
                stateful_samples: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {"schema": SCHEMA, "startup_p2p": review_startup_p2p(capture),
            "sm_count": review_sm_count(capture),
            "stack_temperatures": review_stack_temperatures(capture, stateful_samples),
            "access": "offline-only", "execution_authorized": False}


def review_document(capture: Mapping[str, Any], *,
                    stateful_samples: Mapping[str, Any] | None = None) -> dict[str, Any]:
    cards = capture.get("cards")
    if isinstance(cards, list):
        by_bdf: dict[str, Mapping[str, Any]] = {}
        duplicates: set[str] = set()
        sample_cards = stateful_samples.get("cards") if isinstance(stateful_samples, Mapping) else None
        if isinstance(sample_cards, list):
            for sample in sample_cards:
                if not isinstance(sample, Mapping):
                    continue
                bdf = sample.get("domain_bdf")
                if not isinstance(bdf, str):
                    continue
                if bdf in by_bdf:
                    duplicates.add(bdf)
                else:
                    by_bdf[bdf] = sample
            for bdf in duplicates:
                by_bdf.pop(bdf, None)

        def card_result(card: Mapping[str, Any]) -> dict[str, Any]:
            identity = card.get("card")
            bdf = identity.get("domain_bdf") if isinstance(identity, Mapping) else None
            return {"card": identity,
                    "observation": review_card(
                        card,
                        stateful_samples=by_bdf.get(bdf) if isinstance(bdf, str) else None,
                    )}

        return {"schema": SCHEMA, "cards": [
            card_result(card)
            for card in cards if isinstance(card, Mapping)
        ], "access": "offline-only", "execution_authorized": False}
    return review_card(capture, stateful_samples=stateful_samples)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True,
                        help="XRAY capture or Console dump JSON")
    parser.add_argument("--stateful-samples", type=Path,
                        help="optional separately acquired maintenance-level latch JSON")
    parser.add_argument("--output", type=Path, help="write review JSON here")
    args = parser.parse_args(argv)
    capture = json.loads(args.input.read_text(encoding="utf-8"))
    samples = (json.loads(args.stateful_samples.read_text(encoding="utf-8"))
               if args.stateful_samples else None)
    if not isinstance(capture, Mapping):
        parser.error("input root must be a JSON object")
    result = review_document(capture, stateful_samples=samples)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
