# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Version, journal exhaustion and ECC/identity conflict checks."""

import struct
import unittest

from xray_inforom_semantics import inspect_semantics, review_conversion


def image(word=0xFFFFFFFF, device=0x20C2):
    result = bytearray(b"ROM\x01\x02\x70\x00\x00" + bytes(104))
    een = b"EEN\x01\x00\x70\x00\x03" + struct.pack("<I", word) + bytes(100)
    img = bytearray(b"IMG\x01\x00\x40\x00\x00" + bytes(56))
    struct.pack_into("<HH", img, 24, device, 0x10DE)
    for index, (tag, obj) in enumerate(((b"EEN", een), (b"IMG", img))):
        struct.pack_into("<3sH", result, 14 + index * 5, tag, len(result))
        result.extend(obj)
    return bytes(result)


class InfoROMSemanticsTests(unittest.TestCase):
    def test_journal_parity_and_object_relative_ids(self):
        raw = image(word=0xFFFFFFFE, device=0x20B5)
        result = inspect_semantics(raw)
        fields = {item["field"]: item for item in result["fields"]}
        self.assertTrue(fields["ecc-enable-request"]["requested_enabled"])
        self.assertEqual(fields["pciDeviceId"]["offset_absolute"], 248)
        self.assertEqual(fields["pciDeviceId"]["value"], 0x20B5)
        self.assertFalse(result["hardware_access"])
        self.assertFalse(result["write_authorized"])

    def test_exhaustion_and_unknown_versions_do_not_become_off(self):
        result = inspect_semantics(image(word=0))
        self.assertEqual(result["fields"][0]["status"], "journal-exhausted")
        self.assertIsNone(result["fields"][0]["requested_enabled"])
        raw = bytearray(image())
        raw[115] = 2
        result = inspect_semantics(bytes(raw))
        self.assertEqual(result["fields"][0]["status"], "unsupported-version")
        self.assertNotIn("requested_enabled", result["fields"][0])

    def test_skipped_zero_words_and_second_active_word(self):
        raw = bytearray(image(word=0))
        struct.pack_into("<I", raw, 124, 7)
        result = inspect_semantics(bytes(raw))["fields"][0]
        self.assertEqual(result["active_word_index"], 1)
        self.assertEqual(result["active_word_offset_absolute"], 124)
        self.assertTrue(result["requested_enabled"])

    def test_either_control_column_blocks_ecc_source_candidate(self):
        raw = image(word=0xFFFFFFFE, device=0x20B5)
        for row6, row7 in ((1 << 29, 0), (0, 1 << 29), (1 << 29, 1 << 29)):
            result = review_conversion(raw, row6 | 1 << 28, row7 | 1 << 28, 0x20B5)
            self.assertFalse(result["source_ecc_candidate"])
            self.assertTrue(result["source_policy_blockers"])
        candidate = review_conversion(raw, 1 << 28, 1 << 28, 0x20B5)
        self.assertTrue(candidate["source_ecc_candidate"])
        self.assertEqual(candidate["source_policy_blockers"], [])
        self.assertFalse(candidate["write_authorized"])

    def test_missing_enable_and_identity_conflicts(self):
        result = review_conversion(image(word=1), 0, 0, 0x20F1)
        self.assertEqual(len(result["source_policy_blockers"]), 2)
        for row in (-1, 0x100000000, True):
            with self.assertRaises(ValueError):
                review_conversion(image(), row, 0, 0x20B5)

    def test_device_match_does_not_hide_wrong_vendor(self):
        raw = bytearray(image(word=0xFFFFFFFE, device=0x20B5))
        struct.pack_into("<H", raw, 250, 0xFFFF)
        result = review_conversion(bytes(raw), 1 << 28, 1 << 28, 0x20B5)
        self.assertIn("IMG metadata does not identify NVIDIA vendor 0x10de",
                      result["source_policy_blockers"])


if __name__ == "__main__":
    unittest.main()
