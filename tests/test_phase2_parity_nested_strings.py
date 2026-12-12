# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finite five-kind CIB1 nested-string/key Python/C admission differential.

Every artifact retains its typed images and rebuilds all enclosing hashes.
These are hardware-inert wire verdicts, not plan authorization.
"""

import copy
import hashlib
import random
import unittest
from collections import Counter
from collections.abc import Mapping

import xray_cold_intent_binary_v1 as binary
from tests import test_cib1_outer_adversarial as adversarial
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_v2 import (
    ff_plan,
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
)

SEED = 0x170C1B
FACTORIES = (ff_plan, fpf_plan, iff_prefix_plan, iff_retarget_plan, iff_empty_plan)
EDGE_KEYS = (
    "a",
    "aa",
    "A",
    "a\x01",
    "a\n",
    "a\t",
    "a\x7f",
    '"',
    "\\",
    "\x01",
    "\x1f",
    "\x7f",
    "A" * 63,
    "A" * 64,
)
EDGE_VALUES = ("", "\x01", "\x7f", "é", "\u2028", "Z" * 4096)


def _availability_cases():
    cases: list[tuple[str, Mapping[str, object]]] = [
        ("edge", {key: value}) for key in EDGE_KEYS for value in EDGE_VALUES
    ]
    rng = random.Random(SEED)
    key_alphabet = 'abcABC012-_\\"\t\n\x01\x1f\x7f'
    value_alphabet = "aBé雪😀\u2028\uffff\U0010ffff\x01\x7f"
    for index in range(75):
        count = rng.choice((1, 2, 3, 7, 32, 63, 64))
        keys: set[str] = set()
        while len(keys) < count:
            if count > 7:
                keys.add("k" + str(rng.randrange(1000)))
            else:
                keys.add(
                    "".join(
                        rng.choice(key_alphabet) for _ in range(rng.randrange(1, 12))
                    )
                )
        cases.append(
            (
                f"random-{index}",
                {
                    key: "".join(
                        rng.choice(value_alphabet) for _ in range(rng.randrange(0, 20))
                    )
                    for key in sorted(keys)
                },
            )
        )
    nested: object = "ok"
    for index in range(16):
        nested = {f"k{index}": nested}
    cases.extend(
        (
            ("empty-map", {}),
            ("nested-at-wire-depth-20", {"root": nested}),
            ("two-prefix-keys", {"a": "one", "aa": "two"}),
            ("sixty-four-keys", {f"k{index:02d}": "x" for index in range(64)}),
        )
    )
    return cases


class Phase2ParityNestedStringsTests(unittest.TestCase):
    host: adversarial.Cib1OuterAdversarialTests
    c_source_digest: str

    @classmethod
    def setUpClass(cls):
        adversarial.Cib1OuterAdversarialTests.setUpClass()
        cls.host = adversarial.Cib1OuterAdversarialTests(
            "test_baseline_accepts_without_hardware"
        )
        cls.c_source_digest = hashlib.sha256(
            (adversarial.KERNEL / "170hx_xray_cib1.c").read_bytes()
        ).hexdigest()

    @classmethod
    def tearDownClass(cls):
        adversarial.Cib1OuterAdversarialTests.tearDownClass()

    def _verdicts(self, value):
        forged = adversarial.Cib1OuterAdversarialTests._forge(value)
        c_accepts = self.host._check_c(forged)
        try:
            binary.decode_binary_intent(forged)
            python_accepts = True
        except binary.BinaryColdIntentError:
            python_accepts = False
        return c_accepts, python_accepts

    def test_nested_key_value_and_identity_matrix(self):
        cases = _availability_cases()
        self.assertEqual(len(cases), 163)
        counts: Counter[tuple[bool, bool]] = Counter()
        for factory in FACTORIES:
            base = intent_fixture(factory())
            adversarial.Cib1OuterAdversarialTests.original = (
                binary.encode_binary_intent(adversarial._canonical_bytes(base))
            )
            for label, availability in cases:
                with self.subTest(kind=factory.__name__, case=label):
                    value = copy.deepcopy(base)
                    value["target"]["card"]["availability"] = availability
                    verdict = self._verdicts(value)
                    counts[verdict] += 1
                    self.assertEqual(verdict, (True, True))
            for label, target, post in (
                ("nested-equal", {"a": {"b": "é😀"}}, {"a": {"b": "é😀"}}),
                ("key-order-equal", {"z": 1, "a": 2}, {"a": 2, "z": 1}),
                ("different-value", {"a": "A"}, {"a": "B"}),
                ("different-key", {"a": "A"}, {"b": "A"}),
            ):
                with self.subTest(kind=factory.__name__, identity=label):
                    value = copy.deepcopy(base)
                    value["target"]["expected_post_identity"] = target
                    value["expected_post_state"]["expected_identity"] = post
                    verdict = self._verdicts(value)
                    counts[verdict] += 1
                    self.assertEqual(
                        verdict,
                        (label != "different-value" and label != "different-key",) * 2,
                    )
        self.assertEqual(counts, Counter({(True, True): 825, (False, False): 10}))
        self.assertEqual(
            hashlib.sha256(
                (adversarial.KERNEL / "170hx_xray_cib1.c").read_bytes()
            ).hexdigest(),
            self.c_source_digest,
            "C parser source changed during this differential",
        )


if __name__ == "__main__":
    unittest.main()
