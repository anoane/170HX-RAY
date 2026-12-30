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


def review_provision_candidate(before: bytes, after: bytes,
                               expected_ecc: str) -> dict[str, Any]:
    """Verify an external flat-IFR provisioning candidate without flashing it.

    This is an independent byte-level admission check for the console 2.0
    EEN/ECC route.  An accepted file is only structurally consistent with the
    supported native layout; it is not card-bound or safe to flash.
    """
    if expected_ecc not in ("on", "off", "preserve"):
        raise ValueError("expected_ecc must be on, off, or preserve")
    original = inspect_flat_ifr(before)
    candidate = inspect_flat_ifr(after)
    old_objects = original["objects"]
    new_objects = candidate["objects"]
    old_tags = [entry["tag"] for entry in old_objects]
    new_tags = [entry["tag"] for entry in new_objects]
    if new_tags[:len(old_tags)] != old_tags:
        raise ValueError("candidate moved, removed, or reordered an existing IFR object")
    additions = new_tags[len(old_tags):]
    if additions not in ([], ["EEN"], ["ECC"], ["EEN", "ECC"]):
        raise ValueError("candidate adds an unsupported IFR object")
    old_by_tag = {entry["tag"]: entry for entry in old_objects}
    new_by_tag = {entry["tag"]: entry for entry in new_objects}
    for tag in old_tags:
        old, new = old_by_tag[tag], new_by_tag[tag]
        if old["offset"] != new["offset"] or old["bytes"] != new["bytes"]:
            raise ValueError(f"candidate relocated or resized existing {tag} object")
        old_bytes = before[old["offset"]:old["offset"] + old["bytes"]]
        new_bytes = after[new["offset"]:new["offset"] + new["bytes"]]
        if tag not in ("ROM", "EEN") and old_bytes != new_bytes:
            raise ValueError(f"candidate changed existing {tag} object")

    cursor = len(before)
    for index, tag in enumerate(additions):
        entry = new_by_tag[tag]
        slot = 14 + 5 * (len(old_objects) - 1 + index)
        if slot > 104 or entry["offset"] != cursor:
            raise ValueError("candidate directory or appended object placement is invalid")
        expected_entry = tag.encode("ascii") + cursor.to_bytes(2, "little")
        if after[slot:slot + 5] != expected_entry:
            raise ValueError("candidate directory entry disagrees with object placement")
        payload = after[cursor:cursor + entry["bytes"]]
        if tag == "EEN":
            default_een = EEN_HEADER + b"\xff" * 104
            enabled_een = default_een[:8] + (0xFFFFFFFE).to_bytes(4, "little") + default_een[12:]
            if payload not in (default_een, enabled_een):
                raise ValueError("new EEN object differs from the supported default")
        elif tag == "ECC":
            if (len(payload) != 19936 or payload[:8] != b"ECC\x06\x10\xe0\x4d\x01"
                    or any(payload[8:])):
                raise ValueError("new ECC object differs from the supported default")
        cursor += entry["bytes"]
    if cursor != len(after):
        raise ValueError("candidate has unexplained appended bytes")

    permitted: set[int] = set()
    for index in range(len(additions)):
        slot = 14 + 5 * (len(old_objects) - 1 + index)
        permitted.update(range(slot, slot + 5))
    if "EEN" in old_by_tag:
        entry = old_by_tag["EEN"]
        permitted.update(range(entry["offset"], entry["offset"] + entry["bytes"]))
    changed = [offset for offset, (left, right) in enumerate(zip(before, after))
               if left != right]
    if any(offset not in permitted for offset in changed):
        raise ValueError("candidate changed bytes outside EEN and new directory entries")

    if "EEN" in old_by_tag:
        entry = old_by_tag["EEN"]
        old_een = before[entry["offset"]:entry["offset"] + entry["bytes"]]
        new_een = after[entry["offset"]:entry["offset"] + entry["bytes"]]
        if len(old_een) != 112 or old_een[:8] != EEN_HEADER:
            raise ValueError("existing EEN version is unsupported")
        if old_een != new_een:
            active = next((pos for pos in range(8, 112, 4)
                           if int.from_bytes(old_een[pos:pos + 4], "little")), None)
            if active is None:
                raise ValueError("existing EEN journal is exhausted")
            word = int.from_bytes(old_een[active:active + 4], "little")
            intended = bytearray(old_een)
            intended[active:active + 4] = (word & (word - 1)).to_bytes(4, "little")
            if bin(word).count("1") & 1 or bytes(intended) != new_een:
                raise ValueError("EEN edit is not the supported single-bit parity step")

    before_fields = inspect_semantics(before)["fields"]
    after_fields = inspect_semantics(after)["fields"]

    def request(fields: list[dict[str, Any]]) -> bool | None:
        return next((field.get("requested_enabled") for field in fields
                     if field.get("object") == "EEN"), None)

    prior, proposed = request(before_fields), request(after_fields)
    if ((expected_ecc == "on" and proposed is not True)
            or (expected_ecc == "off" and proposed is not False)
            or (expected_ecc == "preserve" and proposed != prior)):
        raise ValueError("candidate EEN request differs from the declared expectation")
    return {
        "schema": "170hx-xray-inforom-provision-review-v1",
        "source": "portz3r0/pico-ga100vfi-console v2.0.0 native IFR route; independently verified structure",
        "before_sha256": hashlib.sha256(before).hexdigest(),
        "after_sha256": hashlib.sha256(after).hexdigest(),
        "before_bytes": len(before),
        "after_bytes": len(after),
        "added_objects": additions,
        "changed_original_offsets": changed,
        "een_request_before": prior,
        "een_request_after": proposed,
        "expected_ecc": expected_ecc,
        "admitted_offline_structure": True,
        "card_identity_bound": False,
        "gpu_access_performed": False,
        "flash_authorized": False,
        "functional_ecc_proven": False,
        "limits": [
            "Native IFR object consistency does not prove SPI placement or same-card identity.",
            "EEN request and ECC object presence do not prove ECC initialization or correction.",
            "A separate, card-bound backup, cold route review and functional test are required.",
        ],
    }


