# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finite, fully rehashed C/Python CIB1 outer and plane metadata differential.

Every case retains the original typed MAIN transaction and all image bytes.
The host checker links only the C parser; this test never opens hardware.
"""

import copy
import hashlib
import itertools
import unittest
from collections import Counter

import tests.test_cib1_outer_adversarial as adversarial
import xray_cold_intent_binary_v1 as binary
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_v2 import (
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
)

KERNEL = adversarial.KERNEL
_canonical_bytes = adversarial._canonical_bytes


def _set_path(value, path, replacement):
    cursor = value
    for key in path[:-1]:
        cursor = cursor[key]
    cursor[path[-1]] = replacement


def _plane_metadata_cases(base):
    """All nonempty subsets of four independently typed metadata fields."""
    changes = (
        (("planes", "main", "encoding"), "u16le"),
        (("planes", "main", "word_count"), 511),
        (("planes", "rir", "encoding"), "u16le"),
        (("planes", "rir", "word_count"), 7),
    )
    for width in range(1, len(changes) + 1):
        for selected in itertools.combinations(changes, width):
            value = copy.deepcopy(base)
            for path, replacement in selected:
                _set_path(value, path, replacement)
            yield "+".join(".".join(map(str, path)) for path, _ in selected), value


def _relational_cases(base):
    """Coupled changes exercise policy, chronology, identity, and list rules."""
    patches = (
        (
            "campaign-only",
            (("campaign", "campaign_id"), "campaign-pairwise"),
        ),
        (
            "glitch-campaign-only",
            (("glitch_constraints", "campaign_id"), "campaign-pairwise"),
        ),
        (
            "identity-target-only",
            (("target", "expected_post_identity"), {"device": "0x20b5"}),
        ),
        (
            "identity-post-only",
            (("expected_post_state", "expected_identity"), {"device": "0x20b5"}),
        ),
        (
            "late-created-only",
            (("created_utc",), "2026-12-02T10:00:00+00:00"),
        ),
        (
            "late-captured-only",
            (("target", "state", "captured_utc"), "2026-12-02T09:59:00+00:00"),
        ),
        (
            "toolchain-first-only",
            (("toolchain", 0, "role"), base["toolchain"][1]["role"]),
        ),
        (
            "toolchain-second-only",
            (("toolchain", 1, "role"), base["toolchain"][0]["role"]),
        ),
        (
            "bounds-min-only",
            (("glitch_constraints", "parameter_bounds", 0, "minimum"), 200),
        ),
        (
            "bounds-max-only",
            (("glitch_constraints", "parameter_bounds", 0, "maximum"), 220),
        ),
    )
    for name, *edits in patches:
        value = copy.deepcopy(base)
        for path, replacement in edits:
            _set_path(value, path, replacement)
        yield name, value

    coupled = (
        (
            "campaign-and-glitch",
            (("campaign", "campaign_id"), "campaign-pairwise"),
            (("glitch_constraints", "campaign_id"), "campaign-pairwise"),
        ),
        (
            "target-and-post-identity",
            (("target", "expected_post_identity"), {"device": "0x20b5"}),
            (("expected_post_state", "expected_identity"), {"device": "0x20b5"}),
        ),
        (
            "created-and-captured",
            (("created_utc",), "2026-12-02T10:00:00+00:00"),
            (("target", "state", "captured_utc"), "2026-12-02T09:59:00+00:00"),
        ),
        (
            "toolchain-role-swap",
            (("toolchain", 0, "role"), base["toolchain"][1]["role"]),
            (("toolchain", 1, "role"), base["toolchain"][0]["role"]),
        ),
        (
            "bounds-min-max",
            (("glitch_constraints", "parameter_bounds", 0, "minimum"), 200),
            (("glitch_constraints", "parameter_bounds", 0, "maximum"), 220),
        ),
        (
            "bounds-min-max-step-invalid",
            (("glitch_constraints", "parameter_bounds", 0, "minimum"), 200),
            (("glitch_constraints", "parameter_bounds", 0, "maximum"), 220),
            (("glitch_constraints", "parameter_bounds", 0, "step"), 3),
        ),
        (
            "policy-roles-swapped",
            (
                ("authorization_policy", "required_roles"),
                ["independent-reviewer", "author"],
            ),
        ),
        (
            "policy-three-approvals-and-roles",
            (("authorization_policy", "approvals_required"), 3),
            (
                ("authorization_policy", "required_roles"),
                ["author", "independent-reviewer", "observer"],
            ),
        ),
        (
            "duplicate-runtime-addresses",
            (
                ("expected_post_state", "masked_runtime_conditions"),
                [
                    {
                        "address": "0x00001000",
                        "expected": "0x00000001",
                        "mask": "0x00000001",
                    },
                    {
                        "address": "0x00001000",
                        "expected": "0x00000002",
                        "mask": "0x00000002",
                    },
                ],
            ),
        ),
        (
            "distinct-runtime-addresses",
            (
                ("expected_post_state", "masked_runtime_conditions"),
                [
                    {
                        "address": "0x00001000",
                        "expected": "0x00000001",
                        "mask": "0x00000001",
                    },
                    {
                        "address": "0x00001004",
                        "expected": "0x00000002",
                        "mask": "0x00000002",
                    },
                ],
            ),
        ),
    )
    for coupled_case in coupled:
        coupled_name = coupled_case[0]
        coupled_edits = coupled_case[1:]
        value = copy.deepcopy(base)
        for path, replacement in coupled_edits:
            _set_path(value, path, replacement)
        yield coupled_name, value


class Cib1OuterPairwiseTests(unittest.TestCase):
    host: adversarial.Cib1OuterAdversarialTests
    source_sha256: str

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        adversarial.Cib1OuterAdversarialTests.setUpClass()
        cls.host = adversarial.Cib1OuterAdversarialTests(
            "test_baseline_accepts_without_hardware"
        )
        cls.source_sha256 = hashlib.sha256(
            (KERNEL / "170hx_xray_cib1.c").read_bytes()
        ).hexdigest()

    @classmethod
    def tearDownClass(cls):
        adversarial.Cib1OuterAdversarialTests.tearDownClass()
        super().tearDownClass()

    def _differential(self, label, base, cases):
        harness = adversarial.Cib1OuterAdversarialTests
        harness.original = binary.encode_binary_intent(_canonical_bytes(base))
        counts: Counter[tuple[bool, bool]] = Counter()
        mismatches = []
        for case_name, value in cases:
            artifact = harness._forge(value)
            c_accepts = harness._check_c(self.host, artifact)
            try:
                binary.decode_binary_intent(artifact)
                python_accepts = True
            except binary.BinaryColdIntentError:
                python_accepts = False
            if python_accepts:
                # Positive paired edits must also survive the actual producer,
                # proving that the retained fixed core is coherent.
                self.assertEqual(
                    artifact, binary.encode_binary_intent(_canonical_bytes(value))
                )
            counts[(c_accepts, python_accepts)] += 1
            if c_accepts != python_accepts:
                mismatches.append(case_name)
        self.assertFalse(mismatches, f"{label}: C/Python mismatch: {mismatches[:15]}")
        self.assertEqual(
            hashlib.sha256((KERNEL / "170hx_xray_cib1.c").read_bytes()).hexdigest(),
            self.source_sha256,
            "C source changed during this differential run",
        )
        return counts

    def test_all_five_kinds_plane_metadata_power_set(self):
        totals: Counter[tuple[bool, bool]] = Counter()
        for name, factory in (
            ("ff-append", None),
            ("fpf-columns", fpf_plan),
            ("iff-prefix", iff_prefix_plan),
            ("iff-retarget", iff_retarget_plan),
            ("iff-empty-initialize", iff_empty_plan),
        ):
            base = intent_fixture(factory() if factory else None)
            counts = self._differential(name, base, _plane_metadata_cases(base))
            self.assertEqual(sum(counts.values()), 15)
            totals.update(counts)
        self.assertEqual(totals, Counter({(False, False): 75}))
        print(
            f"CIB1 five-kind plane metadata: {dict(totals)}, C SHA-256 {self.source_sha256}"
        )

    def test_all_five_kinds_outer_relational_pairs(self):
        totals: Counter[tuple[bool, bool]] = Counter()
        for name, factory in (
            ("ff-append", None),
            ("fpf-columns", fpf_plan),
            ("iff-prefix", iff_prefix_plan),
            ("iff-retarget", iff_retarget_plan),
            ("iff-empty-initialize", iff_empty_plan),
        ):
            base = intent_fixture(factory() if factory else None)
            counts = self._differential(name, base, _relational_cases(base))
            self.assertEqual(sum(counts.values()), 20)
            totals.update(counts)
        self.assertEqual(totals, Counter({(False, False): 65, (True, True): 35}))
        print(
            f"CIB1 five-kind outer relational: {dict(totals)}, C SHA-256 {self.source_sha256}"
        )


if __name__ == "__main__":
    unittest.main()
