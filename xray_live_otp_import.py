#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Typed console/CiMP burn-intent review and experimental OTP transactions.

A third-party queue is never execution authority. Exact-card, signed,
two-person, interactive transactions remain physically unqualified; this
module cannot certify a card's post-cold behavior or remove the userspace BAR
ownership race.
"""

from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import json
import os
import struct
import subprocess  # nosec B404
import sys
import time
import uuid
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path
from typing import Any

import otp_vfi_append as otp
from xray_console_compat import (COLUMN_ALLOWLIST, SS_OVERRIDE_ROWS,
                                 never_write_reason, strict_json_loads)
from xray_console_master_plan import review_master_plan
from xray_inforom_apply import InfoRomApplyError, _host_lock

CONSOLE_COMMIT = "160ae9a518e1b96299ed14c429a21f5ecf0de369"
CIMP_COMMIT = "00ae163296bfd2f23e58e493fc73ee523fb99a0b"
DALZYU_COMMIT = "f342d996c02b63a09430febb7a725c271ef13591"
SCHEMA = "170hx-xray-upstream-typed-otp-intent-v1"
CANONICAL_TRUST_STORE = "/etc/170hx-xray/typed-otp-trust.json"
HOST_LIVE_LOCK = Path("/run/lock/170hx-xray-live.lock")
SOURCE_VARIANTS = ("console", "cimp")


def _reject_never_write(op: dict[str, Any]) -> None:
    plane = op.get("plane")
    kind = "direct" if plane == "fpf" else plane if isinstance(plane, str) else "unknown"
    reason = never_write_reason(op.get("row"), op.get("after", 0), kind)
    if reason is not None:
        raise TypedOtpImportError(reason)
GPIO_REG, GPIO_TRIGGER, GPIO_MASK = 0xD65C, 0xD604, 0x30FF
GPIO_POLL_SECONDS = 2.0
CIMP_COLUMN_GROUPS = {
    "col_fp64": ("OPT_SM_SPEED_SELECT_DP_CONTROL", (6, 7), 27),
    "col_ecc": ("OPT_ECC_EN", (6, 7), 28),
    "col_row_remap": ("OPT_ROW_REMAPPER_EN", (48, 49), 5),
    "col_opengl": ("OPT_OPENGL_EN", (6, 7), 18),
}
CIMP_RED_FF_GROUPS = frozenset(("speed_select", "reconfig", "nvlink", "a100_devid"))
CIMP_FIELD_GROUPS = {
    **{field: "compute" for field in ("gpc_disable", "pes_disable")},
    **{field: "memory" for field in ("fbio_disable", "fbpa_disable",
                                   "fbp_disable", "rop_l2_disable")},
    **{field: "pcie" for field in ("disable_gen3_speed_bit9",
                                 "pcie_magic_gen4_dis",
                                 "pcie_boot_gen23_dis", "pcie_boot_gen3_dis")},
    **{field: "nvjpg_ofa" for field in ("nvjpg_ofa_bit146",
                                       "nvjpg_ofa_bit371")},
    "nvdec_disable": "nvdec", "sys_pipe_disable": "sys_pipe",
    "speed_select_o78": "speed_select", "speed_select_o79": "speed_select",
    "nvlink_disable": "nvlink", "pcie_devida": "a100_devid",
    "pcie_devidb": "a100_devid",
    **{f"tpc_gpc{index}_disable": "compute" for index in range(8)},
    **{f"reconfig_gpc{index}": "reconfig" for index in range(8)},
}
CIMP_REQUIRED_REGS = frozenset((
    "GPC_DISABLE", "PES_DISABLE", "FBP_DISABLE", "FBP_R_820368",
    "FBIO_DISABLE", "ROP_L2_DISABLE", "GPC_DEFECTIVE", "PES_DEFECTIVE",
    "FBP_DEFECTIVE", "FBPA_DEFECTIVE", "FBIO_DEFECTIVE",
    "ROP_L2_DEFECTIVE", "OPT_DISABLE_GEN3_SPEED",
    "OPT_PCIE_MAGIC_BITS_D", "OPT_PCIE_BOOT_GEN23_DIS",
    "OPT_PCIE_BOOT_GEN3_DIS", "DSOV", "CRC_STATUS", "DEBUGCTRL",
    "FUSECTRL", "PMC_BOOT_0", "IFF_RECORD",
))
CIMP_REQUIRED_WATCH = frozenset((
    "PMC_BOOT_0", "DSOV", "CRC_STATUS", "DEBUGCTRL", "IFF_RECORD",
    "GPC_STATUS", "FBP_STATUS",
)) | (CIMP_REQUIRED_REGS - {"FUSECTRL"}) | frozenset(
    f"{name}_{index}" for name in ("TPC_DISABLE", "TPC_DEFECTIVE",
                                     "TPC_STATUS") for index in range(8))

# The console's intermediate-record gate checks *all* disable fields touched
# by a 16-bit FF block, including FBPA bits 21..23 that share GPC block 8.
# Coordinates are GA100 FF global bit starts and live DEFECTIVE mirrors.
CONSOLE_FF_DEFECT_FIELDS: tuple[tuple[str, int, int, int], ...] = (
    ("FBIO_DISABLE", 83, 24, 0x8205D4),
    ("FBPA_DISABLE", 107, 24, 0x8205D0),
    ("GPC_DISABLE", 131, 8, 0x8205C4),
    ("TPC_GPC0_DISABLE", 187, 8, 0x8205C8),
    ("TPC_GPC1_DISABLE", 195, 8, 0x820508),
    ("TPC_GPC2_DISABLE", 203, 8, 0x82050C),
    ("TPC_GPC3_DISABLE", 211, 8, 0x820514),
    ("TPC_GPC4_DISABLE", 219, 8, 0x820564),
    ("TPC_GPC5_DISABLE", 227, 8, 0x8205AC),
    ("TPC_GPC6_DISABLE", 235, 8, 0x820B84),
    ("TPC_GPC7_DISABLE", 243, 8, 0x820B80),
    ("PES_DISABLE", 251, 24, 0x820698),
    ("FBP_DISABLE", 307, 12, 0x8205CC),
    ("ROP_L2_DISABLE", 319, 24, 0x8205E8),
    ("NVLINK_DISABLE", 368, 3, 0x82068C),
    ("SYS_PIPE_DISABLE", 372, 8, 0x8203AC),
)
CONSOLE_FF_KNOWN_SPANS = {
    1: ((83, 24), (107, 24), (131, 8), (139, 5), (146, 1),
        (251, 24), (307, 12), (319, 24), (368, 3), (371, 1),
        (372, 8), *((187 + 8 * index, 8) for index in range(8)),
        *((392 + 8 * index, 8) for index in range(8))),
    2: ((47 * 16 + 3, 1), (49 * 16 + 6, 2), (593, 16),
        (609, 16), (1248, 24)),
}
CONSOLE_FF_KNOWN_BLOCKS = {
    (chain, block)
    for chain, spans in CONSOLE_FF_KNOWN_SPANS.items()
    for start, width in spans
    for block in range(start // 16, (start + width - 1) // 16 + 1)
}


class TypedOtpImportError(ValueError):
    """An upstream artifact cannot be safely represented by this importer."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _main(path: Path) -> list[int]:
    data = path.read_bytes()
    if len(data) != 2048:
        raise TypedOtpImportError("MAIN must be exactly 2048 bytes (512 u32le rows)")
    return list(struct.unpack("<512I", data))


def _trust(path: Path) -> list[bool]:
    data = path.read_bytes()
    if len(data) != 512 or any(value not in (0, 1) for value in data):
        raise TypedOtpImportError("trust must be 512 bytes, each 0 or 1")
    return [bool(value) for value in data]


def _source_plan(path: Path) -> dict[str, Any]:
    value = strict_json_loads(path.read_bytes())
    if not isinstance(value, dict):
        raise TypedOtpImportError("console master plan must be a JSON object")
    return value


def _rir(path: Path) -> list[int]:
    data = path.read_bytes()
    if len(data) != 32:
        raise TypedOtpImportError("RIR must be exactly 32 bytes (8 u32le rows)")
    return list(struct.unpack("<8I", data))


def _identity(value: Any, bdf: Any) -> dict[str, Any]:
    required = ("domain_bdf", "vendor", "device", "subsystem_vendor",
                "subsystem_device", "revision")
    if (not isinstance(bdf, str) or not isinstance(value, dict) or
            set(value) != set(required) or value["domain_bdf"] != bdf):
        raise TypedOtpImportError("exact PCI identity fields/BDF differ")
    parsed = {key: otp._parse_u32(value[key], key) for key in required[1:]}
    if parsed["vendor"] != 0x10DE or parsed["device"] != 0x20C2:
        raise TypedOtpImportError("typed irreversible path requires exact 10de:20c2")
    return {"domain_bdf": bdf, **parsed}


def _post_identity(value: Any, bdf: Any) -> dict[str, Any]:
    required = ("domain_bdf", "vendor", "device", "subsystem_vendor",
                "subsystem_device", "revision")
    if (not isinstance(bdf, str) or not isinstance(value, dict) or
            set(value) != set(required) or value["domain_bdf"] != bdf):
        raise TypedOtpImportError("post-cold PCI identity fields/BDF differ")
    parsed = {key: otp._parse_u32(value[key], key) for key in required[1:]}
    if parsed["vendor"] != 0x10DE or parsed["device"] not in (0x20C2, 0x20B5):
        raise TypedOtpImportError("post-cold identity must name exact GA100 device")
    return {"domain_bdf": bdf, **parsed}


def _expiry(value: str) -> datetime.datetime:
    try:
        if not value.endswith("Z"):
            raise ValueError("UTC Z suffix required")
        date = datetime.datetime.fromisoformat(value[:-1] + "+00:00")  # noqa: FURB162  # Python 3.9 lacks native Z parsing
    except ValueError as exc:
        raise TypedOtpImportError("expiry is not strict UTC ISO-8601") from exc
    if date.tzinfo != datetime.timezone.utc:  # noqa: UP017  # Python 3.9
        raise TypedOtpImportError("expiry timezone differs from UTC")
    return date


