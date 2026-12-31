# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline review of the Console 2.1 A100 ROM override record set.

This module reads an exact, externally supplied full-SPI image and produces
review artifacts only. It never installs driver options or touches a GPU.
The six source record payloads are credited in docs/OC_OVERRIDE_REVIEW.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from xray_vbios_catalog import (
    A100_80GB_PCIE_FILENAME,
    A100_80GB_PCIE_SHA256,
    A100_80GB_PCIE_SIZE_BYTES,
    A100_80GB_PCIE_SOURCE_FILENAME,
    A100_80GB_PCIE_VERSION,
)

SCHEMA = "170hx-xray-oc-rom-override-review-v1"
SOURCE_COMMIT = "18d36920e896ccbff45aea7e720834c9bfede17f"
SOURCE_PATH = "host/ga100vfi/overclock.py"
CHOICES_WATTS = (300, 325, 350)
OPTION_MAX_BYTES = 1024
OPTION_FIRMWARE_NAME = "ga100-console"
VERSION_BYTES = bytes.fromhex("9200a00003")
POWER_OFFSET = 0x040C2D
CHECKSUM_OFFSET = 0x0423FF
EMBEDDED_IMAGE_BASES = (0x005E00, 0x065E00)
EMBEDDED_IMAGE_SIZE = 0x042400
STOCK_POWER_BYTES = bytes.fromhex("f0490200e0930400e0930400")
STOCK_CHECKSUM_BYTE = 0xE0

# These are the six upstream 300 W after-image payloads and virtual offsets.
# The 325/350 W forms alter only the final 32-bit power value and the three
# checksum bytes. Offsets are driver override offsets, not proven SPI offsets.
_BASE = (
    (POWER_OFFSET, "a0860100e0930400e0930400", "power-range"),
    (CHECKSUM_OFFSET, "f4", "checksum-after-power"),
    (0x041D67, "18fce803", "core-offset-range"),
    (CHECKSUM_OFFSET, "f5", "checksum-after-core"),
    (
        0x03EB2B,
        (
            "070803ff00850287806001480387805101e805e8057a015703870059011b00"
            "1bc006001b03878042011c021c0287001b001bc00600040004000100df02"
            "87802401"
        ),
        "idle-state",
    ),
    (CHECKSUM_OFFSET, "86", "checksum-after-idle"),
)


class OverrideReviewError(ValueError):
    """The offline input or record set cannot be reviewed as requested."""


_FULL_BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\Z")


@dataclass(frozen=True)
class OverrideRecord:
    index: int
    virtual_offset: int
    payload: bytes
    purpose: str

    def wire_bytes(self) -> bytes:
        if not (0 <= self.virtual_offset < 1 << 32):
            raise OverrideReviewError("record offset is outside the format")
        if not (1 <= len(self.payload) <= 255):
            raise OverrideReviewError("record length is outside the format")
        return (
            VERSION_BYTES
            + self.virtual_offset.to_bytes(4, "little")
            + bytes((len(self.payload),))
            + self.payload
        )

    def as_dict(self) -> dict[str, object]:
        wire = self.wire_bytes()
        return {
            "index": self.index,
            "purpose": self.purpose,
            "virtual_offset": self.virtual_offset,
            "payload_length": len(self.payload),
            "payload_hex": self.payload.hex(),
            "wire_hex": wire.hex(),
            "wire_sha256": hashlib.sha256(wire).hexdigest(),
        }


