# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Independent, offline regression checks for native IFR candidate admission."""

import unittest

from xray_inforom_semantics import review_identity_candidate, review_provision_candidate

ROM_HEADER = b"ROM\x01\x02\x70\x00\x00"
EEN = b"EEN\x01\x00\x70\x00\x03" + b"\xff" * 104
ECC = b"ECC\x06\x10\xe0\x4d\x01" + bytes(19928)
IMG = b"IMG\x01\x00\x40\x00\x00" + bytes(56)


def flat_ifr(objects):
    image = bytearray(112)
    image[:8] = ROM_HEADER
    for index, obj in enumerate(objects):
        offset = len(image)
        slot = 14 + 5 * index
        image[slot:slot + 5] = obj[:3] + offset.to_bytes(2, "little")
        image.extend(obj)
    return bytes(image)


class ProvisionCandidateTests(unittest.TestCase):
    def test_external_candidate_adds_een_and_ecc_without_other_edits(self):
        before = flat_ifr((IMG,))
        enabled = EEN[:8] + (0xFFFFFFFE).to_bytes(4, "little") + EEN[12:]
        after = flat_ifr((IMG, enabled, ECC))
        report = review_provision_candidate(before, after, "on")
        self.assertEqual(report["added_objects"], ["EEN", "ECC"])
        self.assertIs(report["een_request_after"], True)
        self.assertFalse(report["flash_authorized"])
        self.assertFalse(report["functional_ecc_proven"])

    def test_existing_een_can_take_only_the_single_parity_step(self):
        before = flat_ifr((IMG, EEN))
        enabled = EEN[:8] + (0xFFFFFFFE).to_bytes(4, "little") + EEN[12:]
        after = flat_ifr((IMG, enabled))
        report = review_provision_candidate(before, after, "on")
        self.assertEqual(report["added_objects"], [])
        self.assertIs(report["een_request_before"], False)
        self.assertIs(report["een_request_after"], True)
        self.assertEqual(report["changed_original_offsets"], [112 + len(IMG) + 8])

    def test_unrelated_object_change_is_rejected(self):
        before = flat_ifr((IMG,))
        changed_img = bytearray(IMG)
        changed_img[-1] = 1
        after = flat_ifr((bytes(changed_img), EEN, ECC))
        with self.assertRaisesRegex(ValueError, "existing IMG"):
            review_provision_candidate(before, after, "off")

    def test_invalid_een_transition_is_rejected(self):
        before = flat_ifr((IMG, EEN))
        altered = bytearray(EEN)
        altered[8] = 0xFC
        with self.assertRaisesRegex(ValueError, "single-bit parity"):
            review_provision_candidate(before, flat_ifr((IMG, bytes(altered))), "on")

    def test_candidate_cannot_claim_ecc_without_een_request(self):
        before = flat_ifr((IMG,))
        with self.assertRaisesRegex(ValueError, "declared expectation"):
            review_provision_candidate(before, flat_ifr((IMG, EEN, ECC)), "on")

    def test_identity_edit_uses_actual_img_directory_offset(self):
        before = flat_ifr((EEN, IMG))
        self.assertNotEqual(before.find(IMG), 112)
        changed = bytearray(before)
        base = 112 + len(EEN)
        changed[base + 24:base + 26] = (0x20B5).to_bytes(2, "little")
        changed[base + 28:base + 30] = (0x1533).to_bytes(2, "little")
        report = review_identity_candidate(before, bytes(changed), 0x20B5, 0x1533)
        self.assertEqual(report["pci_device_id_absolute_offset"], base + 24)
        self.assertFalse(report["fixed_console_offsets_apply"])
        self.assertFalse(report["flash_authorized"])

    def test_identity_edit_rejects_foreign_or_incomplete_change(self):
        before = flat_ifr((IMG,))
        changed = bytearray(before)
        changed[136] = 0xB5
        changed[140:142] = (0x1533).to_bytes(2, "little")
        with self.assertRaisesRegex(ValueError, "outside the selected IMG IDs"):
            review_identity_candidate(before, bytes(changed), 0x20B5, 0x1533)
        changed[137] = 0x20
        report = review_identity_candidate(before, bytes(changed), 0x20B5, 0x1533)
        self.assertTrue(report["fixed_console_offsets_apply"])
        changed[150] = 1
        with self.assertRaisesRegex(ValueError, "outside the selected IMG IDs"):
            review_identity_candidate(before, bytes(changed), 0x20B5, 0x1533)


if __name__ == "__main__":
    unittest.main()