def review_typed_burn(plan: dict[str, Any], rows: list[int],
                      trusted_rows: list[bool], *,
                      identity: dict[str, Any] | None = None,
                      rir: list[int] | None = None,
                      expires_utc: str | None = None,
                      trust_store_sha256: str | None = None,
                      post_cold_identity: dict[str, Any] | None = None) -> dict[str, Any]:
    """Rebase source groups, preserve all typed deltas, and refuse authority."""
    reviewed = review_master_plan(plan, rows, trusted_rows=trusted_rows)
    operations: list[dict[str, Any]] = []
    group_refusals: list[dict[str, Any]] = []
    optional_groups = ("fpf-extra-opengl", "fpf-extra-vgx")
    for group in reviewed["groups"]:
        group_id = group["id"]
        if group["refusals"]:
            group_refusals.append({"group": group_id, "refusals": group["refusals"]})
        if group_id in optional_groups and group["entries"]:
            # These are independently generated suggestions, not selected
            # records.  Requiring a new master plan with explicit selection
            # avoids silently burning an opt-in feature.
            continue
        if group_id == "iff-retarget-p2p" and group["entries"]:
            raise TypedOtpImportError("in-place IFF retarget is not a qualified OTP plane")
        for item in group["entries"]:
            kind = item["kind"]
            if kind not in ("direct", "ff", "iff"):
                raise TypedOtpImportError("unsupported source operation kind")
            if item["row"] is None:
                # The source groups can contain a synthetic zero record with
                # no physical placement.  Preserve it in review metadata,
                # never turn it into a row command.
                continue
            op = {"plane": "fpf" if kind == "direct" else kind,
                  "row": item["row"], "group": group_id}
            if kind == "direct":
                op.update(field=item["field"], bit=item["delta_bit"],
                          before=item["before"], after=item["after"])
            elif kind == "ff":
                op.update(chain=item["chain"], block=item["block"],
                          logical_before=item["before"],
                          logical_after=item["after"], before=rows[item["row"]],
                          after=item["word"],
                          word=item["word"])
            else:
                op.update(word=item["word"], before=rows[item["row"]],
                          after=item["word"])
            _reject_never_write(op)
            operations.append(op)
    # Console emits direct, FF chain-1/chain-2, then IFF.  Keep the exact
    # sequence, including multiple additive direct bits on one physical row.
    ranks = {"fpf": 0, "ff": 1, "iff": 2}
    if [ranks[op["plane"]] for op in operations] != sorted(
            ranks[op["plane"]] for op in operations):
        raise TypedOtpImportError("source operation planes are out of order")
    ff_ops = [op for op in operations if op["plane"] == "ff"]
    ff_v3_blockers: list[str] = []
    if ff_ops:
        ff_rows = [op["row"] for op in ff_ops]
        frontier = max((i for i in range(222, reviewed["iff_start"])
                        if rows[i] != 0), default=221) + 1
        if ff_rows != list(range(frontier, frontier + len(ff_rows))):
            ff_v3_blockers.append(
                "console FF queue is not the exact contiguous global append suffix")
        if ff_rows[-1] >= 487 or reviewed["iff_start"] - ff_rows[-1] - 1 < 16:
            ff_v3_blockers.append("FF queue lacks the 16-row reserve below IFF")
    state = list(rows)
    for op in operations:
        row, before, after = op["row"], op["before"], op["after"]
        if state[row] != before or after == before or (after & before) != before:
            raise TypedOtpImportError("operation is stale, a no-op, or non-monotone")
        state[row] = after
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "source_variant": "console",
        "source_format": "console-master-plan-v2",
        "source_commits": {"console": CONSOLE_COMMIT, "cimp": CIMP_COMMIT,
                           "dalzyu": DALZYU_COMMIT},
        "source_selected": reviewed["source_selected"],
        "bdf": reviewed["bdf"],
        "source_main_sha256": reviewed["source_sha256"],
        "proposed_main_sha256": _sha(struct.pack("<512I", *state)),
        "trusted_rows_sha256": _sha(bytes(int(value) for value in trusted_rows)),
        "iff_start": reviewed["iff_start"],
        "operations": operations,
        "source_refusals": reviewed["source_refusals"],
        "group_refusals": group_refusals,
        "untrusted_rows": [index for index, trusted in enumerate(trusted_rows)
                           if not trusted],
        "synthetic_whole_block_zero_records": reviewed[
            "synthetic_whole_block_zero_records"],
        "ff_v3_blockers": ff_v3_blockers,
        "authority": {"imported_plan_authorized": False,
                      "native_fpf_iff_execution_eligible": False,
                      "experimental_typed_executor_available": True,
                      "console_typed_ff_two_step_available": bool(ff_ops),
                      "v3_ff_route_requires_separate_manifest": bool(ff_ops),
                      "ff_v3_subset_representable": bool(ff_ops) and not ff_v3_blockers},
        "execution_blockers": [
            "qualified FPF/IFF execution requires a plane-specific sealed kernel transaction",
            "no electrically qualified FPF/IFF waveform or same-die cold recovery",
            "console/CiMP userspace resource0 ownership is not kernel-atomic",
        ],
        "source_distinctions": {
            "console": "typed direct, FF and IFF queue; queue row policy can differ from its planner",
            "cimp": "documented burn preflight and staged tool pin; no qualified XRAY kernel executor",
            "dalzyu": "Pico voltage-glitch transport and classification, no OTP writer",
        },
    }
    if (identity is not None or rir is not None or expires_utc is not None or
            trust_store_sha256 is not None or post_cold_identity is not None):
        if identity is None or rir is None or expires_utc is None:
            raise TypedOtpImportError("live binding needs PCI identity, RIR and expiry together")
        if len(rir) != 8 or any(type(word) is not int or not 0 <= word <= 0xFFFFFFFF
                                for word in rir):
            raise TypedOtpImportError("RIR binding needs exactly eight u32 words")
        _expiry(expires_utc)
        pre_identity = _identity(identity, reviewed["bdf"])
        identity_ff = any(op["plane"] == "ff" and op["chain"] == 2 and
                          op["block"] in (37, 38) for op in operations)
        if identity_ff and post_cold_identity is None:
            raise TypedOtpImportError(
                "chain-2 identity FF requires explicit signed post-cold identity")
        payload["live_binding"] = {
            "identity": pre_identity,
            "post_cold_identity": (_post_identity(post_cold_identity, reviewed["bdf"])
                                   if post_cold_identity is not None else pre_identity),
            "post_cold_identity_explicit": post_cold_identity is not None,
            "rir_u32le_sha256": _sha(struct.pack("<8I", *rir)),
            "rir": rir,
            "expires_utc": expires_utc,
            "tool_sha256": _sha(Path(__file__).read_bytes()),
            "otp_backend_sha256": _sha(Path(otp.__file__).read_bytes()),
        }
        if trust_store_sha256 is not None:
            if (len(trust_store_sha256) != 64 or any(
                    character not in "0123456789abcdef"
                    for character in trust_store_sha256)):
                raise TypedOtpImportError("trust-store SHA-256 is invalid")
            payload["live_binding"]["trust_store_sha256"] = trust_store_sha256
        payload["baseline_main_rows"] = list(rows)
    payload["intent_sha256"] = _sha(_canonical(payload))
    return payload


def _u32(value: Any, label: str) -> int:
    if type(value) is int:
        result = value
    elif isinstance(value, str):
        try:
            result = int(value, 0)
        except ValueError as exc:
            raise TypedOtpImportError(f"{label} is not a u32") from exc
    else:
        raise TypedOtpImportError(f"{label} is not a u32")
    if not 0 <= result <= 0xFFFFFFFF:
        raise TypedOtpImportError(f"{label} is outside u32")
    return result