def review_identity_candidate(before: bytes, after: bytes,
                              pci_device: int, pci_subsystem_device: int) -> dict[str, Any]:
    """Admit only an object-relative IMG identity edit in a flat IFR copy.

    Console v2 uses flat offsets 136/140, which equal IMG+24/+28 only when
    IMG begins at byte 112.  Resolve the directory instead of assuming that
    layout.  This verifies a candidate file, never the desirability of a flash.
    """
    for label, value in (("pci_device", pci_device),
                         ("pci_subsystem_device", pci_subsystem_device)):
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFF:
            raise ValueError(f"{label} must be a 16-bit unsigned integer")
    old_inventory = inspect_flat_ifr(before)
    new_inventory = inspect_flat_ifr(after)
    old_objects = old_inventory["objects"]
    new_objects = new_inventory["objects"]
    if len(before) != len(after) or [
        (item["tag"], item["offset"], item["bytes"], item["version"])
        for item in old_objects
    ] != [
        (item["tag"], item["offset"], item["bytes"], item["version"])
        for item in new_objects
    ]:
        raise ValueError("identity candidate changes the InfoROM object layout")
    img = next((item for item in old_objects if item["tag"] == "IMG"), None)
    if img is None or img["bytes"] != 64:
        raise ValueError("supported IMG v1.0 object is required")
    base = img["offset"]
    if before[base:base + 8] != IMG_HEADER or after[base:base + 8] != IMG_HEADER:
        raise ValueError("supported IMG v1.0 header is required")
    expected = bytearray(before)
    expected[base + 24:base + 26] = pci_device.to_bytes(2, "little")
    expected[base + 28:base + 30] = pci_subsystem_device.to_bytes(2, "little")
    if bytes(expected) != after:
        raise ValueError("identity candidate modifies bytes outside the selected IMG IDs")
    return {
        "schema": "170hx-xray-inforom-id-review-v1",
        "before_sha256": hashlib.sha256(before).hexdigest(),
        "after_sha256": hashlib.sha256(after).hexdigest(),
        "img_offset": base,
        "pci_device_id_absolute_offset": base + 24,
        "pci_subsystem_device_id_absolute_offset": base + 28,
        "fixed_console_offsets_apply": base == 112,
        "target_pci_device": f"0x{pci_device:04x}",
        "target_pci_subsystem_device": f"0x{pci_subsystem_device:04x}",
        "admitted_offline_structure": True,
        "same_card_identity_proven": False,
        "flash_authorized": False,
        "source": "portz3r0/pico-ga100vfi-console@160ae9a:service.py:9848-10002; object-relative IMG map from native format",
        "reason": (
            "The console's flat 136/140 offsets are conditional on IMG at 112; "
            "the directory is authoritative for the candidate's actual layout. "
            "A byte-exact candidate still needs card binding and flash review."
        ),
    }
