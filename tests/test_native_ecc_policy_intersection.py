# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned native ECC/remapper generator-policy comparison, synthetic only.

A source-native refusal or matching post image is not physical proof of ECC,
row remapping, safe ordering, or irreversible execution eligibility.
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
)

FIXTURE = Path(__file__).parent / "fixtures/native_ecc_policy_producer_outputs.json"
FIXTURE_SHA256 = "4c5665ec185349e8510ee2ed21369ffcfaf41ffde33fda7ea0e45421a163b2b0"


def _digest(rows: list[int]) -> str:
    return hashlib.sha256(struct.pack("<512I", *rows)).hexdigest()


def _cases() -> tuple[dict, ...]:
    base, _unused = _post_eco_images()
    grade_00 = {"name": "grade_00", "base": base}

    base, _unused = _post_eco_images()
    base[6] |= (1 << 28) | (1 << 29)
    base[7] |= (1 << 28) | (1 << 29)
    grade_11 = {"name": "grade_11", "base": base}

    base, _unused = _post_eco_images()
    base[6] |= 1 << 29
    mixed_control = {"name": "mixed_control", "base": base}

    base, _unused = _post_eco_images()
    base[6] |= 1 << 28
    mixed_data = {"name": "mixed_data", "base": base}
    return grade_00, grade_11, mixed_control, mixed_data


def _ffcalc_script() -> str:
    return textwrap.dedent(
        """\
        import json, sys
        from ffcalc.dump import load_dump
        from ffcalc.generate import plan
        from ffcalc.simulate import simulate
        card = load_dump(sys.argv[1])
        native = plan(card, only=['nvlink_disable'],
                      overrides={'nvlink_disable': 7}, column=sys.argv[2])
        sim = simulate(card, native)
        print(json.dumps({'plan': native, 'errors': sim['errors'],
                          'pending': sim['pending']}))
        """
    )


def _process_result(
    test: unittest.TestCase,
    result: subprocess.CompletedProcess[str],
    dump_path: Path | None,
) -> dict:
    if result.returncode:
        message = result.stderr.splitlines()[-1] if result.stderr else ""
        test.assertTrue(message, "native generator failed without a final error")
        return {"accepted": False, "error": message}
    output = json.loads(result.stdout)
    if dump_path is not None:
        test.assertEqual(output["plan"]["source"], str(dump_path))
        output["plan"]["source"] = "synthetic-pinned-dump"
    return {"accepted": True, "output": output}


def _run_native(test: unittest.TestCase) -> tuple[dict, ...]:
    with tempfile.TemporaryDirectory() as temporary:
        temporary_path = Path(temporary)
        ffcalc_source = _pinned_tree(
            test, FFCALC_SOURCE, FFCALC_PIN, temporary_path / "ffcalc-src"
        )
        console_source = _pinned_tree(
            test, CONSOLE_SOURCE, CONSOLE_PIN, temporary_path / "console-src"
        )
        outputs = []
        for case in _cases():
            case_dir = temporary_path / case["name"]
            case_dir.mkdir()
            dump_path = case_dir / "ffcalc-dump.json"
            rows_path = case_dir / "rows.json"
            dump_path.write_text(
                json.dumps(_ffcalc_dump(case["base"])), encoding="utf-8"
            )
            rows_path.write_text(json.dumps(case["base"]), encoding="utf-8")
            ffcalc_run = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    _ffcalc_script(),
                    str(dump_path),
                    "ecc,row-remap",
                ],
                cwd=ffcalc_source,
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            console_run = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    _native_console_generator_script(),
                    str(rows_path),
                    json.dumps(["ecc"]),
                ],
                cwd=console_source / "host",
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            product = {
                "name": case["name"],
                "baseline_main": case["base"],
                "base_main_sha256": _digest(case["base"]),
                "ffcalc": _process_result(test, ffcalc_run, dump_path),
                "console": _process_result(test, console_run, None),
            }
            if case["name"] == "grade_11":
                remap_run = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-c",
                        _ffcalc_script(),
                        str(dump_path),
                        "row-remap",
                    ],
                    cwd=ffcalc_source,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                product["ffcalc_remap_alone"] = _process_result(
                    test, remap_run, dump_path
                )
            outputs.append(product)
        return tuple(outputs)