def review_cimp_burn(plan: dict[str, Any], snapshot: dict[str, Any],
                     trusted_rows: list[bool]) -> dict[str, Any]:
    """Independently import the pinned CiMP vfi_burn snapshot/plan subset.

    CiMP's own checker remains an additional review; this function never
    treats `rows_match` as a native XRAY certification or authorizes a burn.
    """
    if (not isinstance(plan, dict) or plan.get("sku") != "8gb" or
            not isinstance(snapshot, dict) or snapshot.get("rows_match") is not True or
            snapshot.get("state_unchanged_by_row_read") is not True or
            snapshot.get("rows_error") or snapshot.get("die_id_error") or
            snapshot.get("die_id_match") is False):
        raise TypedOtpImportError("CiMP 8 GB plan/cold two-pass snapshot is incomplete")
    snap_identity = snapshot.get("identity")
    if (not isinstance(snap_identity, dict) or
            _u32(snap_identity.get("vendor"), "CiMP vendor") != 0x10DE or
            _u32(snap_identity.get("device"), "CiMP device") != 0x20C2):
        raise TypedOtpImportError("CiMP typed OTP import needs an exact 10de:20c2 snapshot")
    rows_in = snapshot.get("rows")
    if not isinstance(rows_in, list) or len(rows_in) != 512:
        raise TypedOtpImportError("CiMP snapshot needs all 512 MAIN rows")
    rows = [_u32(word, f"CiMP row {index}") for index, word in enumerate(rows_in)]
    if len(trusted_rows) != 512 or any(type(value) is not bool for value in trusted_rows):
        raise TypedOtpImportError("CiMP import requires an explicit 512-row trust vector")
    bdf = otp._normalize_bdf(snapshot.get("bdf"))
    regs = snapshot.get("regs")
    watched = snapshot.get("row_read_watch")
    per_gpc = snapshot.get("per_gpc")
    if (not isinstance(regs, dict) or not CIMP_REQUIRED_REGS <= set(regs) or
            not isinstance(watched, list) or not CIMP_REQUIRED_WATCH <= set(watched) or
            not isinstance(per_gpc, dict) or any(
                not isinstance(per_gpc.get(name), list) or
                len(per_gpc[name]) != 8 for name in
                ("tpc_disable", "tpc_defective"))):
        raise TypedOtpImportError("CiMP snapshot controller gates are incomplete")
    for name in CIMP_REQUIRED_REGS:
        _u32(regs[name], f"CiMP register {name}")
    for name in ("tpc_disable", "tpc_defective"):
        for index, value in enumerate(per_gpc[name]):
            _u32(value, f"CiMP {name}[{index}]")
    if (_u32(regs["DSOV"], "DSOV") != 1 or
            _u32(regs["CRC_STATUS"], "CRC_STATUS") != 0x55):
        raise TypedOtpImportError("CiMP snapshot is not the expected cold CRC state")
    ctrl = _u32(regs["FUSECTRL"], "FUSECTRL")
    if (_u32(regs["DEBUGCTRL"], "DEBUGCTRL") != 0 or
            _u32(regs["PMC_BOOT_0"], "PMC_BOOT_0") != 0x170000A1 or
            (ctrl >> 16) & 31 != 4 or ctrl & 7 or
            (ctrl >> 20) == 0xBAD):
        raise TypedOtpImportError("CiMP snapshot controller/GA100 gates differ")
    iff_start = _u32(regs["IFF_RECORD"], "IFF_RECORD") & 0x1FF
    if iff_start != 488 or rows[487] != 0:
        raise TypedOtpImportError("CiMP static plan requires IFF start 488 and row 487 blank")
    groups = plan.get("groups")
    direct = plan.get("column_writes", [])
    if "burn" not in plan or "records" in plan:
        raise TypedOtpImportError(
            "CiMP native JSON requires burn/record; internal records/word is not accepted")
    burn = plan["burn"]
    if (not isinstance(groups, list) or not isinstance(direct, list) or
            not isinstance(burn, list)):
        raise TypedOtpImportError("CiMP groups/column_writes/burn grammar differs")
    targets = plan.get("targets")
    if not isinstance(targets, dict) or any(
            not isinstance(name, str) or not name for name in targets):
        raise TypedOtpImportError("CiMP native targets object is missing or malformed")
    for name, value in targets.items():
        _u32(value, f"CiMP target {name}")
    if ("source" in plan and not isinstance(plan["source"], str) or
            "order" in plan and not isinstance(plan["order"], str) or
            "uuid" in plan and plan["uuid"] is not None and
            not isinstance(plan["uuid"], str) or
            "fingerprint" in plan and plan["fingerprint"] is not None and
            not isinstance(plan["fingerprint"], str)):
        raise TypedOtpImportError("CiMP native source/fingerprint/order grammar differs")
    if (not groups or not all(isinstance(group, str) for group in groups) or
            len(groups) != len(set(groups)) or
            not isinstance(plan.get("warnings", []), list)):
        raise TypedOtpImportError("CiMP selected group/warning grammar differs")
    selected_red = {group for group in groups if group in CIMP_RED_FF_GROUPS or
                    group in CIMP_COLUMN_GROUPS}
    red_optin = plan.get("allow_red_groups", [])
    if (not isinstance(red_optin, list) or
            not all(isinstance(group, str) for group in red_optin) or
            len(red_optin) != len(set(red_optin)) or
            set(red_optin) != selected_red):
        raise TypedOtpImportError("CiMP red-group opt-in differs from selected groups")
    if direct and not any(group in CIMP_COLUMN_GROUPS for group in groups):
        raise TypedOtpImportError("CiMP columns are not selected in groups")
    if "col_ecc" in groups and (rows[6] | rows[7]) & (1 << 29):
        raise TypedOtpImportError("CiMP native ECC control/undo bit is set")
    if "col_row_remap" in groups and not ((rows[48] & rows[49]) & (1 << 5)):
        if (rows[6] | rows[7]) & (1 << 29):
            raise TypedOtpImportError("CiMP remapper with ECC control/undo is forbidden")
        if not ((rows[6] & rows[7]) & (1 << 28)) and "col_ecc" not in groups:
            raise TypedOtpImportError("CiMP remapper lacks native ECC column prerequisite")
    if "col_fp64" in groups:
        if not ((rows[6] & rows[7]) & (1 << 26)):
            raise TypedOtpImportError("CiMP FP64 speed-select prerequisite is absent")
        if (rows[6] ^ rows[7]) & (1 << 27):
            raise TypedOtpImportError("CiMP FP64 control columns are asymmetric")
    if "col_opengl" in groups and (rows[6] | rows[7]) & (1 << 19):
        raise TypedOtpImportError("CiMP OpenGL control/undo bit is set")
    expected_direct: list[tuple[str, str, int, int, int, int]] = []
    sim = list(rows)
    for group in ("col_fp64", "col_ecc", "col_row_remap", "col_opengl"):
        if group not in groups:
            continue
        field, pair, bit = CIMP_COLUMN_GROUPS[group]
        for row in pair:
            if not sim[row] & (1 << bit):
                before = sim[row]
                sim[row] |= 1 << bit
                expected_direct.append((group, field, row, bit,
                                        before, sim[row]))
    actual_direct = []
    for item in direct:
        if not isinstance(item, dict):
            raise TypedOtpImportError("CiMP column entry is not an object")
        actual_direct.append((item.get("group"), item.get("name"), item.get("row"),
                              item.get("bit"), _u32(item.get("before"), "CiMP before"),
                              _u32(item.get("after"), "CiMP after")))
    if actual_direct != expected_direct:
        raise TypedOtpImportError("CiMP column pair/order differs from independent allocator")
    column_ops: list[dict[str, Any]] = []
    pre_column_ff: list[dict[str, Any]] = []
    red_ff: list[dict[str, Any]] = []
    state = list(rows)
    for index, item in enumerate(direct):
        if not isinstance(item, dict):
            raise TypedOtpImportError("CiMP column write is not an object")
        column_row, column_bit = item.get("row"), item.get("bit")
        if (type(column_row) is not int or type(column_bit) is not int or
                not 0 <= column_row < 512):
            raise TypedOtpImportError("CiMP column row/bit grammar differs")
        column_field = item.get("name")
        column_group = item.get("group")
        if type(column_group) is not str or type(column_field) is not str:
            raise TypedOtpImportError("CiMP column field/group grammar differs")
        spec = CIMP_COLUMN_GROUPS.get(column_group)
        if (spec is None or column_group not in groups or
                (column_field, column_row, column_bit) not in tuple((spec[0], candidate, spec[2])
                                               for candidate in spec[1]) or
                COLUMN_ALLOWLIST.get((column_row, column_bit), (None,))[0] != column_field):
            raise TypedOtpImportError("CiMP column exceeds typed GA100 allowlist")
        before = _u32(item.get("before"), f"CiMP column {index} before")
        after = _u32(item.get("after"), f"CiMP column {index} after")
        delta = _u32(item.get("delta_mask"), f"CiMP column {index} delta")
        if (state[column_row] != before or delta != 1 << column_bit or
                after != before | delta):
            raise TypedOtpImportError("CiMP column is stale, non-monotone, or not rebased")
        column_ops.append({"plane": "fpf", "group": column_group,
                           "field": column_field, "row": column_row,
                           "bit": column_bit,
                           "before": before, "after": after})
        state[column_row] = after
    if (any(op["group"] == "col_row_remap" for op in column_ops) and
            (((state[6] & state[7]) & (1 << 28)) == 0 or
             (state[6] | state[7]) & (1 << 29))):
        raise TypedOtpImportError("CiMP row-remapper proposal lacks native ECC prerequisite")
    if (any(op["group"] == "col_ecc" for op in column_ops) and
            (state[6] | state[7]) & (1 << 29)):
        raise TypedOtpImportError("CiMP ECC control/undo column is already set")
    for index, item in enumerate(burn):
        if not isinstance(item, dict):
            raise TypedOtpImportError("CiMP FF record is not an object")
        ff_row, chain, block = item.get("row"), item.get("chain"), item.get("block")
        if (type(ff_row) is not int or type(chain) is not int or type(block) is not int
                or not 222 <= ff_row < iff_start or not 1 <= chain <= 2
                or not 0 <= block <= 1023):
            raise TypedOtpImportError("CiMP FF row/record grammar differs")
        word = _u32(item.get("record"), f"CiMP record {index}")
        logical_after = _u32(item.get("new"), f"CiMP record {index} target")
        logical_before = _u32(item.get("old"), f"CiMP record {index} old")
        if (logical_before > 0xFFFF or logical_after > 0xFFFF or
                word != (logical_after << 16) | (block << 6) | chain or
                logical_before == logical_after or state[ff_row] != 0):
            raise TypedOtpImportError("CiMP FF word is packed wrong or row occupied")
        fields = item.get("fields")
        if not isinstance(fields, list) or not fields or not all(
                isinstance(field, str) for field in fields):
            raise TypedOtpImportError("CiMP FF changed-field names are incomplete")
        if any(field not in CIMP_FIELD_GROUPS or
               CIMP_FIELD_GROUPS[field] not in groups for field in fields):
            raise TypedOtpImportError("CiMP FF field/group is unknown or not selected")
        op = {"plane": "ff", "group": "cimp-burn", "row": ff_row,
                           "chain": chain, "block": block,
                           "logical_before": logical_before,
                           "logical_after": logical_after,
                           "before": 0, "after": word, "word": word,
                           "fields": fields}
        if all(CIMP_FIELD_GROUPS[field] in CIMP_RED_FF_GROUPS
               for field in fields):
            red_ff.append(op)
        else:
            pre_column_ff.append(op)
        state[ff_row] = word
    # CiMP vfi_burn.py 00ae runs ordinary FF first, direct columns second,
    # red FF last.  This differs materially from the console queue.
    operations = pre_column_ff + column_ops + red_ff
    for operation in operations:
        _reject_never_write(operation)
    payload: dict[str, Any] = {
        "schema": SCHEMA, "source_format": "cimp-vfi-burn-00ae163",
        "source_variant": "cimp",
        "source_commits": {"console": CONSOLE_COMMIT, "cimp": CIMP_COMMIT,
                           "dalzyu": DALZYU_COMMIT},
        "bdf": bdf, "source_main_sha256": otp._packed_sha256(rows),
        "proposed_main_sha256": otp._packed_sha256(state),
        "trusted_rows_sha256": _sha(bytes(int(value) for value in trusted_rows)),
        "iff_start": iff_start, "operations": operations,
        "source_refusals": list(plan.get("warnings", [])),
        "group_refusals": [],
        "untrusted_rows": [index for index, trusted in enumerate(trusted_rows)
                           if not trusted],
        "synthetic_whole_block_zero_records": [],
        "ff_v3_blockers": ["CiMP FF records require independent XRAY v3 allocation/reserve review"],
        "authority": {"imported_plan_authorized": False,
                      "native_fpf_iff_execution_eligible": False,
                      "experimental_typed_executor_available": True,
                      "ff_execution_requires_separate_xray_v3_manifest": bool(burn)},
        "execution_blockers": [
            "CiMP snapshot row-match is not a native XRAY held-state certificate",
            "native FPF/IFF requires a two-person signed exact-card intent",
            "userspace resource0 ownership is not kernel-atomic",
        ],
        "source_distinctions": {"cimp": "local draft burn wrapper and delta-mask columns",
                                "console": "different GPIO19 strobe and two-step FF strategy",
                                "dalzyu": "glitch transport; no OTP writer"},
        "source_artifact_sha256": {
            "cimp_plan_canonical": _sha(_canonical(plan)),
            "cimp_snapshot_canonical": _sha(_canonical(snapshot)),
        },
    }
    payload["intent_sha256"] = _sha(_canonical(payload))
    return payload


def bind_cimp_review(payload: dict[str, Any], rows: list[int],
                     identity: dict[str, Any], rir: list[int],
                     expires_utc: str, trust_store_sha256: str) -> dict[str, Any]:
    """Attach the exact current bytes and source variant to a CiMP review."""
    if (payload.get("source_variant") != "cimp" or
            payload.get("source_main_sha256") != otp._packed_sha256(rows) or
            len(rir) != 8 or any(type(word) is not int or
                                 not 0 <= word <= 0xFFFFFFFF for word in rir)):
        raise TypedOtpImportError("CiMP live binding differs from the reviewed image")
    _expiry(expires_utc)
    if (len(trust_store_sha256) != 64 or any(character not in
            "0123456789abcdef" for character in trust_store_sha256)):
        raise TypedOtpImportError("CiMP live binding trust-store SHA-256 is invalid")
    result = {key: value for key, value in payload.items() if key != "intent_sha256"}
    result["live_binding"] = {
        "identity": _identity(identity, payload["bdf"]),
        "post_cold_identity": _identity(identity, payload["bdf"]),
        "post_cold_identity_explicit": False,
        "rir_u32le_sha256": _sha(struct.pack("<8I", *rir)),
        "rir": rir,
        "expires_utc": expires_utc,
        "trust_store_sha256": trust_store_sha256,
        "tool_sha256": _sha(Path(__file__).read_bytes()),
        "otp_backend_sha256": _sha(Path(otp.__file__).read_bytes()),
    }
    result["baseline_main_rows"] = list(rows)
    result["intent_sha256"] = _sha(_canonical(result))
    return result


