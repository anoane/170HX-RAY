# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adversarial, hardware-free checks for public FF dump provenance boundaries."""

import contextlib
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest import mock

import xray_format_ir as ir
from tests.native_producer_marker import native_producer_test

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT.parent / "research-sources"
PINNED_DUMP_SHA256 = "4d6e703500349171a7b4d582df4a1b51ba40edfd71a6f7d0f5c5a5b2b79e0791"
PRODUCER_COPIES = (
    SOURCES / "kprinssu-ga100-ff-tools" / "planner" / "ff_dump.py",
    SOURCES / "cmpglitch-archive" / "CMPGlitch" / "tools" / "ff_dump.py",
)


def encoded(chain, block, data):
    return (data << 16) | (block << 6) | chain


def raw_dump():
    entries = []
    blank = []
    for row in range(222, 488):
        value = encoded(1, 7, 0x1234) if row == 222 else 0
        entries.append(
            {
                "row": row,
                "raw": f"0x{value:08X}",
                "record": (
                    {"chain": 1, "iff": 0, "block": 7, "data": 0x1234}
                    if value
                    else None
                ),
            }
        )
        if not value:
            blank.append(row)
    return {
        "bdf": "0000:01:00.0",
        "read_only": True,
        "shadow_only": False,
        "rows": entries,
        "blank_rows": blank,
        "read_errors": [],
        "chains": {"1": {"7": "0x1234"}},
        "inferred_ff_options": {},
    }