class NativeEccPolicyIntersectionTests(unittest.TestCase):
    def test_retained_native_policy_outputs_and_grade_00_post(self):
        raw = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), FIXTURE_SHA256)
        fixture = json.loads(raw)
        self.assertEqual(fixture["schema"], "synthetic-native-ecc-policy-v1")
        self.assertTrue(fixture["synthetic"])
        self.assertEqual(
            fixture["source_pins"], {"ffcalc": FFCALC_PIN, "console": CONSOLE_PIN}
        )
        products = {case["name"]: case for case in fixture["cases"]}
        self.assertEqual(set(products), {case["name"] for case in _cases()})
        for case in _cases():
            product = products[case["name"]]
            self.assertEqual(product["baseline_main"], case["base"])
            self.assertEqual(product["base_main_sha256"], _digest(case["base"]))

        grade_00 = products["grade_00"]
        self.assertTrue(grade_00["ffcalc"]["accepted"])
        self.assertTrue(grade_00["console"]["accepted"])
        ffcalc_output = grade_00["ffcalc"]["output"]
        console_output = grade_00["console"]["output"]
        self.assertEqual(ffcalc_output["errors"], [])
        self.assertEqual(ffcalc_output["plan"]["incomplete"], [])
        self.assertEqual(ffcalc_output["plan"]["burn"], [])
        self.assertEqual(console_output["plan"]["records"], [])
        self.assertEqual(console_output["plan"]["iff_records"], [])
        self.assertEqual(console_output["plan"]["iff_patches"], [])
        expected_coordinates = [(6, 28), (7, 28), (48, 5), (49, 5)]
        self.assertEqual(
            [(item["row"], item["bit"]) for item in ffcalc_output["plan"]["column"]],
            expected_coordinates,
        )
        self.assertEqual(
            [
                (item["row"], item["bit"])
                for item in console_output["plan"]["column_records"]
            ],
            expected_coordinates,
        )
        base = grade_00["baseline_main"]
        post = list(base)
        for row in (6, 7):
            post[row] |= 1 << 28
        for row in (48, 49):
            post[row] |= 1 << 5
        self.assertEqual(grade_00["expected_post_main"], post)
        self.assertEqual(grade_00["post_main_sha256"], _digest(post))

        ffcalc = ir.parse_ffcalc_plan(
            ffcalc_output["plan"],
            ir.parse_ffcalc_snapshot(_ffcalc_dump(base)),
            post,
        )
        snapshot = console.parse_console_snapshot(console_output["snapshot"])
        other = console.parse_console_plan(console_output["plan"], snapshot, post)
        self.assertEqual(snapshot.rir_rows, tuple([0] * 8))
        for parsed in (ffcalc, other):
            self.assertIn("B4", parsed.roundtrip_levels)
            self.assertEqual([parsed.post_rows[row] for row in range(512)], post)
            self.assertTrue(parsed.validation["complete_expected_post_match"])
        self.assertNotIn("B2", ffcalc.roundtrip_levels)
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(other.validation["execution_eligible"])

        for name in ("grade_11", "mixed_control", "mixed_data"):
            product = products[name]
            self.assertFalse(product["ffcalc"]["accepted"])
            self.assertFalse(product["console"]["accepted"])
            self.assertIn("ColumnRefused", product["ffcalc"]["error"])
            self.assertIn("Refusal", product["console"]["error"])
        self.assertIn("bit 29", products["mixed_control"]["ffcalc"]["error"])
        self.assertIn(
            "primary/redundant mismatch", products["mixed_control"]["console"]["error"]
        )
        self.assertIn("half-burnt pair", products["mixed_data"]["ffcalc"]["error"])

        remap_alone = products["grade_11"]["ffcalc_remap_alone"]
        self.assertTrue(remap_alone["accepted"])
        remap_output = remap_alone["output"]
        self.assertEqual(remap_output["errors"], [])
        self.assertEqual(remap_output["plan"]["incomplete"], [])
        self.assertEqual(remap_output["plan"]["burn"], [])
        self.assertEqual(
            [(item["row"], item["bit"]) for item in remap_output["plan"]["column"]],
            [(48, 5), (49, 5)],
        )
        base = products["grade_11"]["baseline_main"]
        remap_post = list(base)
        for row in (48, 49):
            remap_post[row] |= 1 << 5
        self.assertEqual(products["grade_11"]["remap_only_post_main"], remap_post)
        self.assertEqual(
            products["grade_11"]["remap_only_post_sha256"], _digest(remap_post)
        )
        parsed_remap = ir.parse_ffcalc_plan(
            remap_output["plan"],
            ir.parse_ffcalc_snapshot(_ffcalc_dump(base)),
            remap_post,
        )
        self.assertIn("B4", parsed_remap.roundtrip_levels)
        self.assertFalse(parsed_remap.authorization["execution_eligible"])

    @native_producer_test
    def test_exact_pinned_generators_reproduce_policy_matrix(self):
        if sys.version_info < (3, 10):
            self.skipTest("pinned console generator requires Python 3.10+")
        native = _run_native(self)
        fixture = json.loads(FIXTURE.read_bytes())
        for product in native:
            expected = next(
                case for case in fixture["cases"] if case["name"] == product["name"]
            )
            for key in ("ffcalc", "console", "ffcalc_remap_alone"):
                if key in expected:
                    self.assertEqual(product[key], expected[key])
            self.assertEqual(product["baseline_main"], expected["baseline_main"])


if __name__ == "__main__":
    unittest.main()
