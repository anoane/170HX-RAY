# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bound v3 cold-capture timestamps to CIB1's epoch and UTC precision.

The binary differential cases rehash the CIB1 core and envelope after changing
the source document. These are host-only checks, not held-card receipts.
"""

from __future__ import annotations

import copy
import unittest
from types import ModuleType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tests.test_cib1_outer_adversarial import Cib1OuterAdversarialTests

import xray_cold_intent_binary_v1 as binary
import xray_cold_intent_v3 as cold
import xray_crypto as crypto

CASES = (
    (
        "exact UTC epoch",
        "1970-01-01T00:00:00Z",
        "1970-01-01T00:00:00Z",
        True,
    ),
    (
        "first microsecond",
        "1970-01-01T00:00:00.000001Z",
        "1970-01-01T00:00:00Z",
        True,
    ),
    (
        "creation and capture retain microseconds",
        "1970-01-01T00:00:00.000002Z",
        "1970-01-01T00:00:00.000001Z",
        True,
    ),
    (
        "textual 1969 but exact UTC epoch",
        "1969-12-31T23:00:00-01:00",
        "1969-12-31T23:00:00-01:00",
        True,
    ),
    (
        "both instants before epoch",
        "1969-12-31T23:59:59Z",
        "1969-12-31T23:59:58Z",
        False,
    ),
    (
        "local 1970 but UTC before epoch",
        "1970-01-01T00:00:00+01:00",
        "1970-01-01T00:00:00+01:00",
        False,
    ),
    (
        "only capture before epoch",
        "1970-01-01T00:00:00Z",
        "1969-12-31T23:59:59Z",
        False,
    ),
)


class Cib1PreEpochParityTests(unittest.TestCase):
    outer: ModuleType
    checker: Cib1OuterAdversarialTests

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        try:
            from tests import test_cib1_outer_adversarial as outer
        except ModuleNotFoundError as exc:
            if exc.name == "cryptography":
                raise unittest.SkipTest(
                    "optional cryptography package is unavailable"
                ) from exc
            raise
        cls.outer = outer
        outer.Cib1OuterAdversarialTests.setUpClass()
        cls.checker = outer.Cib1OuterAdversarialTests(
            "test_baseline_accepts_without_hardware"
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.outer.Cib1OuterAdversarialTests.tearDownClass()
        super().tearDownClass()

    def test_rehashed_c_and_python_utc_epoch_boundary(self) -> None:
        for label, created, captured, expected in CASES:
            with self.subTest(case=label):
                value = copy.deepcopy(self.outer.Cib1OuterAdversarialTests.base)
                value["created_utc"] = created
                value["target"]["state"]["captured_utc"] = captured
                data = self.outer.Cib1OuterAdversarialTests._forge(value)
                c_accepts = self.checker._check_c(data)
                try:
                    binary.decode_binary_intent(data)
                    python_accepts = True
                except binary.BinaryColdIntentError:
                    python_accepts = False
                self.assertEqual(c_accepts, expected)
                self.assertEqual(python_accepts, expected)

    def test_v3_json_validator_refuses_pre_epoch_utc(self) -> None:
        value = copy.deepcopy(self.outer.Cib1OuterAdversarialTests.base)
        value["created_utc"] = "1970-01-01T00:00:00+01:00"
        value["target"]["state"]["captured_utc"] = value["created_utc"]
        with self.assertRaisesRegex(
            cold.ColdIntentError, "predates the CIB1 UTC epoch"
        ):
            cold.validate_cold_intent(value)
        with self.assertRaisesRegex(
            binary.BinaryColdIntentError, "predates the CIB1 UTC epoch"
        ):
            binary.encode_binary_intent(crypto.canonical_json_bytes(value))

    def test_validity_bounds_share_the_unsigned_cib1_epoch(self) -> None:
        base = self.outer.Cib1OuterAdversarialTests.base
        for label, field, value, accepted in (
            (
                "validity starts at UTC epoch through negative offset",
                "not_before_utc",
                "1969-12-31T23:00:00-01:00",
                True,
            ),
            (
                "validity starts one second before UTC epoch",
                "not_before_utc",
                "1969-12-31T23:59:59Z",
                False,
            ),
            (
                "textual 1970 validity starts in UTC 1969",
                "not_before_utc",
                "1970-01-01T00:00:00+01:00",
                False,
            ),
            (
                "validity expires before UTC epoch",
                "expires_utc",
                "1969-12-31T23:59:59Z",
                False,
            ),
        ):
            with self.subTest(case=label):
                document = copy.deepcopy(base)
                document["validity"][field] = value
                encoded = crypto.canonical_json_bytes(document)
                if accepted:
                    cold.validate_cold_intent(document)
                    wire = binary.encode_binary_intent(encoded)
                    self.assertTrue(self.checker._check_c(wire))
                else:
                    with self.assertRaisesRegex(
                        cold.ColdIntentError, "predates the CIB1 UTC epoch"
                    ):
                        cold.validate_cold_intent(document)
                    with self.assertRaises(binary.BinaryColdIntentError):
                        binary.encode_binary_intent(encoded)

        missing = copy.deepcopy(base)
        del missing["validity"]["not_before_utc"]
        with self.assertRaises(cold.ColdIntentError):
            cold.validate_cold_intent(missing)

    def test_only_validity_bounds_require_whole_utc_seconds(self) -> None:
        base = self.outer.Cib1OuterAdversarialTests.base
        for label, field, value, accepted in (
            (
                "local fractions cancel to an exact UTC second",
                "not_before_utc",
                "2026-12-02T09:00:00.500000+00:00:00.5",
                True,
            ),
            (
                "validity start retains one UTC microsecond",
                "not_before_utc",
                "2026-12-02T09:00:00.000001Z",
                False,
            ),
            (
                "validity expiry retains one UTC microsecond",
                "expires_utc",
                "2026-12-03T09:00:00.000001Z",
                False,
            ),
        ):
            with self.subTest(case=label):
                document = copy.deepcopy(base)
                document["validity"][field] = value
                encoded = crypto.canonical_json_bytes(document)
                if accepted:
                    cold.validate_cold_intent(document)
                    wire = binary.encode_binary_intent(encoded)
                    self.assertTrue(self.checker._check_c(wire))
                else:
                    with self.assertRaisesRegex(
                        cold.ColdIntentError,
                        "subsecond UTC precision not represented by CIB1",
                    ):
                        cold.validate_cold_intent(document)
                    with self.assertRaises(binary.BinaryColdIntentError):
                        binary.encode_binary_intent(encoded)


if __name__ == "__main__":
    unittest.main()
