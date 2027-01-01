#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Strict offline review of the console memory PLL and CiMP Gen4 sequences.

This module contains no hardware-write primitive. A source-described operation
is not an execution authorization, and supplied snapshots are not live reads.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

CONSOLE_COMMIT = "f0b199bdb0c44999f9668da016d5604b67c6fa0f"
CIMP_COMMIT = "00ae163296bfd2f23e58e493fc73ee523fb99a0b"
CONSOLE_SOURCE = (
    "https://github.com/portz3r0/pico-ga100vfi-console/blob/"
    + CONSOLE_COMMIT + "/host/ga100vfi/overclock.py"
)
CIMP_E1_SOURCE = (
    "https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/"
    + CIMP_COMMIT + "/tools/pcie/cmp-e1steps"
)
CIMP_RETRAIN_SOURCE = (
    "https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/"
    + CIMP_COMMIT + "/tools/pcie/cmp-gen4retrain"
)

PLL_LOCK = 0x903C7C
PLL_CFG = 0x903C90
PLL_COEFF = 0x903C98
PLL_COEFF_ALL = 0x98BC98
PRI_FENCE = 0x1211FC
PLL_PARTITIONS = 24
PLL_PARTITION_STRIDE = 0x4000
GEN23_DISABLE = 0x82057C
DISABLE_SW_OVERRIDE = 0x820084

# Name, address, bits to clear, bits to set. Order is an essential part of E1.
E1_STEPS = (
    ("VSEC_HIER", 0x88610, 0x00000000, 0x00001001),
    ("PRIV_MISC_1", 0x8841C, 0xC0005000, 0x00002800),
    ("CYA_0", 0x8C2C0, 0x0080200D, 0x00000000),
    ("88CE4", 0x88CE4, 0x000000FF, 0x00000014),
    ("88CE0", 0x88CE0, 0x0000003F, 0x00000006),
    ("PL_LINK_RATE", 0x8C1C0, 0x000F0000, 0x00040000),
    ("LINK_CONFIG_0", 0x8C040, 0x000C0000, 0x00000000),
)
E1_OFFSETS = frozenset((GEN23_DISABLE, DISABLE_SW_OVERRIDE)) | frozenset(
    step[1] for step in E1_STEPS
)
_BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[01][0-9a-f]\.[0-7]\Z")


class VolatileReviewError(ValueError):
    """The supplied offline snapshot is malformed or fails a prerequisite."""


def _integer(value: Any, label: str, maximum: int = 0xFFFFFFFF) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise VolatileReviewError(f"{label} must be an unsigned integer <= {maximum}")
    return value


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or any(type(key) is not str for key in value):
        raise VolatileReviewError(f"{label} must be an object with string keys")
    return value


def _fields(value: Mapping[str, Any], label: str, required: set[str]) -> None:
    if set(value) != required:
        missing = sorted(required - set(value))
        extra = sorted(set(value) - required)
        raise VolatileReviewError(f"{label} fields differ: missing={missing}, extra={extra}")


def _identity(value: Any, *, cmp_only: bool) -> dict[str, Any]:
    raw = _mapping(value, "identity")
    _fields(raw, "identity", {"bdf", "vendor_id", "device_id",
                              "subsystem_vendor_id", "subsystem_device_id", "uuid"})
    bdf = raw["bdf"]
    if not isinstance(bdf, str) or _BDF.fullmatch(bdf) is None:
        raise VolatileReviewError("identity.bdf must be a canonical lowercase PCI address")
    uuid = raw["uuid"]
    if not isinstance(uuid, str) or not uuid.startswith("GPU-") or len(uuid) < 8:
        raise VolatileReviewError("identity.uuid must be a GPU UUID")
    identity: dict[str, Any] = {"bdf": bdf, "uuid": uuid}
    for key in ("vendor_id", "device_id", "subsystem_vendor_id", "subsystem_device_id"):
        identity[key] = _integer(raw[key], "identity." + key, 0xFFFF)
    if identity["vendor_id"] != 0x10DE:
        raise VolatileReviewError("identity is not an NVIDIA PCI function")
    allowed = (0x20C2,) if cmp_only else (0x20C2, 0x20B5, 0x2082, 0x2080)
    if identity["device_id"] not in allowed:
        raise VolatileReviewError("device ID is outside this review route")
    return identity


