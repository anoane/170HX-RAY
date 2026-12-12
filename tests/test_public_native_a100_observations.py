#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic public A100 capture checks; no third-party dump is bundled."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "170HX-XRAY.py"
BDF = "0000:01:00.0"


class PublicNativeA100ObservationTests(unittest.TestCase):
    def run_analyze(self, payload):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.json"
            output = Path(directory) / "analysis.json"
            source.write_text(json.dumps(payload), encoding="utf-8")
            process = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SCRIPT),
                    "analyze-rows",
                    str(source),
                    "--card",
                    BDF,
                    "--fuseless-start",
                    "222",
                    "--fuseless-end",
                    "501",
                    "--sparse-policy",
                    "reject",
                    "--row-view",
                    "locked_controller",
                    "--output",
                    str(output),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            document = (
                json.loads(output.read_text(encoding="utf-8"))
                if output.exists()
                else None
            )
            return process, document

    @staticmethod
    def synthetic_main(iff_record):
        rows = [0] * 512
        rows[500] = 0x082381FD
        rows[501] = 0x88888888
        return {
            "schema": 1,
            "gpus": [
                {
                    "bdf": BDF,
                    "named": {"IFF_RECORD": iff_record},
                    "fuse_rows": rows,
                }
            ],
        }

    def test_single_pass_native_main_matches_iff_but_remains_uncertified(self):
        process, document = self.run_analyze(self.synthetic_main((501 << 16) | 500))
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(document["input"]["detected_format"], "ga100-fusedump-v1")
        self.assertTrue(document["analysis"]["decode_complete"])
        comparison = document["public_native_iff_record_crosscheck"]
        self.assertEqual(comparison["state"], "match")
        self.assertFalse(comparison["planning_allowed"])
        self.assertFalse(comparison["capture_certified"])
        self.assertFalse(document["certified_controller_main_decode"])
        self.assertFalse(document["controller_main_capture_certification"]["available"])
        self.assertFalse(document["exact_under_declared_assumptions"])
        self.assertIn("single pass: row coherence is unverified", document["warnings"])

    def test_native_register_mismatch_is_visible_and_cannot_certify_capture(self):
        process, document = self.run_analyze(self.synthetic_main((501 << 16) | 499))
        self.assertEqual(process.returncode, 0, process.stderr)
        comparison = document["public_native_iff_record_crosscheck"]
        self.assertEqual(comparison["state"], "mismatch")
        self.assertFalse(comparison["start_agrees"])
        self.assertFalse(comparison["planning_allowed"])
        self.assertFalse(document["certified_controller_main_decode"])
        self.assertTrue(
            any("IFF_RECORD" in warning for warning in document["warnings"])
        )

    def test_shadow_only_public_capture_is_not_a_physical_main_input(self):
        payload = {
            "schema": "shadow-only",
            "gpus": [
                {
                    "bdf": BDF,
                    "named": {"IFF_RECORD": (501 << 16) | 500},
                    "fuse_ctrl": {"0x00820050": "0x01f501f4"},
                }
            ],
        }
        process, document = self.run_analyze(payload)
        self.assertEqual(process.returncode, 2)
        self.assertIsNone(document)
        self.assertIn("error:", process.stderr)


if __name__ == "__main__":
    unittest.main()