def derive_records(watts: int) -> tuple[OverrideRecord, ...]:
    """Rebuild the six ordered records, verifying each relative checksum delta."""
    if type(watts) is not int or watts not in CHOICES_WATTS:
        raise OverrideReviewError("highest limit must be 300, 325 or 350 W")
    base = [bytes.fromhex(payload) for _at, payload, _purpose in _BASE]
    if len(base[0]) != 12 or [len(base[i]) for i in (1, 3, 5)] != [1] * 3:
        raise OverrideReviewError("source record grammar changed")
    if base[0][:8] != (100_000).to_bytes(4, "little") + (300_000).to_bytes(4, "little"):
        raise OverrideReviewError("source power limits changed")
    if base[0][8:] != (300_000).to_bytes(4, "little"):
        raise OverrideReviewError("source high limit changed")
    changed = (watts * 1000).to_bytes(4, "little")
    delta = (sum(changed) - sum(base[0][8:])) & 0xFF
    payloads = list(base)
    payloads[0] = base[0][:8] + changed
    for i in (1, 3, 5):
        payloads[i] = bytes(((base[i][0] - delta) & 0xFF,))
        if (sum(payloads[0]) - sum(base[0]) + payloads[i][0] - base[i][0]) & 0xFF:
            raise OverrideReviewError("relative checksum conservation failed")
    records = tuple(
        OverrideRecord(i, offset, payloads[i], purpose)
        for i, (offset, _payload, purpose) in enumerate(_BASE)
    )
    if tuple(r.virtual_offset for r in records) != (
        POWER_OFFSET,
        CHECKSUM_OFFSET,
        0x041D67,
        CHECKSUM_OFFSET,
        0x03EB2B,
        CHECKSUM_OFFSET,
    ):
        raise OverrideReviewError("record order or coordinates changed")
    for record in records:
        wire = record.wire_bytes()
        if wire[:5] != VERSION_BYTES or wire[9] != len(wire) - 10:
            raise OverrideReviewError("record encoding round trip failed")
    return records


def replay_embedded_images(
    full_spi: bytes, records: Sequence[OverrideRecord]
) -> dict[str, Any]:
    """Independently replay ordered records on both pinned-ROM image windows.

    This proves a byte-level raw-SPI mapping and additive checksums, not that
    NVIDIA's loaded driver uses either window or accepts the override format.
    """
    if len(full_spi) != A100_80GB_PCIE_SIZE_BYTES or len(records) != 6:
        raise OverrideReviewError(
            "embedded image replay needs the complete ROM and records"
        )
    windows = []
    for base in EMBEDDED_IMAGE_BASES:
        end = base + EMBEDDED_IMAGE_SIZE
        if end > len(full_spi):
            raise OverrideReviewError("embedded image window is outside the ROM")
        windows.append(full_spi[base:end])
    if windows[0] != windows[1]:
        raise OverrideReviewError("the two embedded VBIOS image windows differ")
    out = []
    for base, original in zip(EMBEDDED_IMAGE_BASES, windows):
        if original[:2] != b"\x55\xaa":
            raise OverrideReviewError("embedded image lacks the option-ROM signature")
        if original[POWER_OFFSET : POWER_OFFSET + 12] != STOCK_POWER_BYTES:
            raise OverrideReviewError("embedded image stock power bytes differ")
        if original[CHECKSUM_OFFSET] != STOCK_CHECKSUM_BYTE:
            raise OverrideReviewError("embedded image stock checksum byte differs")
        if sum(original) & 0xFF:
            raise OverrideReviewError("embedded image stock additive checksum differs")
        changed = bytearray(original)
        steps = []
        for i, record in enumerate(records):
            at = record.virtual_offset
            end = at + len(record.payload)
            if at < 0 or end > EMBEDDED_IMAGE_SIZE:
                raise OverrideReviewError("record exceeds embedded image boundary")
            before = bytes(changed[at:end])
            changed[at:end] = record.payload
            residue = sum(changed) & 0xFF
            if i in (1, 3, 5) and residue:
                raise OverrideReviewError(
                    f"embedded image checksum failed after record {i}"
                )
            steps.append(
                {
                    "index": i,
                    "virtual_offset": at,
                    "raw_spi_offset": base + at,
                    "before_hex": before.hex(),
                    "after_hex": record.payload.hex(),
                    "image_sum_mod_256_after": residue,
                }
            )
        out.append(
            {
                "raw_spi_base": base,
                "window_size_bytes": EMBEDDED_IMAGE_SIZE,
                "stock_power_hex": original[POWER_OFFSET : POWER_OFFSET + 12].hex(),
                "stock_checksum_byte_hex": f"{original[CHECKSUM_OFFSET]:02x}",
                "original_image_sha256": hashlib.sha256(original).hexdigest(),
                "original_image_sum_mod_256": sum(original) & 0xFF,
                "replayed_image_sha256": hashlib.sha256(changed).hexdigest(),
                "replayed_image_sum_mod_256": sum(changed) & 0xFF,
                "steps": steps,
            }
        )
    if out[0]["replayed_image_sha256"] != out[1]["replayed_image_sha256"]:
        raise OverrideReviewError("replayed embedded images differ")
    return {
        "candidate_embedded_images": out,
        "copies_equal_before_and_after": True,
        "full_image_checksums_zero_after_records_1_3_5": True,
        "raw_spi_mapping_byte_replay_verified": True,
        "loaded_driver_image_mapping_verified": False,
    }