def _word(raw: Any, label: str, *, allow_all_ones: bool = False) -> int:
    word = _integer(raw, label)
    if (word & 0xFFF00000) == 0xBAD00000 or (word == 0xFFFFFFFF and not allow_all_ones):
        raise VolatileReviewError(f"{label} is a BAR error sentinel")
    return word


def _registers(value: Any, required: frozenset[int]) -> dict[int, int]:
    raw = _mapping(value, "registers")
    expected = {f"0x{offset:06x}" for offset in required}
    _fields(raw, "registers", expected)
    return {offset: _word(raw[f"0x{offset:06x}"], f"registers.0x{offset:06x}")
            for offset in required}


def _base(route: str, identity: Mapping[str, Any], source: str) -> dict[str, Any]:
    return {
        "schema": "170hx-xray-volatile-source-plan-v1",
        "route": route,
        "identity": dict(identity),
        "source": source,
        "input_identity_independently_verified": False,
        "evidence_stage": "representable",
        "execution_eligible": False,
        "hardware_access": False,
        "write_authorized": False,
        "execution_blockers": [
            "Offline snapshot is not an exact-current live card capture.",
            "No exclusive, driver-coordinated, kernel-owned BAR transaction is implemented.",
            "No on-card recovery and host power-cycle qualification is attached to this plan.",
        ],
    }


