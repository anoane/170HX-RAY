# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned native three-producer global NVLink FF intersection.

This verifies serialized plan compatibility on a synthetic complete image.
It does not establish a per-link map, hardware effect, or burn eligibility.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import xray_console_compat as console
import xray_format_ir as ir
from tests.native_producer_marker import native_producer_test
from tests.test_native_ffcalc_console_bundle import (
    CONSOLE_PIN,
    CONSOLE_SOURCE,
    FFCALC_PIN,
    FFCALC_SOURCE,
    _ffcalc_dump,
    _native_console_generator_script,
    _pinned_tree,
    _post_eco_images,
    _record,
)

ROOT = Path(__file__).resolve().parents[1]
FFTOOLS_SOURCE = ROOT.parent / "research-sources" / "kprinssu-ga100-ff-tools"
FFTOOLS_PIN = "594e83ddd336469aea303d466d0c1d2a1edb2d05"


def _native_fftools_dump(rows: list[int]) -> dict:
    return {
        "rows": [
            {
                "row": row,
                "raw": f"0x{value:08X}",
                "record": (
                    {
                        "chain": value & 31,
                        "iff": (value >> 5) & 1,
                        "block": (value >> 6) & 1023,
                        "data": value >> 16,
                    }
                    if value
                    else None
                ),
            }
            for row, value in enumerate(rows)
        ],
        "blank_rows": [row for row, value in enumerate(rows) if not value],
        "read_errors": [],
    }


