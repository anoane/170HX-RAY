# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Optional grammar differential against the retained historical emitter.

The upstream script itself remains outside the public tree. This exercises
its table printer, not its live GPU reader, target planner, or burn journal.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import unittest
from pathlib import Path

from tests.native_producer_marker import native_producer_test
from xray_ff_table_import import parse_ff_table

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT.parent
    / "discord-export/1518634379604136178/1518695328008638516/media"
    / "ff_calc-4f60ab2609276f29.py"
)
SOURCE_SHA256 = "dcd499b566a407c53b518e98bdcd56caf072a3a2148ad369cfa89aa18def5e85"


def _native_module():
    if not SOURCE.is_file():
        raise unittest.SkipTest(
            "retained historical ff_calc source is outside checkout"
        )
    actual = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if actual != SOURCE_SHA256:
        raise AssertionError(f"historical ff_calc source SHA-256 changed: {actual}")
    spec = importlib.util.spec_from_file_location(
        "xray_pinned_historical_ff_calc", SOURCE
    )
    if spec is None or spec.loader is None:
        raise AssertionError("cannot load pinned historical ff_calc source")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _printed_table(module, records):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        print(
            "## FF-TABLE-BEGIN serial=TEST recipe=all  "
            "(data rows: col1=FUSEADDR row, col2=FUSEWDATA record)"
        )
        print("Final Calculated FF Table")
        module.print_plan(records)
        print("## FF-TABLE-END")
    return output.getvalue().encode("utf-8")


class NativeHistoricalFFTableTests(unittest.TestCase):
    @native_producer_test
    def test_pinned_printer_populated_and_empty_tables_round_trip(self):
        module = _native_module()
        records = [
            {
                "row": 222,
                "record": 0x00000681,
                "chain": 1,
                "offset": 26,
                "new": 0,
                "supersedes": None,
                "fields": ["tpc_gpc3_reconfig"],
                "foreign_mask": 0,
                "preserved": 0,
            },
            {
                "row": 223,
                "record": 0xDD0013C2,
                "chain": 2,
                "offset": 79,
                "new": 0xDD00,
                "supersedes": 0x131,
                "fields": ["sm_speed"],
                "foreign_mask": 1,
                "preserved": 0xDD00,
            },
        ]
        populated_bytes = _printed_table(module, records)
        populated = parse_ff_table(populated_bytes)
        self.assertEqual(populated.to_source_bytes(), populated_bytes)
        self.assertEqual(
            [(row.row, row.word) for row in populated.claimed_rows],
            [(222, 0x00000681), (223, 0xDD0013C2)],
        )
        self.assertEqual(populated.compatibility, ("B0", "P"))
        self.assertFalse(populated.execution_eligible)

        empty_bytes = _printed_table(module, [])
        empty = parse_ff_table(empty_bytes)
        self.assertEqual(empty.to_source_bytes(), empty_bytes)
        self.assertEqual(empty.claimed_rows, ())
        self.assertEqual(len(empty.unknown_physical_rows), 512)


if __name__ == "__main__":
    unittest.main()