def verify_two_person_approval(intent: dict[str, Any], approvals: dict[str, Any],
                               trust: dict[str, Any], *,
                               allow_historical_expiry: bool = False) -> dict[str, Any]:
    """Verify distinct offline Ed25519 author/reviewer signatures.

    The private keys remain off the GPU/glitch host.  The trust document is an
    operator-supplied public-key policy and must be controlled independently.
    """
    if "live_binding" not in intent:
        raise TypedOtpImportError("signed execution requires a live-bound intent")
    digest = intent.get("intent_sha256")
    unsigned = {key: value for key, value in intent.items() if key != "intent_sha256"}
    if not isinstance(digest, str) or digest != _sha(_canonical(unsigned)):
        raise TypedOtpImportError("typed intent content digest differs")
    expiry = _expiry(intent["live_binding"]["expires_utc"])
    now = datetime.datetime.now(datetime.timezone.utc)  # noqa: UP017  # Python 3.9
    if not allow_historical_expiry and not now < expiry <= now + datetime.timedelta(days=30):
        raise TypedOtpImportError("signed intent is expired or extends beyond 30 days")
    if (approvals.get("schema") != "170hx-xray-typed-otp-approvals-v1" or
            approvals.get("intent_sha256") != digest or
            trust.get("schema") != "170hx-xray-typed-otp-trust-v1"):
        raise TypedOtpImportError("approval/trust schema or digest differs")
    keys = trust.get("keys")
    signatures = approvals.get("signatures")
    if not isinstance(keys, list) or not isinstance(signatures, list):
        raise TypedOtpImportError("approval/trust key lists are missing")
    allowed = {}
    for key in keys:
        if (not isinstance(key, dict) or
                set(key) != {"id", "role", "revoked", "public_key_pem"} or
                not isinstance(key.get("id"), str) or not key["id"] or
                not isinstance(key.get("public_key_pem"), str)
                or key.get("id") in allowed or key.get("role") not in
                ("author", "reviewer") or key.get("revoked") is not False):
            raise TypedOtpImportError("trust contains duplicate, revoked or invalid key")
        allowed[key["id"]] = key
    if len(signatures) != 2:
        raise TypedOtpImportError("exactly two detached signatures are required")
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise TypedOtpImportError("Ed25519 verification dependency is unavailable") from exc
    message = b"170HX-XRAY typed OTP intent v1\0" + bytes.fromhex(digest)
    roles: dict[str, str] = {}
    for signature in signatures:
        if not isinstance(signature, dict) or set(signature) != {"key_id", "signature_base64"}:
            raise TypedOtpImportError("signature entry grammar differs")
        key_id = signature["key_id"]
        if key_id not in allowed or key_id in roles:
            raise TypedOtpImportError("signature uses unknown or repeated key")
        key = allowed[key_id]
        try:
            public = serialization.load_pem_public_key(
                key["public_key_pem"].encode("ascii"))
            if not isinstance(public, Ed25519PublicKey):
                raise TypeError("not an Ed25519 key")
            encoded = signature["signature_base64"]
            raw = base64.b64decode(encoded, validate=True)
            if len(raw) != 64:
                raise ValueError("Ed25519 signature length differs")
            public.verify(raw, message)
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            raise TypedOtpImportError("detached signature/key is invalid") from exc
        except Exception as exc:
            raise TypedOtpImportError("detached Ed25519 verification failed") from exc
        roles[key_id] = key["role"]
    if set(roles.values()) != {"author", "reviewer"}:
        raise TypedOtpImportError("author and independent reviewer roles are required")
    return {"intent_sha256": digest, "signers": roles, "expires_utc":
            intent["live_binding"]["expires_utc"]}


def assert_v3_ff_equivalence(intent: dict[str, Any], validated: dict[str, Any]) -> None:
    """A console FF subset may only reach the existing v3 writer by exact match."""
    if intent.get("schema") != SCHEMA:
        raise TypedOtpImportError("typed intent schema differs")
    if (intent.get("source_refusals") or intent.get("group_refusals") or
            intent.get("untrusted_rows") or
            intent.get("synthetic_whole_block_zero_records") or
            intent.get("ff_v3_blockers")):
        raise TypedOtpImportError("source intent has refusals, untrusted rows, or FF reserve gaps")
    operations = intent.get("operations")
    if not isinstance(operations, list) or not operations:
        raise TypedOtpImportError("source intent has no FF operations")
    if any(op.get("plane") != "ff" for op in operations):
        raise TypedOtpImportError("FPF/IFF cannot be routed through the FF-only v3 writer")
    if intent.get("bdf") != validated.get("bdf") or intent.get(
            "source_main_sha256") != otp._packed_sha256(validated["baseline"]):
        raise TypedOtpImportError("v3 identity or complete MAIN baseline differs")
    if intent.get("iff_start") != validated.get("iff_boundary"):
        raise TypedOtpImportError("v3 IFF boundary differs")
    actual = [(op["row"], op["word"]) for op in operations]
    sealed = [(op["row"], op["word"]) for op in validated["operations"]]
    if actual != sealed:
        raise TypedOtpImportError("v3 sealed FF rows/words differ from console source intent")


def preflight_transport(bar: Any, rows: list[int], iff_start: int) -> dict[str, Any]:
    """Use XRAY's exact controller gates and two complete MAIN reads, no OTP."""
    session = otp.VfiAppendSession(bar, {"iff_boundary": iff_start,
                                        "baseline": rows, "operations": []})
    before = session.gate_snapshot(require_armed=False)
    capture = session.capture_pair_with_expected(rows, "typed upstream live preflight")
    after = session.gate_snapshot(require_armed=False)
    if before["EFP_STATUS"] != after["EFP_STATUS"]:
        raise TypedOtpImportError("EFP changed during live preflight")
    return {"status": "LIVE_PREFLIGHT_PASS_NO_OTP", "gates_before": before,
            "gates_after": after, "main_capture": capture,
            "controller_read_commands": session.controller_read_commands,
            "operational_mmio_writes": session.operational_writes,
            "otp_program_commands": 0}


def live_preflight(intent: dict[str, Any], rows: list[int], identity: dict[str, Any],
                   *, sysfs_root: str = "/sys/bus/pci/devices",
                   bar_factory: Callable[[str], Any] = otp.MappedBar0) -> dict[str, Any]:
    """Bind exact unbound PCI function and resource across a no-OTP read pass."""
    if intent.get("schema") != SCHEMA or intent.get("source_main_sha256") != otp._packed_sha256(rows):
        raise TypedOtpImportError("live preflight intent/MAIN binding differs")
    if intent.get("untrusted_rows"):
        raise TypedOtpImportError("live preflight requires a trusted complete MAIN image")
    bdf = intent["bdf"]
    state_root = Path(otp.CANONICAL_STATE_DIR)
    otp._validate_state_directory(state_root)
    with _host_lock(HOST_LIVE_LOCK), otp.DeviceLock(state_root, bdf):
        first = otp.inspect_live_identity(sysfs_root, bdf, identity, require_ownership=True)
        with bar_factory(first["resource0"]) as bar:
            rebound = otp.inspect_live_identity(sysfs_root, bdf, identity,
                                                require_ownership=True)
            if rebound != first:
                raise TypedOtpImportError("PCI identity/resource changed across BAR0 open")
            result = preflight_transport(bar, rows, intent["iff_start"])
            final = otp.inspect_live_identity(sysfs_root, bdf, identity,
                                              require_ownership=True)
            if final != first:
                raise TypedOtpImportError("PCI identity/resource changed after preflight")
    result["exact_bdf"] = bdf
    result["source_main_sha256"] = intent["source_main_sha256"]
    result["rir_checked"] = False
    result["execution_authorized"] = False
    return result


def _confirm_typed(intent: dict[str, Any], *, input_func: Callable[[str], str],
                   stdin_isatty: bool, stderr_isatty: bool,
                   preflight_sha256: str) -> bool:
    if not stdin_isatty or not stderr_isatty:
        raise TypedOtpImportError("typed OTP execution requires an interactive TTY")
    expected = (
        ("Do you really want to proceed? Type yes: ", "yes"),
        ("Type exact PCI BDF: ", intent["bdf"]),
        ("Type signed intent SHA-256: ", intent["intent_sha256"]),
        ("Type live preflight MAIN SHA-256: ", preflight_sha256),
        ("Type I ACCEPT OTP BRICK RISK: ", "I ACCEPT OTP BRICK RISK"),
    )
    for prompt, answer in expected:
        if input_func(prompt) != answer:
            raise TypedOtpImportError("typed OTP TTY confirmation failed")
    return True


def _two_pass_exact(session: otp.VfiAppendSession, expected: list[int],
                    label: str) -> dict[str, Any]:
    first = session.read_all_rows(expected)
    second = session.read_all_rows(expected)
    if first != second or first != expected:
        raise otp.VfiAppendUncertain(f"{label}: complete MAIN pair differs")
    return {"label": label, "passes": 2, "rows_per_pass": len(first),
            "complete_main_u32le_sha256": otp._packed_sha256(first)}


def _validate_typed_live_intent(intent: dict[str, Any]) -> None:
    digest = intent.get("intent_sha256")
    if (intent.get("schema") != SCHEMA or not isinstance(digest, str) or
            digest != _sha(_canonical({key: value for key, value in intent.items()
                                      if key != "intent_sha256"}))):
        raise TypedOtpImportError("typed live intent digest or schema differs")
    operations = intent.get("operations")
    if not isinstance(operations, list) or not operations:
        raise TypedOtpImportError("typed live intent has no operations")
    variant = intent.get("source_variant")
    if variant not in SOURCE_VARIANTS:
        raise TypedOtpImportError("typed source variant is missing or unknown")
    if (variant == "console" and intent.get("source_format") !=
            "console-master-plan-v2") or (variant == "cimp" and
            intent.get("source_format") != "cimp-vfi-burn-00ae163"):
        raise TypedOtpImportError("typed source format/variant binding differs")
    if intent.get("source_commits") != {
            "console": CONSOLE_COMMIT, "cimp": CIMP_COMMIT,
            "dalzyu": DALZYU_COMMIT}:
        raise TypedOtpImportError("typed source commits differ")
    seen_iff = []
    order: list[int] = []
    baseline = _main_from_digest_bound_intent(intent)
    if intent.get("trusted_rows_sha256") != _sha(bytes([1] * 512)):
        raise TypedOtpImportError("typed live requires trust in all 512 MAIN rows")
    state = list(baseline)
    ff_rows: list[int] = []
    iff_start = intent.get("iff_start")
    if type(iff_start) is not int or not 222 < iff_start <= 488:
        raise TypedOtpImportError("typed IFF start is outside the physical window")
    for op in operations:
        if not isinstance(op, dict) or op.get("plane") not in ("fpf", "ff", "iff"):
            raise TypedOtpImportError("typed live path accepts only FPF/FF/IFF")
        _reject_never_write(op)
        row, before, after = op.get("row"), op.get("before"), op.get("after")
        if (type(row) is not int or type(before) is not int or type(after) is not int
                or not 0 <= row < 512 or not 0 <= before <= 0xFFFFFFFF
                or not 0 <= after <= 0xFFFFFFFF):
            raise TypedOtpImportError("typed row/word grammar differs")
        if state[row] != before or before == after or after & before != before:
            raise TypedOtpImportError("typed source image replay is stale or non-monotone")
        if op["plane"] == "fpf":
            order.append(0)
            if op.get("field") == "OPT_ROW_REMAPPER_EN":
                raise TypedOtpImportError(
                    "row-remapper is review-only until native ECC function is cold-validated")
            bit = op.get("bit")
            if (type(bit) is not int or COLUMN_ALLOWLIST.get((row, bit), (None,))[0]
                    != op.get("field") or after != before | (1 << bit)):
                raise TypedOtpImportError("FPF field is outside the pinned typed allowlist")
        elif op["plane"] == "ff":
            if variant != "console":
                raise TypedOtpImportError("CiMP mixed FF/column queue has no typed live route")
            order.append(1)
            chain, block, logical_after = (op.get("chain"), op.get("block"),
                                            op.get("logical_after"))
            if (not 222 <= row < iff_start or before != 0 or
                    type(chain) is not int or chain not in (1, 2) or
                    type(block) is not int or not 0 <= block <= 1023 or
                    (chain, block) not in CONSOLE_FF_KNOWN_BLOCKS or
                    type(logical_after) is not int or not 0 <= logical_after <= 0xFFFF or
                    after != ((logical_after << 16) | (block << 6) | chain) or
                    op.get("word") != after):
                raise TypedOtpImportError("console FF word/placement grammar differs")
            ff_rows.append(row)
        else:
            order.append(2)
            if (row not in SS_OVERRIDE_ROWS or op.get("word") != SS_OVERRIDE_ROWS[row]
                    or after != op["word"] or before != 0):
                raise TypedOtpImportError("IFF operation is outside exact SS tuple")
            seen_iff.append(row)
        state[row] = after
    if seen_iff and seen_iff != [484, 485, 486, 487]:
        raise TypedOtpImportError("IFF execution requires the complete four-word SS tuple")
    if variant == "cimp" and seen_iff:
        raise TypedOtpImportError("CiMP pinned source has no live IFF transaction")
    if seen_iff and iff_start != 488:
        raise TypedOtpImportError("console SS tuple needs initial IFF start 488")
    if order != sorted(order):
        raise TypedOtpImportError("typed source plane order is not monotone")
    if variant == "console":
        for op in operations:
            if op["plane"] == "fpf" and not state[op["row"] ^ 1] & (1 << op["bit"]):
                raise TypedOtpImportError(
                    "console FPF option-bit mirror pair is incomplete")
    if variant == "console" and ff_rows:
        if (intent.get("ff_v3_blockers") or
                len(set(ff_rows)) != len(ff_rows) or
                ff_rows[-1] >= iff_start or iff_start - ff_rows[-1] - 1 < 16):
            raise TypedOtpImportError("console FF queue lacks exact suffix/reserve authority")
        frontier = max((index for index in range(222, iff_start)
                        if baseline[index] != 0), default=221) + 1
        if ff_rows != list(range(frontier, frontier + len(ff_rows))):
            raise TypedOtpImportError("console FF queue is not the global append suffix")
    if otp._packed_sha256(state) != intent.get("proposed_main_sha256"):
        raise TypedOtpImportError("typed proposed complete MAIN digest differs")
    binding = intent.get("live_binding")
    if not isinstance(binding, dict):
        raise TypedOtpImportError("typed live requires exact identity/RIR binding")
    pre_identity = _identity(binding.get("identity"), intent.get("bdf"))
    post_identity = _post_identity(binding.get("post_cold_identity"), intent.get("bdf"))
    identity_ff = any(op["plane"] == "ff" and op["chain"] == 2 and
                      op["block"] in (37, 38) for op in operations)
    if identity_ff:
        selected = intent.get("source_selected")
        if (variant != "console" or
                not binding.get("post_cold_identity_explicit") or
                not isinstance(selected, list) or "devid" not in selected):
            raise TypedOtpImportError(
                "identity FF needs explicit signed post-cold identity and source selection")
        raise TypedOtpImportError(
            "identity FF live is blocked: DEVIDA/DEVIDB epoch order is not qualified")
    elif post_identity != pre_identity or binding.get("post_cold_identity_explicit") not in (
            False, None):
        raise TypedOtpImportError("non-identity plan cannot change post-cold PCI identity")
    if (intent.get("source_refusals") or intent.get("group_refusals") or
            intent.get("untrusted_rows") or
            intent.get("synthetic_whole_block_zero_records")):
        raise TypedOtpImportError("typed live intent has unresolved source blockers")


