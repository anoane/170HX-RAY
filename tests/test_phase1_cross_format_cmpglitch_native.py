# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded CMPGlitch/xPatrik native-mode and physical-replay differential."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import xray_format_ir as ir

from tests.native_producer_marker import native_producer_test

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT.parent / "research-sources/cmpglitch-archive/CMPGlitch/tools/ff_derive.py"
NATIVE_SHA256 = "b564a55e00c6ad5662cd87855548886e0415f4323b1f2cbe3770e43b37ef9dc7"
NATIVE_DUMP = (
    ROOT.parent / "research-sources/cmpglitch-archive/CMPGlitch/tools/ff_dump.py"
)
NATIVE_DUMP_SHA256 = "4d6e703500349171a7b4d582df4a1b51ba40edfd71a6f7d0f5c5a5b2b79e0791"
NATIVE_FF = ROOT.parent / "research-sources/cmpglitch-archive/CMPGlitch/tools/ff.json"
NATIVE_FF_SHA256 = "86aea88b95810c72187a016eec6e8c9f53cd8916c394133aae4e876cdb980564"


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
    def test_ga100_ff_tools_loader_only_dump_has_no_producer_chain_claim(self):
        rows = dict(_baseline().rows)
        rows[6] = _encoded(3, 1, 0xBEEF)
        source = {
            "rows": [
                {
                    "row": row,
                    "raw": f"0x{value:08X}",
                    "record": (
                        None
                        if value == 0
                        else {
                            "chain": value & 31,
                            "iff": (value >> 5) & 1,
                            "block": (value >> 6) & 1023,
                            "data": value >> 16,
                        }
                    ),
                }
                for row, value in rows.items()
            ],
            "blank_rows": [row for row, value in rows.items() if not value],
            "read_errors": [],
        }
        loader_only = ir.parse_cmpglitch_dump(source, "ga100-ff-tools")
        self.assertIn("B3", loader_only.roundtrip_levels)
        self.assertIsNone(
            loader_only.metadata["producer_chains_match_physical_ff_replay"]
        )
        self.assertEqual(ir.replay_ff(loader_only.rows)[(1, 7)], 0x1234)

        # A declared chain map is a different claim: the dump producer's
        # all-row decode includes the factory row, unlike the planner loader.
        source["chains"] = {"1": {"7": "0x1234"}, "3": {"1": "0xBEEF"}}
        produced = ir.parse_cmpglitch_dump(source, "ga100-ff-tools")
        self.assertIn("B2", produced.roundtrip_levels)
        self.assertNotIn("B3", produced.roundtrip_levels)
        self.assertFalse(produced.metadata["producer_chains_match_physical_ff_replay"])

        source.pop("chains")
        source["inferred_ff_options"] = {"OPT_GPC_DISABLE": "0x0"}
        inferred_claim = ir.parse_cmpglitch_dump(source, "ga100-ff-tools")
        self.assertNotIn("B3", inferred_claim.roundtrip_levels)
        source.pop("inferred_ff_options")
        cmp_missing_chains = ir.parse_cmpglitch_dump(source, "CMPGlitch")
        self.assertNotIn("B3", cmp_missing_chains.roundtrip_levels)

    @native_producer_test
    def test_pinned_ff_dump_custom_range_preserves_native_chains_without_b3(self):
        if not NATIVE_DUMP.is_file() or not NATIVE_FF.is_file():
            self.skipTest("retained CMPGlitch producer and capture are not present")
        self.assertEqual(
            hashlib.sha256(NATIVE_DUMP.read_bytes()).hexdigest(), NATIVE_DUMP_SHA256
        )
        self.assertEqual(
            hashlib.sha256(NATIVE_FF.read_bytes()).hexdigest(), NATIVE_FF_SHA256
        )
        source = json.loads(NATIVE_FF.read_bytes())
        captured = {
            entry["row"]: int(entry["raw"], 16)
            for entry in source["rows"]
            if entry["raw"] is not None
        }
        self.assertEqual(len(captured), 266)
        # A mocked read of one non-IFF row before the default range exercises
        # the source producer's real --start/--end and build_chains paths.
        captured[221] = _encoded(3, 1, 0xBEEF)
        spec = importlib.util.spec_from_file_location(
            "pinned_cmpglitch_ff_dump", NATIVE_DUMP
        )
        if spec is None or spec.loader is None:
            self.fail(f"cannot load {NATIVE_DUMP}")
        native = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(native)

        class FakeBar0:
            def __init__(self, _bdf):
                pass

            def rd(self, offset):
                if offset == native.FUSECTRL:
                    return native.STATE_IDLE
                if offset == native.CRC_STATUS:
                    return 0x55
                return 0

            def close(self):
                pass

        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "wider.json"
            argv = [
                str(NATIVE_DUMP),
                "--bdf",
                "0000:01:00.0",
                "--start",
                "221",
                "--end",
                "487",
                "--out",
                str(out),
            ]
            with (
                mock.patch.object(native, "Bar0", FakeBar0),
                mock.patch.object(
                    native, "read_row", side_effect=lambda _bar, row: captured[row]
                ),
                mock.patch.object(native.os, "geteuid", return_value=0),
                mock.patch.object(native.sys, "platform", "linux"),
                mock.patch.object(sys, "argv", argv),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(native.main(), 0)
            raw = out.read_bytes()
        emitted = json.loads(raw)
        self.assertEqual(emitted["chains"]["3"]["1"], "0xBEEF")
        self.assertNotIn((3, 1), ir.replay_ff(captured))
        parsed = ir.parse_cmpglitch_dump(raw)
        self.assertEqual(parsed.to_source_bytes(), raw)
        self.assertIn("B2", parsed.roundtrip_levels)
        self.assertNotIn("B3", parsed.roundtrip_levels)
        self.assertFalse(parsed.metadata["producer_chains_match_physical_ff_replay"])
        self.assertIn("outside or beyond", " ".join(parsed.projection_losses))
        emitted["chains"]["3"]["1"] = "0xDEAD"
        with self.assertRaisesRegex(ir.FormatIRError, "producer row replay"):
            ir.parse_cmpglitch_dump(emitted)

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
