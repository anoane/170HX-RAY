#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Deterministic corruption sweeps over synthetic GA100 binary envelopes.

These builders are test fixtures, not producer artifacts or physical proof.
The signature bytes are intentionally outside the frame hashes, so their
integrity needs a separately supplied public key.
"""

import unittest

import xray_ga100_artifacts as artifacts
from tests.test_ga100_binary_boundaries import dmp, plan


def flipped(source: bytes, offset: int) -> bytes:
    value = bytearray(source)
    value[offset] ^= 1
    return bytes(value)


class BinaryIntegritySweepTests(unittest.TestCase):
    def test_dmp_sampled_single_byte_corruption_is_refused(self):
        source = dmp()
        offsets = set(range(0, len(source), max(1, len(source) // 512)))
        offsets.update((0, 1, 7, 8, 15, len(source) - 1))
        for offset in sorted(offsets):
            with self.subTest(offset=offset):
                with self.assertRaises(artifacts.ArtifactError):
                    artifacts.parse_ga100dmp(flipped(source, offset))

    def test_every_plan_signed_region_byte_is_integrity_checked(self):
        source = plan()
        signed_end = len(source) - 64
        for offset in range(signed_end):
            with self.subTest(offset=offset):
                with self.assertRaises(artifacts.ArtifactError):
                    artifacts.parse_ga100pln(flipped(source, offset))

        unsigned_parse = artifacts.parse_ga100pln(flipped(source, signed_end))
        self.assertFalse(unsigned_parse["authority"]["authorized"])


if __name__ == "__main__":
    unittest.main()