def _program_typed_one(session: otp.VfiAppendSession, op: dict[str, Any],
                       expected: list[int]) -> dict[str, Any]:
    """Issue one source-typed row pulse with journal-before-command discipline."""
    _reject_never_write(op)
    row, old, target = op["row"], op["before"], op["after"]
    session._attest_ownership()
    session.gate_snapshot(require_armed=True)
    if session.read_row(row, expected=old) != old:
        raise TypedOtpImportError("typed target row differs before command")
    if expected[row] != old or target == old or target & old != old:
        raise TypedOtpImportError("typed operation is stale or not 0-to-1")
    delta = target & ~old & 0xFFFFFFFF
    if delta == 0 or (op["plane"] == "fpf" and delta != 1 << op["bit"]):
        raise TypedOtpImportError("typed programming delta differs from one allowed field")
    session._active_operation = {"row": row, "word": delta}
    token = uuid.uuid4().hex
    if session.journal is None:
        raise TypedOtpImportError("irreversible typed command requires a durable journal")
    session.journal.append(
        "ATTEMPT_COMMITTED", "attempt-committed", plane=op["plane"], row=row,
        expected_old=f"0x{old:08x}", target=f"0x{target:08x}",
        delta=f"0x{delta:08x}",
        attempt_token=token, before_image_sha256=otp._packed_sha256(expected))
    session.attempts_committed += 1
    session.command_uncertain = True
    try:
        session._write(otp.FUSEADDR, row, "program-address")
        session._read_address_latch(row)
        session._write(otp.FUSEWDATA, delta, "program-word")
        session._read_address_latch(row)
        session.gate_snapshot(require_armed=True)
        session.journal.append(
            "COMMAND_BOUNDARY", "program-command-boundary",
            plane=op["plane"], row=row, target=f"0x{target:08x}",
            delta=f"0x{delta:08x}",
            attempt_token=token)
        session._attest_ownership()
        session._write(otp.FUSECTRL, otp.CMD_PROGRAM, "program-command")
        session.program_commands += 1
        session.journal.append(
            "COMMAND_ISSUED", "program-command-issued",
            plane=op["plane"], row=row, target=f"0x{target:08x}",
            delta=f"0x{delta:08x}",
            attempt_token=token)
        session._wait_idle(otp.CMD_PROGRAM, row)
        session.journal.append("COMMAND_IDLE", "program-command-idle",
                               row=row, attempt_token=token)
        if session.read_row(row, expected=target) != target:
            raise otp.VfiAppendUncertain("typed row readback differs after pulse")
        expected[row] = target
        capture = _two_pass_exact(session, expected, f"post-typed-row-{row}")
        session.gate_snapshot(require_armed=True)
        session.journal.append(
            "PREFIX_IMAGE_VERIFIED", "prefix-image-verified",
            row=row, plane=op["plane"], attempt_token=token,
            complete_main_u32le_sha256=capture["complete_main_u32le_sha256"])
        session.verified_program_commands += 1
        session.command_uncertain = False
        return capture
    finally:
        session._active_operation = None


