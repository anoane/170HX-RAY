# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned native ffcalc/console media and MIG plan intersections.

These are complete synthetic row-image comparisons, not evidence that any
engine, system pipe or OTP operation works on a physical card.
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

FIXTURE_PATH = Path(__file__).parent / "fixtures/native_media_mig_producer_outputs.json"
FIXTURE_SHA256 = "25aa726bb7f5dea849634beca1263d935977f5fdd7225ef17b9acc63d64a5148"


def _frozen_outputs() -> dict:
    raw = FIXTURE_PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FIXTURE_SHA256:
        raise AssertionError("pinned synthetic producer-output fixture changed")
    product = json.loads(raw)
    if product["schema"] != "170hx-xray-native-media-mig-output-v1":
        raise AssertionError("unexpected synthetic producer-output schema")
    if not product["synthetic"] or product["source_pins"] != {
        "ffcalc": FFCALC_PIN,
        "console": CONSOLE_PIN,
    }:
        raise AssertionError("synthetic producer-output pin mismatch")
    return product


def _main_sha256(rows: list[int]) -> str:
    return hashlib.sha256(struct.pack("<512I", *rows)).hexdigest()


def _fixtures() -> tuple[dict, ...]:
    """Use unrelated occupied rows only to make FF append order explicit."""
    base, _ = _post_eco_images()
    mig_post = list(base)
    mig_post[241] = _record(1, 23, 0x000F)
    mig = {
        "name": "mig-sys-pipe",
        "base": base,
        "post": mig_post,
        "option_words": {"sys_pipe_disable": 2, "sys_pipe_defective": 0},
        "info": {},
        "ffcalc_keys": ["sys_pipe_disable"],
        "overrides": {"sys_pipe_disable": 0},
        "console_features": ["mig"],
        "console_targets": {"sys_pipe": 0},
        "records": [(241, 1, 23, 0x002F, 0x000F)],
    }

    base, _ = _post_eco_images()
    base[222] = _record(1, 8, 0xF800)
    nvdec_post = list(base)
    nvdec_post[241] = _record(1, 8, 0)
    nvdec = {
        "name": "nvdec-five-bit",
        "base": base,
        "post": nvdec_post,
        "option_words": {"nvdec_disable": 31, "status_nvdec": 31},
        "info": {"nvdec_disable": 31, "status_nvdec": 31},
        "ffcalc_keys": ["nvdec_disable"],
        "overrides": {"nvdec_disable": 0},
        "console_features": ["nvdec"],
        "console_targets": {"nvdec": 0},
        "records": [(241, 1, 8, 0xF800, 0)],
    }

    base, _ = _post_eco_images()
    base[223] = _record(1, 9, 0x0004)
    media_post = list(base)
    media_post[241] = _record(1, 9, 0)
    media_post[242] = _record(1, 23, 0x0027)
    paired_media = {
        "name": "nvjpg-ofa-two-bit-set",
        "base": base,
        "post": media_post,
        "option_words": {
            "nvjpg_disable": 1,
            "status_nvjpg": 1,
            "ofa_disable": 1,
            "status_ofa": 1,
        },
        "info": {
            "nvjpg_disable": 1,
            "status_nvjpg": 1,
            "ofa_disable": 1,
            "status_ofa": 1,
        },
        "ffcalc_keys": [
            "nvjpg_ofa_disable_bit146",
            "nvjpg_ofa_disable_bit371",
        ],
        "overrides": {},
        "console_features": ["nvjpg", "ofa"],
        "console_targets": {"nvjpg": 0, "ofa": 0},
        "records": [(241, 1, 9, 0x0004, 0), (242, 1, 23, 0x002F, 0x0027)],
    }
    return mig, nvdec, paired_media


