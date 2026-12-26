# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Review supplied PCIe/BAR1/P2P observations without accessing hardware.

The vendor register interpretation is pinned to a community kernel patch.
It is a source comparison, not a qualification of that patch on another board.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any


SOURCE_COMMIT = "b9e6cab94356f7f52717a43ae21f82fe5ed3031c"
SOURCE_URL = "https://github.com/givisok/cmp-170hx-driver-fuse"
SOURCE_PATCH = "kernel/9902-pci-quirk-cmp170hx-rebar-early-128g.patch"
MIB = 1 << 20
REGISTER_MAP = {
    "cya_resize_bar1": 0x88724,
    "bar1_config": 0x88DCC,
    "rebar_cap_bar1": 0x88BBC,
    "rebar_ctrl_bar1": 0x88BC0,
}
_FIELDS = frozenset({
    "schema", "bdf", "pci_device_id", "registers", "bar1_bytes", "vram_bytes",
    "wpr_end_bytes", "static_bar1", "caps_forced", "can_access_peer",
    "pci_power_state", "active_mapped_windows", "peer_test",
})


def _integer(value: Any, label: str, maximum: int) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("%s must be an integer in [0, %d]" % (label, maximum))
    return value


def _optional_integer(data: Mapping[str, Any], key: str) -> int | None:
    if key not in data:
        return None
    return _integer(data[key], key, (1 << 63) - 1)


def _optional_bool(data: Mapping[str, Any], key: str) -> bool | None:
    if key not in data:
        return None
    if type(data[key]) is not bool:
        raise ValueError("%s must be a boolean" % key)
    return bool(data[key])


def _registers(value: Any) -> dict[str, int]:
    if not isinstance(value, Mapping) or set(value) - REGISTER_MAP.keys():
        raise ValueError("registers must contain only named BAR1 registers")
    return {key: _integer(raw, "registers." + key, 0xFFFFFFFF)
            for key, raw in value.items()}