class NativeThreeWayNvlinkTests(unittest.TestCase):
    @native_producer_test
    def test_pinned_generators_replay_identical_global_nvlink_plan(self):
        if sys.version_info < (3, 10):
            self.skipTest(
                "pinned console generator requires int.bit_count (Python 3.10+)"
            )
        base, _ = _post_eco_images()
        # Native ga100-ff-tools requires every row in its fixed FF prefix to
        # be occupied. Repeated zero-payload C2/B0 records are format filler;
        # they make no claim about physically useful pool allocation.
        base[222:237] = [_record(2, 0, 0)] * 15
        post = list(base)
        post[241] = _record(1, 23, 0x0028)
        expected_record = (241, 1, 23, 0x002F, 0x0028)

        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, temporary_path / "ffcalc-src"
            )
            console_source = _pinned_tree(
                self, CONSOLE_SOURCE, CONSOLE_PIN, temporary_path / "console-src"
            )
            fftools_source = _pinned_tree(
                self, FFTOOLS_SOURCE, FFTOOLS_PIN, temporary_path / "fftools-src"
            )
            ffcalc_dump = _ffcalc_dump(base)
            fftools_dump = _native_fftools_dump(base)
            ffcalc_dump_path = temporary_path / "ffcalc-dump.json"
            fftools_dump_path = temporary_path / "fftools-dump.json"
            defects_path = temporary_path / "defects.json"
            rows_path = temporary_path / "rows.json"
            output_path = temporary_path / "plans"
            output_path.mkdir()
            ffcalc_dump_path.write_text(json.dumps(ffcalc_dump), encoding="utf-8")
            fftools_dump_path.write_text(json.dumps(fftools_dump), encoding="utf-8")
            rows_path.write_text(json.dumps(base), encoding="utf-8")

            ffcalc_script = textwrap.dedent(
                """\
                import json, sys
                from ffcalc.dump import load_dump
                from ffcalc.generate import plan
                from ffcalc.simulate import simulate
                card = load_dump(sys.argv[1])
                native = plan(card, only=['nvlink_disable'],
                              overrides={'nvlink_disable': 0})
                sim = simulate(card, native)
                print(json.dumps({'plan': native, 'errors': sim['errors'],
                                  'pending': sim['pending']}))
                """
            )
            ffcalc_run = subprocess.run(
                [sys.executable, "-B", "-c", ffcalc_script, str(ffcalc_dump_path)],
                cwd=ffcalc_source,
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(ffcalc_run.returncode, 0, ffcalc_run.stderr)
            native_ffcalc = json.loads(ffcalc_run.stdout)

            console_run = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    _native_console_generator_script(),
                    str(rows_path),
                    json.dumps(["nvlink"]),
                ],
                cwd=console_source / "host",
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(console_run.returncode, 0, console_run.stderr)
            native_console = json.loads(console_run.stdout)

            fftools_script = textwrap.dedent(
                """\
                import json, sys, types
                from planner.ffcard import derive, SM_HBM, NVLINK
                names = {field[4] for field in SM_HBM + NVLINK}
                registers = [{'name': name, 'value': '0x0'}
                             for name in sorted(names)]
                with open(sys.argv[2], 'w', encoding='utf-8') as output:
                    json.dump({'registers': registers}, output)
                args = types.SimpleNamespace(
                    dump=sys.argv[1], defects=sys.argv[2], card='test',
                    plans=['nvlink'], skip_rows=0, out_dir=sys.argv[3],
                    force=False)
                raise SystemExit(derive(args))
                """
            )
            fftools_run = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    fftools_script,
                    str(fftools_dump_path),
                    str(defects_path),
                    str(output_path),
                ],
                cwd=fftools_source,
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(fftools_run.returncode, 0, fftools_run.stderr)
            native_fftools = json.loads(
                (output_path / "test_plan_nvlink.json").read_text(encoding="utf-8")
            )

        retained = json.loads(
            (ROOT / "tests/fixtures/native_global_nvlink_three_way.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            retained["source_commits"],
            {
                "ffcalc": FFCALC_PIN,
                "console": CONSOLE_PIN,
                "ga100_ff_tools": FFTOOLS_PIN,
            },
        )
        self.assertEqual(retained["baseline_main"], base)
        self.assertEqual(retained["expected_post_main"], post)
        self.assertEqual(retained["ffcalc_dump"], ffcalc_dump)
        self.assertEqual(retained["fftools_dump"], fftools_dump)
        normalized_ffcalc = copy.deepcopy(native_ffcalc)
        self.assertEqual(normalized_ffcalc["plan"]["source"], str(ffcalc_dump_path))
        normalized_ffcalc["plan"]["source"] = "synthetic-ffcalc-dump-path"
        self.assertEqual(retained["native_ffcalc"], normalized_ffcalc)
        self.assertEqual(retained["native_console"], native_console)
        self.assertEqual(retained["native_fftools"], native_fftools)

        self.assertEqual(native_ffcalc["errors"], [])
        self.assertEqual(
            set(native_ffcalc["pending"]),
            {
                "disable_gen3_speed_bit1",
                "pcie_magic_gen4_dis",
                "pcie_boot_gen23_dis",
                "pcie_boot_gen3_dis",
            },
        )
        self.assertEqual(native_ffcalc["plan"]["incomplete"], [])
        self.assertEqual(native_ffcalc["plan"]["column"], [])
        self.assertEqual(native_console["plan"]["iff_records"], [])
        self.assertEqual(native_console["plan"]["column_records"], [])
        self.assertEqual(native_fftools["expect_fields"], {"OPT_NVLINK_DISABLE": "0x0"})
        self.assertEqual(
            [
                (
                    record["row"],
                    record["chain"],
                    record["block"],
                    int(record["old"], 16),
                    int(record["new"], 16),
                )
                for record in native_ffcalc["plan"]["burn"]
            ],
            [expected_record],
        )
        self.assertEqual(
            [
                (
                    record["row"],
                    record["chain"],
                    record["block"],
                    record["before"],
                    record["after"],
                )
                for record in native_console["plan"]["records"]
            ],
            [expected_record],
        )
        self.assertEqual(
            [
                (
                    record["row"],
                    record["chain"],
                    record["block"],
                    int(record["old_data"], 16),
                    int(record["new_data"], 16),
                )
                for record in native_fftools["records"]
            ],
            [expected_record],
        )

        ffcalc = ir.parse_ffcalc_plan(
            native_ffcalc["plan"], ir.parse_ffcalc_snapshot(ffcalc_dump), post
        )
        snapshot = console.parse_console_snapshot(native_console["snapshot"])
        console_plan = console.parse_console_plan(
            native_console["plan"], snapshot, post
        )
        fftools_base = ir.parse_cmpglitch_dump(fftools_dump, "ga100-ff-tools")
        fftools = ir.parse_ga100_ff_tools_plan(
            native_fftools, fftools_base, dict(enumerate(post))
        )
        self.assertIn("B3", fftools_base.roundtrip_levels)
        for parsed in (ffcalc, console_plan, fftools):
            self.assertIn("B4", parsed.roundtrip_levels)
            self.assertEqual([parsed.post_rows[row] for row in range(512)], post)
            self.assertTrue(parsed.validation["complete_expected_post_match"])
        self.assertEqual(ir.replay_ff(dict(enumerate(base)))[(1, 23)], 0x002F)
        self.assertEqual(ir.replay_ff(dict(enumerate(post)))[(1, 23)], 0x0028)
        self.assertEqual(
            (ir.replay_ff(dict(enumerate(post)))[(1, 23)] >> 4) & 0xFF,
            2,
        )
        self.assertEqual(snapshot.rir_rows, tuple([0] * 8))
        self.assertNotIn("B2", ffcalc.roundtrip_levels)
        self.assertNotIn("B2", fftools.roundtrip_levels)
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(console_plan.validation["execution_eligible"])
        self.assertFalse(fftools.authorization["execution_eligible"])
        self.assertFalse(fftools.validation["native_derivation_targets_verified"])
        self.assertTrue(fftools.validation["native_declared_fields_replay_verified"])
        self.assertTrue(fftools.validation["native_unchanged_fields_replay_verified"])
        self.assertTrue(fftools.validation["native_declared_encoding_verified"])
        self.assertTrue(
            any(
                "feature/target semantics" in loss
                for loss in console_plan.projection_losses
            )
        )
        self.assertTrue(
            any("feature effects" in loss for loss in fftools.projection_losses)
        )


if __name__ == "__main__":
    unittest.main()
