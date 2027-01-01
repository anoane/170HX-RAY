# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline, review-only InfoROM ECC-counter reset sequence for native IFR files.

This module does not invoke NVFlash, change a driver, or write a GPU.  A native
same-card backup, an exclusive driver hold, a durable before-command journal,
and exact per-stage device readbacks cannot be established by this offline
module.  Consequently every generated manifest remains execution-ineligible.
The two-image sequence is based on a public tool's reported behavior; the
counter-reset effect has not been independently measured by XRAY.
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import re
import stat
import struct
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

SCHEMA = "170hx-xray-inforom-ecc-reset-review-v1"
HEADER = b"ROM\x01\x02\x70\x00\x00"
ROM_LENGTH = 112
MAX_LENGTH = 0x20000
DIRECTORY = tuple(range(14, 109, 5))
ECC_LENGTH = 0x4DE0
ECC_HEADER = b"ECC" + bytes((6, 16)) + struct.pack("<H", ECC_LENGTH) + b"\x01"
EEN_HEADER = b"EEN" + bytes((1, 0)) + struct.pack("<H", 112) + b"\x03"
SUPPORTED_GA100 = frozenset((0x20C2, 0x2082, 0x20B5))
BDF = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
TAG = re.compile(rb"^[A-Z0-9]{3}$")
IDENTITY_KEYS = (
    "bdf", "vendor_id", "device_id", "subsystem_vendor_id",
    "subsystem_device_id", "serial",
)
BLOCKERS = (
    "No qualified two-stage ECC-reset executor or kernel ownership across driver/hotplug",
    "No independently qualified driver-unloaded and verified temporary hold",
    "No authoritative same-die native backup and two-stage cold/readback specimen",
    "No measured recovery for interrupted first or second InfoROM flash",
    "No independent demonstration that this two-stage sequence resets counters",
)


class InfoRomReviewError(ValueError):
    """The backup, identity, or review evidence is incomplete or ambiguous."""


@dataclass(frozen=True)
class IfrObject:
    tag: bytes
    offset: int
    data: bytes
    slot: int

    @property
    def end(self) -> int:
        return self.offset + len(self.data)


@dataclass(frozen=True)
class IfrImage:
    raw: bytes
    objects: tuple[IfrObject, ...]

    def by_tag(self) -> dict[bytes, IfrObject]:
        return {obj.tag: obj for obj in self.objects}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_native_ifr(data: bytes) -> IfrImage:
    """Parse the complete native flat IFR directory without filling gaps."""
    if not isinstance(data, bytes) or not ROM_LENGTH <= len(data) <= MAX_LENGTH:
        raise InfoRomReviewError("native IFR length is invalid")
    if data[:len(HEADER)] != HEADER:
        raise InfoRomReviewError("native IFR ROM directory header is unknown")
    objects = []
    seen = set()
    empty_seen = False
    spans = [(0, ROM_LENGTH)]
    for slot in DIRECTORY:
        entry = data[slot:slot + 5]
        if entry == bytes(5):
            empty_seen = True
            continue
        tag, offset = struct.unpack("<3sH", entry)
        if empty_seen or not TAG.fullmatch(tag) or tag in seen:
            raise InfoRomReviewError("native IFR directory is ambiguous")
        if offset < ROM_LENGTH or offset + 8 > len(data):
            raise InfoRomReviewError("native IFR object offset is invalid")
        size = struct.unpack_from("<H", data, offset + 5)[0]
        end = offset + size
        if size < 8 or end > len(data) or data[offset:offset + 3] != tag:
            raise InfoRomReviewError("native IFR object header/length is invalid")
        if any(offset < stop and end > start for start, stop in spans):
            raise InfoRomReviewError("native IFR objects overlap")
        spans.append((offset, end))
        seen.add(tag)
        objects.append(IfrObject(tag, offset, data[offset:end], slot))
    return IfrImage(data, tuple(objects))


