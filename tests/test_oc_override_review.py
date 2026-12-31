# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline exact-image and golden-vector tests for A100 ROM override review."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_oc_override_review as review
from xray_vbios_catalog import (
    A100_80GB_PCIE_SHA256,
    A100_80GB_PCIE_SIZE_BYTES,
    A100_80GB_PCIE_SOURCE_FILENAME,
)

# Independent full wire vectors from console 2.1, commit 18d36920. The 300 W
# variant fixes the unchanged records; each new limit fixes power and checksum.
BASE_HEX = (
    "9200a000032d0c04000ca0860100e0930400e0930400",
    "9200a00003ff23040001f4",
    "9200a00003671d04000418fce803",
    "9200a00003ff23040001f5",
    (
        "9200a000032beb030041070803ff00850287806001480387805101e805e805"
        "7a015703870059011b001bc006001b03878042011c021c0287001b001bc006"
        "00040004000100df0287802401"
    ),
    "9200a00003ff2304000186",
)
CHANGED = {
    325: ("88f50400", "ea", "eb", "7c"),
    350: ("30570500", "df", "e0", "71"),
}


def synthetic_full_spi() -> bytes:
    """Two checksum-valid mapped windows without distributing the real ROM."""
    window = bytearray(review.EMBEDDED_IMAGE_SIZE)
    window[:2] = b"\x55\xaa"
    window[review.POWER_OFFSET : review.POWER_OFFSET + 12] = review.STOCK_POWER_BYTES
    window[review.CHECKSUM_OFFSET] = review.STOCK_CHECKSUM_BYTE
    window[0x03EB2B] = 254
    window[0x100] = (-sum(window)) & 0xFF
    full_spi = bytearray(A100_80GB_PCIE_SIZE_BYTES)
    for base in review.EMBEDDED_IMAGE_BASES:
        full_spi[base : base + review.EMBEDDED_IMAGE_SIZE] = window
    return bytes(full_spi)