def review_memory_pll(document: Mapping[str, Any]) -> dict[str, Any]:
    """Model the console broadcast coefficient write, fence and readback."""
    doc = _mapping(document, "document")
    _fields(doc, "document", {"schema", "identity", "memory_pll"})
    schema = doc["schema"]
    if schema not in ("170hx-xray-memory-pll-observation-v1",
                      "170hx-xray-memory-pll-observation-v2"):
        raise VolatileReviewError("unsupported memory PLL observation schema")
    identity = _identity(doc["identity"], cmp_only=False)
    raw = _mapping(doc["memory_pll"], "memory_pll")
    legacy = schema.endswith("-v1")
    if legacy:
        _fields(raw, "memory_pll", {"lock", "configuration", "coefficient",
                                      "stock_multiplier", "target_multiplier"})
        # V1 preserves historical imports; it cannot establish that partition
        # zero is active when another FBPA hosts the live PLL observation.
        lock = _word(raw["lock"], "memory_pll.lock", allow_all_ones=True)
        cfg = _word(raw["configuration"], "memory_pll.configuration")
        old = _word(raw["coefficient"], "memory_pll.coefficient")
        selected_partition = 0
        observed_partitions = 1
    else:
        _fields(raw, "memory_pll", {"partitions", "stock_multiplier",
                                      "target_multiplier"})
        parts = raw["partitions"]
        if not isinstance(parts, list) or len(parts) != PLL_PARTITIONS:
            raise VolatileReviewError("memory_pll.partitions must contain all 24 FBPA samples")
        active: list[tuple[int, int, int, int]] = []
        for index, item in enumerate(parts):
            sample = _mapping(item, f"memory_pll.partitions[{index}]")
            _fields(sample, f"memory_pll.partitions[{index}]",
                    {"index", "lock", "configuration", "coefficient"})
            if _integer(sample["index"], "partition index", 23) != index:
                raise VolatileReviewError("memory PLL partition samples must be in physical order")
            coeff = _integer(sample["coefficient"], "partition coefficient")
            if coeff in (0, 0xFFFFFFFF) or (coeff & 0xFFF00000) == 0xBAD00000:
                continue
            configuration = _word(sample["configuration"], "partition configuration")
            if not configuration & 0x20:
                raise VolatileReviewError(f"active memory PLL partition {index} is unstable")
            permission = _word(sample["lock"], "partition lock", allow_all_ones=True)
            active.append((index, permission, configuration, coeff))
        if not active:
            raise VolatileReviewError("no active memory PLL partition was observed")
        selected_partition, lock, cfg, old = active[0]
        multipliers = {(coeff >> 8) & 0xFF for _, _, _, coeff in active}
        if len(multipliers) != 1:
            raise VolatileReviewError("active memory PLL partitions disagree on multiplier")
        observed_partitions = PLL_PARTITIONS
    if old == 0:
        raise VolatileReviewError("memory PLL coefficient zero is unavailable")
    stock = _integer(raw["stock_multiplier"], "memory_pll.stock_multiplier", 255)
    target = _integer(raw["target_multiplier"], "memory_pll.target_multiplier", 255)
    if not 30 <= stock <= 80 or not stock <= target <= 80:
        raise VolatileReviewError("target must be between stock multiplier and 80, stock >= 30")
    current = (old >> 8) & 0xFF
    if not 30 <= current <= 80:
        raise VolatileReviewError("current multiplier is outside the reviewed range")
    if not cfg & 0x20:
        raise VolatileReviewError("supplied PLL configuration is not stable")
    writable = bool(lock & 0x10)
    new = (old & ~0xFF00) | (target << 8)
    result = _base("console-memory-pll", identity, CONSOLE_SOURCE)
    result.update({
        "source_commit": CONSOLE_COMMIT,
        "source_sha256": "99712b38b96ed005e1177d638160aa6e26fb2802de3c3bdd8814c616d21db872",
        "snapshot": {"lock": lock, "configuration": cfg, "coefficient": old,
                     "selected_partition": selected_partition,
                     "observed_partitions": observed_partitions,
                     "legacy_partition0_only": legacy,
                     "current_multiplier": current, "stock_multiplier": stock,
                     "target_multiplier": target, "writable_lock_bit": writable},
        "candidate": None if not writable or new == old else {
            "write": {"name": "PLL_COEFF_ALL", "offset": PLL_COEFF_ALL,
                      "value": new, "width_bits": 32},
            "fence": {"name": "PRI_FENCE", "offset": PRI_FENCE,
                      "value": 0, "width_bits": 32},
            "poll": {"name": "PLL_CFG", "offset": PLL_CFG + selected_partition * PLL_PARTITION_STRIDE,
                     "stable_mask": 0x20, "reads_before_timed_poll": 500,
                     "timeout_seconds": 0.5},
            "readback": {"name": "PLL_COEFF", "offset": PLL_COEFF + selected_partition * PLL_PARTITION_STRIDE,
                         "expected": new},
            "on_failure": "Attempt old coefficient once; uncertain rollback requires cold restart.",
        },
        "no_op": new == old,
        "source_reports_writable": writable,
        "stock_mhz": stock * 27,
        "target_mhz": target * 27,
        "qualification_required": [
            "Exact-card live identity and BAR ownership checked at each write.",
            "Journal persisted before each command, with no automatic retry after ambiguity.",
            "HBM address/data and ECC tests at each multiplier step, with temperature and power telemetry.",
            "A validated rollback or cold power-cycle path on this board.",
        ],
        "source_cross_check_warning": (
            "Console 2.1.1 replaced struct.pack_into with an aligned native "
            "u32 memoryview store after a reported transient zero-store hazard. "
            "The exact PLL waveform and bound-driver ownership remain unmeasured."
        ),
    })
    if not writable:
        result["execution_blockers"].append("Console PLL_LOCK bit 4 is closed on the supplied snapshot.")
    if legacy:
        result["execution_blockers"].append(
            "V1 observed only partition zero; use V2 with all 24 FBPA samples before live review.")
    return result


def _link(raw: Any, label: str) -> dict[str, int]:
    value = _word(raw, label)
    speed = value & 0xF
    width = (value >> 4) & 0x3F
    if speed not in (1, 2, 3, 4, 5) or width not in (1, 2, 4, 8, 16):
        raise VolatileReviewError(f"{label} has an invalid link speed or width")
    return {"raw": value, "speed": speed, "width": width}