def _bdf(value: str) -> str:
    if not isinstance(value, str) or not _FULL_BDF.fullmatch(value.lower()):
        raise OverrideReviewError("card identity must be a full PCI BDF")
    return value.lower()


def encode_option_text(bdfs: Sequence[str], watts: int) -> str:
    """Build source-compatible text and enforce its actual ASCII byte length.

    This function only builds an offline representation. A separate experimental
    host-stage flow requires exact card and ROM evidence before using it.
    """
    derive_records(watts)
    cards = [_bdf(value) for value in bdfs]
    if not cards or len(cards) != len(set(cards)):
        raise OverrideReviewError("option requires unique exact PCI BDFs")
    result = "".join(
        f"pci={bdf};"
        + "".join(
            f"romOverride{i:02X}={OPTION_FIRMWARE_NAME}/A0{watts}{i}.bin;"
            for i in range(6)
        )
        for bdf in sorted(cards)
    )
    if len(result.encode("ascii")) > OPTION_MAX_BYTES:
        raise OverrideReviewError("encoded ROM override option exceeds 1024 bytes")
    return result


def detect_option_power(text: str, bdf: str) -> int | None:
    """Detect only a complete, internally consistent 2.1 option for one BDF.

    Earlier filenames do not prove their highest watt value and stay unknown.
    """
    selected = _bdf(bdf)
    if not isinstance(text, str) or not text.isascii():
        raise OverrideReviewError("driver option text must be ASCII")
    matches = []
    for section in text.split("pci=")[1:]:
        head, sep, tail = section.partition(";")
        if sep and head.lower() == selected:
            matches.append(tail)
    if not matches:
        return None
    if len(matches) != 1:
        raise OverrideReviewError("driver option repeats the selected PCI BDF")
    if not matches[0].endswith(";"):
        raise OverrideReviewError("driver option is missing its final separator")
    observed = matches[0].strip(";").split(";")
    if len(observed) != 6:
        raise OverrideReviewError("driver option has an incomplete record set")
    seen = []
    for i, item in enumerate(observed):
        match = re.fullmatch(
            rf"romOverride{i:02X}={OPTION_FIRMWARE_NAME}/A0(\d{{3}}){i}\.bin",
            item,
        )
        if match is None:
            raise OverrideReviewError("driver option contains an unknown record name")
        seen.append(int(match.group(1)))
    if len(set(seen)) != 1 or seen[0] not in CHOICES_WATTS:
        raise OverrideReviewError("driver option contains mixed or unsupported limits")
    return seen[0]