class OverrideReviewTests(unittest.TestCase):
    def test_exact_record_vectors_and_order(self) -> None:
        self.assertEqual(
            tuple(record.wire_bytes().hex() for record in review.derive_records(300)),
            BASE_HEX,
        )
        for watts, (high, check1, check2, check3) in CHANGED.items():
            records = review.derive_records(watts)
            self.assertEqual(records[0].wire_bytes().hex(), BASE_HEX[0][:-8] + high)
            self.assertEqual(records[1].payload.hex(), check1)
            self.assertEqual(records[3].payload.hex(), check2)
            self.assertEqual(records[5].payload.hex(), check3)
            self.assertEqual(
                tuple(records[i].wire_bytes().hex() for i in (2, 4)),
                (BASE_HEX[2], BASE_HEX[4]),
            )
            self.assertEqual(
                [r.virtual_offset for r in records],
                [0x40C2D, 0x423FF, 0x41D67, 0x423FF, 0x3EB2B, 0x423FF],
            )
            for record in records:
                wire = record.wire_bytes()
                self.assertEqual(wire[:5], review.VERSION_BYTES)
                self.assertEqual(
                    int.from_bytes(wire[5:9], "little"), record.virtual_offset
                )
                self.assertEqual(wire[9], len(record.payload))
                self.assertEqual(wire[10:], record.payload)

    def test_checksum_delta_and_limit_grammar(self) -> None:
        base = review.derive_records(300)
        for watts in review.CHOICES_WATTS:
            records = review.derive_records(watts)
            power = records[0].payload
            self.assertEqual(int.from_bytes(power[:4], "little"), 100_000)
            self.assertEqual(int.from_bytes(power[4:8], "little"), 300_000)
            self.assertEqual(int.from_bytes(power[8:], "little"), watts * 1000)
            delta = sum(power) - sum(base[0].payload)
            for i in (1, 3, 5):
                self.assertEqual(
                    (delta + records[i].payload[0] - base[i].payload[0]) & 0xFF, 0
                )
        for bad in (False, True, 0, 150, 301, 375, 300.0, "300"):
            with self.subTest(bad=bad), self.assertRaises(review.OverrideReviewError):
                review.derive_records(cast(int, bad))

    def test_exact_card_option_text_detection_and_byte_cap(self) -> None:
        cards = [f"0000:{i:02x}:00.0" for i in range(1, 5)]
        for watts in review.CHOICES_WATTS:
            option = review.encode_option_text(cards, watts)
            self.assertEqual(len(option.encode("ascii")), 1004)
            self.assertTrue(option.startswith(f"pci={cards[0]};"))
            for bdf in cards:
                self.assertEqual(review.detect_option_power(option, bdf), watts)
            self.assertIsNone(review.detect_option_power(option, "0000:ff:00.0"))
        with self.assertRaisesRegex(review.OverrideReviewError, "1024"):
            review.encode_option_text([*cards, "0000:05:00.0"], 325)
        with self.assertRaisesRegex(review.OverrideReviewError, "unique"):
            review.encode_option_text([cards[0], cards[0].upper()], 325)
        with self.assertRaisesRegex(review.OverrideReviewError, "full PCI BDF"):
            review.encode_option_text(["03:00.0"], 325)

    def test_power_detection_rejects_mixed_incomplete_and_legacy_names(self) -> None:
        bdf = "0000:03:00.0"
        good = review.encode_option_text([bdf], 325)
        variants = (
            good.replace("A03251.bin", "A03501.bin"),
            good.replace("romOverride05=ga100-console/A03255.bin;", ""),
            good.replace("A03250.bin", "A0old0.bin"),
            good[:-1],
            good + good,
        )
        for variant in variants:
            with (
                self.subTest(variant=variant),
                self.assertRaises(review.OverrideReviewError),
            ):
                review.detect_option_power(variant, bdf)

    def test_image_size_hash_and_symlink_are_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            wrong = root / "wrong.rom"
            wrong.write_bytes(b"not a ROM")
            with self.assertRaisesRegex(review.OverrideReviewError, "size"):
                review.review_exact_image(wrong, 300)
            wrong.write_bytes(bytes(A100_80GB_PCIE_SIZE_BYTES))
            with self.assertRaisesRegex(review.OverrideReviewError, "SHA-256"):
                review.review_exact_image(wrong, 300)
            link = root / "link.rom"
            link.symlink_to(wrong)
            with self.assertRaises(review.OverrideReviewError):
                review.review_exact_image(link, 300)

    def test_published_review_only_files_and_no_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "review"
            records = review.derive_records(325)
            report: dict[str, Any] = {
                "schema": review.SCHEMA,
                "installation_authorized": False,
                "records": [r.as_dict() for r in records],
            }
            review.publish_review(report, dest)
            self.assertEqual(
                sorted(p.name for p in dest.iterdir()),
                [*(f"override-{i:02d}.bin" for i in range(6)), "review.json"],
            )
            for i, record in enumerate(records):
                data = (dest / f"override-{i:02d}.bin").read_bytes()
                self.assertEqual(data, record.wire_bytes())
                self.assertEqual(
                    hashlib.sha256(data).hexdigest(),
                    report["records"][i]["wire_sha256"],
                )
            self.assertFalse(
                json.loads((dest / "review.json").read_text())[
                    "installation_authorized"
                ]
            )
            with self.assertRaises(FileExistsError):
                review.publish_review(report, dest)

    def test_exact_known_external_rom_when_supplied(self) -> None:
        source = ROOT.parent / A100_80GB_PCIE_SOURCE_FILENAME
        if not source.is_file():
            self.skipTest("external proprietary full-SPI ROM is not supplied")
        expected_sums = {
            300: [236, 0, 255, 0, 111, 0],
            325: [246, 0, 255, 0, 111, 0],
            350: [1, 0, 255, 0, 111, 0],
        }
        for watts in review.CHOICES_WATTS:
            with self.subTest(watts=watts):
                result = review.review_exact_image(source, watts, ["0000:03:00.0"])
                self.assertEqual(result["image"]["sha256"], A100_80GB_PCIE_SHA256)
                self.assertEqual(result["highest_limit_watts"], watts)
                raw = result["raw_spi_check"]
                self.assertTrue(raw["copies_equal_before_and_after"])
                self.assertTrue(raw["raw_spi_mapping_byte_replay_verified"])
                self.assertTrue(raw["full_image_checksums_zero_after_records_1_3_5"])
                self.assertFalse(raw["loaded_driver_image_mapping_verified"])
                copies = raw["candidate_embedded_images"]
                self.assertEqual([x["raw_spi_base"] for x in copies], [0x5E00, 0x65E00])
                self.assertEqual(
                    copies[0]["original_image_sha256"],
                    copies[1]["original_image_sha256"],
                )
                self.assertEqual(
                    copies[0]["replayed_image_sha256"],
                    copies[1]["replayed_image_sha256"],
                )
                for copy in copies:
                    self.assertEqual(copy["window_size_bytes"], 0x42400)
                    self.assertEqual(
                        copy["stock_power_hex"], "f0490200e0930400e0930400"
                    )
                    self.assertEqual(copy["stock_checksum_byte_hex"], "e0")
                    self.assertEqual(copy["original_image_sum_mod_256"], 0)
                    self.assertEqual(copy["replayed_image_sum_mod_256"], 0)
                    self.assertEqual(
                        [s["image_sum_mod_256_after"] for s in copy["steps"]],
                        expected_sums[watts],
                    )
                    self.assertEqual(
                        copy["steps"][0]["before_hex"], "f0490200e0930400e0930400"
                    )
                    self.assertEqual(copy["steps"][1]["before_hex"], "e0")
                    self.assertEqual(
                        copy["steps"][0]["raw_spi_offset"],
                        copy["raw_spi_base"] + 0x40C2D,
                    )
                    self.assertEqual(
                        copy["steps"][1]["raw_spi_offset"],
                        copy["raw_spi_base"] + 0x423FF,
                    )
                self.assertFalse(result["driver_virtual_image_mapping_verified"])
                self.assertFalse(result["installation_authorized"])
                option = result["driver_option_review"]
                self.assertEqual(option["detected_highest_limit_watts"], watts)
                self.assertEqual(option["option_ascii_bytes"], 251)
                self.assertTrue(option["option_length_within_1024_bytes"])
                self.assertFalse(option["option_installed"])

    def test_replay_rejects_copy_mismatch_bad_stock_and_bad_checksum(self) -> None:
        image = bytearray(synthetic_full_spi())
        records = review.derive_records(325)
        copy_mismatch = bytearray(image)
        copy_mismatch[0x65E00 + 0x1000] ^= 1
        with self.assertRaisesRegex(review.OverrideReviewError, "differ"):
            review.replay_embedded_images(bytes(copy_mismatch), records)
        bad_stock = bytearray(image)
        for base in review.EMBEDDED_IMAGE_BASES:
            bad_stock[base + review.POWER_OFFSET] ^= 1
        with self.assertRaisesRegex(review.OverrideReviewError, "stock power"):
            review.replay_embedded_images(bytes(bad_stock), records)
        bad_checksum_records = list(records)
        bad_checksum_records[1] = replace(records[1], payload=b"\x00")
        with self.assertRaisesRegex(review.OverrideReviewError, "checksum failed"):
            review.replay_embedded_images(bytes(image), bad_checksum_records)
        out_of_bounds = list(records)
        out_of_bounds[0] = replace(records[0], virtual_offset=0x423FF)
        with self.assertRaisesRegex(review.OverrideReviewError, "boundary"):
            review.replay_embedded_images(bytes(image), out_of_bounds)

    def test_synthetic_full_window_checksum_replay_all_power_choices(self) -> None:
        image = synthetic_full_spi()
        expected = {
            300: [236, 0, 255, 0, 111, 0],
            325: [246, 0, 255, 0, 111, 0],
            350: [1, 0, 255, 0, 111, 0],
        }
        for watts in review.CHOICES_WATTS:
            with self.subTest(watts=watts):
                result = review.replay_embedded_images(
                    image, review.derive_records(watts)
                )
                self.assertTrue(result["copies_equal_before_and_after"])
                self.assertEqual(len(result["candidate_embedded_images"]), 2)
                for copy in result["candidate_embedded_images"]:
                    self.assertEqual(copy["original_image_sum_mod_256"], 0)
                    self.assertEqual(copy["replayed_image_sum_mod_256"], 0)
                    self.assertEqual(
                        [s["image_sum_mod_256_after"] for s in copy["steps"]],
                        expected[watts],
                    )


if __name__ == "__main__":
    unittest.main()