class ConsoleTypedSession(otp.VfiAppendSession):
    """Only the pinned console's GPIO19/EN transaction alphabet is added."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.console_saved_gpio: int | None = None

    def _write(self, offset: int, value: int, role: str) -> None:
        """Extend the backend alphabet only with exact console phase writes."""
        if role not in ("console-enable-zero", "console-gpio-high",
                        "console-gpio-low", "console-gpio-restore",
                        "console-gpio-trigger", "console-fusectrl-zero"):
            super()._write(offset, value, role)
            return
        saved = self.console_saved_gpio
        allowed = ((role == "console-enable-zero" and
                    offset == otp.EN_SW_OVERRIDE and value == 0) or
                   (role == "console-fusectrl-zero" and
                    offset == otp.FUSECTRL and value == 0) or
                   (role == "console-gpio-trigger" and
                    offset == GPIO_TRIGGER and value == 1) or
                   (saved is not None and offset == GPIO_REG and (
                       (role == "console-gpio-high" and value ==
                        ((saved & ~GPIO_MASK) | 0x3000)) or
                       (role == "console-gpio-low" and value ==
                        ((saved & ~GPIO_MASK) | 0x2000)) or
                       (role == "console-gpio-restore" and value == saved))))
        if not allowed:
            raise TypedOtpImportError("console typed MMIO alphabet violation")
        if self.poisoned:
            raise otp.VfiAppendPoison("console MMIO forbidden after controller poison")
        try:
            self.bar.write32(offset, value)
        except Exception as exc:
            self.poisoned = True
            raise otp.VfiAppendPoison("console typed MMIO write failed") from exc
        self.operational_writes += 1
        self.event_log.append(("write", offset, value, role))

    def gpio_preflight(self) -> int:
        """Capture the normal, low GPIO19 state before any setup write."""
        saved = self._raw_read(GPIO_REG)
        if saved & 0xFF or saved & (0x1000 | 0x8000 | 0x40000):
            raise TypedOtpImportError("GPIO19 mux/latch preflight differs from console")
        self.console_saved_gpio = saved
        return saved

    def gpio_strobe(self, high: bool) -> None:
        """Apply one source-shaped GPIO19 high or low trigger and poll it."""
        saved = self.console_saved_gpio
        if saved is None:
            raise TypedOtpImportError("GPIO19 was not preflighted")
        value = (saved & ~GPIO_MASK) | 0x2000 | (0x1000 if high else 0)
        self._write(GPIO_REG, value,
                    "console-gpio-high" if high else "console-gpio-low")
        actual = self._raw_read(GPIO_REG)
        if actual & GPIO_MASK != value & GPIO_MASK:
            self.poisoned = True
            raise otp.VfiAppendPoison("GPIO19 write did not latch")
        self._write(GPIO_TRIGGER, 1, "console-gpio-trigger")
        deadline = self.clock() + GPIO_POLL_SECONDS
        while self._raw_read(GPIO_TRIGGER) & 1:
            if self.clock() >= deadline:
                self.poisoned = True
                raise otp.VfiAppendPoison("GPIO19 TRIGGER completion is uncertain")
            self.sleeper(0.0001)

    def restore_gpio(self) -> None:
        """Restore the preflighted GPIO word after a verified transaction."""
        saved = self.console_saved_gpio
        if saved is None or self.poisoned:
            return
        self._write(GPIO_REG, saved, "console-gpio-restore")
        self._write(GPIO_TRIGGER, 1, "console-gpio-trigger")
        deadline = self.clock() + GPIO_POLL_SECONDS
        while self._raw_read(GPIO_TRIGGER) & 1:
            if self.clock() >= deadline:
                self.poisoned = True
                raise otp.VfiAppendPoison("GPIO19 restore is uncertain")
            self.sleeper(0.0001)
        if self._raw_read(GPIO_REG) != saved:
            self.poisoned = True
            raise otp.VfiAppendPoison("GPIO19 restore readback differs")


def _console_arm(session: ConsoleTypedSession) -> None:
    """Conservative source-order SENSE, WDATA_SECURE, SBFE preparation."""
    before = session.gate_snapshot(require_armed=False, expected_en=0)
    if before["EFP_STATUS"] != 0 or before["RESENSE_DISABLE"] != 0:
        raise TypedOtpImportError("console subset requires EFP=0 and fresh SENSE gate")
    if session.journal is None:
        raise TypedOtpImportError("console OTP requires a durable journal")
    session.phase = "setup-started"
    session.setup_started = True
    session.journal.append("SETUP_INTENT", "setup-intent", source_variant="console")
    session.journal.append("SENSE_BOUNDARY", "sense-command-boundary")
    session._write(otp.FUSECTRL, otp.CMD_SENSE, "sense-command")
    session._wait_idle(otp.CMD_SENSE)
    sensed = session.gate_snapshot(require_armed=False, expected_en=0)
    if sensed["EFP_STATUS"] != 1 or sensed["RESENSE_DISABLE"] != 1:
        raise TypedOtpImportError("console SENSE did not arm EFP exactly once")
    session.journal.append("SENSE_VERIFIED", "sense-verified")
    session._write(otp.EN_SW_OVERRIDE, 1, "enable-override")
    try:
        if session._raw_read(otp.EN_SW_OVERRIDE) != 1:
            raise TypedOtpImportError("console EN_SW=1 did not latch during arm")
        session._write(otp.WDATA_WR_SECURE, 0, "open-wdata")
        if session._raw_read(otp.WDATA_WR_SECURE) != 0:
            raise TypedOtpImportError("console WDATA_SECURE did not clear")
        session._write(otp.SBFE_SHADOW, 0, "clear-sbfe")
        if session._raw_read(otp.SBFE_SHADOW) != 0:
            raise TypedOtpImportError("console SBFE did not clear")
        session.gate_snapshot(require_armed=True, expected_en=1)
        session.journal.append("ARMED", "armed", source_variant="console")
    finally:
        if not session.poisoned:
            session._write(otp.EN_SW_OVERRIDE, 0, "console-enable-zero")
            session.sleeper(0.05)
    if session._raw_read(otp.EN_SW_OVERRIDE) != 0:
        raise TypedOtpImportError("console EN_SW=0 did not latch after arm")
    session.phase = "armed-finalized"


def _console_ff_field_plane(rows: list[int], iff_start: int,
                            start: int, width: int) -> int:
    """Replay last-wins chain-1 records for one complete logical field."""
    winning_blocks: dict[int, int] = {}
    for row in range(222, iff_start):
        word = rows[row]
        if word in (0, 0xFFFFFFFF):
            continue
        if word & 0x20:
            raise TypedOtpImportError("IFF marker appeared inside console FF pool")
        if word & 0x1F != 1:
            continue
        block = (word >> 6) & 0x3FF
        if block * 16 < start + width and block * 16 + 16 > start:
            winning_blocks[block] = (word >> 16) & 0xFFFF
    result = 0
    for field_bit in range(width):
        global_bit = start + field_bit
        data = winning_blocks.get(global_bit // 16)
        if data is not None and (data >> (global_bit % 16)) & 1:
            result |= 1 << field_bit
    return result


def _console_ff_defect_gate(session: ConsoleTypedSession, current: list[int],
                            iff_start: int, op: dict[str, Any], *,
                            verify_image: bool = True) -> None:
    """Refuse a whole-word FF record that newly exposes defective units."""
    if op["plane"] != "ff":
        return
    # A two-pass complete image also certifies the FF pool, including every
    # earlier row whose last-wins value contributes to the touched block.
    if verify_image:
        _two_pass_exact(session, current, f"console pre-FF-row-{op['row']}")
    row, word = op["row"], op["word"]
    if current[row] != 0:
        raise TypedOtpImportError("console FF target ceased to be blank")
    after = list(current)
    after[row] = word
    if word & 0x1F != 1:
        return  # chain 2 has no known DEFECTIVE disable plane in this catalog.
    block = (word >> 6) & 0x3FF
    for name, start, width, offset in CONSOLE_FF_DEFECT_FIELDS:
        if not (block * 16 < start + width and block * 16 + 16 > start):
            continue
        session._ctrl(require_exact=True)
        first = session._raw_read(offset)
        session._ctrl(require_exact=True)
        second = session._raw_read(offset)
        if (first != second or first == 0xFFFFFFFF or
                first >> 20 == 0xBAD):
            raise TypedOtpImportError(
                f"console {name} DEFECTIVE mirror is unreadable or unstable")
        defective = first & ((1 << width) - 1)
        before_plane = _console_ff_field_plane(current, iff_start, start, width)
        after_plane = _console_ff_field_plane(after, iff_start, start, width)
        newly_exposed = defective & before_plane & ~after_plane
        if newly_exposed:
            raise TypedOtpImportError(
                f"console FF row {row} newly enables defective {name} "
                f"units 0x{newly_exposed:x}")


def _program_console_one(session: ConsoleTypedSession, op: dict[str, Any],
                         expected: list[int]) -> list[dict[str, Any]]:
    """One direct/IFF pulse or the console's FF inert then arm pair."""
    if session.journal is None:
        raise TypedOtpImportError("console OTP requires a durable journal")
    _reject_never_write(op)
    row, target = op["row"], op["after"]
    steps = ([target & ~0x1F, target] if op["plane"] == "ff" else [target])
    prior = op["before"]
    reports: list[dict[str, Any]] = []
    gpio_touched = False
    try:
        for index, want in enumerate(steps):
            step = ("A" if index == 0 else "B") if op["plane"] == "ff" else "single"
            session._attest_ownership()
            gates = session.gate_snapshot(require_armed=False, expected_en=0)
            if (gates["EFP_STATUS"] != 1 or gates["FUSEWDATA_PLM"] != 0xFFFFFFFF or
                    gates["SBFE_SHADOW"] != 0 or gates["WDATA_WR_SECURE"] != 0):
                raise TypedOtpImportError("console programming gate changed before pulse")
            if expected[row] != prior or session.read_row(row, expected=prior) != prior:
                raise TypedOtpImportError("console target row changed before pulse")
            delta = want & ~prior & 0xFFFFFFFF
            if not delta or want & prior != prior:
                raise TypedOtpImportError("console pulse delta is empty or non-monotone")
            token = uuid.uuid4().hex
            session._active_operation = {"row": row, "word": delta}
            session.journal.append(
                "ATTEMPT_COMMITTED", "attempt-committed", plane=op["plane"],
                row=row, step=step, expected_old=f"0x{prior:08x}",
                target=f"0x{want:08x}", delta=f"0x{delta:08x}",
                attempt_token=token,
                before_image_sha256=otp._packed_sha256(expected))
            session.attempts_committed += 1
            session.command_uncertain = True
            session._write(otp.EN_SW_OVERRIDE, 1, "enable-override")
            if session._raw_read(otp.EN_SW_OVERRIDE) != 1:
                raise TypedOtpImportError("console EN_SW=1 did not latch")
            gpio_touched = True
            command_idle_journaled = False
            try:
                session.journal.append("GPIO_HIGH_BOUNDARY", "gpio-high-boundary",
                                       row=row, step=step, attempt_token=token)
                session.gpio_strobe(True)
                session._write(otp.FUSECTRL, 0, "console-fusectrl-zero")
                session._write(otp.FUSEADDR, row, "program-address")
                session._read_address_latch(row)
                session._write(otp.FUSEWDATA, delta, "program-word")
                session.journal.append("COMMAND_BOUNDARY", "program-command-boundary",
                                       row=row, step=step, attempt_token=token)
                session._attest_ownership()
                session._write(otp.FUSECTRL, otp.CMD_PROGRAM, "program-command")
                session.program_commands += 1
                session.journal.append("COMMAND_ISSUED", "program-command-issued",
                                       row=row, step=step, attempt_token=token)
                session._wait_idle(otp.CMD_PROGRAM, row)
                session.journal.append("COMMAND_IDLE", "program-command-idle",
                                       row=row, step=step, attempt_token=token)
                command_idle_journaled = True
            finally:
                if command_idle_journaled and not session.poisoned:
                    session.gpio_strobe(False)
                    session.journal.append("GPIO_LOW", "gpio-low",
                                           row=row, step=step, attempt_token=token)
            if session.poisoned:
                raise otp.VfiAppendPoison("console controller poisoned after pulse")
            session._write(otp.EN_SW_OVERRIDE, 0, "console-enable-zero")
            session.sleeper(0.05)
            if session._raw_read(otp.EN_SW_OVERRIDE) != 0:
                raise TypedOtpImportError("console EN_SW=0 did not latch after pulse")
            if session.read_row(row, expected=want) != want:
                raise otp.VfiAppendUncertain("console row readback differs after pulse")
            expected[row] = want
            session.journal.append("ROW_VERIFIED", "row-verified",
                                   row=row, step=step, word=f"0x{want:08x}",
                                   target=f"0x{want:08x}",
                                   attempt_token=token)
            session.verified_program_commands += 1
            session.command_uncertain = False
            reports.append({"row": row, "step": step, "word": want,
                            "delta": delta, "attempt_token": token})
            prior = want
            session._active_operation = None
        return reports
    finally:
        session._active_operation = None
        if not session.poisoned and not session.command_uncertain:
            if gpio_touched:
                session.restore_gpio()
            if session._raw_read(otp.EN_SW_OVERRIDE) != 0:
                session._write(otp.EN_SW_OVERRIDE, 0, "console-enable-zero")
                session.sleeper(0.05)


def _run_console_typed_session(session: ConsoleTypedSession,
                               intent: dict[str, Any],
                               pre_arm_confirmation: Callable[[str], bool]) -> dict[str, Any]:
    baseline = session.runtime_baseline
    if baseline is None or len(baseline) != 512:
        raise TypedOtpImportError("certified held MAIN baseline is required")
    cold = _main_from_digest_bound_intent(intent)
    if baseline[:488] != cold[:488]:
        raise TypedOtpImportError("console held physical rows 0..487 differ from source")
    session.gpio_preflight()
    pre_gates = session.gate_snapshot(require_armed=False, expected_en=0)
    if pre_gates["EFP_STATUS"] != 0 or pre_gates["RESENSE_DISABLE"] != 0:
        raise TypedOtpImportError("console requires fresh EFP=0, RESENSE_DISABLE=0")
    preflight = _two_pass_exact(session, baseline, "console held MAIN preflight")
    after_pre_gates = session.gate_snapshot(require_armed=False, expected_en=0)
    if (after_pre_gates["EFP_STATUS"] != 0 or
            after_pre_gates["RESENSE_DISABLE"] != 0 or
            session._raw_read(GPIO_REG) != session.console_saved_gpio):
        raise TypedOtpImportError("console gate or GPIO19 changed during preflight")
    if session.journal is None:
        raise TypedOtpImportError("console OTP requires a durable journal")
    session.journal.append("LIVE_PREFLIGHT", "typed-live-preflight",
                           source_variant="console",
                           complete_main_u32le_sha256=preflight[
                               "complete_main_u32le_sha256"])
    if pre_arm_confirmation(preflight["complete_main_u32le_sha256"]) is not True:
        raise TypedOtpImportError("operator did not confirm exact live pre-state")
    session.journal.append("OPERATOR_CONFIRMED", "typed-operator-confirmed")
    session.journal.append(
        "GOLDILOCKS_PASSIVE", "goldilocks-passive",
        source_variant="console",
        gates={key: f"0x{value:08x}" for key, value in pre_gates.items()})
    session.journal.append(
        "LIVE_IMAGE_BOUND", "live-image-bound",
        complete_main_u32le_sha256=preflight["complete_main_u32le_sha256"],
        compare_u32le_sha256=otp._packed_sha256(baseline[:488]),
        suffix_u32le_sha256=otp._packed_sha256(baseline[488:]))
    session.phase = "preflight"
    _console_arm(session)
    current = list(baseline)
    armed_image = _two_pass_exact(session, current, "console post-arm EN=0 baseline")
    session.journal.append(
        "ARMED_IMAGE_BOUND", "armed-image-bound",
        complete_main_u32le_sha256=armed_image["complete_main_u32le_sha256"],
        compare_u32le_sha256=otp._packed_sha256(current[:488]),
        suffix_u32le_sha256=otp._packed_sha256(current[488:]),
        passes=2, rows_per_pass=512, source_variant="console", en_sw_override=0)
    # Mirror the console's whole-queue gate before the FIRST irreversible
    # pulse: a late unsafe FF row must not leave earlier columns half-burned.
    preview = list(current)
    for op in intent["operations"]:
        if preview[op["row"]] != op["before"]:
            raise TypedOtpImportError("console queue preview is stale")
        _console_ff_defect_gate(session, preview, intent["iff_start"], op,
                                verify_image=False)
        preview[op["row"]] = op["after"]
    pulse_reports: list[dict[str, Any]] = []
    for op in intent["operations"]:
        if current[op["row"]] != op["before"]:
            raise TypedOtpImportError("console held target differs from signed plan")
        _console_ff_defect_gate(session, current, intent["iff_start"], op)
        pulse_reports.extend(_program_console_one(session, op, current))
    boundary = 484 if any(op["plane"] == "iff" for op in intent["operations"]) else intent[
        "iff_start"]
    otp.validate_live_ff_iff_structure(current, boundary)
    final = _two_pass_exact(session, current, "console final complete image")
    gates = session.gate_snapshot(require_armed=False, expected_en=0)
    if gates["EFP_STATUS"] != 1 or session._raw_read(GPIO_REG) != session.console_saved_gpio:
        raise TypedOtpImportError("console final controller/GPIO state differs")
    session.journal.append("TYPED_FINAL_IMAGE_VERIFIED", "typed-final-image-verified",
                           complete_main_u32le_sha256=final[
                               "complete_main_u32le_sha256"],
                           source_variant="console", pulses=len(pulse_reports))
    return {"status": "TYPED_ROWS_VERIFIED_COLD_VERIFY_REQUIRED",
            "execution_qualified": False, "source_variant": "console",
            "program_commands": session.program_commands,
            "controller_read_commands": session.controller_read_commands,
            "operational_mmio_writes": session.operational_writes,
            "rows_verified": [op["row"] for op in intent["operations"]],
            "pulse_reports": pulse_reports,
            "final_complete_main_u32le_sha256": final["complete_main_u32le_sha256"]}


