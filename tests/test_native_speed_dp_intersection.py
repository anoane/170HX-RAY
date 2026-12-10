# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned native rate-select/DP-control intersection on a synthetic image.

Equal physical post images do not establish FP64 throughput, a correct
individual selector order, an eligible OTP transaction, or a live card state.
"""

from __future__ import annotations

import hashlib
import json
import struct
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

FIXTURE = Path(__file__).parent / "fixtures/native_speed_dp_producer_outputs.json"
FIXTURE_SHA256 = "4ce93b37942df09b3e8d92950a8e94311fd2bb3dff3a051566ab89d784883842"
BASE_SHA256 = "cb0b4de2f4574d9b51c9e082e1ca2d17d1eea99772f1c083cc981a821b6475a7"
POST_SHA256 = "595921a737f17a141b771827d9761813f440c7c0f5c342a87c9fb1dfb1ba12e3"


def _image_digest(rows: list[int]) -> str:
    return hashlib.sha256(struct.pack("<512I", *rows)).hexdigest()


def _images() -> tuple[list[int], list[int]]:
    base, _unused = _post_eco_images()
    # Eight 3-bit selectors read five in the synthetic snapshot. Block 79's
    # upper byte is intentionally unrelated data and must be preserved.
    base[222] = _record(2, 78, 0xDB6D)
    base[223] = _record(2, 79, 0xAAB6)
    post = list(base)
    post[6] |= 1 << 27
    post[7] |= 1 << 27
    post[241] = _record(2, 78, 0)
    post[242] = _record(2, 79, 0xAA00)
    return base, post


def _ffcalc_script() -> str:
    return textwrap.dedent(
        """\
        import json, sys
        from ffcalc.dump import load_dump
        from ffcalc.generate import plan
        from ffcalc.simulate import simulate
        card = load_dump(sys.argv[1])
        native = plan(card, only=['rate_select'],
                      overrides={'rate_select': 0}, column='fp64')
        sim = simulate(card, native)
        print(json.dumps({'plan': native, 'errors': sim['errors'],
                          'pending': sim['pending']}))
        """
    )


def _console_script() -> str:
    script = _native_console_generator_script()
    before = "registers[name] = 0\n"
    if script.count(before) != 1:
        raise AssertionError("pinned synthetic console register builder changed")
    return script.replace(before, "registers[name] = 5\n")


def _generate_native(test: unittest.TestCase, base: list[int]) -> tuple[dict, dict]:
    with tempfile.TemporaryDirectory() as temporary:
        temporary_path = Path(temporary)
        ffcalc_source = _pinned_tree(
            test, FFCALC_SOURCE, FFCALC_PIN, temporary_path / "ffcalc-src"
        )
        console_source = _pinned_tree(
            test, CONSOLE_SOURCE, CONSOLE_PIN, temporary_path / "console-src"
        )
        dump = _ffcalc_dump(base)
        dump["option_words"] = {"rate_select": 0xB6DB6D}
        dump_path = temporary_path / "ffcalc-dump.json"
        rows_path = temporary_path / "rows.json"
        dump_path.write_text(json.dumps(dump), encoding="utf-8")
        rows_path.write_text(json.dumps(base), encoding="utf-8")

        ffcalc_run = subprocess.run(
            [sys.executable, "-B", "-c", _ffcalc_script(), str(dump_path)],
            cwd=ffcalc_source,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        test.assertEqual(ffcalc_run.returncode, 0, ffcalc_run.stderr)
        native_ffcalc = json.loads(ffcalc_run.stdout)
        test.assertEqual(native_ffcalc["plan"]["source"], str(dump_path))
        native_ffcalc["plan"]["source"] = "synthetic-pinned-dump"

        console_run = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                _console_script(),
                str(rows_path),
                json.dumps(["sm_speed"]),
            ],
            cwd=console_source / "host",
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        test.assertEqual(console_run.returncode, 0, console_run.stderr)
        native_console = json.loads(console_run.stdout)
    return native_ffcalc, native_console


class NativeSpeedDpIntersectionTests(unittest.TestCase):
    def test_retained_native_outputs_replay_complete_image(self):
        raw = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), FIXTURE_SHA256)
        fixture = json.loads(raw)
        self.assertEqual(fixture["schema"], "synthetic-native-speed-dp-v1")
        self.assertTrue(fixture["synthetic"])
        self.assertEqual(
            fixture["source_pins"], {"ffcalc": FFCALC_PIN, "console": CONSOLE_PIN}
        )
        base, post = _images()
        self.assertEqual(fixture["baseline_main"], base)
        self.assertEqual(fixture["expected_post_main"], post)
        self.assertEqual(_image_digest(base), BASE_SHA256)
        self.assertEqual(_image_digest(post), POST_SHA256)
        self.assertEqual(
            [
                (row, base[row], post[row])
                for row in range(512)
                if base[row] != post[row]
            ],
            [
                (6, 0x86500003, 0x8E500003),
                (7, 0x86500003, 0x8E500003),
                (241, 0, _record(2, 78, 0)),
                (242, 0, _record(2, 79, 0xAA00)),
            ],
        )

        dump = _ffcalc_dump(base)
        dump["option_words"] = {"rate_select": 0xB6DB6D}
        self.assertEqual(fixture["ffcalc_dump"], dump)
        native_ffcalc = fixture["native_ffcalc"]
        native_console = fixture["native_console"]
        self.assertEqual(native_ffcalc["plan"]["source"], "synthetic-pinned-dump")
        self.assertEqual(native_ffcalc["errors"], [])
        self.assertEqual(native_ffcalc["plan"]["incomplete"], [])
        self.assertEqual(len(native_ffcalc["plan"]["burn"]), 2)
        self.assertEqual(len(native_ffcalc["plan"]["column"]), 2)
        self.assertEqual(native_console["plan"]["features"], ["sm_speed"])
        self.assertEqual(native_console["plan"]["targets"], {"speed_select": 0})
        self.assertEqual(native_console["plan"]["iff_records"], [])
        self.assertEqual(native_console["plan"]["iff_patches"], [])

        ffcalc = ir.parse_ffcalc_plan(
            native_ffcalc["plan"], ir.parse_ffcalc_snapshot(dump), post
        )
        snapshot = console.parse_console_snapshot(native_console["snapshot"])
        other = console.parse_console_plan(native_console["plan"], snapshot, post)
        self.assertEqual(snapshot.rir_rows, tuple([0] * 8))
        self.assertEqual(ffcalc.to_source_document(), native_ffcalc["plan"])
        self.assertEqual(snapshot.to_source_document(), native_console["snapshot"])
        self.assertEqual(other.to_source_document(), native_console["plan"])
        for parsed in (ffcalc, other):
            self.assertIn("B4", parsed.roundtrip_levels)
            self.assertEqual([parsed.post_rows[row] for row in range(512)], post)
            self.assertTrue(parsed.validation["complete_expected_post_match"])
        self.assertEqual(
            ffcalc.validation["declared_target_values"]["rate_select"]["status"],
            "MATCH",
        )
        self.assertFalse(ffcalc.validation["declared_target_values_verified"])
        self.assertEqual(
            set(ffcalc.validation["pending_declared_targets"]),
            {
                "disable_gen3_speed_bit1",
                "pcie_magic_gen4_dis",
                "pcie_boot_gen23_dis",
                "pcie_boot_gen3_dis",
            },
        )
        self.assertNotIn("B2", ffcalc.roundtrip_levels)
        self.assertEqual(
            other.required_rchk_columns,
            tuple(sorted(row * 32 + bit for row in (6, 7) for bit in (26, 27))),
        )
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(other.validation["execution_eligible"])

        wrong_post = list(post)
        wrong_post[7] = base[7]
        with self.assertRaisesRegex(ir.FormatIRError, "row\\(s\\) \\[7\\]"):
            ir.parse_ffcalc_plan(
                native_ffcalc["plan"], ir.parse_ffcalc_snapshot(dump), wrong_post
            )
        with self.assertRaisesRegex(console.ConsoleCompatError, "post at \\[7\\]"):
            console.parse_console_plan(native_console["plan"], snapshot, wrong_post)

    @native_producer_test
    def test_exact_pinned_generators_reproduce_retained_outputs(self):
        if sys.version_info < (3, 10):
            self.skipTest("pinned console generator requires Python 3.10+")
        base, post = _images()
        native_ffcalc, native_console = _generate_native(self, base)
        fixture = json.loads(FIXTURE.read_bytes())
        self.assertEqual(native_ffcalc, fixture["native_ffcalc"])
        self.assertEqual(native_console, fixture["native_console"])
        self.assertEqual(
            [
                (
                    record["row"],
                    record["chain"],
                    record["block"],
                    record["old"],
                    record["new"],
                )
                for record in native_ffcalc["plan"]["burn"]
            ],
            [(241, 2, 78, "0xdb6d", "0x0000"), (242, 2, 79, "0xaab6", "0xaa00")],
        )
        self.assertEqual(
            [
                (record["row"], record["bit"], record["before"], record["after"])
                for record in native_console["plan"]["column_records"]
            ],
            [(6, 27, 0x86500003, 0x8E500003), (7, 27, 0x86500003, 0x8E500003)],
        )
        self.assertEqual(_image_digest(post), POST_SHA256)


if __name__ == "__main__":
    unittest.main()
