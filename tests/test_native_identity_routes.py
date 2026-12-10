# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned native identity plans: one exact intersection and two distinct routes.

This compares synthetic full-image FF replay, not an electrically qualified
identity conversion, VBIOS migration, or permission to write a fuse.
"""

from __future__ import annotations

import hashlib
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

FIXTURE = Path(__file__).with_name("fixtures") / "native_identity_routes.json"
FIXTURE_SHA256 = "7577dc7d7278460d7f914006c9768efd5ca0512105f791713796c5ad04c1b4c0"


def _identity_images() -> tuple[list[int], dict[str, list[int]]]:
    base, _ = _post_eco_images()
    # CMP DEVIDA/B are 16-bit fields starting at C2 bits 593/609. The high
    # bit of each sits in the next block's bit zero and is clear here.
    base[222] = _record(2, 37, 0x4184)
    base[223] = _record(2, 38, 0x4184)
    images = {}
    for route, b_value in (
        ("legacy_paired", 0x416A),
        ("native_table_pair", 0x41EA),
        ("a_only", None),
    ):
        post = list(base)
        post[241] = _record(2, 37, 0x416A)
        if b_value is not None:
            post[242] = _record(2, 38, b_value)
        images[route] = post
    return base, images


def _decoded_ids(rows: list[int]) -> tuple[int, int]:
    blocks = ir.replay_ff(dict(enumerate(rows)))
    a = (blocks[(2, 37)] >> 1) | ((blocks[(2, 38)] & 1) << 15)
    b = (blocks[(2, 38)] >> 1) | ((blocks[(2, 39)] & 1) << 15)
    return a, b


class NativeIdentityRoutesTests(unittest.TestCase):
    def test_committed_synthetic_native_identity_fixture_roundtrip(self):
        """Replay producer outputs without requiring either external checkout."""
        raw = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), FIXTURE_SHA256)
        fixture = json.loads(raw)
        self.assertEqual(fixture["schema"], "synthetic-native-identity-routes-v1")
        self.assertEqual(
            fixture["producer_pins"],
            {"ffcalc": FFCALC_PIN, "console": CONSOLE_PIN},
        )
        base, post = _identity_images()
        self.assertEqual(fixture["console"]["snapshot"]["rows"], base)
        self.assertEqual(_decoded_ids(base), (0x20C2, 0x20C2))
        snapshot = console.parse_console_snapshot(fixture["console"]["snapshot"])
        self.assertEqual(snapshot.rir_rows, tuple([0] * 8))
        ffcalc_base = ir.parse_ffcalc_snapshot(_ffcalc_dump(base))

        for route, expected_ids in (
            ("legacy_paired", (0x20B5, 0x20B5)),
            ("native_table_pair", (0x20B5, 0x20F5)),
            ("a_only", (0x20B5, 0x20C2)),
        ):
            with self.subTest(route=route):
                outcome = fixture["ffcalc"][route]
                self.assertEqual(outcome["errors"], [])
                self.assertEqual(outcome["plan"]["incomplete"], [])
                self.assertEqual(_decoded_ids(post[route]), expected_ids)
                parsed = ir.parse_ffcalc_plan(outcome["plan"], ffcalc_base, post[route])
                self.assertIn("B4", parsed.roundtrip_levels)
                self.assertTrue(parsed.validation["complete_expected_post_match"])
                self.assertEqual(
                    [parsed.post_rows[row] for row in range(512)], post[route]
                )
                self.assertFalse(parsed.authorization["execution_eligible"])
                for other_route in post:
                    if other_route != route:
                        with self.assertRaisesRegex(
                            ir.FormatIRError, "replay differs from expected post"
                        ):
                            ir.parse_ffcalc_plan(
                                outcome["plan"], ffcalc_base, post[other_route]
                            )

        console_plan = fixture["console"]["plan"]
        self.assertEqual(console_plan["targets"], {"devida": 0x20B5, "devidb": 0x20B5})
        parsed_console = console.parse_console_plan(
            console_plan, snapshot, post["legacy_paired"]
        )
        self.assertIn("B4", parsed_console.roundtrip_levels)
        self.assertEqual(list(parsed_console.post_rows), post["legacy_paired"])
        self.assertFalse(parsed_console.validation["execution_eligible"])
        for other_route in ("native_table_pair", "a_only"):
            with self.assertRaisesRegex(
                console.ConsoleCompatError, "differs from expected post"
            ):
                console.parse_console_plan(console_plan, snapshot, post[other_route])

    @native_producer_test
    def test_pinned_native_identity_routes_preserve_a_b_divergence(self):
        if sys.version_info < (3, 10):
            self.skipTest(
                "pinned console generator requires int.bit_count (Python 3.10+)"
            )
        base, post = _identity_images()
        dump = _ffcalc_dump(base)
        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, temporary_path / "ffcalc-src"
            )
            console_source = _pinned_tree(
                self, CONSOLE_SOURCE, CONSOLE_PIN, temporary_path / "console-src"
            )
            dump_path = temporary_path / "ffcalc-dump.json"
            rows_path = temporary_path / "rows.json"
            dump_path.write_text(json.dumps(dump), encoding="utf-8")
            rows_path.write_text(json.dumps(base), encoding="utf-8")
            ffcalc_script = textwrap.dedent(
                """\
                import json, sys
                from ffcalc.dump import load_dump
                from ffcalc.generate import plan
                from ffcalc.simulate import simulate
                card = load_dump(sys.argv[1])
                routes = (
                    ('legacy_paired', ('pcie_devida', 'pcie_devidb'),
                     {'pcie_devidb': 0x20b5}),
                    ('native_table_pair', ('pcie_devida', 'pcie_devidb'), {}),
                    ('a_only', ('pcie_devida',), {}),
                )
                result = {}
                for name, only, overrides in routes:
                    native = plan(card, only=only, a100=True,
                                  overrides=overrides, mig=False)
                    sim = simulate(card, native)
                    result[name] = {'plan': native, 'errors': sim['errors'],
                                    'pending': sim['pending']}
                print(json.dumps(result))
                """
            )
            ffcalc_run = subprocess.run(
                [sys.executable, "-B", "-c", ffcalc_script, str(dump_path)],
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
                    json.dumps(["devid"]),
                ],
                cwd=console_source / "host",
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(console_run.returncode, 0, console_run.stderr)
            native_console = json.loads(console_run.stdout)

        raw = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), FIXTURE_SHA256)
        fixture = json.loads(raw)
        # ffcalc stamps the transient input filename into each generated plan.
        for outcome in native_ffcalc.values():
            self.assertEqual(outcome["plan"]["source"], str(dump_path))
            outcome["plan"]["source"] = "synthetic-ffcalc-dump"
        self.assertEqual(native_ffcalc, fixture["ffcalc"])
        self.assertEqual(native_console, fixture["console"])

        expected = {
            "legacy_paired": [
                (241, 2, 37, 0x4184, 0x416A),
                (242, 2, 38, 0x4184, 0x416A),
            ],
            "native_table_pair": [
                (241, 2, 37, 0x4184, 0x416A),
                (242, 2, 38, 0x4184, 0x41EA),
            ],
            "a_only": [(241, 2, 37, 0x4184, 0x416A)],
        }
        expected_ids = {
            "legacy_paired": (0x20B5, 0x20B5),
            "native_table_pair": (0x20B5, 0x20F5),
            "a_only": (0x20B5, 0x20C2),
        }
        self.assertEqual(_decoded_ids(base), (0x20C2, 0x20C2))
        self.assertEqual(native_console["plan"]["features"], ["devid"])
        self.assertEqual(
            native_console["plan"]["targets"],
            {"devida": 0x20B5, "devidb": 0x20B5},
        )
        self.assertEqual(native_console["plan"]["iff_records"], [])
        self.assertEqual(native_console["plan"]["column_records"], [])
        console_records = [
            (r["row"], r["chain"], r["block"], r["before"], r["after"])
            for r in native_console["plan"]["records"]
        ]
        self.assertEqual(console_records, expected["legacy_paired"])

        ffcalc_base = ir.parse_ffcalc_snapshot(dump)
        for route, outcome in native_ffcalc.items():
            native = outcome["plan"]
            self.assertEqual(outcome["errors"], [])
            self.assertEqual(native["incomplete"], [])
            self.assertEqual(
                set(outcome["pending"]),
                {
                    "disable_gen3_speed_bit1",
                    "pcie_magic_gen4_dis",
                    "pcie_boot_gen23_dis",
                    "pcie_boot_gen3_dis",
                },
            )
            records = [
                (r["row"], r["chain"], r["block"], int(r["old"], 16), int(r["new"], 16))
                for r in native["burn"]
            ]
            self.assertEqual(records, expected[route])
            self.assertEqual(_decoded_ids(post[route]), expected_ids[route])
            parsed = ir.parse_ffcalc_plan(native, ffcalc_base, post[route])
            self.assertIn("B4", parsed.roundtrip_levels)
            self.assertEqual([parsed.post_rows[row] for row in range(512)], post[route])
            self.assertTrue(parsed.validation["complete_expected_post_match"])
            self.assertEqual(parsed.validation["contradicted_declared_targets"], ())
            self.assertFalse(parsed.authorization["execution_eligible"])
            self.assertEqual(
                parsed.validation["declared_target_values"]["pcie_devida"]["status"],
                "MATCH",
            )
            if route == "a_only":
                self.assertNotIn("pcie_devidb", native["targets"])
            else:
                self.assertEqual(
                    parsed.validation["declared_target_values"]["pcie_devidb"][
                        "status"
                    ],
                    "MATCH",
                )

        snapshot = console.parse_console_snapshot(native_console["snapshot"])
        parsed_console = console.parse_console_plan(
            native_console["plan"], snapshot, post["legacy_paired"]
        )
        self.assertIn("B4", parsed_console.roundtrip_levels)
        self.assertEqual(list(parsed_console.post_rows), post["legacy_paired"])
        self.assertEqual(snapshot.rir_rows, tuple([0] * 8))
        self.assertFalse(parsed_console.validation["execution_eligible"])
        self.assertEqual(
            [
                native_ffcalc["legacy_paired"]["plan"]["burn"][i]["record"]
                for i in range(2)
            ],
            [f"0x{_record(r[1], r[2], r[4]):08x}" for r in console_records],
        )
        self.assertNotEqual(post["legacy_paired"], post["native_table_pair"])
        self.assertNotEqual(post["legacy_paired"], post["a_only"])
        self.assertNotEqual(post["native_table_pair"], post["a_only"])


if __name__ == "__main__":
    unittest.main()