def run_typed_session(session: otp.VfiAppendSession,
                      intent: dict[str, Any], *,
                      pre_arm_confirmation: Callable[[str], bool],
                      source_variant: str | None = None) -> dict[str, Any]:
    """Experimental FPF/IFF executor over XRAY's guarded controller alphabet."""
    _validate_typed_live_intent(intent)
    if source_variant is None:
        source_variant = intent["source_variant"]
    if source_variant != intent["source_variant"]:
        raise TypedOtpImportError("source variant differs from signed typed intent")
    if source_variant == "console":
        if not isinstance(session, ConsoleTypedSession):
            raise TypedOtpImportError("console typed live requires its GPIO19/EN session")
        if session.write_strategy != otp.STRATEGY_PUBLIC_DIRECT:
            raise TypedOtpImportError("console typed live requires source-order SENSE strategy")
        return _run_console_typed_session(session, intent, pre_arm_confirmation)
    if session.write_strategy != otp.STRATEGY_EVIDENCE_GUARDED:
        raise TypedOtpImportError(
            "CiMP typed live requires EN-before-SENSE evidence-led strategy")
    operations = intent["operations"]
    baseline = session.runtime_baseline
    if baseline is None or len(baseline) != 512:
        raise TypedOtpImportError("certified held MAIN baseline is required")
    expected = list(baseline)
    # Native direct rows must remain exact under the held-state transform.
    for op in operations:
        if op["row"] <= 487 and op["before"] != expected[op["row"]]:
            raise TypedOtpImportError("held physical target row differs from source plan")
        expected[op["row"]] = op["after"]
    session.phase = "new"
    before_gates = session.gate_snapshot(require_armed=False, expected_en=0)
    if before_gates["EFP_STATUS"] != 0 or before_gates["RESENSE_DISABLE"] != 0:
        raise TypedOtpImportError(
            "CiMP typed live requires EFP=0, RESENSE_DISABLE=0 for EN-before-SENSE")
    session.initial_efp_status = before_gates["EFP_STATUS"]
    preflight = _two_pass_exact(session, baseline, "typed preflight before setup")
    after_gates = session.gate_snapshot(require_armed=False, expected_en=0)
    if after_gates["EFP_STATUS"] != session.initial_efp_status:
        raise TypedOtpImportError("EFP changed during typed preflight")
    if session.journal is None:
        raise TypedOtpImportError("typed execution requires a durable journal")
    session.journal.append(
        "LIVE_PREFLIGHT", "typed-live-preflight",
        complete_main_u32le_sha256=preflight["complete_main_u32le_sha256"],
        gates={key: f"0x{value:08x}" for key, value in before_gates.items()})
    if pre_arm_confirmation(preflight["complete_main_u32le_sha256"]) is not True:
        raise TypedOtpImportError("operator did not confirm exact live pre-state")
    session.journal.append(
        "OPERATOR_CONFIRMED", "typed-operator-confirmed",
        complete_main_u32le_sha256=preflight["complete_main_u32le_sha256"])
    session.journal.append(
        "GOLDILOCKS_PASSIVE", "goldilocks-passive",
        source_variant="cimp",
        gates={key: f"0x{value:08x}" for key, value in before_gates.items()})
    session.journal.append(
        "LIVE_IMAGE_BOUND", "live-image-bound",
        complete_main_u32le_sha256=preflight["complete_main_u32le_sha256"],
        compare_u32le_sha256=otp._packed_sha256(baseline[:488]),
        suffix_u32le_sha256=otp._packed_sha256(baseline[488:]))
    session.phase = "preflight"
    session.sense_and_arm()
    session.finalize_armed_runtime_baseline()
    current = list(baseline)
    captures = []
    for op in operations:
        captures.append(_program_typed_one(session, op, current))
    if any(op["plane"] == "iff" for op in operations):
        # A partial four-word IFF header/data sequence is intentionally not
        # parsed between pulses.  Only the completed suffix is parseable.
        otp.validate_live_ff_iff_structure(current, 484)
    else:
        otp.validate_live_ff_iff_structure(current, intent["iff_start"])
    final = _two_pass_exact(session, current, "typed final complete image")
    session.gate_snapshot(require_armed=True)
    session.journal.append("TYPED_FINAL_IMAGE_VERIFIED", "typed-final-image-verified",
                           complete_main_u32le_sha256=final[
                               "complete_main_u32le_sha256"],
                           source_variant="cimp", pulses=session.program_commands)
    return {"status": "TYPED_ROWS_VERIFIED_COLD_VERIFY_REQUIRED",
            "execution_qualified": False, "program_commands": session.program_commands,
            "controller_read_commands": session.controller_read_commands,
            "operational_mmio_writes": session.operational_writes,
            "rows_verified": [op["row"] for op in operations],
            "prefix_captures": captures,
            "final_complete_main_u32le_sha256": otp._packed_sha256(current)}


def execute_typed_live(intent: dict[str, Any], intent_path: Path,
                       approvals: dict[str, Any], trust: dict[str, Any],
                       held_capture_path: Path, journal_path: Path, *,
                       approvals_path: Path | None = None,
                       trust_path: Path | None = None,
                       write_strategy: str, source_variant: str,
                       sysfs_root: str = "/sys/bus/pci/devices",
                       input_func: Callable[[str], str] = input,
                       stdin_isatty: bool | None = None,
                       stderr_isatty: bool | None = None,
                       bar_factory: Callable[[str], Any] = otp.MappedBar0) -> dict[str, Any]:
    """Opt-in experimental source-typed one-shot session; never auto-retry.

    The route has a userspace BAR ownership race and no board-qualified
    waveform.  Its result is never a certified physical unlock.  It is kept
    separate from the blank-FF v3 backend. Console FF uses a two-pulse path.
    """
    otp.validate_write_strategy(write_strategy)
    if sysfs_root != "/sys/bus/pci/devices" or os.geteuid() != 0:
        raise TypedOtpImportError("typed execution requires root and canonical PCI sysfs")
    if intent.get("schema") != SCHEMA or "live_binding" not in intent:
        raise TypedOtpImportError("typed execution requires an exact-card bound intent")
    _validate_typed_live_intent(intent)
    if source_variant != intent["source_variant"]:
        raise TypedOtpImportError("source variant differs from signed typed intent")
    strategy_by_source = {"console": otp.STRATEGY_PUBLIC_DIRECT,
                          "cimp": otp.STRATEGY_EVIDENCE_GUARDED}
    if write_strategy != strategy_by_source[source_variant]:
        raise TypedOtpImportError("typed live write strategy differs from pinned source")
    if (trust_path is None or str(trust_path) != CANONICAL_TRUST_STORE or
            trust_path.is_symlink() or not trust_path.is_file()):
        raise TypedOtpImportError("typed execution requires the canonical public-key trust store")
    trust_stat = trust_path.stat()
    if trust_stat.st_uid != 0 or trust_stat.st_mode & 0o022:
        raise TypedOtpImportError("typed public-key trust store is not root-owned and protected")
    trust_bytes = trust_path.read_bytes()
    if (intent["live_binding"].get("trust_store_sha256") != _sha(trust_bytes) or
            strict_json_loads(trust_bytes) != trust):
        raise TypedOtpImportError("signed intent is bound to another trust-store revision")
    if (approvals_path is None or not approvals_path.is_absolute() or
            not approvals_path.is_file() or approvals_path.is_symlink()):
        raise TypedOtpImportError("detached approvals require exact absolute regular file")
    approvals_bytes = approvals_path.read_bytes()
    if strict_json_loads(approvals_bytes) != approvals:
        raise TypedOtpImportError("detached approvals changed before verification")
    certified = verify_two_person_approval(intent, approvals, trust)
    if stdin_isatty is None:
        stdin_isatty = sys.stdin.isatty()
    if stderr_isatty is None:
        stderr_isatty = sys.stderr.isatty()
    if (not intent_path.is_absolute() or not intent_path.is_file() or
            intent_path.is_symlink()):
        raise TypedOtpImportError("signed intent must be an absolute regular file")
    intent_bytes = intent_path.read_bytes()
    on_disk = strict_json_loads(intent_bytes)
    if on_disk != intent:
        raise TypedOtpImportError("signed intent file differs from recomputed source")
    if (not held_capture_path.is_absolute() or not held_capture_path.is_file() or
            held_capture_path.is_symlink()):
        raise TypedOtpImportError("held-state native capture must be an absolute regular file")
    age = time.time() - held_capture_path.stat().st_mtime
    if not -5 <= age <= otp.HELD_CAPTURE_MAX_AGE_SECONDS:
        raise TypedOtpImportError("held-state capture is stale or future-dated")
    binding = intent["live_binding"]
    baseline = _main_from_digest_bound_intent(intent)
    if binding.get("tool_sha256") != _sha(Path(__file__).read_bytes()) or binding.get(
            "otp_backend_sha256") != _sha(Path(otp.__file__).read_bytes()):
        raise TypedOtpImportError("signed intent is bound to another tool/backend build")
    validated = {
        "bdf": intent["bdf"], "identity": binding["identity"],
        "post_cold_identity": binding["post_cold_identity"],
        "baseline": baseline, "rir": binding["rir"],
        "iff_boundary": intent["iff_start"],
        "profile_id": f"{source_variant}-typed-otp-experimental",
        "path": str(intent_path),
        "file_sha256": _sha(intent_bytes),
        "content_sha256": intent["intent_sha256"],
        "operations": intent["operations"],
    }
    held = otp.validate_held_state_capture(held_capture_path, validated)
    state_root = Path(otp.CANONICAL_STATE_DIR)
    otp._validate_state_directory(state_root)
    if journal_path.parent.resolve() != state_root.resolve():
        raise TypedOtpImportError("journal must be directly in canonical OTP state directory")
    otp._require_journal_basename(journal_path, intent["bdf"])
    boot_id = otp._read_boot_id(otp.CANONICAL_BOOT_ID_PATH)
    journal = None
    session = None
    with ExitStack() as guards:
        guards.enter_context(_host_lock(HOST_LIVE_LOCK))
        guards.enter_context(otp.DeviceLock(state_root, intent["bdf"]))
        otp.assert_no_unresolved_journals(state_root, validated, journal_path)
        first = otp.inspect_live_identity(sysfs_root, intent["bdf"],
                                          binding["identity"], require_ownership=True)
        journal = otp.DurableJournal(
            journal_path, validated, boot_id, _sha(Path(__file__).read_bytes()),
            write_strategy=write_strategy)
        try:
            journal.append("CREATED", "session-created",
                           backend=f"{source_variant}-typed-otp-experimental",
                           otp_backend_sha256=binding["otp_backend_sha256"],
                           source_commits=intent["source_commits"],
                           signed_approval=certified,
                           held_state_capture_sha256=held["file_sha256"])
            with bar_factory(first["resource0"]) as bar:
                rebound = otp.inspect_live_identity(
                    sysfs_root, intent["bdf"], binding["identity"],
                    require_ownership=True)
                if rebound != first:
                    raise TypedOtpImportError("PCI identity/resource changed across BAR0 open")

                def ownership_check() -> bool:
                    current = otp.inspect_live_identity(
                        sysfs_root, intent["bdf"], binding["identity"],
                        require_ownership=True)
                    if current != first:
                        raise TypedOtpImportError("PCI ownership changed before command")
                    return True

                session_class = (ConsoleTypedSession if source_variant == "console"
                                 else otp.VfiAppendSession)
                session = session_class(
                    bar, validated, journal=journal,
                    ownership_check=ownership_check,
                    held_baseline=held["runtime_baseline"],
                    write_strategy=write_strategy)
                journal.append("IDENTITY_BOUND", "identity-bound",
                               live_identity=first["identity"])
                journal.append("RUNTIME_AUTHORIZED", "runtime-authorized",
                               signed_approval=certified,
                               intent_path=str(intent_path),
                               intent_file_sha256=_sha(intent_bytes),
                               approvals_path=str(approvals_path),
                               approvals_file_sha256=_sha(approvals_bytes),
                               trust_store_path=str(trust_path),
                               trust_store_file_sha256=_sha(trust_bytes))
                result = run_typed_session(
                    session, intent, pre_arm_confirmation=lambda image_digest:
                    _confirm_typed(intent, input_func=input_func,
                                   stdin_isatty=stdin_isatty,
                                   stderr_isatty=stderr_isatty,
                                   preflight_sha256=image_digest),
                    source_variant=source_variant)
                final = otp.inspect_live_identity(
                    sysfs_root, intent["bdf"], binding["identity"],
                    require_ownership=True)
                if final != first:
                    raise TypedOtpImportError("PCI identity/resource changed before terminal")
                journal.append("PENDING_COLD_VERIFY", "session-terminal",
                               rows_verified=result["rows_verified"],
                               cold_verify_required=True,
                               execution_qualified=False)
                result["journal"] = str(journal_path)
                result["intent_sha256"] = intent["intent_sha256"]
                result["automatic_retry_forbidden"] = True
                return result
        except Exception as exc:
            poisoned = bool(session and session.poisoned)
            uncertain = bool(session and session.command_uncertain)
            attempts = session.attempts_committed if session else 0
            programs = session.program_commands if session else 0
            setup = bool(session and session.setup_started)
            terminal, rule = otp._failure_terminal_policy(
                poisoned, uncertain, attempts, programs, setup)
            try:
                journal.append(terminal, "session-terminal",
                               reason=str(exc), poison=poisoned,
                               command_uncertain=uncertain,
                               attempts_committed=attempts,
                               program_commands=programs, rule=rule)
            except Exception as journal_exc:  # noqa: BLE001  # journal failure may be any I/O exception
                raise otp.VfiAppendUncertain(
                    f"{exc}; terminal journal write failed: {journal_exc}") from exc
            raise
        finally:
            journal.close()


