#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Differential and mutation tests for the review-only binary core fixture."""

import copy
import hashlib
import struct
import unittest

import xray_cold_intent_binary_core as binary
import xray_crypto as crypto
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_v2 import ff_plan, fpf_plan, iff_prefix_plan


class ColdBinaryCoreTests(unittest.TestCase):
    def test_exact_images_and_scalar_offsets_for_three_typed_planes(self):
        for factory in (ff_plan, fpf_plan, iff_prefix_plan):
            with self.subTest(factory=factory.__name__):
                intent = intent_fixture(factory())
                source = crypto.canonical_json_bytes(intent)
                encoded = binary.encode_core_fixture(source)
                decoded = binary.decode_core_fixture(encoded)
                self.assertEqual(len(encoded), 4608)
                self.assertEqual(encoded[:8], b"XRAYCIF0")
                self.assertEqual(int.from_bytes(encoded[8:10], "little"), 0)
                self.assertEqual(int.from_bytes(encoded[12:16], "little"), 4608)
                self.assertEqual(encoded[16:48], hashlib.sha256(encoded[48:]).digest())
                self.assertEqual(encoded[48:80], hashlib.sha256(source).digest())
                self.assertEqual(
                    encoded[80:112],
                    bytes.fromhex(intent["cold_capture_binding"]["sha256"]),
                )
                self.assertEqual(decoded["pci"], intent["target"]["pci"])
                self.assertEqual(decoded["held_device"], "0x2080")
                for plane, count in (("main", 512), ("rir", 8)):
                    for phase in ("pre", "post"):
                        expected = [
                            int(word, 16)
                            for word in intent["planes"][plane][phase + "_words"]
                        ]
                        self.assertEqual(len(expected), count)
                        self.assertEqual(
                            decoded["images"][plane + "_" + phase], expected
                        )
                self.assertTrue(decoded["review_only"])
                for key in (
                    "signed_execution_profile",
                    "execution_eligible",
                    "physically_validated",
                    "execution_authorized",
                ):
                    self.assertFalse(decoded[key])

    def test_one_bit_corruption_at_every_byte_offset_is_refused(self):
        source = crypto.canonical_json_bytes(intent_fixture())
        encoded = binary.encode_core_fixture(source)
        for offset in range(len(encoded)):
            changed = bytearray(encoded)
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(binary.BinaryCoreError):
                binary.decode_core_fixture(bytes(changed))

    def test_rehashed_wrong_pci_and_image_are_still_refused(self):
        encoded = bytearray(
            binary.encode_core_fixture(crypto.canonical_json_bytes(intent_fixture()))
        )
        # Header 48, source hash 32, capture hash 32, size 8, epoch 4,
        # domain 2, BDF/revision 4, then vendor and cold device u16.
        cold_device_offset = 48 + 32 + 32 + 8 + 4 + 2 + 4 + 2
        encoded[cold_device_offset : cold_device_offset + 2] = (0x20B5).to_bytes(
            2, "little"
        )
        encoded[16:48] = hashlib.sha256(encoded[48:]).digest()
        with self.assertRaisesRegex(binary.BinaryCoreError, "scalar constraint"):
            binary.decode_core_fixture(bytes(encoded))

        encoded = bytearray(
            binary.encode_core_fixture(crypto.canonical_json_bytes(intent_fixture()))
        )
        encoded[-4] ^= 1  # An image change with the outer digest recomputed.
        encoded[16:48] = hashlib.sha256(encoded[48:]).digest()
        with self.assertRaisesRegex(binary.BinaryCoreError, "complete packed image"):
            binary.decode_core_fixture(bytes(encoded))

    def test_canonical_source_and_whole_second_requirement(self):
        intent = intent_fixture()
        changed = copy.deepcopy(intent)
        changed["validity"]["not_before_utc"] = "2026-12-02T09:00:00.500000+00:00"
        with self.assertRaisesRegex(binary.BinaryCoreError, "subsecond"):
            binary.encode_core_fixture(crypto.canonical_json_bytes(changed))
        with self.assertRaises(Exception):
            binary.encode_core_fixture(crypto.canonical_json_bytes(intent) + b"\n")

    def test_layout_is_fixed_and_no_production_signature_field_exists(self):
        self.assertEqual(binary.HEADER.size, 48)
        self.assertEqual(binary.SCALARS.size, 112)
        self.assertEqual(binary.HASHES.size, 288)
        self.assertEqual(binary.IMAGES.size, 4160)
        self.assertEqual(binary.TOTAL_BYTES, 4608)
        self.assertFalse(hasattr(binary, "sign"))
        self.assertFalse(hasattr(binary, "execute"))
        self.assertEqual(struct.unpack_from("<H", b"\x00\x00")[0], binary.VERSION)
        vector = binary.encode_core_fixture(
            crypto.canonical_json_bytes(intent_fixture())
        )
        self.assertEqual(
            hashlib.sha256(vector).hexdigest(),
            "02996c69601a56dc3204438930afb9a1a02648bafdd7cfa96c7da62ab6790a94",
        )


if __name__ == "__main__":
    unittest.main()
