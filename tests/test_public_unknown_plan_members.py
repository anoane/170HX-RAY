# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Future producer operations must not inherit a physical B4 grade."""

import copy
import json
import unittest
from pathlib import Path
from typing import Any, ClassVar

from xray_format_ir import (
    DumpIR,
    parse_cmpglitch_plan,
    parse_ffcalc_plan,
    parse_ga100_ff_tools_plan,
)

FIXTURE = Path(__file__).with_name("fixtures") / "native_global_nvlink_three_way.json"


class UnknownPlanMembersTests(unittest.TestCase):
    baseline: ClassVar[DumpIR]
    post: ClassVar[dict[int, int]]
    ffcalc_plan: ClassVar[dict[str, Any]]
    fftools_plan: ClassVar[dict[str, Any]]

    @classmethod
    def setUpClass(cls):
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.baseline = DumpIR(
            "synthetic",
            "synthetic",
            dict(enumerate(fixture["baseline_main"])),
            (),
            {},
            ("B1", "B2"),
        )
        cls.post = dict(enumerate(fixture["expected_post_main"]))
        cls.ffcalc_plan = fixture["native_ffcalc"]["plan"]
        cls.fftools_plan = fixture["native_fftools"]

    def test_ffcalc_unknown_top_and_record_members_withhold_b4(self):
        for location in ("top", "record", "analysis", "analysis.hard"):
            plan = copy.deepcopy(self.ffcalc_plan)
            if location == "top":
                plan["future_plane_writes"] = [{"row": 5, "bit": 3}]
            elif location == "record":
                plan["burn"][0]["future_operation"] = "extra"
            elif location == "analysis":
                plan["analysis"]["future_plane_writes"] = [{"row": 5, "bit": 3}]
            else:
                plan["analysis"]["hard"]["future_plane_writes"] = [{"row": 5, "bit": 3}]
            with self.subTest(location=location):
                result = parse_ffcalc_plan(plan, self.baseline, self.post)
                self.assertNotIn("B4", result.roundtrip_levels)
                self.assertNotIn("B3", result.roundtrip_levels)
                self.assertTrue(result.validation["unsupported_operation_grammar"])
                self.assertTrue(result.validation["unrecognized_plan_members"])
                self.assertEqual(result.to_source_document(), plan)
        self.assertIn(
            "B4",
            parse_ffcalc_plan(
                self.ffcalc_plan, self.baseline, self.post
            ).roundtrip_levels,
        )
        raw = json.dumps(plan, sort_keys=True).encode("utf-8")
        preserved = parse_ffcalc_plan(raw, self.baseline, self.post)
        self.assertIn("B0", preserved.roundtrip_levels)
        self.assertNotIn("B3", preserved.roundtrip_levels)
        self.assertEqual(preserved.to_source_bytes(), raw)

    def test_ga100_ff_tools_unknown_top_record_and_baseline_members_withhold_b4(self):
        for location in ("top", "record", "baseline", "card"):
            plan = copy.deepcopy(self.fftools_plan)
            if location == "top":
                plan["future_plane_writes"] = [{"row": 5, "bit": 3}]
            elif location == "record":
                plan["records"][0]["future_operation"] = "extra"
            elif location == "baseline":
                plan["baseline"]["future_identity"] = "extra"
            else:
                plan["card"] = {"future_plane_writes": [{"row": 5, "bit": 3}]}
            with self.subTest(location=location):
                result = parse_ga100_ff_tools_plan(plan, self.baseline, self.post)
                self.assertNotIn("B4", result.roundtrip_levels)
                self.assertNotIn("B3", result.roundtrip_levels)
                self.assertTrue(result.validation["unsupported_operation_grammar"])
                self.assertTrue(result.validation["unrecognized_plan_members"])
                self.assertEqual(result.to_source_document(), plan)
        self.assertIn(
            "B4",
            parse_ga100_ff_tools_plan(
                self.fftools_plan, self.baseline, self.post
            ).roundtrip_levels,
        )

    def test_cmpglitch_future_member_withholds_b4(self):
        rows = [0] * 512
        rows[222] = (7 << 6) | 1
        rows[223] = (7 << 6) | 1
        baseline = DumpIR(
            "synthetic",
            "synthetic",
            dict(enumerate(rows[:222] + [rows[222]] + [0] * 289)),
            (),
            {},
            ("B1", "B2"),
        )
        expected = dict(enumerate(rows))
        plan = {
            "mode": "noop",
            "records": [
                {
                    "row": 223,
                    "chain": 1,
                    "block": 7,
                    "new_data": "0x0000",
                    "encoded": "0x000001c1",
                    "noop": True,
                }
            ],
        }
        self.assertIn(
            "B4", parse_cmpglitch_plan(plan, baseline, expected).roundtrip_levels
        )
        plan["future_plane_writes"] = [{"row": 5, "bit": 3}]
        result = parse_cmpglitch_plan(plan, baseline, expected)
        self.assertNotIn("B4", result.roundtrip_levels)
        self.assertNotIn("B3", result.roundtrip_levels)
        self.assertTrue(result.validation["unrecognized_plan_members"])
        nested = copy.deepcopy(plan)
        nested.pop("future_plane_writes")
        nested["word_changes"] = [
            {
                "word": "synthetic",
                "chain": 1,
                "bits": [0, 1],
                "current": "0x0",
                "target": "0x0",
                "future_operation": "extra",
            }
        ]
        nested_result = parse_cmpglitch_plan(nested, baseline, expected)
        self.assertNotIn("B3", nested_result.roundtrip_levels)
        self.assertNotIn("B4", nested_result.roundtrip_levels)


if __name__ == "__main__":
    unittest.main()
