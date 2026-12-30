# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline regression tests for the pinned Pico command timing arithmetic."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any

import xray_pico_timing_review as timing

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "170hx_glitch_campaign.py"


class PicoTimingReviewTests(unittest.TestCase):
    def test_reported_single_pulse_is_commanded_before_reset_release(self):
        review = timing.review_pico_timing(
            pulses=1, t_dip_us=50, delay_us=117, pw_us=196,
            v_dip_mv=355,
        )
        self.assertEqual(review["schema"], timing.SCHEMA)
        self.assertEqual(review["vout_command_schedule"], [{
            "pulse_index": 1,
            "dip_vout_command_scheduled_us": -67,
            "restore_vout_command_scheduled_us": 129,
            "command_start_separation_us": 196,
        }])
        self.assertTrue(review["first_dip_command_precedes_scheduled_release"])
        self.assertEqual(review["nominal_vid"]["dip"]["vid_code"], 57)
        self.assertEqual(review["nominal_vid"]["dip"]["nominal_mv"], 356.25)
        self.assertIsNone(review["measured_rail_edges"])
        self.assertIsNone(review["measured_reset_release_us"])
        self.assertFalse(review["profile_complete"])
        self.assertIn("v_restore_mv", review["missing_profile_evidence"])
        self.assertIn("gap_us for the complete Pico command",
                      review["missing_profile_evidence"])
        self.assertTrue(any("t_restore_us" in item
                            for item in review["missing_profile_evidence"]))
        self.assertFalse(review["hardware_transport"])
        self.assertEqual(review["pulses_issued"], 0)
        self.assertFalse(review["eligible_to_burn"])

    def test_three_pulses_require_explicit_gap_and_preserve_schedule(self):
        review = timing.review_pico_timing(
            pulses=3, t_dip_us=-60, delay_us=117, pw_us=198,
            gap_us=150, v_dip_mv=355, v_restore_mv=750,
        )
        starts = review["vout_command_schedule"]
        self.assertEqual(
            [(p["dip_vout_command_scheduled_us"],
              p["restore_vout_command_scheduled_us"]) for p in starts],
            [(-177, 21), (171, 369), (519, 717)],
        )
        self.assertEqual(review["nominal_vid"]["restore"]["vid_code"], 120)
        self.assertNotIn("v_restore_mv", review["missing_profile_evidence"])
        self.assertFalse(review["profile_complete"])

    def test_source_bounds_and_missing_gap_are_refused(self):
        base: dict[str, Any] = {
            "pulses": 1, "t_dip_us": 50, "delay_us": 117, "pw_us": 196,
            "v_dip_mv": 355,
        }
        variants: list[tuple[dict[str, Any], str]] = [
            ({"pulses": 0}, "pulses"),
            ({"pulses": 6}, "pulses"),
            ({"pulses": True}, "pulses"),
            ({"t_dip_us": 1001}, "t_dip_us"),
            ({"delay_us": 401}, "delay_us"),
            ({"pw_us": 35}, "pw_us"),
            ({"v_dip_mv": 401}, "v_dip_mv"),
            ({"pulses": 2}, "gap_us is required"),
            ({"gap_us": 35}, "gap_us"),
            ({"v_restore_mv": 549}, "v_restore_mv"),
        ]
        for override, message in variants:
            with self.subTest(override=override), self.assertRaisesRegex(
                timing.PicoTimingReviewError, message
            ):
                timing.review_pico_timing(**(base | override))

    def test_cli_emits_only_offline_review(self):
        result = subprocess.run(
            [
                sys.executable, "-B", str(CLI), "pico-timing-review",
                "--pulses", "1", "--t-dip-us", "50", "--delay-us", "117",
                "--pw-us", "196", "--v-dip-mv", "355",
            ],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        review = json.loads(result.stdout)
        self.assertEqual(
            review["vout_command_schedule"][0]["dip_vout_command_scheduled_us"],
            -67,
        )
        self.assertFalse(review["hardware_transport"])
        self.assertFalse(review["eligible_to_burn"])

    def test_pure_module_has_no_hardware_transport_import(self):
        path = ROOT / "xray_pico_timing_review.py"
        parsed = ast.parse(path.read_text(encoding="utf-8"))
        imports: list[str | None] = []
        for node in ast.walk(parsed):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.append(node.module)
        self.assertEqual(imports, ["__future__", "typing"])


if __name__ == "__main__":
    unittest.main()
