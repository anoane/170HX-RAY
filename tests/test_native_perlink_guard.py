# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned console per-link read guard versus XRAY's review-only candidate.

This compares synthetic read-side semantics. No physical map, link effect,
plan correctness, or irreversible operation is established by this test.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from tests.native_producer_marker import native_producer_test
from tests.test_native_ffcalc_console_bundle import (
    CONSOLE_PIN,
    CONSOLE_SOURCE,
    _pinned_tree,
    _post_eco_images,
    _record,
)
from tests.test_public_models import load_xray


def _rows(include_block24: bool) -> list[int]:
    rows, _unused = _post_eco_images()
    rows[237] = _record(1, 23, 0xA02F)
    if include_block24:
        rows[242] = _record(1, 24, 0x0012)
    return rows


def _xray_candidate(rows: list[int]) -> dict:
    xray = load_xray()
    effective = [
        {
            "chain": 1,
            "block": 23,
            "row": 237,
            "data": "0xa02f",
        }
    ]
    if rows[242]:
        effective.append(
            {
                "chain": 1,
                "block": 24,
                "row": 242,
                "data": "0x0012",
            }
        )
    decoded = xray.decode_logical_field_catalog(
        {"effective_ff_records": effective}, rows
    )
    return next(
        item for item in decoded["entries"] if item["name"] == "OPT_PERLINK_DISABLE"
    )


def _native_script() -> str:
    return textwrap.dedent(
        """\
        import json, sys
        from ga100vfi.console import ga100_ff as native

        rows = json.load(open(sys.argv[1], encoding='utf-8'))
        blocks = native.decode(rows, 488)
        registers = {
            'iff': (507 << 16) | 488,
            'gen3': 0,
            'nvlink_cp': 0,
            'lane_disable': 0,
            'lane_defective': 0,
            'pcie_magic_d': native.get_field(blocks, native.FIELDS['gen4']) << 25,
        }
        for field in native.READ_FIELDS:
            if field.register:
                registers[field.name] = native.get_field(blocks, field)
            if field.defect_slices:
                registers[field.name + '_defective'] = (
                    native.physical_defect(rows, field)
                )
        for name in native.CP_REGISTERS:
            registers[name + '_cp'] = 0
        registers['layout_perlink'] = int(sys.argv[2], 0)
        guard = next(f for f in native.LAYOUT_GUARDS
                     if f.name == 'layout_perlink')
        snapshot = native.Snapshot(
            '0000:01:00.0', rows, registers, rir_rows=[0] * 8
        )
        snapshot.validate()
        print(json.dumps({
            'accepted': True,
            'guard': {
                'chain': guard.chain, 'start': guard.start,
                'width': guard.width, 'register': guard.register,
            },
            'decoded': native.get_field(snapshot.blocks, guard),
            'readout': registers['layout_perlink'],
            'block24_present': (1, 24) in snapshot.blocks,
        }, sort_keys=True))
        """
    )


class NativePerlinkGuardTests(unittest.TestCase):
    def test_xray_candidate_is_nested_and_missing_block_stays_unknown(self):
        complete = _xray_candidate(_rows(True))
        self.assertEqual(complete["status"], "unlocated")
        self.assertIsNone(complete["value"])
        self.assertFalse(complete["planning_allowed"])
        candidate = complete["source_candidate"]
        self.assertEqual(
            candidate["coordinate"],
            {
                "chain": 1,
                "start_bit": 380,
                "width": 12,
            },
        )
        self.assertEqual(candidate["decoded"]["value"], 0x12A)
        missing = _xray_candidate(_rows(False))
        self.assertEqual(missing["status"], "unlocated")
        self.assertIsNone(missing["value"])
        self.assertIsNone(missing["source_candidate"]["decoded"]["value"])
        self.assertFalse(missing["source_candidate"]["decoded"]["complete"])

    @native_producer_test
    def test_pinned_console_guard_accepts_synthetic_nonzero_and_missing_block(self):
        if sys.version_info < (3, 10):
            self.skipTest("pinned console source requires Python 3.10+ int.bit_count")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source = _pinned_tree(
                self, CONSOLE_SOURCE, CONSOLE_PIN, directory / "console-src"
            )
            for include_block24, expected in ((True, 0x12A), (False, 0xA)):
                rows = _rows(include_block24)
                path = directory / (
                    "complete.json" if include_block24 else "missing.json"
                )
                path.write_text(json.dumps(rows), encoding="utf-8")
                run = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-c",
                        _native_script(),
                        str(path),
                        hex(expected),
                    ],
                    cwd=source / "host",
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(run.returncode, 0, run.stderr)
                native = json.loads(run.stdout)
                self.assertTrue(native["accepted"])
                self.assertEqual(
                    native["guard"],
                    {
                        "chain": 1,
                        "start": 380,
                        "width": 12,
                        "register": 0x8207F0,
                    },
                )
                self.assertEqual(native["decoded"], expected)
                self.assertEqual(native["readout"], expected)
                self.assertEqual(native["block24_present"], include_block24)
                candidate = _xray_candidate(rows)
                self.assertIsNone(candidate["value"])
                self.assertEqual(
                    candidate["source_candidate"]["decoded"]["value"],
                    expected if include_block24 else None,
                )
            path = directory / "missing.json"
            mismatched = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    _native_script(),
                    str(path),
                    hex(0x12A),
                ],
                cwd=source / "host",
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertNotEqual(mismatched.returncode, 0)
            self.assertIn("FF/live mismatch for layout_perlink", mismatched.stderr)


if __name__ == "__main__":
    unittest.main()
