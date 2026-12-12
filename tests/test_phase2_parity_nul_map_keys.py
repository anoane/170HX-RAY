# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded, hardware-inert Python/C CIB1 NUL-key differential.

Each fault retains complete typed images and rebuilds the source, core, and
envelope hashes. A matching refusal is only a wire admission property.
"""

import copy
import hashlib
import unittest

import xray_cold_intent_binary_v1 as binary
import xray_crypto as crypto
from tests import test_cib1_c_parser as cib1_host
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_v2 import (
    ff_plan,
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
)


class Phase2ParityNulMapKeysTests(unittest.TestCase):
    host: cib1_host.Cib1CParserTests

    @classmethod
    def setUpClass(cls):
        cib1_host.Cib1CParserTests.setUpClass()
        cls.host = cib1_host.Cib1CParserTests(
            "test_all_typed_python_vectors_have_matching_c_dispatch"
        )

    @classmethod
    def tearDownClass(cls):
        cib1_host.Cib1CParserTests.tearDownClass()

    @staticmethod
    def _rehash_nul_key(original, changed):
        """Change one same-length nested key and rehash every enclosing layer."""
        fixed_start = binary.HEADER.size
        fixed_end = fixed_start + binary.core.TOTAL_BYTES
        fixed = bytearray(original[fixed_start:fixed_end])
        record = original[fixed_end:]
        old_key = b"\x09phase2key"
        new_key = b"\x09phase2\x00ey"
        if record.count(old_key) != 1:
            raise AssertionError("the synthetic key must occur exactly once")
        record = record.replace(old_key, new_key, 1)
        fixed[48:80] = hashlib.sha256(crypto.canonical_json_bytes(changed)).digest()
        fixed[16:48] = hashlib.sha256(fixed[48:]).digest()
        payload = bytes(fixed) + record
        header = binary.HEADER.pack(
            binary.MAGIC,
            binary.VERSION,
            0,
            binary.HEADER.size + len(payload),
            len(fixed),
            len(record),
            hashlib.sha256(payload).digest(),
        )
        return header + payload

    def test_all_five_typed_kinds_reject_rehashed_nul_map_key(self):
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            with self.subTest(kind=factory.__name__):
                base = intent_fixture(factory())
                base["target"]["card"]["availability"] = {"phase2key": True}
                original = binary.encode_binary_intent(
                    crypto.canonical_json_bytes(base)
                )
                self.assertEqual(self.host.check(original).returncode, 0)
                changed = copy.deepcopy(base)
                changed["target"]["card"]["availability"] = {"phase2\x00ey": True}
                with self.assertRaisesRegex(
                    binary.BinaryColdIntentError, "map key cannot contain NUL"
                ):
                    binary.encode_binary_intent(crypto.canonical_json_bytes(changed))
                forged = self._rehash_nul_key(original, changed)
                self.assertNotEqual(self.host.check(forged).returncode, 0)
                with self.assertRaisesRegex(
                    binary.BinaryColdIntentError, "map key cannot contain NUL"
                ):
                    binary.decode_binary_intent(forged)


if __name__ == "__main__":
    unittest.main()
