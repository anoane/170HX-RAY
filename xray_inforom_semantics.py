# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline, version-bounded InfoROM field and conversion-policy inspection.

Offsets are relative to each validated object, never to a universal SPI image.
No patcher, NVFlash invocation, MMIO or fuse transport is provided here.
"""

from __future__ import annotations

import hashlib
from typing import Any

from xray_inforom_backup import inspect_flat_ifr

SOURCE_COMMIT = "5ae5a44484dd4b721f9660a2c71a3113aabe2a2a"
SOURCE_ROOT = (
    "https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/"
    + SOURCE_COMMIT + "/"
)
EEN_HEADER = b"EEN\x01\x00\x70\x00\x03"
IMG_HEADER = b"IMG\x01\x00\x40\x00\x00"


def _evidence(path: str, confidence: int, reason: str) -> dict[str, Any]:
    return {
        "source": SOURCE_ROOT + path,
        "source_commit": SOURCE_COMMIT,
        "certainty_percent": confidence,
        "certainty_reason": reason,
        "physical_validation": "not-established-by-source-parity",
    }


def inspect_semantics(data: bytes) -> dict[str, Any]:
    """Retain unknown objects while decoding only exact EEN/IMG versions."""
    inventory = inspect_flat_ifr(data)
    objects = {entry["tag"]: entry for entry in inventory["objects"]}
    fields: list[dict[str, Any]] = []
    for tag in ("EEN", "IMG"):
        entry = objects.get(tag)
        if entry is None:
            fields.append({"object": tag, "status": "absent"})
            continue
        base = entry["offset"]
        raw = data[base:base + entry["bytes"]]
        if tag == "EEN":
            if len(raw) != 112 or raw[:8] != EEN_HEADER:
                fields.append({"object": tag, "status": "unsupported-version",
                               "offset": base, "raw_sha256": entry["sha256"]})
                continue
            words = [int.from_bytes(raw[pos:pos + 4], "little")
                     for pos in range(8, 112, 4)]
            active = next((index for index, value in enumerate(words) if value), None)
            field: dict[str, Any] = {
                "object": tag, "field": "ecc-enable-request",
                "status": "journal-exhausted" if active is None else "decoded",
                "object_offset": base, "journal_offset_relative": 8,
                "journal_words_u32le": words,
                "active_word_index": active,
                "active_word_offset_absolute": None if active is None else base + 8 + active * 4,
                "requested_enabled": None if active is None else bool(bin(words[active]).count("1") & 1),
                "hardware_ecc_operational": "unknown",
                **_evidence("tools/ten_gb/inforom.py", 85,
                            "Exact source-version/header agreement and odd-parity algorithm; "
                            "no independent correction or fault-injection proof."),
            }
            fields.append(field)
        else:
            if len(raw) != 64 or raw[:8] != IMG_HEADER:
                fields.append({"object": tag, "status": "unsupported-version",
                               "offset": base, "raw_sha256": entry["sha256"]})
                continue
            for name, pos in (("pciDeviceId", 24), ("pciVendorId", 26),
                              ("pciSubsystemDeviceId", 28), ("pciSubsystemVendorId", 30)):
                fields.append({
                    "object": tag, "field": name, "status": "decoded",
                    "offset_relative": pos, "offset_absolute": base + pos,
                    "width_bytes": 2, "byte_order": "little",
                    "value": int.from_bytes(raw[pos:pos + 2], "little"),
                    **_evidence("tools/ten_gb/inforom.py", 90,
                                "Exact IMG v1.0 header and native patcher agree on the +24/+26/+28/+30 tuple; "
                                "this is InfoROM metadata, not a fuse or live PCI identity."),
                })
    return {
        "schema": "170hx-xray-inforom-semantics-v1",
        "sha256": hashlib.sha256(data).hexdigest(),
        "inventory": inventory, "fields": fields,
        "opaque_objects": [entry for entry in inventory["objects"]
                           if entry["tag"] not in ("ROM", "EEN", "IMG")],
        "limits": [
            "ECC object presence and EEN odd parity do not prove working ECC.",
            "Unknown versions and BBX/DEM/OMS/RRL payloads remain raw; no guessed offsets.",
            "Flat IFR directory offsets do not describe the physical SPI/JFS layout.",
            "Source confidence is an evidence assessment, not a measured probability.",
        ],
        "hardware_access": False, "write_authorized": False,
    }


def review_conversion(data: bytes, row6: int, row7: int, target_device: int) -> dict[str, Any]:
    """Report CiMP's ECC/InfoROM route prerequisites without authorizing writes."""
    for name, value in (("row6", row6), ("row7", row7)):
        if type(value) is not int or not 0 <= value <= 0xFFFFFFFF:
            raise ValueError(f"{name} must be a physical unsigned 32-bit MAIN row")
    if type(target_device) is not int or target_device not in (0x20B5, 0x20F1):
        raise ValueError("target must be A100 PCIe 0x20b5 or 0x20f1")
    report = inspect_semantics(data)
    enabled = tuple((row >> 28) & 1 for row in (row6, row7))
    controls = tuple((row >> 29) & 1 for row in (row6, row7))
    requested = next((field.get("requested_enabled") for field in report["fields"]
                      if field.get("object") == "EEN"), None)
    img_device = next((field["value"] for field in report["fields"]
                       if field.get("field") == "pciDeviceId"), None)
    img_vendor = next((field["value"] for field in report["fields"]
                       if field.get("field") == "pciVendorId"), None)
    # Match the restrictive source policy: either control bit prevents treating
    # the redundant ECC column pair as freely provisionable.
    source_ecc_candidate = enabled == (1, 1) and controls == (0, 0)
    blockers = []
    if requested is None:
        blockers.append("EEN request is absent, exhausted, or an unsupported version")
    if requested is True and not source_ecc_candidate:
        blockers.append("EEN requests ECC but the physical row pair fails CiMP's ECC prerequisite")
    if img_device != target_device:
        blockers.append("IMG metadata does not match the proposed A100 device ID")
    if img_vendor != 0x10DE:
        blockers.append("IMG metadata does not identify NVIDIA vendor 0x10de")
    return {
        "schema": "170hx-xray-inforom-conversion-review-v1",
        "inforom": report, "target_device": f"0x{target_device:04x}",
        "row6": f"0x{row6:08x}", "row7": f"0x{row7:08x}",
        "physical_rows_to_ifr_card_binding": "caller-supplied; not independently verified",
        "ecc_enable_bits": list(enabled), "ecc_control_bits": list(controls),
        "source_ecc_candidate": source_ecc_candidate,
        "source_policy_blockers": blockers,
        "non_ecc_route_requires": [
            "An independently reviewed board-compatible non-ECC VBIOS with exact digest binding",
            "EEN OFF established from a supported native object, per-card backups preserved",
            "Cold-power-cycle capture after identity/VBIOS changes and before InfoROM continuation",
            "Keep row-remapper writes ineligible while ECC prerequisites remain unproven",
        ],
        "sequence": [
            "Per-card full MAIN/RIR/shadow, VBIOS, InfoROM and VRM backups",
            "Review physical ECC enable/control columns and the selected VBIOS ECC expectations",
            "Complete and cold-verify the independently reviewed identity stage",
            "Flash the bound board-compatible VBIOS; cold-cycle and recapture identity",
            "Review IMG metadata and EEN request against the newly booted route",
            "Validate boot, HBM, ECC status/counters, SMs and relevant functional workloads",
        ],
        "sequence_scope": "source-derived route review; not a universal electrical procedure",
        **_evidence("tools/ten_gb/inforom.py", 80,
                    "Restrictive source preflight and workflow agree; per-specimen electrical "
                    "and cold-recovery evidence is still required."),
        "hardware_access": False, "write_authorized": False,
    }
