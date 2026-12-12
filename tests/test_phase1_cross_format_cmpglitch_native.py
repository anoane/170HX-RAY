# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded CMPGlitch/xPatrik native-mode and physical-replay differential."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import xray_format_ir as ir

from tests.native_producer_marker import native_producer_test

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT.parent / "research-sources/cmpglitch-archive/CMPGlitch/tools/ff_derive.py"
NATIVE_SHA256 = "b564a55e00c6ad5662cd87855548886e0415f4323b1f2cbe3770e43b37ef9dc7"


def _encoded(chain: int, block: int, data: int) -> int:
    return (data << 16) | (block << 6) | chain


def _baseline() -> ir.DumpIR:
    rows = {row: 0 for row in range(512)}
    rows[222] = _encoded(1, 7, 0x1234)
    entries = []
    for row, value in rows.items():
        record = (
            None
            if value == 0
            else {
                "chain": value & 0x1F,
                "iff": (value >> 5) & 1,
                "block": (value >> 6) & 0x3FF,
                "data": value >> 16,
            }
        )
        entries.append({"row": row, "raw": "0x%08X" % value, "record": record})
    return ir.parse_cmpglitch_dump(
        {
            "shadow_only": False,
            "rows": entries,
            "blank_rows": list(range(223, 488)),
            "read_errors": [],
            "chains": {"1": {"7": "0x1234"}},
        }
    )


def _record(row: int, chain: int, block: int, data: int) -> dict:
    return {
        "row": row,
        "chain": chain,
        "block": block,
        "new_data": "0x%04X" % data,
        "encoded": "0x%08X" % _encoded(chain, block, data),
    }


class CMPGlitchNativeModeTests(unittest.TestCase):
    def test_invented_mode_cannot_earn_matching_post_b4(self):
        baseline = _baseline()
        record = _record(223, 1, 7, 0x1234)
        record["old_data"] = "0x1234"
        post = dict(baseline.rows)
        post[223] = _encoded(1, 7, 0x1234)
        with self.assertRaisesRegex(
            ir.FormatIRError, "unsupported CMPGlitch native mode"
        ):
            ir.parse_cmpglitch_plan(
                {"mode": "invented", "records": [record]}, baseline, post
            )

    def test_multi_record_or_other_block_noop_is_refused(self):
        baseline = _baseline()
        same = _record(223, 1, 7, 0x1234)
        repeated = _record(224, 1, 7, 0x1234)
        other = _record(223, 1, 8, 0)
        for records in ([same, repeated], [other]):
            with self.subTest(records=records):
                post = dict(baseline.rows)
                for record in records:
                    post[record["row"]] = int(record["encoded"], 16)
                with self.assertRaisesRegex(
                    ir.FormatIRError, "native noop requires one Chain-1 Block-7"
                ):
                    ir.parse_cmpglitch_plan(
                        {"mode": "noop", "records": records}, baseline, post
                    )

    @native_producer_test
    def test_pinned_ff_derive_emits_only_native_noop_and_unlock(self):
        if not NATIVE.is_file():
            self.skipTest("retained CMPGlitch archive is not in this checkout")
        digest = hashlib.sha256(NATIVE.read_bytes()).hexdigest()
        self.assertEqual(digest, NATIVE_SHA256)
        baseline = _baseline()
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            ff = work / "ff.json"
            defects = work / "defects.json"
            ff.write_text(
                json.dumps(
                    {
                        "chains": {"1": {"7": "0x1234"}},
                        "blank_rows": list(range(223, 488)),
                    }
                ),
                encoding="ascii",
            )
            defects.write_text('{"registers":[]}', encoding="ascii")
            for mode, extra, expected in (
                ("noop", ("--noop",), 0x1234),
                ("unlock", (), 0),
            ):
                with self.subTest(mode=mode):
                    output = work / (mode + ".json")
                    run = subprocess.run(
                        [
                            sys.executable,
                            "-B",
                            str(NATIVE),
                            "--ff",
                            str(ff),
                            "--defects",
                            str(defects),
                            "--out",
                            str(output),
                            *extra,
                        ],
                        cwd=work,
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(run.returncode, 0, run.stderr or run.stdout)
                    raw = output.read_bytes()
                    document = json.loads(raw)
                    self.assertEqual(document["mode"], mode)
                    self.assertEqual(len(document["records"]), 1)
                    post = dict(baseline.rows)
                    post[223] = _encoded(1, 7, expected)
                    parsed = ir.parse_cmpglitch_plan(raw, baseline, post)
                    self.assertEqual(parsed.to_source_bytes(), raw)
                    self.assertIn("B4", parsed.roundtrip_levels)
                    self.assertEqual(dict(parsed.post_rows), post)
                    self.assertFalse(parsed.authorization["execution_eligible"])


if __name__ == "__main__":
    unittest.main()
