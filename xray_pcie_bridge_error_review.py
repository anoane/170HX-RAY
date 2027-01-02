# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only PCIe ancestor snapshots and offline error-mask proposal review.

This module never opens PCI config space for writing and emits no write command.
It corrects Console's PCI Command SERR# mask from 0x0400 to 0x0100.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SNAPSHOT_SCHEMA = "170hx-xray-pcie-bridge-error-snapshot-v1"
REVIEW_SCHEMA = "170hx-xray-pcie-bridge-error-review-v1"
BDF_RE = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\Z")
HEX_SHA = re.compile(r"[0-9a-f]{64}\Z")
PCI_COMMAND_SERR = 0x0100
PCI_COMMAND_INTX_DISABLE = 0x0400
PCIE_DEVCTL_FATAL_ERROR_REPORTING = 0x0004
AER_UNCOR_MASK_SURPRISE_DOWN = 0x0020
AER_UNCOR_MASK_COMPLETION_TIMEOUT = 0x4000
CONFIG_READ_LIMIT = 4096


class BridgeReviewError(ValueError):
    """The snapshot or the PCI capability chain cannot be trusted."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise BridgeReviewError("duplicate JSON key")
        result[key] = value
    return result


def _read_config(path: Path) -> bytes:
    flags = os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        data = os.pread(fd, CONFIG_READ_LIMIT, 0)
    finally:
        os.close(fd)
    if len(data) < 256:
        raise BridgeReviewError(f"short PCI config snapshot: {path}")
    return data


def capture_snapshot(bdf: str, *, sysfs_root: Path = Path("/sys/bus/pci/devices")
                     ) -> dict[str, Any]:
    """Read endpoint identity and exact ancestor bridge config images only."""
    if not BDF_RE.fullmatch(bdf):
        raise BridgeReviewError("canonical PCI BDF is required")
    endpoint = (sysfs_root / bdf).resolve(strict=True)
    chain = [part for part in endpoint.parts if BDF_RE.fullmatch(part)]
    if not chain or chain[-1] != bdf or not chain[:-1]:
        raise BridgeReviewError("endpoint has no trustworthy PCI ancestor chain")
    bridges = []
    for bridge_bdf in chain[:-1]:
        physical = (sysfs_root / bridge_bdf).resolve(strict=True)
        if physical not in endpoint.parents or physical.name != bridge_bdf:
            raise BridgeReviewError("ancestor alias does not match endpoint path")
        data = _read_config(sysfs_root / bridge_bdf / "config")
        if _bridge_link_state(data) == "down":
            raise BridgeReviewError("upstream PCIe link reports down; endpoint not read")
        bridges.append({"bdf": bridge_bdf, "physical_path": str(physical),
                        "config_size": len(data), "config_sha256": _sha(data),
                        "config_hex": data.hex()})
    endpoint_config = _read_config(sysfs_root / bdf / "config")
    if struct.unpack_from("<H", endpoint_config)[0] in (0, 0xffff):
        raise BridgeReviewError("endpoint PCI config identity is unavailable")
    return {"schema": SNAPSHOT_SCHEMA,
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),  # noqa: UP017 (Python 3.9)
            "endpoint_bdf": bdf, "endpoint_physical_path": str(endpoint),
            "endpoint_vendor_id": struct.unpack_from("<H", endpoint_config, 0)[0],
            "endpoint_device_id": struct.unpack_from("<H", endpoint_config, 2)[0],
            "endpoint_config_sha256": _sha(endpoint_config),
            "bridges": bridges}


def _validate_snapshot(value: dict[str, Any]) -> list[tuple[dict[str, Any], bytes]]:
    if not isinstance(value, dict) or set(value) != {
            "schema", "captured_at_utc", "endpoint_bdf", "endpoint_physical_path",
            "endpoint_vendor_id", "endpoint_device_id", "endpoint_config_sha256",
            "bridges"} or value["schema"] != SNAPSHOT_SCHEMA:
        raise BridgeReviewError("exact bridge snapshot schema is required")
    endpoint_bdf = value["endpoint_bdf"]
    endpoint_path = value["endpoint_physical_path"]
    if (not isinstance(endpoint_bdf, str) or not BDF_RE.fullmatch(endpoint_bdf)
            or not isinstance(endpoint_path, str) or not Path(endpoint_path).is_absolute()
            or Path(endpoint_path).name != endpoint_bdf
            or not isinstance(value["captured_at_utc"], str)
            or not isinstance(value["endpoint_config_sha256"], str)
            or not HEX_SHA.fullmatch(value["endpoint_config_sha256"])):
        raise BridgeReviewError("endpoint snapshot identity is malformed")
    for key in ("endpoint_vendor_id", "endpoint_device_id"):
        if type(value[key]) is not int or not 0 <= value[key] <= 0xffff:
            raise BridgeReviewError("endpoint PCI ID is malformed")
    bridges = value["bridges"]
    if not isinstance(bridges, list) or not 1 <= len(bridges) <= 32:
        raise BridgeReviewError("one through 32 exact ancestor bridges are required")
    expected_chain = [part for part in Path(endpoint_path).parts
                      if BDF_RE.fullmatch(part)][:-1]
    if [bridge.get("bdf") if isinstance(bridge, dict) else None
            for bridge in bridges] != expected_chain:
        raise BridgeReviewError("bridge list differs from physical ancestor chain")
    result = []
    for bridge in bridges:
        if not isinstance(bridge, dict) or set(bridge) != {
                "bdf", "physical_path", "config_size", "config_sha256", "config_hex"}:
            raise BridgeReviewError("bridge snapshot fields are incomplete")
        physical = bridge["physical_path"]
        digest = bridge["config_sha256"]
        encoded = bridge["config_hex"]
        if (not isinstance(physical, str) or
                Path(physical) not in Path(endpoint_path).parents or
                Path(physical).name != bridge["bdf"] or
                not isinstance(digest, str) or not HEX_SHA.fullmatch(digest) or
                not isinstance(encoded, str) or len(encoded) > CONFIG_READ_LIMIT * 2):
            raise BridgeReviewError("bridge path or config encoding is malformed")
        try:
            data = bytes.fromhex(encoded)
        except ValueError as exc:
            raise BridgeReviewError("bridge config is not hex") from exc
        if (type(bridge["config_size"]) is not int or
                len(data) != bridge["config_size"] or
                not 256 <= len(data) <= CONFIG_READ_LIMIT or _sha(data) != digest):
            raise BridgeReviewError("bridge config size or SHA-256 differs")
        result.append((bridge, data))
    return result


def _read(data: bytes, offset: int, size: int) -> int:
    if offset < 0 or offset + size > len(data):
        raise BridgeReviewError("PCI capability exceeds captured config space")
    return int.from_bytes(data[offset:offset + size], "little")


def _capability(data: bytes, wanted: int) -> int | None:
    if not _read(data, 0x06, 2) & 0x10:
        return None
    at = _read(data, 0x34, 1) & 0xfc
    seen: set[int] = set()
    while at:
        if at < 0x40 or at > 0xfc or at in seen:
            raise BridgeReviewError("malformed or cyclic standard PCI capability chain")
        seen.add(at)
        if _read(data, at, 1) == wanted:
            return at
        at = _read(data, at + 1, 1) & 0xfc
    return None


def _extended_capability(data: bytes, wanted: int) -> int | None:
    if len(data) < 0x104:
        return None
    at = 0x100
    seen: set[int] = set()
    while at:
        if at < 0x100 or at in seen:
            raise BridgeReviewError("malformed or cyclic extended PCI capability chain")
        seen.add(at)
        header = _read(data, at, 4)
        if header in (0, 0xffffffff):
            return None
        if header & 0xffff == wanted:
            return at
        at = (header >> 20) & 0xffc
    return None


def _bridge_link_state(data: bytes) -> str:
    """Decode the captured bridge's DLL report without claiming live state."""
    pcie = _capability(data, 0x10)
    if pcie is None:
        return "unavailable"
    link_cap = _read(data, pcie + 0x0c, 4)
    if link_cap == 0xffffffff:
        raise BridgeReviewError("upstream PCIe link capability unavailable")
    if not link_cap & (1 << 20):
        return "not-reported"
    link_status = _read(data, pcie + 0x12, 2)
    if link_status == 0xffff:
        raise BridgeReviewError("upstream PCIe link status unavailable")
    return "active" if link_status & (1 << 13) else "down"


