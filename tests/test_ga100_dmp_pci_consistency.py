# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""GA100DMP sysfs identity must agree with its retained PCI config bytes.

All products are synthetic and fully rehashed by the independent DMP builder.
No device or fuse controller is opened.
"""

import struct
import unittest

import xray_ga100_artifacts as reader
from tests.test_ga100_binary_boundaries import dmp, dmp_card, plan


def pci_config():
    image = bytearray(256)
    struct.pack_into("<HH", image, 0x00, 0x10DE, 0x20C2)
    image[0x08] = 0xA1
    image[0x09:0x0C] = bytes((0x00, 0x02, 0x03))
    struct.pack_into("<HH", image, 0x2C, 0x10DE, 0x145F)
    return bytes(image)


def card_with_config(change=None):
    config = pci_config()

    def edit(entries):
        result = []
        for tag, payload in entries:
            if tag == b"PCIC":
                payload = config
            if change and tag == change[0]:
                payload = change[1]
            result.append((tag, payload))
        return result

    return dmp_card(edit=edit)


class DmpPciConsistencyTests(unittest.TestCase):
    def test_matching_sysfs_and_config_identity(self):
        parsed = reader.parse_ga100dmp(dmp([card_with_config()]))
        card = parsed["cards"][0]
        self.assertTrue(card["pci_identity_consistent"])
        self.assertEqual(card["pci_config_identity"]["vendor"], "0x10de")
        self.assertEqual(card["pci_config_identity"]["device"], "0x20c2")
        self.assertEqual(card["pci_config_identity"]["class"], "0x030200")

    def test_each_rehashed_sysfs_identity_mismatch_is_refused(self):
        cases = (
            (b"VEND", b"0x10df"),
            (b"DEVI", b"0x20b5"),
            (b"SVID", b"0x10df"),
            (b"SDID", b"0x1460"),
            (b"REVI", b"0xa2"),
            (b"CLAS", b"0x030000"),
        )
        for tag, changed in cases:
            with self.subTest(tag=tag):
                with self.assertRaisesRegex(
                    reader.ArtifactError, "PCI config identity"
                ):
                    reader.parse_ga100dmp(dmp([card_with_config((tag, changed))]))

    def test_rehashed_config_identity_mismatch_is_refused(self):
        config = bytearray(pci_config())
        config[2] ^= 1  # Device ID, with a matching outer frame digest.
        with self.assertRaisesRegex(reader.ArtifactError, "PCI config identity"):
            reader.parse_ga100dmp(dmp([card_with_config((b"PCIC", bytes(config)))]))

    def test_non_endpoint_config_header_is_refused(self):
        config = bytearray(pci_config())
        config[0x0E] = 1  # A bridge would interpret 0x2c differently.
        with self.assertRaisesRegex(reader.ArtifactError, "endpoint type-0"):
            reader.parse_ga100dmp(dmp([card_with_config((b"PCIC", bytes(config)))]))

    def test_plan_input_binding_refuses_conflicted_config_and_retains_identity(self):
        matched = reader.bind_ga100dmp_to_ga100pln(dmp([card_with_config()]), plan())
        self.assertTrue(matched["dump_card"]["pci_identity_consistent"])
        self.assertEqual(
            matched["dump_card"]["pci_config_identity"]["device"], "0x20c2"
        )
        self.assertFalse(matched["authority"]["execution_eligible"])
        with self.assertRaisesRegex(reader.ArtifactError, "PCI config identity"):
            reader.bind_ga100dmp_to_ga100pln(
                dmp([card_with_config((b"DEVI", b"0x20b5"))]), plan()
            )

    def test_sysfs_whitespace_is_accepted_but_nonhex_is_refused(self):
        parsed = reader.parse_ga100dmp(dmp([card_with_config((b"VEND", b"0x10de\n"))]))
        self.assertTrue(parsed["cards"][0]["pci_identity_consistent"])
        with self.assertRaisesRegex(reader.ArtifactError, "PCI sysfs identity"):
            reader.parse_ga100dmp(dmp([card_with_config((b"VEND", b"0xzzzz"))]))
        with self.assertRaisesRegex(reader.ArtifactError, "implausibly long"):
            reader.parse_ga100dmp(
                dmp([card_with_config((b"VEND", b"0x" + b"0" * 5000))])
            )


if __name__ == "__main__":
    unittest.main()