def _main_from_digest_bound_intent(intent: dict[str, Any]) -> list[int]:
    # A signed digest alone cannot reconstruct bytes.  The caller must attach
    # the complete image as a verified, exact source artifact at execution.
    rows = intent.get("baseline_main_rows")
    if (not isinstance(rows, list) or len(rows) != 512 or
            any(type(word) is not int or not 0 <= word <= 0xFFFFFFFF for word in rows)
            or otp._packed_sha256(rows) != intent.get("source_main_sha256")):
        raise TypedOtpImportError("signed intent lacks exact complete MAIN bytes")
    return rows


def _write_output(output: str, document: dict[str, Any]) -> None:
    data = json.dumps(document, sort_keys=True, indent=2) + "\n"
    if output == "-":
        sys.stdout.write(data)
        return
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(output, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("review", "review-cimp", "live-preflight",
                                           "execute-v3-ff", "experimental-typed-execute"))
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--main", type=Path,
                        help="console: complete 2048-byte little-endian MAIN image")
    parser.add_argument("--snapshot", type=Path,
                        help="CiMP: complete native cold snapshot JSON")
    parser.add_argument("--trusted-rows", required=True, type=Path,
                        help="explicit 512-byte 0/1 row-trust vector")
    parser.add_argument("--identity", type=Path,
                        help="exact card PCI identity JSON for live preflight")
    parser.add_argument("--post-cold-identity", type=Path,
                        help="explicit six-field expected identity after an identity FF burn")
    parser.add_argument("--rir", type=Path,
                        help="complete 32-byte little-endian RIR image for signed live binding")
    parser.add_argument("--expires-utc",
                        help="signed typed-intent expiry, strict UTC ISO-8601 with Z")
    parser.add_argument("--sealed-v3", type=Path,
                        help="separately reviewed XRAY v3 blank-FF manifest")
    parser.add_argument("--intent", type=Path,
                        help="exact signed typed intent emitted by review")
    parser.add_argument("--approvals", type=Path,
                        help="two detached Ed25519 signatures over the typed intent")
    parser.add_argument("--trust-store", type=Path,
                        help="offline-controlled public-key trust policy")
    parser.add_argument("--accept-userspace-race", action="store_true")
    parser.add_argument("--acknowledge-electrical-unqualified", action="store_true")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--held-state-capture", type=Path)
    parser.add_argument("--journal", type=Path)
    parser.add_argument("--profile")
    parser.add_argument("--write-strategy", choices=otp.WRITE_STRATEGIES)
    parser.add_argument("--source-variant", choices=SOURCE_VARIANTS,
                        help="exact electrical source variant; mandatory for typed live")
    parser.add_argument("--output", default="-")
    args = parser.parse_args(argv)
    try:
        identity = (strict_json_loads(args.identity.read_bytes())
                    if args.identity is not None else None)
        if identity is not None and not isinstance(identity, dict):
            raise TypedOtpImportError("identity must be a JSON object")
        post_identity = (strict_json_loads(args.post_cold_identity.read_bytes())
                         if args.post_cold_identity is not None else None)
        if post_identity is not None and not isinstance(post_identity, dict):
            raise TypedOtpImportError("post-cold identity must be a JSON object")
        bind_live = (args.rir is not None or args.expires_utc is not None or
                     post_identity is not None)
        cimp = (args.action == "review-cimp" or
                args.source_variant == "cimp")
        if cimp:
            if args.snapshot is None:
                raise TypedOtpImportError("CiMP review requires --snapshot")
            if post_identity is not None:
                raise TypedOtpImportError("CiMP column route cannot change identity")
            snapshot = _source_plan(args.snapshot)
            intent = review_cimp_burn(_source_plan(args.plan), snapshot,
                                      _trust(args.trusted_rows))
            rows = [_u32(word, "CiMP MAIN row") for word in snapshot["rows"]]
            if args.main is not None and _main(args.main) != rows:
                raise TypedOtpImportError("CiMP snapshot and --main image differ")
            if bind_live:
                if (identity is None or args.rir is None or
                        args.expires_utc is None or args.trust_store is None):
                    raise TypedOtpImportError(
                        "CiMP live binding needs --identity, --rir, --expires-utc and --trust-store")
                intent = bind_cimp_review(intent, rows, identity,
                                          _rir(args.rir), args.expires_utc,
                                          _sha(args.trust_store.read_bytes()))
        else:
            if args.main is None:
                raise TypedOtpImportError("console review requires --main")
            rows = _main(args.main)
            intent = review_typed_burn(
                _source_plan(args.plan), rows, _trust(args.trusted_rows),
                identity=identity if bind_live else None,
                rir=_rir(args.rir) if args.rir is not None else None,
                expires_utc=args.expires_utc if bind_live else None,
                post_cold_identity=post_identity,
                trust_store_sha256=(_sha(args.trust_store.read_bytes())
                                      if args.trust_store is not None and bind_live else None))
        if args.action in ("review", "review-cimp"):
            _write_output(args.output, intent)
            return 0
        if args.action == "live-preflight":
            if args.identity is None:
                raise TypedOtpImportError("live preflight requires --identity")
            if identity is None:
                raise TypedOtpImportError("live preflight requires exact identity")
            _write_output(args.output, live_preflight(intent, rows, identity))
            return 0
        if args.action == "experimental-typed-execute":
            if args.source_variant is None:
                raise TypedOtpImportError("typed live requires --source-variant")
            if not all((args.intent, args.approvals, args.trust_store,
                        args.held_state_capture, args.journal,
                        args.write_strategy, args.identity, args.rir,
                        args.expires_utc)):
                raise TypedOtpImportError(
                    "experimental-typed-execute needs signed --intent, --approvals, "
                    "--trust-store, --held-state-capture, --journal, "
                    "--write-strategy, --identity, --rir and --expires-utc")
            if not (args.accept_userspace_race and
                    args.acknowledge_electrical_unqualified):
                raise TypedOtpImportError(
                    "experimental typed execution requires both risk acknowledgements")
            if args.output != "-" and (Path(args.output).exists() or
                                        Path(args.output).is_symlink()):
                raise TypedOtpImportError("execution output must be create-only")
            signed_intent = strict_json_loads(args.intent.read_bytes())
            if signed_intent != intent:
                raise TypedOtpImportError("signed intent differs from source/current inputs")
            approvals = strict_json_loads(args.approvals.read_bytes())
            trust = strict_json_loads(args.trust_store.read_bytes())
            if not isinstance(approvals, dict) or not isinstance(trust, dict):
                raise TypedOtpImportError("approval/trust documents must be JSON objects")
            _write_output(args.output, execute_typed_live(
                intent, args.intent, approvals, trust, args.held_state_capture,
                args.journal, approvals_path=args.approvals,
                trust_path=args.trust_store,
                write_strategy=args.write_strategy,
                source_variant=args.source_variant))
            return 0
        if cimp:
            raise TypedOtpImportError("CiMP FF queue cannot enter the console v3 FF route")
        if not all((args.sealed_v3, args.receipt, args.held_state_capture,
                    args.journal, args.profile, args.write_strategy)):
            raise TypedOtpImportError(
                "execute-v3-ff requires --sealed-v3, --receipt, --held-state-capture, "
                "--journal, --profile and --write-strategy")
        validated = otp.load_and_validate_manifest(
            args.sealed_v3, expected_bdf=intent["bdf"], expected_profile=args.profile)
        assert_v3_ff_equivalence(intent, validated)
        # The existing XRAY frontend owns the TTY receipt, one-shot journal,
        # held-state certificate and live programming session.  Never replace
        # that transaction with the console's unsealed userspace queue.
        command = [sys.executable, "-B", str(Path(__file__).with_name("170HX-XRAY.py")),
                   "full-write", str(args.sealed_v3), "--access", "otp-write",
                   "--execute", "--backend", otp.BACKEND_ID,
                   "--write-strategy", args.write_strategy,
                   "--bdf", intent["bdf"], "--profile", args.profile,
                   "--receipt", str(args.receipt), "--journal", str(args.journal),
                   "--held-state-capture", str(args.held_state_capture),
                   "--output", args.output]
        return subprocess.call(command)  # nosec B603
    except (OSError, ValueError, InfoRomApplyError, otp.VfiAppendError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
