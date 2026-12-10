#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One pinned, source-native SM FF intersection on a complete synthetic image.

This compares plan bytes and declared topology only. It never accesses a GPU.
"""

from __future__ import annotations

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


def _sm_fixture() -> tuple[list[int], list[int], dict]:
    """One FF-disabled TPC, with no synthetic hard defect or RECONFIG record."""
    base, _ = _post_eco_images()
    base[222] = _record(1, 11, 0x0800)  # GPC0/TPC0 bit 0 at chain-1 bit 187.
    post = list(base)
    post[241] = _record(1, 11, 0)
    dump = _ffcalc_dump(base)
    dump["option_words"] = {
        "tpc_gpc0_disable": 1,
        "tpc_gpc0_defective": 0,
        "gpc_disable": 0,
        "gpc_defective": 0,
        "pes_disable": 0,
        "pes_defective": 0,
    }
    return base, post, dump


class NativeSmIntersectionTests(unittest.TestCase):
    @native_producer_test
    def test_pinned_native_plans_share_one_tpc_ff_change(self):
        if sys.version_info < (3, 10):
            self.skipTest(
                "pinned console generator requires int.bit_count (Python 3.10+)"
            )
        base, post, dump = _sm_fixture()
        with tempfile.TemporaryDirectory() as temporary:
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, Path(temporary) / "ffcalc-src"
            )
            console_source = _pinned_tree(
                self,
                CONSOLE_SOURCE,
                CONSOLE_PIN,
                Path(temporary) / "console-src",
            )
            dump_path = Path(temporary) / "ffcalc-dump.json"
            rows_path = Path(temporary) / "rows.json"
            dump_path.write_text(json.dumps(dump), encoding="utf-8")
            rows_path.write_text(json.dumps(base), encoding="utf-8")
            ffcalc_script = textwrap.dedent(
                """\
                import json, sys
                from ffcalc.dump import load_dump
                from ffcalc.generate import plan
                from ffcalc.simulate import simulate
                card = load_dump(sys.argv[1])
                result = plan(card, only=('tpc_gpc0_disable',),
                              overrides={'tpc_gpc0_disable': 0})
                simulated = simulate(card, result)
                print(json.dumps({'plan': result, 'errors': simulated['errors'],
                                  'pending': simulated['pending']}))
                """
            )
            ffcalc_run = subprocess.run(
                [sys.executable, "-B", "-c", ffcalc_script, str(dump_path)],
                cwd=ffcalc_source,
                check=False,
                capture_output=True,
                text=True,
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
                    json.dumps(["sms"]),
                ],
                cwd=console_source / "host",
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(console_run.returncode, 0, console_run.stderr)
            native_console = json.loads(console_run.stdout)

        expected = [(241, 1, 11, 0x0800, 0)]
        self.assertEqual(native_ffcalc["errors"], [])
        self.assertEqual(native_ffcalc["plan"]["incomplete"], [])
        self.assertEqual(
            [
                (r["row"], r["chain"], r["block"], int(r["old"], 16), int(r["new"], 16))
                for r in native_ffcalc["plan"]["burn"]
            ],
            expected,
        )
        self.assertEqual(
            [
                (r["row"], r["chain"], r["block"], r["before"], r["after"])
                for r in native_console["plan"]["records"]
            ],
            expected,
        )
        self.assertEqual(native_console["plan"]["features"], ["sms"])
        self.assertEqual(native_console["plan"]["iff_records"], [])
        self.assertEqual(native_console["plan"]["column_records"], [])
        self.assertEqual(native_ffcalc["plan"]["analysis"]["sm_count"], 128)
        self.assertFalse(native_ffcalc["plan"]["analysis"]["reconfig"]["read"])
        self.assertIsNone(native_ffcalc["plan"]["analysis"]["reconfig"]["sm_now"])

        ffcalc = ir.parse_ffcalc_plan(
            native_ffcalc["plan"],
            ir.parse_ffcalc_snapshot(dump),
            post,
        )
        snapshot = console.parse_console_snapshot(native_console["snapshot"])
        other = console.parse_console_plan(native_console["plan"], snapshot, post)
        self.assertIn("B4", ffcalc.roundtrip_levels)
        self.assertIn("B4", other.roundtrip_levels)
        self.assertEqual([ffcalc.post_rows[row] for row in range(512)], post)
        self.assertEqual(list(other.post_rows), post)
        self.assertEqual(
            ffcalc.validation["declared_target_values"]["tpc_gpc0_disable"]["status"],
            "MATCH",
        )
        self.assertEqual(ffcalc.validation["contradicted_declared_targets"], ())
        self.assertEqual(
            set(ffcalc.validation["pending_declared_targets"]),
            {
                "disable_gen3_speed_bit1",
                "pcie_magic_gen4_dis",
                "pcie_boot_gen23_dis",
                "pcie_boot_gen3_dis",
            },
        )
        self.assertFalse(ffcalc.validation["declared_target_values_verified"])
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(other.validation["execution_eligible"])


if __name__ == "__main__":
    unittest.main()