def _pcie_snapshot(value: Any, *, e1: bool) -> dict[str, Any]:
    raw = _mapping(value, "pcie")
    common = {"root_bdf", "driver_bound", "compute_process_count",
              "endpoint_lnksta", "root_lnksta", "endpoint_aer_ue",
              "root_aer_ue", "xid_count"}
    if not e1:
        common |= {"endpoint_lnkcap", "endpoint_lnkcap2", "root_lnkcap2"}
    _fields(raw, "pcie", common)
    root = raw["root_bdf"]
    if not isinstance(root, str) or _BDF.fullmatch(root) is None:
        raise VolatileReviewError("pcie.root_bdf must be canonical")
    if type(raw["driver_bound"]) is not bool:
        raise VolatileReviewError("pcie.driver_bound must be Boolean")
    count = _integer(raw["compute_process_count"], "pcie.compute_process_count", 65535)
    endpoint = _link(raw["endpoint_lnksta"], "pcie.endpoint_lnksta")
    port = _link(raw["root_lnksta"], "pcie.root_lnksta")
    if endpoint["speed"] != 3 or port["speed"] != 3:
        raise VolatileReviewError("both endpoint and root port must be at Gen3")
    if endpoint["width"] != port["width"]:
        raise VolatileReviewError("endpoint and root port link widths disagree")
    ue_endpoint = _word(raw["endpoint_aer_ue"], "pcie.endpoint_aer_ue")
    ue_port = _word(raw["root_aer_ue"], "pcie.root_aer_ue")
    xid = _integer(raw["xid_count"], "pcie.xid_count", (1 << 31) - 1)
    if ue_endpoint or ue_port:
        raise VolatileReviewError("uncorrectable PCIe AER status must be clear")
    if not raw["driver_bound"] or count:
        raise VolatileReviewError("CiMP preconditions require bound driver and no compute process")
    result = {"root_bdf": root, "driver_bound": True,
              "compute_process_count": 0, "endpoint_lnksta": endpoint,
              "root_lnksta": port, "endpoint_aer_ue": 0,
              "root_aer_ue": 0, "xid_count": xid}
    if not e1:
        result["endpoint_lnkcap"] = _word(raw["endpoint_lnkcap"], "pcie.endpoint_lnkcap")
        result["endpoint_lnkcap2"] = _word(raw["endpoint_lnkcap2"], "pcie.endpoint_lnkcap2")
        result["root_lnkcap2"] = _word(raw["root_lnkcap2"], "pcie.root_lnkcap2")
    return result


def review_cimp_e1(document: Mapping[str, Any]) -> dict[str, Any]:
    """Model seven ordered, masked BAR0 transforms, without touching BAR0."""
    doc = _mapping(document, "document")
    _fields(doc, "document", {"schema", "identity", "pcie", "registers"})
    if doc["schema"] != "170hx-xray-cimp-e1-observation-v1":
        raise VolatileReviewError("unsupported CiMP E1 observation schema")
    identity = _identity(doc["identity"], cmp_only=True)
    pcie = _pcie_snapshot(doc["pcie"], e1=True)
    if pcie["root_bdf"] == identity["bdf"]:
        raise VolatileReviewError("root port and endpoint cannot be the same PCI function")
    regs = _registers(doc["registers"], E1_OFFSETS)
    if regs[GEN23_DISABLE] != 0:
        raise VolatileReviewError("OPT_PCIE_BOOT_GEN23_DIS is set; CiMP reports a host halt at E1 write 7")
    if not regs[DISABLE_SW_OVERRIDE] & 1:
        raise VolatileReviewError("DISABLE_SW_OVERRIDE bit 0 is not set on the supplied snapshot")
    steps = []
    for index, (name, offset, clear_mask, set_mask) in enumerate(E1_STEPS, 1):
        before = regs[offset]
        after = ((before & ~clear_mask) | set_mask) & 0xFFFFFFFF
        steps.append({"index": index, "name": name, "offset": offset,
                      "width_bits": 32, "before": before, "clear_mask": clear_mask,
                      "set_mask": set_mask, "after": after,
                      "write_needed": before != after,
                      "mandatory_stop_if_readback_differs": True})
    result = _base("cimp-e1", identity, CIMP_E1_SOURCE)
    result.update({
        "source_commit": CIMP_COMMIT,
        "source_sha256": "2b8792033809ad155545745e2f2b1bbdd2d4e5602eb5279cb051c710374ae9a4",
        "snapshot": {"pcie": pcie,
                     "registers": {f"0x{offset:06x}": regs[offset] for offset in sorted(regs)}},
        "ordered_steps": steps,
        "last_step_special_handling": {
            "before": "Set Hardware Autonomous Speed Disable, LnkCtl2 bit 5, on root and endpoint.",
            "after": "No BAR0 access for 3 seconds; read root link/AER before endpoint BAR0.",
        },
        "per_step_required_checks": [
            "Exact-card PCI identity, D0, BAR and ownership generation unchanged.",
            "Persist journal-before-write; one aligned 32-bit store only.",
            "Exact register readback; stop immediately on mismatch or poisoned read.",
            "Both links remain Gen3 at original width, no new AER UE or Xid.",
        ],
        "postcondition": "Fresh endpoint/root PCI capture is required before Gen4 retrain.",
        "source_gap": (
            "At this pinned revision cmp-e1steps prints a readback mismatch but does "
            "not make mismatch alone a stopping condition; XRAY requires it."
        ),
    })
    return result