def prepare_images(backup: bytes) -> tuple[bytes, bytes, bool]:
    """Return remove-tail image, blank-ECC image, and whether ECC was nonblank.

    EEN/ECC must be the last two directory objects and a contiguous physical
    suffix.  Every unknown object is copied byte-for-byte.  The first image
    removes both records; the second restores original EEN and a blank ECC.
    """
    parsed = parse_native_ifr(backup)
    if len(parsed.objects) < 2 or {o.tag for o in parsed.objects[-2:]} != {
        b"EEN", b"ECC"
    }:
        raise InfoRomReviewError("EEN and ECC are not the last two directory entries")
    objects = parsed.by_tag()
    een, ecc = objects[b"EEN"], objects[b"ECC"]
    if len(een.data) != 112 or een.data[:8] != EEN_HEADER:
        raise InfoRomReviewError("EEN record format is unqualified")
    if len(ecc.data) != ECC_LENGTH or ecc.data[:8] != ECC_HEADER:
        raise InfoRomReviewError("ECC record format is unqualified")
    tail = sorted((een, ecc), key=lambda obj: obj.offset)
    if (tail[0].end != tail[1].offset or tail[1].end != len(backup)
            or any(obj.end > tail[0].offset for obj in parsed.objects[:-2])):
        raise InfoRomReviewError("EEN/ECC are not a contiguous physical suffix")

    removed = bytearray(backup[:tail[0].offset])
    for obj in (een, ecc):
        removed[obj.slot:obj.slot + 5] = bytes(5)
    blank = bytearray(backup)
    blank[ecc.offset:ecc.end] = ECC_HEADER + bytes(ECC_LENGTH - len(ECC_HEADER))
    removed_bytes, blank_bytes = bytes(removed), bytes(blank)

    without = parse_native_ifr(removed_bytes).by_tag()
    restored = parse_native_ifr(blank_bytes).by_tag()
    if (set(without) != set(objects) - {b"EEN", b"ECC"}
            or any(without[tag].data != objects[tag].data for tag in without)
            or set(restored) != set(objects)
            or any(restored[tag].data != objects[tag].data
                   for tag in restored if tag != b"ECC")
            or restored[b"ECC"].data != ECC_HEADER + bytes(ECC_LENGTH - 8)):
        raise InfoRomReviewError("image transformation changed unrelated objects")
    return removed_bytes, blank_bytes, ecc.data != restored[b"ECC"].data


def validate_identity(identity: Mapping[str, object]) -> dict[str, object]:
    if not isinstance(identity, Mapping) or any(
        key not in identity for key in IDENTITY_KEYS
    ):
        raise InfoRomReviewError("exact card identity is incomplete")
    result = {key: identity[key] for key in IDENTITY_KEYS}
    if not isinstance(result["bdf"], str) or not BDF.fullmatch(result["bdf"]):
        raise InfoRomReviewError("card BDF is not canonical")
    for key in IDENTITY_KEYS[1:5]:
        value = result[key]
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFF:
            raise InfoRomReviewError(f"card {key} is not a 16-bit identifier")
    if result["vendor_id"] != 0x10DE or result["device_id"] not in SUPPORTED_GA100:
        raise InfoRomReviewError("card is not a supported GA100 identity")
    if not isinstance(result["serial"], str) or not result["serial"].strip():
        raise InfoRomReviewError("card serial is empty")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", result["serial"]):
        raise InfoRomReviewError("card serial contains unsupported characters")
    return result


def _read_regular(path: Path) -> bytes:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not ROM_LENGTH <= info.st_size <= MAX_LENGTH:
            raise InfoRomReviewError("backup/readback is not a bounded regular file")
        data = bytearray()
        while len(data) < info.st_size:
            chunk = os.read(fd, info.st_size - len(data))
            if not chunk:
                raise InfoRomReviewError("backup/readback ended early")
            data.extend(chunk)
        if os.read(fd, 1):
            raise InfoRomReviewError("backup/readback changed during read")
        return bytes(data)
    finally:
        os.close(fd)