def _read_exact_image(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise OverrideReviewError("ROM path is not a regular file")
            if info.st_size != A100_80GB_PCIE_SIZE_BYTES:
                raise OverrideReviewError("full-SPI image size is not 1,048,576 bytes")
            with os.fdopen(os.dup(fd), "rb") as stream:
                data = stream.read(A100_80GB_PCIE_SIZE_BYTES + 1)
            if len(data) != A100_80GB_PCIE_SIZE_BYTES:
                raise OverrideReviewError("full-SPI image changed while reading")
            after = os.fstat(fd)
            if (info.st_ino, info.st_size, info.st_mtime_ns) != (
                after.st_ino,
                after.st_size,
                after.st_mtime_ns,
            ):
                raise OverrideReviewError("full-SPI image changed while reading")
            return data
        finally:
            os.close(fd)
    except OSError as exc:
        raise OverrideReviewError(f"cannot read exact full-SPI image: {exc}") from exc


def review_exact_image(
    path: Path, watts: int, bdfs: Sequence[str] = ()
) -> dict[str, Any]:
    """Bind every record to the reviewed exact ROM hash, with no live effects."""
    path = Path(path)
    image = _read_exact_image(path)
    digest = hashlib.sha256(image).hexdigest()
    if digest != A100_80GB_PCIE_SHA256:
        raise OverrideReviewError("full-SPI SHA-256 differs from reviewed A100 image")
    records = derive_records(watts)
    raw_replay = replay_embedded_images(image, records)
    option = encode_option_text(bdfs, watts) if bdfs else None
    return {
        "schema": SCHEMA,
        "source": {
            "repository": "https://github.com/portz3r0/pico-ga100vfi-console",
            "commit": SOURCE_COMMIT,
            "path": SOURCE_PATH,
            "license": "MIT; source record bytes are credited in docs/OC_OVERRIDE_REVIEW.md",
        },
        "image": {
            "input_filename": path.name,
            "canonical_filename": A100_80GB_PCIE_FILENAME,
            "known_source_filename": A100_80GB_PCIE_SOURCE_FILENAME,
            "size_bytes": len(image),
            "sha256": digest,
            "version_claim": A100_80GB_PCIE_VERSION,
            "exact_reviewed_hash_verified": True,
        },
        "highest_limit_watts": watts,
        "default_limit_watts": 300,
        "lowest_limit_watts": 100,
        "records": [record.as_dict() for record in records],
        "driver_option_review": {
            "exact_card_bdfs": sorted(_bdf(value) for value in bdfs),
            "option_text": option,
            "option_ascii_bytes": len(option.encode("ascii")) if option else None,
            "option_length_within_1024_bytes": None if option is None else True,
            "detected_highest_limit_watts": (
                detect_option_power(option, bdfs[0]) if option else None
            ),
            "option_installed": False,
        },
        "relative_checksum_delta_mod_256": (
            sum(records[0].payload[8:]) - sum(bytes.fromhex(_BASE[0][1])[8:])
        )
        & 0xFF,
        "raw_spi_check": raw_replay,
        "driver_virtual_image_mapping_verified": False,
        "driver_application_verified": False,
        "power_limit_available_on_card_verified": False,
        "load_and_thermal_qualification_verified": False,
        "installation_authorized": False,
        "flash_authorized": False,
        "status": "offline-embedded-image-replay-verified",
    }


def publish_review(report: dict[str, Any], directory: Path) -> None:
    """Write new, uninstalled review files; refuse overwrite and symlinks."""
    directory = Path(directory)
    directory.mkdir(mode=0o700)
    try:
        for record in report["records"]:
            name = f"override-{record['index']:02d}.bin"
            with (directory / name).open("xb") as stream:
                stream.write(bytes.fromhex(record["wire_hex"]))
                stream.flush()
                os.fsync(stream.fileno())
        with (directory / "review.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except Exception:
        for name in ("review.json", *(f"override-{n:02d}.bin" for n in range(6))):
            try:
                (directory / name).unlink()
            except FileNotFoundError:
                pass
        directory.rmdir()
        raise


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rom",
        required=True,
        type=Path,
        help="exact externally supplied 92.00.A0.00.03 full-SPI ROM",
    )
    parser.add_argument("--watts", required=True, type=int, choices=CHOICES_WATTS)
    parser.add_argument(
        "--bdf",
        action="append",
        default=[],
        help="full PCI BDF; repeat for a reviewed multi-card option",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="new directory for six uninstalled .bin files and review.json",
    )
    args = parser.parse_args(argv)
    try:
        result = review_exact_image(args.rom, args.watts, args.bdf)
        if args.out_dir is None:
            print(json.dumps(result, indent=2, sort_keys=True))
        else:
            publish_review(result, args.out_dir)
            print(args.out_dir / "review.json")
    except (OverrideReviewError, OSError, FileExistsError) as exc:
        parser.exit(2, f"offline review failed: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