def _delta(data: bytes, offset: int, width: int, *, clear: int, set_bits: int,
           name: str) -> dict[str, Any]:
    old = _read(data, offset, width)
    affected = clear | set_bits
    proposed = (old & ~clear) | set_bits
    return {"name": name, "offset": offset, "width_bytes": width,
            "old": old, "clear_mask": clear, "set_mask": set_bits,
            "affected_mask": affected, "proposed": proposed,
            "change_required": old != proposed,
            "rollback_mask": affected, "rollback_masked_value": old & affected}


def review_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Return offline masked proposals; never authorize or execute them."""
    bridges = _validate_snapshot(snapshot)
    reviewed = []
    for entry, data in bridges:
        vendor, device = _read(data, 0, 2), _read(data, 2, 2)
        class_code = (_read(data, 0x0b, 1) << 8) | _read(data, 0x0a, 1)
        header_type = _read(data, 0x0e, 1) & 0x7f
        if vendor in (0, 0xffff) or class_code != 0x0604 or header_type != 1:
            raise BridgeReviewError("ancestor is not an answering PCI-to-PCI bridge")
        changes = [_delta(data, 0x04, 2, clear=PCI_COMMAND_SERR, set_bits=0,
                          name="PCI_COMMAND_SERR")]
        unavailable = []
        pcie = _capability(data, 0x10)
        if pcie is None:
            unavailable.append("PCIe Device Control capability absent")
        else:
            changes.append(_delta(data, pcie + 8, 2,
                                  clear=PCIE_DEVCTL_FATAL_ERROR_REPORTING,
                                  set_bits=0, name="PCI_EXP_DEVCTL_FERE"))
        aer = _extended_capability(data, 0x0001)
        if aer is None:
            unavailable.append("AER capability absent or beyond captured config")
        else:
            changes.append(_delta(data, aer + 8, 4, clear=0,
                                  set_bits=(AER_UNCOR_MASK_SURPRISE_DOWN |
                                            AER_UNCOR_MASK_COMPLETION_TIMEOUT),
                                  name="AER_UNCOR_ERROR_MASK"))
        reviewed.append({"bdf": entry["bdf"], "physical_path": entry["physical_path"],
                         "vendor_id": vendor, "device_id": device,
                         "captured_dll_link_state": _bridge_link_state(data),
                         "config_sha256": entry["config_sha256"],
                         "config_size": len(data), "changes": changes,
                         "unavailable": unavailable})
    return {"schema": REVIEW_SCHEMA, "status": "offline-proposal-only",
            "execution_authorized": False,
            "snapshot_sha256": _sha(_canonical(snapshot)),
            "endpoint_bdf": snapshot["endpoint_bdf"],
            "endpoint_physical_path": snapshot["endpoint_physical_path"],
            "bridges": reviewed,
            "rollback_and_recovery_blockers": [
                "shared ancestor bridges may serve unrelated PCIe devices",
                "the snapshot can become stale before any manual change",
                "masked rollback needs fresh readback and independent ownership",
                "reset, hotplug and fatal errors can prevent reliable rollback",
                "no host-specific recovery or failure-injection qualification is present"],
            "source_correction": "PCI_COMMAND_SERR is 0x0100; 0x0400 is INTx Disable"}


def _load_snapshot(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 512 * 1024:
        raise BridgeReviewError("snapshot must be a bounded regular JSON file")
    try:
        value = json.loads(path.read_text(encoding="utf-8"),
                           object_pairs_hook=_strict_pairs)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise BridgeReviewError("snapshot JSON is unreadable or malformed") from exc
    _validate_snapshot(value)
    return value


def _write_new(path: Path, value: dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8") as output:
        output.write(json.dumps(value, sort_keys=True, indent=2) + "\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    capture = subcommands.add_parser("capture", help="read exact ancestor config snapshots")
    capture.add_argument("--bdf", required=True)
    capture.add_argument("--sysfs-root", type=Path, default=Path("/sys/bus/pci/devices"))
    capture.add_argument("--out", type=Path, required=True)
    review = subcommands.add_parser("review", help="review a prior snapshot offline")
    review.add_argument("--snapshot", type=Path, required=True)
    review.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = (capture_snapshot(args.bdf, sysfs_root=args.sysfs_root)
                  if args.action == "capture" else review_snapshot(_load_snapshot(args.snapshot)))
        _write_new(args.out, result)
    except (BridgeReviewError, OSError) as exc:
        parser.exit(2, f"refused: {exc}\n")
    print(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