def _ffcalc_script() -> str:
    return textwrap.dedent(
        """\
        import json, sys
        from ffcalc.dump import load_dump
        from ffcalc.generate import plan
        from ffcalc.simulate import simulate
        card = load_dump(sys.argv[1])
        native = plan(card, only=json.loads(sys.argv[2]),
                      overrides=json.loads(sys.argv[3]))
        sim = simulate(card, native)
        print(json.dumps({'plan': native, 'errors': sim['errors'],
                          'pending': sim['pending']}))
        """
    )


class NativeMediaMigIntersections(unittest.TestCase):
    def test_committed_native_outputs_replay_without_external_repositories(self):
        """Public-clone importer regression; this does not rerun producers."""
        frozen = {case["name"]: case for case in _frozen_outputs()["cases"]}
        self.assertEqual(set(frozen), {case["name"] for case in _fixtures()})
        for case in _fixtures():
            with self.subTest(case=case["name"]):
                product = frozen[case["name"]]
                self.assertEqual(
                    product["base_main_sha256"], _main_sha256(case["base"])
                )
                self.assertEqual(
                    product["post_main_sha256"], _main_sha256(case["post"])
                )
                dump = _ffcalc_dump(case["base"])
                dump["option_words"] = case["option_words"]
                dump["info"] = case["info"]
                ffcalc = ir.parse_ffcalc_plan(
                    product["ffcalc"]["plan"],
                    ir.parse_ffcalc_snapshot(dump),
                    case["post"],
                )
                snapshot = console.parse_console_snapshot(
                    product["console"]["snapshot"]
                )
                other = console.parse_console_plan(
                    product["console"]["plan"], snapshot, case["post"]
                )
                self.assertEqual(ffcalc.to_source_document(), product["ffcalc"]["plan"])
                self.assertEqual(
                    snapshot.to_source_document(), product["console"]["snapshot"]
                )
                self.assertEqual(other.to_source_document(), product["console"]["plan"])
                for parsed in (ffcalc, other):
                    self.assertIn("B4", parsed.roundtrip_levels)
                    self.assertEqual(
                        [parsed.post_rows[row] for row in range(512)], case["post"]
                    )
                    self.assertTrue(parsed.validation["complete_expected_post_match"])
                for field in case["ffcalc_keys"]:
                    self.assertEqual(
                        ffcalc.validation["declared_target_values"][field]["status"],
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
                self.assertNotIn("B2", ffcalc.roundtrip_levels)
                self.assertEqual(snapshot.rir_rows, tuple([0] * 8))
                self.assertFalse(ffcalc.authorization["execution_eligible"])
                self.assertFalse(other.validation["execution_eligible"])

    @native_producer_test
    def test_pinned_native_media_and_mig_plans_replay_complete_images(self):
        if sys.version_info < (3, 10):
            self.skipTest(
                "pinned console generator requires int.bit_count (Python 3.10+)"
            )
        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            frozen = {case["name"]: case for case in _frozen_outputs()["cases"]}
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, temporary_path / "ffcalc-src"
            )
            console_source = _pinned_tree(
                self, CONSOLE_SOURCE, CONSOLE_PIN, temporary_path / "console-src"
            )
            for case in _fixtures():
                with self.subTest(case=case["name"]):
                    case_dir = temporary_path / case["name"]
                    case_dir.mkdir()
                    dump = _ffcalc_dump(case["base"])
                    dump["option_words"] = case["option_words"]
                    dump["info"] = case["info"]
                    dump_path = case_dir / "ffcalc-dump.json"
                    rows_path = case_dir / "rows.json"
                    dump_path.write_text(json.dumps(dump), encoding="utf-8")
                    rows_path.write_text(json.dumps(case["base"]), encoding="utf-8")
                    ffcalc_run = subprocess.run(
                        [
                            sys.executable,
                            "-B",
                            "-c",
                            _ffcalc_script(),
                            str(dump_path),
                            json.dumps(case["ffcalc_keys"]),
                            json.dumps(case["overrides"]),
                        ],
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
                            json.dumps(case["console_features"]),
                        ],
                        cwd=console_source / "host",
                        check=False,
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )
                    self.assertEqual(console_run.returncode, 0, console_run.stderr)
                    native_console = json.loads(console_run.stdout)
                    self.assertEqual(native_ffcalc["plan"]["source"], str(dump_path))
                    native_ffcalc["plan"]["source"] = "synthetic-pinned-dump"
                    self.assertEqual(native_ffcalc, frozen[case["name"]]["ffcalc"])
                    self.assertEqual(native_console, frozen[case["name"]]["console"])

                    self.assertEqual(native_ffcalc["errors"], [])
                    self.assertEqual(native_ffcalc["plan"]["incomplete"], [])
                    self.assertEqual(native_ffcalc["plan"]["column"], [])
                    self.assertEqual(
                        set(native_ffcalc["pending"]),
                        {
                            "disable_gen3_speed_bit1",
                            "pcie_magic_gen4_dis",
                            "pcie_boot_gen23_dis",
                            "pcie_boot_gen3_dis",
                        },
                    )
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
                        case["records"],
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
                        case["records"],
                    )
                    self.assertEqual(
                        native_console["plan"]["targets"],
                        case["console_targets"],
                    )
                    for field in case["ffcalc_keys"]:
                        self.assertEqual(native_ffcalc["plan"]["targets"][field], "0x0")
                    self.assertEqual(native_console["plan"]["iff_records"], [])
                    self.assertEqual(native_console["plan"]["column_records"], [])

                    ffcalc = ir.parse_ffcalc_plan(
                        native_ffcalc["plan"],
                        ir.parse_ffcalc_snapshot(dump),
                        case["post"],
                    )
                    snapshot = console.parse_console_snapshot(
                        native_console["snapshot"]
                    )
                    other = console.parse_console_plan(
                        native_console["plan"], snapshot, case["post"]
                    )
                    for parsed in (ffcalc, other):
                        self.assertIn("B4", parsed.roundtrip_levels)
                        self.assertEqual(
                            [parsed.post_rows[row] for row in range(512)],
                            case["post"],
                        )
                        self.assertTrue(
                            parsed.validation["complete_expected_post_match"]
                        )
                    self.assertEqual(snapshot.rir_rows, tuple([0] * 8))
                    self.assertNotIn("B2", ffcalc.roundtrip_levels)
                    self.assertFalse(ffcalc.authorization["execution_eligible"])
                    self.assertFalse(other.validation["execution_eligible"])
                    logical_after = ir.replay_ff(dict(enumerate(case["post"])))
                    if case["name"] == "nvjpg-ofa-two-bit-set":
                        self.assertEqual(logical_after[(1, 9)] & 0x0004, 0)
                        self.assertEqual(logical_after[(1, 23)] & 0x0008, 0)
                        self.assertEqual(logical_after[(1, 23)] & 0x07, 0x07)
                        self.assertEqual((logical_after[(1, 23)] >> 4) & 0xFF, 2)

    @native_producer_test
    def test_missing_ffcalc_media_proof_does_not_become_a_plan(self):
        """Source refusal is retained even though synthetic FF rows exist."""
        case = _fixtures()[1]
        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, temporary_path / "ffcalc-src"
            )
            dump = _ffcalc_dump(case["base"])
            dump["option_words"] = case["option_words"]
            dump_path = temporary_path / "missing-proof.json"
            dump_path.write_text(json.dumps(dump), encoding="utf-8")
            run = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    _ffcalc_script(),
                    str(dump_path),
                    json.dumps(case["ffcalc_keys"]),
                    json.dumps(case["overrides"]),
                ],
                cwd=ffcalc_source,
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            native = json.loads(run.stdout)
            self.assertEqual(native["plan"]["burn"], [])
            self.assertNotIn("nvdec_disable", native["plan"]["targets"])
            self.assertTrue(
                any("never read" in warning for warning in native["plan"]["warnings"])
            )


if __name__ == "__main__":
    unittest.main()
