# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portable CLI coverage for CiMP JSON and historical FF-TABLE projection."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "170HX-XRAY.py"
FIXTURES = ROOT / "tests/fixtures/cimp_ea2878d"


def _call(*args):
    return subprocess.run(
        [
            sys.executable,
            str(CLI),
            "inspect-public-format",
            *(str(item) for item in args),
        ],
        check=False,
        capture_output=True,
        text=True,
    )


def _table_bytes():
    return (
        b"CARD SERIAL (ECID): TEST\n"
        b"## FF-TABLE-BEGIN serial=TEST recipe=all  "
        b"(data rows: col1=FUSEADDR row, col2=FUSEWDATA record)\n"
        b"Final Calculated FF Table\n"
        b"row   record       chain   offset  data    supersedes fields\n"
        b"--------------------------------------------------------------------------------------------\n"
        b"0x16B 0x00000681  1       0x01A   0x0000  row 0x147  tpc_gpc3_reconfig\n"
        b"0x16C 0x00001382  2       0x04E   0x0000  (new)       sm_speed\n"
        b"\n2 record(s), rows 0x16B-0x16C  (0 carry preserved live data)\n"
        b"## FF-TABLE-END\n"
        b"reg w 0x820000 0x2\n"
    )


class ExtraPublicFormatCLITests(unittest.TestCase):
    def test_native_cimp_snapshot_plan_and_exact_reemit(self):
        raw_plan = (FIXTURES / "synth-plan.json").read_bytes()
        raw_snap = (FIXTURES / "synth-snap.json").read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            plan = folder / "plan.json"
            snap = folder / "snap.json"
            reemit = folder / "same-plan.json"
            plan.write_bytes(raw_plan)
            snap.write_bytes(raw_snap)
            dumped = _call(
                snap, "--kind", "dump", "--variant", "cimp-vfi-snap-json-ea2878d"
            )
            self.assertEqual(dumped.returncode, 0, dumped.stderr)
            dump_info = json.loads(dumped.stdout)["inspection"]
            self.assertTrue(dump_info["complete_main"])
            self.assertEqual(dump_info["known_rows"], 512)
            self.assertEqual(dump_info["roundtrip_levels"], ["B0", "B1", "B2"])

            inspected = _call(
                plan,
                "--kind",
                "plan",
                "--variant",
                "cimp-fuseplan-json-ea2878d",
                "--baseline",
                snap,
                "--baseline-variant",
                "cimp-vfi-snap-json-ea2878d",
                "--reemit",
                reemit,
            )
            self.assertEqual(inspected.returncode, 0, inspected.stderr)
            info = json.loads(inspected.stdout)
            self.assertEqual(info["inspection"]["record_count"], 15)
            self.assertEqual(info["inspection"]["roundtrip_levels"], ["B0", "B1", "B3"])
            self.assertTrue(
                info["authority_boundary"]["compatibility_is_not_correctness"]
            )
            self.assertFalse(info["inspection"]["authorization"]["execution_eligible"])
            self.assertFalse(
                info["inspection"]["validation"]["native_producer_policy_verified"]
            )
            self.assertEqual(reemit.read_bytes(), raw_plan)

            native_snap = json.loads(raw_snap)
            post_rows = list(native_snap["rows"])
            for record in json.loads(raw_plan)["burn"]:
                post_rows[record["row"]] = record["record"]
            # This constructed post exercises the B4 comparison gate.  It is
            # not a separate physical capture or proof of feature behavior.
            post = folder / "constructed-post.json"
            post.write_text(
                json.dumps(
                    {
                        "sku": "8gb",
                        "ff_rows": {
                            str(row): word for row, word in enumerate(post_rows)
                        },
                        "option_words": {},
                    }
                )
            )
            with_post = _call(
                plan,
                "--kind",
                "plan",
                "--variant",
                "cimp-fuseplan-json-ea2878d",
                "--baseline",
                snap,
                "--baseline-variant",
                "cimp-vfi-snap-json-ea2878d",
                "--expected-post",
                post,
                "--expected-post-variant",
                "ffcalc-snapshot-vcurrent",
            )
            self.assertEqual(with_post.returncode, 0, with_post.stderr)
            post_info = json.loads(with_post.stdout)["inspection"]
            self.assertIn("B4", post_info["roundtrip_levels"])
            self.assertFalse(post_info["authorization"]["execution_eligible"])
            changed_post = folder / "changed-post.json"
            changed = json.loads(post.read_text())
            changed["ff_rows"]["300"] = "0x00000001"
            changed_post.write_text(json.dumps(changed))
            mismatch = _call(
                plan,
                "--kind",
                "plan",
                "--variant",
                "cimp-fuseplan-json-ea2878d",
                "--baseline",
                snap,
                "--baseline-variant",
                "cimp-vfi-snap-json-ea2878d",
                "--expected-post",
                changed_post,
                "--expected-post-variant",
                "ffcalc-snapshot-vcurrent",
            )
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("differs from expected post", mismatch.stderr)

            unstable = json.loads(raw_snap)
            unstable["rows_match"] = False
            snap.write_text(json.dumps(unstable))
            refused = _call(
                plan,
                "--kind",
                "plan",
                "--variant",
                "cimp-fuseplan-json-ea2878d",
                "--baseline",
                snap,
                "--baseline-variant",
                "cimp-vfi-snap-json-ea2878d",
            )
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("unmatched MAIN passes", refused.stderr)

            missing = json.loads(raw_snap)
            missing["rows"].pop()
            snap.write_text(json.dumps(missing))
            incomplete = _call(
                plan,
                "--kind",
                "plan",
                "--variant",
                "cimp-fuseplan-json-ea2878d",
                "--baseline",
                snap,
                "--baseline-variant",
                "cimp-vfi-snap-json-ea2878d",
            )
            self.assertNotEqual(incomplete.returncode, 0)
            self.assertIn("exactly 512 MAIN", incomplete.stderr)

            snap.write_bytes(raw_snap)
            wrong_schema = _call(
                plan,
                "--kind",
                "plan",
                "--variant",
                "cimp-fuseplan-json-ea2878d",
                "--baseline",
                snap,
                "--baseline-variant",
                "ffcalc-snapshot-vcurrent",
            )
            self.assertNotEqual(wrong_schema.returncode, 0)
            self.assertIn("complete exact 512-row MAIN", wrong_schema.stderr)

    def test_historical_ff_table_is_projection_and_never_uses_baseline(self):
        source = b"\xef\xbb\xbf" + _table_bytes().replace(b"\n", b"\r\n")
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            table = folder / "table.txt"
            copied = folder / "same-table.txt"
            table.write_bytes(source)
            inspected = _call(
                table,
                "--kind",
                "table",
                "--variant",
                "historical-ff-table-text-v1",
                "--reemit",
                copied,
            )
            self.assertEqual(inspected.returncode, 0, inspected.stderr)
            info = json.loads(inspected.stdout)["inspection"]
            self.assertEqual(info["roundtrip_levels"], ["B0", "P"])
            self.assertEqual(info["known_physical_rows"], 0)
            self.assertEqual(info["unknown_physical_row_count"], 512)
            self.assertEqual(info["claimed_record_count"], 2)
            self.assertEqual(info["untrusted_command_lines"], ["reg w 0x820000 0x2"])
            self.assertFalse(info["authorization"]["execution_eligible"])
            self.assertEqual(copied.read_bytes(), source)

            refused = _call(
                table,
                "--kind",
                "table",
                "--variant",
                "historical-ff-table-text-v1",
                "--baseline",
                table,
                "--baseline-variant",
                "cimp-vfi-snap-json-ea2878d",
            )
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("cannot be bound", refused.stderr)


if __name__ == "__main__":
    unittest.main()
