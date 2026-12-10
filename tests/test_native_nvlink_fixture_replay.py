# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Replay retained synthetic native NVLink outputs in a fresh public clone.

This verifies the importers without the external producer checkouts. The
separate pinned-generator test establishes where these fixture bytes came
from when those exact source archives are available.
"""

from __future__ import annotations

import hashlib
import json
import struct
import unittest
from pathlib import Path

import xray_console_compat as console
import xray_format_ir as ir


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/native_global_nvlink_three_way.json"
FIXTURE_SHA256 = "5707c0929d87cda4fa91b37f4793d47d8136e24dacac8df65f6f4dbe6c349523"
SOURCE_COMMITS = {
    "ffcalc": "30f46ff663fe6d631a70b42d0399926aab06b943",
    "console": "5575e2d93bf345bb3051f6797f1a42cdd97b3e6c",
    "ga100_ff_tools": "594e83ddd336469aea303d466d0c1d2a1edb2d05",
}
BASE_SHA256 = "a6990f92e24f04216584e334ab2bab3590a641b7617b13a67092f09fdc907ea2"
POST_SHA256 = "5ae662110ea709ca1c37500463dda03ed0f60e0f9dd00b8cc325daf8edf3c730"


def _image_digest(rows: list[int]) -> str:
    return hashlib.sha256(struct.pack("<512I", *rows)).hexdigest()


class NativeGlobalNvlinkFixtureTests(unittest.TestCase):
    def test_three_producer_outputs_replay_identically_without_sources(self):
        raw = FIXTURE.read_bytes()
        self.assertLessEqual(len(raw), 128 * 1024)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), FIXTURE_SHA256)
        fixture = json.loads(raw)
        self.assertEqual(
            set(fixture),
            {
                "schema",
                "source_commits",
                "baseline_main",
                "expected_post_main",
                "ffcalc_dump",
                "fftools_dump",
                "native_ffcalc",
                "native_console",
                "native_fftools",
            },
        )
        self.assertEqual(
            fixture["schema"], "170hx-xray-native-global-nvlink-fixture-v1"
        )
        self.assertEqual(fixture["source_commits"], SOURCE_COMMITS)
        self.assertEqual(
            fixture["native_ffcalc"]["plan"]["source"],
            "synthetic-ffcalc-dump-path",
        )
        base = fixture["baseline_main"]
        post = fixture["expected_post_main"]
        self.assertEqual(len(base), 512)
        self.assertEqual(len(post), 512)
        self.assertEqual(_image_digest(base), BASE_SHA256)
        self.assertEqual(_image_digest(post), POST_SHA256)
        self.assertEqual(
            [
                (row, base[row], post[row])
                for row in range(512)
                if base[row] != post[row]
            ],
            [(241, 0, 0x002805C1)],
        )

        ffcalc = ir.parse_ffcalc_plan(
            fixture["native_ffcalc"]["plan"],
            ir.parse_ffcalc_snapshot(fixture["ffcalc_dump"]),
            post,
        )
        snapshot = console.parse_console_snapshot(fixture["native_console"]["snapshot"])
        console_plan = console.parse_console_plan(
            fixture["native_console"]["plan"], snapshot, post
        )
        fftools_base = ir.parse_cmpglitch_dump(
            fixture["fftools_dump"], "ga100-ff-tools"
        )
        fftools = ir.parse_ga100_ff_tools_plan(
            fixture["native_fftools"], fftools_base, dict(enumerate(post))
        )
        for parsed in (ffcalc, console_plan, fftools):
            self.assertIn("B4", parsed.roundtrip_levels)
            self.assertEqual([parsed.post_rows[row] for row in range(512)], post)
            self.assertTrue(parsed.validation["complete_expected_post_match"])
        self.assertEqual(ir.replay_ff(dict(enumerate(base)))[(1, 23)], 0x002F)
        self.assertEqual(ir.replay_ff(dict(enumerate(post)))[(1, 23)], 0x0028)
        self.assertEqual(snapshot.rir_rows, tuple([0] * 8))
        self.assertNotIn("B2", ffcalc.roundtrip_levels)
        self.assertNotIn("B2", fftools.roundtrip_levels)
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(console_plan.validation["execution_eligible"])
        self.assertFalse(fftools.authorization["execution_eligible"])
        self.assertFalse(fftools.validation["native_derivation_targets_verified"])


if __name__ == "__main__":
    unittest.main()
