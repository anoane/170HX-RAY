# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic native-IFR boundary tests; these do not qualify live flashing."""

import errno
import json
import struct
import tempfile
import unittest
from pathlib import Path

import xray_inforom_ecc_reset as review

IDENTITY = {
    "bdf": "0000:01:00.0", "vendor_id": 0x10DE, "device_id": 0x20C2,
    "subsystem_vendor_id": 0x10DE, "subsystem_device_id": 0x1585,
    "serial": "synthetic-card-001",
}


def native_fixture(*, nonblank=True, ecc_last=True):
    rom = bytearray(review.ROM_LENGTH)
    rom[:8] = review.HEADER
    bid = b"BID" + bytes((1, 0)) + struct.pack("<H", 16) + b"\x00" + bytes(8)
    een = review.EEN_HEADER + bytes((0xFF,)) * 104
    ecc = bytearray(review.ECC_HEADER + bytes(review.ECC_LENGTH - 8))
    if nonblank:
        ecc[100] = 7
    ordered = ((bid, een, bytes(ecc)) if ecc_last
               else (bid, bytes(ecc), een))
    data = rom
    for index, obj in enumerate(ordered):
        slot = review.DIRECTORY[index]
        data[slot:slot + 5] = struct.pack("<3sH", obj[:3], len(data))
        data.extend(obj)
    return bytes(data)


class InfoRomEccResetReviewTests(unittest.TestCase):
    def test_only_een_ecc_suffix_changes(self):
        original = native_fixture()
        removed, blank, changed = review.prepare_images(original)
        self.assertTrue(changed)
        before = review.parse_native_ifr(original).by_tag()
        stage1 = review.parse_native_ifr(removed).by_tag()
        stage2 = review.parse_native_ifr(blank).by_tag()
        self.assertEqual(set(stage1), {b"BID"})
        self.assertEqual(stage1[b"BID"].data, before[b"BID"].data)
        self.assertEqual(stage2[b"BID"].data, before[b"BID"].data)
        self.assertEqual(stage2[b"EEN"].data, before[b"EEN"].data)
        self.assertEqual(stage2[b"ECC"].data,
                         review.ECC_HEADER + bytes(review.ECC_LENGTH - 8))
        self.assertNotEqual(review.sha256(original), review.sha256(blank))

    def test_rejects_ambiguous_or_unqualified_layout(self):
        original = native_fixture()
        for bad in (original[:-1], b"bad" + original[3:]):
            with self.subTest(length=len(bad)), self.assertRaises(
                review.InfoRomReviewError
            ):
                review.prepare_images(bad)
        duplicate = bytearray(original)
        duplicate[review.DIRECTORY[1]:review.DIRECTORY[1] + 3] = b"BID"
        with self.assertRaises(review.InfoRomReviewError):
            review.prepare_images(bytes(duplicate))
        malformed = bytearray(original)
        ecc = review.parse_native_ifr(original).by_tag()[b"ECC"]
        malformed[ecc.offset + 3] ^= 1
        with self.assertRaises(review.InfoRomReviewError):
            review.prepare_images(bytes(malformed))
        extra = bytearray(original)
        tail = b"FOO" + bytes((1, 0)) + struct.pack("<H", 8) + b"\x00"
        slot = review.DIRECTORY[3]
        extra[slot:slot + 5] = struct.pack("<3sH", b"FOO", len(extra))
        extra.extend(tail)
        with self.assertRaises(review.InfoRomReviewError):
            review.prepare_images(bytes(extra))

    def test_bundle_is_per_card_durable_and_review_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            backup = folder / "native.ifr"
            backup.write_bytes(native_fixture())
            bundle = folder / "card-001-review"
            plan = review.build_review_bundle(backup, bundle, IDENTITY)
            self.assertFalse(plan["execution_eligible"])
            self.assertFalse(plan["source_backup_provenance_verified"])
            self.assertEqual((bundle / "original.ifr").read_bytes(), backup.read_bytes())
            saved = json.loads((bundle / "review-plan.json").read_text())
            self.assertEqual(saved["sha256"]["original.ifr"],
                             review.sha256(backup.read_bytes()))
            self.assertEqual(len((bundle / "review-journal.jsonl").read_text().splitlines()), 3)
            with self.assertRaises(FileExistsError):
                review.build_review_bundle(backup, bundle, IDENTITY)

            check = review.verify_stage_readback(
                bundle, 2, bundle / "stage2-blank-ecc.ifr", IDENTITY
            )
            self.assertTrue(check["exact_match"])
            self.assertFalse(check["device_origin_attested"])
            wrong = folder / "wrong.ifr"
            wrong.write_bytes(backup.read_bytes())
            self.assertFalse(review.verify_stage_readback(
                bundle, 2, wrong, IDENTITY)["exact_match"])
            with self.assertRaises(review.InfoRomReviewError):
                review.verify_stage_readback(
                    bundle, 2, bundle / "stage2-blank-ecc.ifr",
                    dict(IDENTITY, serial="different-card")
                )
            manifest_path = bundle / "review-plan.json"
            tampered = json.loads(manifest_path.read_text())
            tampered["stages"][1]["image"] = "../../wrong.ifr"
            manifest_path.write_text(json.dumps(tampered))
            with self.assertRaisesRegex(review.InfoRomReviewError, "stage name/order"):
                review.verify_stage_readback(
                    bundle, 2, bundle / "stage2-blank-ecc.ifr", IDENTITY
                )

    def test_noop_and_live_execution_refusal(self):
        _, _, changed = review.prepare_images(native_fixture(nonblank=False))
        self.assertFalse(changed)
        with self.assertRaises(OSError) as caught:
            review.execute_live(confirm=True, driver_unloaded=True)
        self.assertEqual(caught.exception.errno, errno.EOPNOTSUPP)
        with self.assertRaises(review.InfoRomReviewError):
            review.validate_identity(dict(IDENTITY, serial=""))


if __name__ == "__main__":
    unittest.main()