def _durable_file(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
    finally:
        os.close(fd)


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def build_review_bundle(backup_path: Path, output_dir: Path,
                        identity: Mapping[str, object]) -> dict[str, object]:
    """Create a durable, exclusive per-card review bundle. No GPU is touched."""
    target = validate_identity(identity)
    backup = _read_regular(Path(backup_path))
    removed, blank, changed = prepare_images(backup)
    files = {
        "original.ifr": backup,
        "stage1-without-een-ecc.ifr": removed,
        "stage2-blank-ecc.ifr": blank,
    }
    plan: dict[str, object] = {
        "schema": SCHEMA,
        "identity": target,
        "source_backup_path": str(Path(backup_path).resolve()),
        "source_backup_provenance_verified": False,
        "execution_eligible": False,
        "effect_verified_on_hardware": False,
        "would_change_ecc_record": changed,
        "sha256": {name: sha256(data) for name, data in files.items()},
        "length": {name: len(data) for name, data in files.items()},
        "stages": [
            {"order": 1, "intent": "remove EEN and ECC tail records",
             "image": "stage1-without-een-ecc.ifr",
             "expected_exact_readback_sha256": sha256(removed)},
            {"order": 2, "intent": "restore original EEN and blank ECC",
             "image": "stage2-blank-ecc.ifr",
             "expected_exact_readback_sha256": sha256(blank)},
        ] if changed else [],
        "required_before_each_stage": [
            "explicit operator confirmation for this exact card and image hash",
            "all NVIDIA modules unloaded and no driver bound to target",
            "verified effective temporary driver-load hold",
            "same-card identity and complete native backup revalidated",
            "durable journal entry committed before the flash command",
        ],
        "required_after_each_stage": [
            "same-card native InfoROM readback byte-for-byte equal to staged image",
            "stop on any uncertainty; no automatic retry or cleanup flash",
        ],
        "execution_blockers": list(BLOCKERS),
    }
    output = Path(output_dir)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    _sync_directory(output.parent)
    # A partial bundle is preserved for forensic inspection on any failure.
    for name, data in files.items():
        _durable_file(output / name, data)
    _durable_file(output / "review-plan.json",
                  (json.dumps(plan, indent=2, sort_keys=True) + "\n").encode())
    journal = (
        {"event": "BACKUP_COPIED", "sha256": sha256(backup),
         "identity": target},
        {"event": "TWO_STAGE_IMAGES_PREPARED", "changed": changed,
         "stage1_sha256": sha256(removed), "stage2_sha256": sha256(blank)},
        {"event": "LIVE_EXECUTION_BLOCKED", "blockers": list(BLOCKERS)},
    )
    _durable_file(output / "review-journal.jsonl", b"".join(
        (json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n").encode()
        for event in journal
    ))
    _sync_directory(output)
    return plan


def verify_stage_readback(bundle_dir: Path, stage: int, readback_path: Path,
                          identity: Mapping[str, object]) -> dict[str, object]:
    """Compare a supplied artifact to the staged image, without device trust."""
    target = validate_identity(identity)
    bundle = Path(bundle_dir)
    manifest = json.loads(
        _read_regular_json(bundle / "review-plan.json"), object_pairs_hook=_unique_pairs
    )
    if manifest.get("schema") != SCHEMA or target != manifest.get("identity"):
        raise InfoRomReviewError("readback identity or manifest schema differs")
    if stage not in (1, 2) or not manifest.get("would_change_ecc_record"):
        raise InfoRomReviewError("stage is absent from this review sequence")
    original = _read_regular(bundle / "original.ifr")
    stage1, stage2, changed = prepare_images(original)
    if (not changed or manifest.get("sha256", {}).get("original.ifr") != sha256(original)
            or manifest.get("length", {}).get("original.ifr") != len(original)):
        raise InfoRomReviewError("review backup differs from its manifest")
    expected_name, derived = (
        ("stage1-without-een-ecc.ifr", stage1) if stage == 1
        else ("stage2-blank-ecc.ifr", stage2)
    )
    item = manifest["stages"][stage - 1]
    if item.get("order") != stage or item.get("image") != expected_name:
        raise InfoRomReviewError("review stage name/order differs from canonical sequence")
    expected = _read_regular(bundle / expected_name)
    observed = _read_regular(Path(readback_path))
    if (expected != derived or sha256(expected) != item["expected_exact_readback_sha256"]
            or sha256(expected) != manifest.get("sha256", {}).get(expected_name)
            or len(expected) != manifest.get("length", {}).get(expected_name)):
        raise InfoRomReviewError("staged image differs from canonical backup-derived image")
    parse_native_ifr(observed)
    return {
        "stage": stage, "identity": target,
        "expected_sha256": sha256(expected), "observed_sha256": sha256(observed),
        "exact_match": observed == expected,
        "device_origin_attested": False,
        "execution_eligible": False,
    }


def _read_regular_json(path: Path) -> str:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 65536:
            raise InfoRomReviewError("review manifest is not a bounded regular file")
        data = os.read(fd, info.st_size + 1)
        if len(data) != info.st_size:
            raise InfoRomReviewError("review manifest changed during read")
        return data.decode("utf-8", errors="strict")
    finally:
        os.close(fd)


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise InfoRomReviewError("review manifest has duplicate JSON keys")
        result[key] = value
    return result


def execute_live(*_args: object, **_kwargs: object) -> None:
    """Explicitly refuse live flashing until all physical gates exist."""
    raise OSError(errno.EOPNOTSUPP,
                  "InfoROM ECC reset is review-only; no qualified live executor")


def main(argv: Optional[list[str]] = None) -> int:  # noqa: UP045 (Python 3.9)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    review = commands.add_parser("review", help="prepare offline review bundle")
    review.add_argument("--backup", type=Path, required=True)
    review.add_argument("--identity-json", type=Path, required=True)
    review.add_argument("--output", type=Path, required=True)
    check = commands.add_parser("verify-readback", help="compare supplied artifact")
    check.add_argument("--bundle", type=Path, required=True)
    check.add_argument("--stage", type=int, choices=(1, 2), required=True)
    check.add_argument("--readback", type=Path, required=True)
    check.add_argument("--identity-json", type=Path, required=True)
    args = parser.parse_args(argv)
    identity = json.loads(_read_regular_json(args.identity_json))
    if args.command == "review":
        result = build_review_bundle(args.backup, args.output, identity)
    else:
        result = verify_stage_readback(args.bundle, args.stage, args.readback, identity)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
