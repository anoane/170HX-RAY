# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline, whole-image comparison of two native flat InfoROM exports.

Object metadata alone cannot detect modifications in directory gaps. This
module compares every raw byte and reports object changes separately. It does
not decode RRL entries or establish that the two files came from one card.
"""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
from typing import Any

from xray_inforom_backup import inspect_flat_ifr

MAX_IFR_BYTES = 0x20000
MAX_REPORTED_RANGES = 64


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_flat_ifr(path: str | Path) -> bytes:
    """Read one bounded, regular, unlinked file and check its IFR structure."""
    source = Path(path)
    if source.is_symlink():
        raise ValueError("IFR input must not be a symlink")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(source, flags)
    with os.fdopen(descriptor, "rb") as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_IFR_BYTES:
            raise ValueError("IFR input must be a regular file of at most 131072 bytes")
        data = handle.read(MAX_IFR_BYTES + 1)
        after = os.fstat(handle.fileno())
        if len(data) > MAX_IFR_BYTES or (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
            before.st_ctime_ns,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise ValueError("IFR input changed while being read")
    inspect_flat_ifr(data)
    return data


def _changed_ranges(before: bytes, after: bytes) -> tuple[int, list[list[int]], int]:
    limit = max(len(before), len(after))
    count = 0
    ranges: list[list[int]] = []
    run_start: int | None = None
    total_ranges = 0
    for offset in range(limit):
        different = (
            offset >= len(before)
            or offset >= len(after)
            or before[offset] != after[offset]
        )
        if different:
            count += 1
            if run_start is None:
                run_start = offset
        elif run_start is not None:
            total_ranges += 1
            if len(ranges) < MAX_REPORTED_RANGES:
                ranges.append([run_start, offset])
            run_start = None
    if run_start is not None:
        total_ranges += 1
        if len(ranges) < MAX_REPORTED_RANGES:
            ranges.append([run_start, limit])
    return count, ranges, total_ranges


def _object_map(inventory: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["tag"]: entry for entry in inventory["objects"]}


def _payload_nonzero(data: bytes, entry: dict[str, Any] | None) -> int | None:
    if entry is None:
        return None
    start = entry["offset"] + (0 if entry["tag"] == "ROM" else 8)
    stop = entry["offset"] + entry["bytes"]
    return sum(value != 0 for value in data[start:stop])


def _outside_object_mask(length: int, objects: list[dict[str, Any]]) -> bytearray:
    mask = bytearray(length)
    for entry in objects:
        start = entry["offset"]
        stop = min(length, start + entry["bytes"])
        mask[start:stop] = b"\x01" * (stop - start)
    return mask


def compare_flat_ifr(before: bytes, after: bytes) -> dict[str, Any]:
    """Compare all bytes, structure and named objects without interpreting RRL."""
    first = inspect_flat_ifr(before)
    second = inspect_flat_ifr(after)
    old_objects = _object_map(first)
    new_objects = _object_map(second)
    changed_count, ranges, total_ranges = _changed_ranges(before, after)
    old_mask = _outside_object_mask(len(before), first["objects"])
    new_mask = _outside_object_mask(len(after), second["objects"])
    unclassified = sum(
        1
        for offset in range(max(len(before), len(after)))
        if not (old_mask[offset] if offset < len(old_mask) else 0)
        and not (new_mask[offset] if offset < len(new_mask) else 0)
        and (
            offset >= len(before)
            or offset >= len(after)
            or before[offset] != after[offset]
        )
    )
    objects = []
    for tag in sorted(old_objects.keys() | new_objects.keys()):
        old = old_objects.get(tag)
        new = new_objects.get(tag)
        record: dict[str, Any] = {
            "tag": tag,
            "before": old,
            "after": new,
            "same_object_bytes": old is not None
            and new is not None
            and old["sha256"] == new["sha256"],
        }
        if tag in ("RRL", "EEN", "ECC"):
            record["before_nonzero_payload_bytes"] = _payload_nonzero(before, old)
            record["after_nonzero_payload_bytes"] = _payload_nonzero(after, new)
        objects.append(record)
    old_rrl = old_objects.get("RRL")
    new_rrl = new_objects.get("RRL")
    old_rrl_nonzero = _payload_nonzero(before, old_rrl)
    new_rrl_nonzero = _payload_nonzero(after, new_rrl)
    return {
        "schema": "170hx-xray-inforom-byte-compare-v1",
        "before": {"bytes": len(before), "sha256": _digest(before), "inventory": first},
        "after": {"bytes": len(after), "sha256": _digest(after), "inventory": second},
        "raw_equal": before == after,
        "changed_byte_positions": changed_count,
        "changed_ranges_half_open": ranges,
        "changed_range_count": total_ranges,
        "reported_range_limit": MAX_REPORTED_RANGES,
        "outside_both_object_maps_changed_positions": unclassified,
        "objects": objects,
        "rrl_payload_nonzero_to_zero": bool(
            old_rrl is not None
            and new_rrl is not None
            and old_rrl_nonzero is not None
            and old_rrl_nonzero > 0
            and new_rrl_nonzero == 0
        ),
        "same_card_identity": "unverified-from-IFR-alone",
        "interpretation_limit": (
            "RRL nonzero bytes are not classified as defective, retired, or "
            "overclock-related rows; ECC and remapper effects are unproven"
        ),
        "hardware_access": False,
        "write_authorized": False,
    }