def _peer_test(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    keys = {"kind", "bytes_checked", "iterations", "all_bytes_verified", "match"}
    if not isinstance(value, Mapping) or set(value) != keys:
        raise ValueError("peer_test must contain exactly the five evidence fields")
    if value["kind"] not in ("capability-only", "data-copy"):
        raise ValueError("peer_test.kind is unsupported")
    result: dict[str, Any] = {"kind": value["kind"]}
    for key in ("bytes_checked", "iterations"):
        result[key] = _integer(value[key], "peer_test." + key, (1 << 63) - 1)
    for key in ("all_bytes_verified", "match"):
        result[key] = _optional_bool(value, key)
    return result


def review_pcie_p2p_observation(document: Mapping[str, Any]) -> dict[str, Any]:
    """Decode a strict offline observation; missing evidence stays unknown."""
    if not isinstance(document, Mapping) or set(document) - _FIELDS:
        raise ValueError("unexpected PCIe/P2P observation fields")
    if document.get("schema") != "170hx-xray-pcie-p2p-observation-v1":
        raise ValueError("unsupported PCIe/P2P observation schema")
    bdf = document.get("bdf")
    if bdf is not None and (not isinstance(bdf, str) or re.fullmatch(
        r"[0-9a-f]{4}:[0-9a-f]{2}:[01][0-9a-f]\.[0-7]", bdf
    ) is None):
        raise ValueError("bdf must be a canonical lowercase PCI address")
    device_id = document.get("pci_device_id")
    if device_id is not None:
        device_id = _integer(device_id, "pci_device_id", 0xFFFF)
    registers = _registers(document.get("registers", {}))
    bar1 = _optional_integer(document, "bar1_bytes")
    vram = _optional_integer(document, "vram_bytes")
    wpr_end = _optional_integer(document, "wpr_end_bytes")
    mapped = _optional_integer(document, "active_mapped_windows")
    static = _optional_bool(document, "static_bar1")
    forced = _optional_bool(document, "caps_forced")
    capability = _optional_bool(document, "can_access_peer")
    power = document.get("pci_power_state")
    if power is not None and power not in ("D0", "D1", "D2", "D3hot", "D3cold", "unknown"):
        raise ValueError("unsupported pci_power_state")
    test = _peer_test(document.get("peer_test"))
    decoded: dict[str, Any] = {}
    unreadable: list[str] = []
    for key, raw in registers.items():
        if raw == 0xFFFFFFFF or raw & 0xFFFF0000 == 0xBADF0000:
            unreadable.append(key)
            continue
        if key == "cya_resize_bar1":
            code = raw & 0x1F
            decoded[key] = {"size_code": code, "bytes": MIB << code,
                            "write_enable": bool(raw & 0x20)}
        elif key == "bar1_config":
            code = raw & 0xF
            decoded[key] = {"size_code": code, "bytes": MIB << (code + 6),
                            "overwrite": bool(raw & 0x80000000)}
        elif key == "rebar_ctrl_bar1":
            code = (raw >> 8) & 0x3F
            decoded[key] = {"size_code": code, "bytes": MIB << code}
        else:
            decoded[key] = {"supported_size_codes": [code for code in range(28)
                                                     if raw & (1 << (code + 4))]}
    register_sizes = {key: data["bytes"] for key, data in decoded.items()
                      if "bytes" in data}
    consistent = None if len(register_sizes) < 2 else len(set(register_sizes.values())) == 1
    covers_vram = None if bar1 is None or vram is None else bar1 >= vram
    covers_wpr = None if bar1 is None or wpr_end is None else bar1 >= wpr_end
    warnings: list[str] = []
    if unreadable:
        warnings.append("Register error sentinels are unavailable, not capability bits.")
    if consistent is False:
        warnings.append("Vendor and REBAR size readouts disagree.")
    if static is True and (covers_vram is False or covers_wpr is False):
        warnings.append("Static BAR1 does not cover the supplied VRAM or firmware endpoint.")
    if forced is True and static is False:
        warnings.append("Capability force without static BAR1 has a reported corruption failure.")
    if power is not None and power != "D0":
        warnings.append("Supplied PCI power state is not D0; no live-read assumption is established.")
    if mapped is not None and mapped > 0:
        warnings.append("Active mappings were supplied; a resize or reload would need ownership checks.")
    data_proof = bool(test is not None and test["kind"] == "data-copy"
                      and test["bytes_checked"] > 0 and test["iterations"] > 0
                      and test["all_bytes_verified"] and test["match"])
    if capability is True and not data_proof:
        warnings.append("Peer capability does not establish correct peer data traffic.")
    if test is not None and test["kind"] == "data-copy" and not test["match"]:
        warnings.append("Supplied peer-copy evidence reports a data mismatch.")
    return {
        "schema": "170hx-xray-pcie-p2p-review-v1",
        "bdf": bdf, "pci_device_id": device_id,
        "evidence_stage": "observed" if document.keys() - {"schema"} else "unknown",
        "input_identity_independently_verified": False,
        "register_map_bar0": dict(REGISTER_MAP),
        "registers": dict(registers), "decoded": decoded,
        "unavailable_registers": unreadable,
        "register_size_readouts_consistent": consistent,
        "bar1_bytes": bar1, "vram_bytes": vram, "wpr_end_bytes": wpr_end,
        "bar1_covers_supplied_vram": covers_vram,
        "bar1_covers_supplied_wpr_endpoint": covers_wpr,
        "static_bar1": static, "caps_forced": forced, "can_access_peer": capability,
        "pci_power_state": power, "active_mapped_windows": mapped,
        "peer_test": test, "supplied_full_byte_copy_pass": data_proof,
        "transport_independently_verified": False,
        "long_term_stability_verified": False,
        "warnings": warnings,
        "source": {
            "commit": SOURCE_COMMIT,
            "mapping_url": SOURCE_URL + "/blob/" + SOURCE_COMMIT + "/" + SOURCE_PATCH,
            "mapping_lines": [20, 25, 49, 63],
            "mapping_confidence_percent": 90,
            "confidence_reason": "Exact community source coordinates and size arithmetic; no new local hardware validation.",
            "report_url": SOURCE_URL + "/blob/" + SOURCE_COMMIT + "/p2p-trial/RESULT.md",
            "report_date": "2026-12-20",
            "report_raw_machine_artifacts_present": False,
            "report_scope": "Three-card 128-GiB static-BAR1 report, not a universal aperture requirement.",
            "source_contradictions": [
                "KERNEL-128G-PLAN.md still says the kernel trial has not started.",
                "0016 P2P patch comments still specify 64G despite the reported 128G requirement for this 80G setup.",
                "nvidia-load-hook gates on a kernel-name substring, not actual BAR1 readback.",
            ],
        },
        "hardware_access": False, "write_authorized": False,
        "execution_eligible": False,
    }
