# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whole-image InfoROM regression checks using synthetic flat IFR images."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from xray_inforom_compare import compare_flat_ifr, read_flat_ifr


def _ifr(rrl_payload=b"\x00" * 8, gap_marker=0):
    raw = bytearray(160)
    raw[:8] = b"ROM\x01\x02\x70\x00\x00"
    raw[14:19] = b"RRL\x70\x00"
    raw[112:120] = b"RRL\x01\x00\x10\x00\x00"
    raw[120:128] = rrl_payload
    raw[150] = gap_marker
    return bytes(raw)


class InfoRomCompareTests(unittest.TestCase):
    def test_raw_gap_change_is_visible_when_object_hashes_are_unchanged(self):
        comparison = compare_flat_ifr(_ifr(), _ifr(gap_marker=7))
        self.assertFalse(comparison["raw_equal"])
        self.assertEqual(comparison["changed_byte_positions"], 1)
        self.assertEqual(comparison["changed_ranges_half_open"], [[150, 151]])
        self.assertEqual(comparison["outside_both_object_maps_changed_positions"], 1)
        self.assertTrue(
            all(item["same_object_bytes"] for item in comparison["objects"])
        )
        self.assertFalse(comparison["write_authorized"])

    def test_rrl_payload_removed_is_observed_but_not_interpreted(self):
        comparison = compare_flat_ifr(_ifr(b"\x01" + b"\x00" * 7), _ifr())
        self.assertTrue(comparison["rrl_payload_nonzero_to_zero"])
        self.assertEqual(comparison["outside_both_object_maps_changed_positions"], 0)
        rrl = next(item for item in comparison["objects"] if item["tag"] == "RRL")
        self.assertEqual(rrl["before_nonzero_payload_bytes"], 1)
        self.assertEqual(rrl["after_nonzero_payload_bytes"], 0)
        self.assertIn("not classified", comparison["interpretation_limit"])

    def test_cli_writes_new_private_report_and_never_replaces_input(self):
        script = Path(__file__).resolve().parents[1] / "170HX-XRAY.py"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before = root / "before.ifr"
            after = root / "after.ifr"
            report = root / "comparison.json"
            before.write_bytes(_ifr(gap_marker=1))
            after.write_bytes(_ifr(gap_marker=2))
            command = [
                sys.executable,
                str(script),
                "inforom-compare",
                "--before",
                str(before),
                "--after",
                str(after),
                "--output",
                str(report),
            ]
            environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            completed = subprocess.run(
                command, check=False, env=environment, capture_output=True
            )
            self.assertEqual(completed.returncode, 0, completed.stderr.decode())
            self.assertEqual(
                json.loads(report.read_text())["changed_byte_positions"], 1
            )
            self.assertEqual(report.stat().st_mode & 0o777, 0o600)
            self.assertEqual(before.read_bytes(), _ifr(gap_marker=1))
            command[-1] = str(before)
            blocked = subprocess.run(
                command, check=False, env=environment, capture_output=True
            )
            self.assertNotEqual(blocked.returncode, 0)
            self.assertEqual(before.read_bytes(), _ifr(gap_marker=1))

    def test_symlink_and_fifo_inputs_are_refused_before_reading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            regular = root / "regular.ifr"
            regular.write_bytes(_ifr())
            symlink = root / "linked.ifr"
            symlink.symlink_to(regular)
            with self.assertRaisesRegex(ValueError, "symlink"):
                read_flat_ifr(symlink)
            fifo = root / "fifo.ifr"
            os.mkfifo(fifo)
            with self.assertRaisesRegex(ValueError, "regular file"):
                read_flat_ifr(fifo)


if __name__ == "__main__":
    unittest.main()