class ShadowOnlyBoundaryTests(unittest.TestCase):
    @native_producer_test
    def test_pinned_native_shadow_only_never_serializes_row_members(self):
        for path in PRODUCER_COPIES:
            with self.subTest(path=str(path)):
                if not path.is_file():
                    self.skipTest("pinned producer copy is unavailable")
                source = path.read_bytes()
                self.assertEqual(hashlib.sha256(source).hexdigest(), PINNED_DUMP_SHA256)
                spec = importlib.util.spec_from_file_location(
                    f"pinned_ff_dump_{len(str(path))}", path
                )
                if spec is None or spec.loader is None:
                    raise RuntimeError(f"cannot load {path}")
                native = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(native)
                fusectrl, idle, crc = (
                    native.FUSECTRL,
                    native.STATE_IDLE,
                    native.CRC_STATUS,
                )

                class FakeBar:
                    def __init__(self, _bdf):
                        pass

                    def rd(self, offset, ctrl=fusectrl, idle_state=idle, crc_addr=crc):
                        if offset == ctrl:
                            return idle_state
                        if offset == crc_addr:
                            return 0x55
                        return 0

                    def close(self):
                        pass

                with tempfile.TemporaryDirectory() as directory:
                    output = Path(directory) / "shadow.json"
                    argv = [
                        "ff_dump.py",
                        "--bdf",
                        "0000:01:00.0",
                        "--shadow-only",
                        "--out",
                        str(output),
                    ]
                    with (
                        mock.patch.object(native, "Bar0", FakeBar),
                        mock.patch.object(
                            native, "read_row", side_effect=AssertionError("raw read")
                        ),
                        mock.patch.object(native.os, "geteuid", return_value=0),
                        mock.patch.object(native.sys, "platform", "linux"),
                        mock.patch.object(native.sys, "argv", argv),
                        contextlib.redirect_stdout(io.StringIO()),
                    ):
                        self.assertEqual(native.main(), 0)
                    artifact = output.read_bytes()
                    emitted = json.loads(artifact)
                self.assertTrue(emitted["shadow_only"])
                self.assertTrue(
                    {
                        "rows",
                        "blank_rows",
                        "read_errors",
                        "chains",
                        "inferred_ff_options",
                    }.isdisjoint(emitted)
                )
                producer = (
                    "ga100-ff-tools" if path == PRODUCER_COPIES[0] else "CMPGlitch"
                )
                imported = ir.parse_cmpglitch_dump(artifact, producer)
                self.assertEqual(imported.roundtrip_levels, ("B0", "B1"))
                self.assertEqual(imported.to_source_bytes(), artifact)
                self.assertEqual(imported.rows, {})
                self.assertIn(
                    "no physical FF row image", " ".join(imported.projection_losses)
                )

    def test_shadow_only_with_raw_or_decoded_members_is_rejected(self):
        source = raw_dump()
        for producer in ("CMPGlitch", "ga100-ff-tools"):
            parsed = ir.parse_cmpglitch_dump(source, producer)
            self.assertIn("B3", parsed.roundtrip_levels)
            for member in (
                "rows",
                "blank_rows",
                "read_errors",
                "chains",
                "inferred_ff_options",
            ):
                with self.subTest(producer=producer, member=member):
                    contradictory = {
                        "shadow_only": True,
                        member: deepcopy(source[member]),
                    }
                    with self.assertRaisesRegex(
                        ir.FormatIRError, "shadow-only FF dump cannot contain"
                    ):
                        ir.parse_cmpglitch_dump(contradictory, producer)
            shadow = ir.parse_cmpglitch_dump({"shadow_only": True}, producer)
            self.assertNotIn("B2", shadow.roundtrip_levels)
            self.assertNotIn("B3", shadow.roundtrip_levels)
            self.assertEqual(shadow.rows, {})
            self.assertIn(223, shadow.unknown_rows)

    def test_duplicate_flag_and_failed_row_cannot_become_zero(self):
        with self.assertRaisesRegex(ir.FormatIRError, "duplicate key"):
            ir.parse_cmpglitch_dump(
                b'{"shadow_only":false,"shadow_only":true,"rows":[]}'
            )
        source = raw_dump()
        source["rows"][1] = {"row": 223, "raw": None, "error": "timeout"}
        source["blank_rows"].remove(223)
        source["read_errors"] = [223]
        source.pop("chains")
        baseline = ir.parse_cmpglitch_dump(source)
        self.assertIn(223, baseline.unknown_rows)
        self.assertNotIn(223, baseline.rows)
        self.assertNotIn("B3", baseline.roundtrip_levels)
        plan = {
            "mode": "custom",
            "records": [
                {
                    "row": 223,
                    "chain": 1,
                    "block": 7,
                    "old_data": "0x1234",
                    "new_data": "0x5678",
                    "encoded": f"0x{encoded(1, 7, 0x5678):08X}",
                }
            ],
        }
        with self.assertRaisesRegex(ir.FormatIRError, "lacks exact rows"):
            ir.parse_cmpglitch_plan(plan, baseline)

    def test_raw_capture_with_all_timeouts_keeps_explicit_unknowns(self):
        source = raw_dump()
        source["rows"] = [
            {"row": row, "raw": None, "error": "timeout"} for row in range(222, 488)
        ]
        source["blank_rows"] = []
        source["read_errors"] = list(range(222, 488))
        source.pop("chains")
        source.pop("inferred_ff_options")
        parsed = ir.parse_cmpglitch_dump(source)
        self.assertIn("B2", parsed.roundtrip_levels)
        self.assertNotIn("B3", parsed.roundtrip_levels)
        self.assertEqual(len(parsed.unknown_rows), 266)
        self.assertEqual(parsed.rows, {})

    def test_shifted_iff_boundary_refuses_occupied_operand_as_ff_append(self):
        rows = {row: 0 for row in range(512)}
        rows[222] = encoded(1, 7, 0x1234)
        rows[486] = 0x0823823D  # WRITE_DW command; row 487 is its operand.
        baseline = ir.parse_ffcalc_snapshot(
            {"sku": "8gb", "ff_rows": {str(row): value for row, value in rows.items()}}
        )
        plan = {
            "mode": "custom",
            "records": [
                {
                    "row": 487,
                    "chain": 1,
                    "block": 7,
                    "old_data": "0x1234",
                    "new_data": "0x5678",
                    "encoded": f"0x{encoded(1, 7, 0x5678):08X}",
                }
            ],
        }
        self.assertEqual(ir.replay_ff(baseline.rows)[(1, 7)], 0x1234)
        with self.assertRaisesRegex(ir.FormatIRError, "physical FF interval"):
            ir.parse_cmpglitch_plan(plan, baseline)


if __name__ == "__main__":
    unittest.main()