def review_cimp_retrain(document: Mapping[str, Any]) -> dict[str, Any]:
    """Model the post-E1, one-attempt config-space Gen4 retrain."""
    doc = _mapping(document, "document")
    _fields(doc, "document", {"schema", "identity", "pcie"})
    if doc["schema"] != "170hx-xray-cimp-retrain-observation-v1":
        raise VolatileReviewError("unsupported CiMP retrain observation schema")
    identity = _identity(doc["identity"], cmp_only=True)
    pcie = _pcie_snapshot(doc["pcie"], e1=False)
    if pcie["root_bdf"] == identity["bdf"]:
        raise VolatileReviewError("root port and endpoint cannot be the same PCI function")
    if pcie["endpoint_lnkcap"] & 0xF != 4:
        raise VolatileReviewError("endpoint LnkCap does not advertise Gen4 after E1")
    if not pcie["endpoint_lnkcap2"] & 0x10 or not pcie["root_lnkcap2"] & 0x10:
        raise VolatileReviewError("endpoint and root LnkCap2 must advertise 16 GT/s")
    result = _base("cimp-gen4-retrain", identity, CIMP_RETRAIN_SOURCE)
    result.update({
        "source_commit": CIMP_COMMIT,
        "source_sha256": "20959cd06de9405a1134ae6819bd199050f62c2b4b7ce21e388775a56707765b",
        "snapshot": {"pcie": pcie},
        "ordered_steps": [
            {"index": 1, "target": pcie["root_bdf"],
             "pci_capability": "CAP_EXP", "register": "LnkCtl2", "offset_in_cap": 0x30,
             "width_bits": 16, "mask": 0x000F, "value": 4},
            {"index": 2, "target": identity["bdf"],
             "pci_capability": "CAP_EXP", "register": "LnkCtl2", "offset_in_cap": 0x30,
             "width_bits": 16, "mask": 0x000F, "value": 4},
            {"index": 3, "target": pcie["root_bdf"],
             "pci_capability": "CAP_EXP", "register": "LnkCtl", "offset_in_cap": 0x10,
             "width_bits": 16, "mask": 0x0020, "value": 0x0020},
        ],
        "settle_seconds": 60,
        "sample_interval_seconds": 5,
        "on_failure": "If link remains readable, park both target speeds at Gen3; do not retrain again this boot.",
        "on_link_loss": "Do not touch the card; cold power cycle and inspect root port first.",
        "required_postcondition": "Both ends Gen4 at no less than original width; no new AER UE or Xid; bandwidth and long settle still required.",
    })
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline review of source-mapped volatile PLL and PCIe routes")
    parser.add_argument("route", choices=("memory-pll", "cimp-e1", "cimp-retrain"))
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path,
                        help="write JSON to a new file; stdout if omitted")
    args = parser.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
        reviewer = {"memory-pll": review_memory_pll,
                    "cimp-e1": review_cimp_e1,
                    "cimp-retrain": review_cimp_retrain}[args.route]
        result = reviewer(doc)
        encoded = json.dumps(result, sort_keys=True, indent=2) + "\n"
        if args.output is None:
            sys.stdout.write(encoded)
        else:
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(encoded)
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(2, f"review refused: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
