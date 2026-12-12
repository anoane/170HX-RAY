# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned current ffcalc 30f46ff FF-plus-column compatibility vectors.

The ordered column-entry shape and independent expected row values come from
sayhellotojungle/cmp170hx-ffcalc commit
30f46ff663fe6d631a70b42d0399926aab06b943, specifically
``ffcalc/columnfuses.py`` and ``ffcalc/simulate.py``. The baseline is synthetic;
this test establishes format/replay compatibility, not field correctness,
electrical safety, or permission to write a fuse.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import xray_format_ir as ir

ROOT = Path(__file__).resolve().parents[1]
FFCALC_REVISION = "30f46ff663fe6d631a70b42d0399926aab06b943"
FFCALC_EXTERNAL = ROOT.parent / "research-sources" / "cmp170hx-ffcalc-2026-12-10"


def _record(chain: int, block: int, value: int) -> int:
    return (value << 16) | (block << 6) | chain


def _baseline(*, missing_row=None) -> ir.DumpIR:
    rows = {f"{index:03d}": "0x00000000" for index in range(512)}
    rows["006"] = "0x86500003"
    rows["007"] = "0x86500003"
    rows["048"] = "0x000fdfd6"
    rows["049"] = "0xa62fdfd6"
    rows["237"] = f"0x{_record(1, 23, 0x002F):08x}"
    rows["238"] = "0x000209c2"
    rows["239"] = "0x00080bc2"
    rows["240"] = "0x00c00c42"
    if missing_row is not None:
        rows.pop(f"{missing_row:03d}")
    return ir.parse_ffcalc_snapshot(
        {
            "sku": "8gb",
            "uuid": "GPU-format-only",
            "fingerprint": "synthetic",
            "source": "synthetic",
            "ff_rows": rows,
            "option_words": {},
            "info": {},
        }
    )


def _columns() -> list[dict]:
    # Native ffcalc 30f46ff emits these six entries for --column all.
    # The ECC writes see the prior DP write's row value, not the baseline.
    return (
        [
            {
                "group": "col_fp64",
                "name": "OPT_SM_SPEED_SELECT_DP_CONTROL",
                "row": row,
                "bit": 27,
                "delta_mask": 0x08000000,
                "before": 0x86500003,
                "after": 0x8E500003,
            }
            for row in (6, 7)
        ]
        + [
            {
                "group": "col_ecc",
                "name": "OPT_ECC_EN",
                "row": row,
                "bit": 28,
                "delta_mask": 0x10000000,
                "before": 0x8E500003,
                "after": 0x9E500003,
            }
            for row in (6, 7)
        ]
        + [
            {
                "group": "col_row_remap",
                "name": "OPT_ROW_REMAPPER_EN",
                "row": row,
                "bit": 5,
                "delta_mask": 0x20,
                "before": before,
                "after": after,
            }
            for row, before, after in (
                (48, 0x000FDFD6, 0x000FDFF6),
                (49, 0xA62FDFD6, 0xA62FDFF6),
            )
        ]
    )


def _plan() -> dict:
    # The FF record corresponds to the current producer's --only
    # nvlink_disable output on its synthetic blog sample.
    return {
        "sku": "8gb",
        "source": "synthetic",
        "uuid": "GPU-format-only",
        "fingerprint": "synthetic",
        "burn": [
            {
                "row": 241,
                "chain": 1,
                "block": 23,
                "old": "0x002f",
                "new": "0x0028",
                "record": f"0x{_record(1, 23, 0x0028):08x}",
                "fields": ["nvlink_disable"],
            }
        ],
        "column": _columns(),
        "targets": {
            "nvlink_disable": "0x0",
            "disable_gen3_speed_bit1": "0x0",
            "disable_gen3_speed_bit9": "0x0",
            "pcie_magic_gen4_dis": "0x0",
            "pcie_boot_gen23_dis": "0x0",
            "pcie_boot_gen3_dis": "0x0",
        },
        "analysis": {},
        "warnings": [],
        "incomplete": [],
    }


def _expected_post(baseline: ir.DumpIR) -> dict[int, int]:
    expected = dict(baseline.rows)
    expected[241] = _record(1, 23, 0x0028)
    expected[6] = 0x9E500003
    expected[7] = 0x9E500003
    expected[48] = 0x000FDFF6
    expected[49] = 0xA62FDFF6
    return expected


def _unqualified_reconfig_plan() -> dict:
    plan = _plan()
    plan["burn"] = [{
        "row": 241,
        "chain": 1,
        "block": 24,
        "old": "0x0000",
        "new": "0x0001",
        "record": f"0x{_record(1, 24, 1):08x}",
        "fields": ["tpc_reconfig_gpc0"],
    }]
    plan["column"] = []
    plan["targets"] = {}
    return plan


class FfcalcCurrentCompatibilityTests(unittest.TestCase):
    def test_optional_pinned_native_generator_and_simulator_differential(self):
        if not FFCALC_EXTERNAL.is_dir():
            self.skipTest("pinned external ffcalc source is absent")
        revision = subprocess.run(
            ["git", "-C", str(FFCALC_EXTERNAL), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
        if revision.returncode or revision.stdout.strip() != FFCALC_REVISION:
            self.skipTest("external ffcalc source is not at the pinned revision")
        baseline = _baseline()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "base.json"
            path.write_text(json.dumps(baseline.original), encoding="utf-8")
            script = (
                "import json,sys\n"
                "from ffcalc.dump import load_dump\n"
                "from ffcalc.generate import plan\n"
                "from ffcalc.simulate import simulate\n"
                "card=load_dump(sys.argv[1])\n"
                "native=plan(card,only=['nvlink_disable'],"
                "overrides={'nvlink_disable':0},column='all')\n"
                "result=simulate(card,native)\n"
                "print(json.dumps({'plan':native,'errors':result['errors'],"
                "'column':result['column']},sort_keys=True))\n"
            )
            completed = subprocess.run(
                [sys.executable, "-B", "-c", script, str(path)],
                cwd=FFCALC_EXTERNAL,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            native = json.loads(completed.stdout)
        self.assertEqual(native["errors"], [])
        self.assertEqual(native["plan"]["burn"], _plan()["burn"])
        self.assertEqual(native["plan"]["column"], _plan()["column"])
        self.assertEqual(native["plan"]["targets"], _plan()["targets"])
        self.assertEqual(native["plan"]["incomplete"], [])
        self.assertEqual(
            {int(row): value for row, value in native["column"]["rows_after"].items()},
            {6: 0x9E500003, 7: 0x9E500003, 48: 0x000FDFF6, 49: 0xA62FDFF6},
        )
        parsed = ir.parse_ffcalc_plan(
            native["plan"], baseline, _expected_post(baseline)
        )
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(parsed.post_rows, _expected_post(baseline))
        self.assertEqual(ir.replay_ff(parsed.post_rows)[(1, 23)] & 0x7, 0)
        self.assertFalse(parsed.authorization["execution_eligible"])

    def test_ffcalc_snapshot_numeric_grammar_matches_current_loader(self):
        source = dict(deepcopy(_baseline().original))
        source["ff_rows"]["0x0A"] = source["ff_rows"].pop("010")
        source["option_words"] = {"decimal": "010", "hex": "0X10"}
        source["info"] = {"decimal": "010"}
        parsed = ir.parse_ffcalc_snapshot(source)
        self.assertIn(10, parsed.rows)
        self.assertEqual(parsed.metadata["option_words"]["decimal"], 10)
        self.assertEqual(parsed.metadata["option_words"]["hex"], 16)
        for field in ("ff_rows", "option_words", "info"):
            with self.subTest(field=field):
                candidate = deepcopy(source)
                if field == "ff_rows":
                    candidate[field]["0b1010"] = candidate[field].pop("0x0A")
                else:
                    candidate[field]["binary"] = "0b10"
                with self.assertRaises(ir.FormatIRError):
                    ir.parse_ffcalc_snapshot(candidate)

    def test_column_numeric_grammar_matches_current_plan_loader(self):
        baseline = _baseline()
        source = _plan()
        source["column"][0]["row"] = "006"
        source["column"][0]["bit"] = "027"
        source["column"][0]["delta_mask"] = "0134217728"
        source["column"][0]["before"] = "02253389827"
        source["column"][0]["after"] = "02387607555"
        parsed = ir.parse_ffcalc_plan(source, baseline, _expected_post(baseline))
        self.assertEqual(parsed.column_writes[0].row, 6)
        self.assertEqual(parsed.column_writes[0].bit, 27)
        for field in ("row", "bit", "delta_mask", "before", "after"):
            with self.subTest(field=field):
                candidate = deepcopy(source)
                candidate["column"][0][field] = "0b10"
                with self.assertRaises(ir.FormatIRError):
                    ir.parse_ffcalc_plan(candidate, baseline)

    def test_cli_inspection_reports_both_physical_planes_without_authority(self):
        baseline = _baseline()
        source = json.dumps(_plan(), indent=2).encode("utf-8")
        expected = dict(baseline.original)
        expected["ff_rows"] = {
            f"{row:03d}": f"0x{value:08x}"
            for row, value in _expected_post(baseline).items()
        }
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "base.json").write_text(json.dumps(baseline.original))
            (directory / "post.json").write_text(json.dumps(expected))
            (directory / "plan.json").write_bytes(source)
            command = [
                sys.executable,
                str(ROOT / "170HX-XRAY.py"),
                "inspect-public-format",
                str(directory / "plan.json"),
                "--kind",
                "plan",
                "--variant",
                "ffcalc-plan-vcurrent",
                "--baseline",
                str(directory / "base.json"),
                "--baseline-variant",
                "ffcalc-snapshot-vcurrent",
                "--expected-post",
                str(directory / "post.json"),
                "--expected-post-variant",
                "ffcalc-snapshot-vcurrent",
                "--reemit",
                str(directory / "reemit.json"),
                "--output",
                str(directory / "inspection.json"),
            ]
            completed = subprocess.run(
                command, check=False, capture_output=True, text=True
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            inspection = json.loads((directory / "inspection.json").read_text())
            summary = inspection["inspection"]
            self.assertEqual(summary["record_count"], 1)
            self.assertEqual(summary["column_write_count"], 6)
            self.assertEqual(summary["post_known_rows"], 512)
            self.assertIn("B4", summary["roundtrip_levels"])
            self.assertFalse(inspection["authority_boundary"]["authorization"])
            self.assertEqual((directory / "reemit.json").read_bytes(), source)

    def test_ff_and_column_have_one_complete_physical_post_image(self):
        baseline = _baseline()
        plan = _plan()
        encoded = json.dumps(plan, indent=2).encode("utf-8")
        parsed = ir.parse_ffcalc_plan(encoded, baseline, _expected_post(baseline))
        self.assertIn("B0", parsed.roundtrip_levels)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(parsed.to_source_bytes(), encoded)
        self.assertEqual(parsed.post_rows, _expected_post(baseline))
        self.assertFalse(parsed.authorization["execution_eligible"])

    def test_half_pair_and_stale_or_reordered_column_are_refused(self):
        baseline = _baseline()
        for name, mutate in (
            ("half_pair", lambda p: p["column"].pop()),
            ("stale_before", lambda p: p["column"][2].update(before=0x86500003)),
            ("reordered", lambda p: p["column"].insert(0, p["column"].pop(2))),
            ("changed_after", lambda p: p["column"][0].update(after=0x9E500003)),
            ("unknown_group", lambda p: p["column"][0].update(group="unknown")),
        ):
            with self.subTest(name=name):
                candidate = _plan()
                mutate(candidate)
                with self.assertRaises(ir.FormatIRError):
                    ir.parse_ffcalc_plan(candidate, baseline)

    def test_column_requires_a_read_factory_row(self):
        with self.assertRaises(ir.FormatIRError):
            ir.parse_ffcalc_plan(_plan(), _baseline(missing_row=6))

    def test_incomplete_plan_cannot_claim_complete_target_equivalence(self):
        baseline = _baseline()
        candidate = _plan()
        candidate["incomplete"] = ["reconfig: readout absent"]
        parsed = ir.parse_ffcalc_plan(candidate, baseline, _expected_post(baseline))
        self.assertNotIn("B4", parsed.roundtrip_levels)
        self.assertIn("incomplete", " ".join(parsed.projection_losses).lower())
        self.assertEqual(parsed.original["incomplete"], candidate["incomplete"])

    def test_unqualified_reconfig_record_keeps_physical_replay_inspect_only(self):
        baseline = _baseline()
        expected = dict(baseline.rows)
        expected[241] = _record(1, 24, 1)
        parsed = ir.parse_ffcalc_plan(_unqualified_reconfig_plan(), baseline, expected)
        self.assertTrue(parsed.validation["complete_expected_post_match"])
        self.assertTrue(parsed.validation["unsupported_operation_grammar"])
        self.assertTrue(parsed.validation["reconfig_record_present"])
        self.assertFalse(parsed.validation["reconfig_card_specific_eligibility_checked"])
        self.assertNotIn("B4", parsed.roundtrip_levels)
        self.assertIn("RECONFIG", " ".join(parsed.projection_losses))
        self.assertFalse(parsed.authorization["execution_eligible"])

    def test_ffcalc_iff_bit_baseline_refuses_false_b4_parity(self):
        # A complete physical snapshot can contain an IFF command or an
        # all-ones invalidated word. The pinned ffcalc replay rejects both;
        # the generic cross-producer FF replay deliberately has other rules.
        for value in (0x00000020, 0xFFFFFFFF):
            with self.subTest(row_value=f"0x{value:08x}"):
                source = deepcopy(_baseline().original)
                source["ff_rows"]["300"] = f"0x{value:08x}"
                baseline = ir.parse_ffcalc_snapshot(source)
                self.assertEqual(baseline.rows[300], value)
                with self.assertRaisesRegex(
                    ir.FormatIRError, "ffcalc native FF replay rejects IFF-bit row"
                ):
                    ir.parse_ffcalc_plan(
                        {"burn": [], "column": [], "targets": {}, "incomplete": []},
                        baseline,
                        dict(baseline.rows),
                    )

    def test_optional_native_ffcalc_replay_rejects_same_iff_rows(self):
        if not FFCALC_EXTERNAL.is_dir():
            self.skipTest("pinned external ffcalc source is absent")
        revision = subprocess.run(
            ["git", "-C", str(FFCALC_EXTERNAL), "rev-parse", "HEAD"],
            check=False, capture_output=True, text=True,
        )
        if revision.returncode or revision.stdout.strip() != FFCALC_REVISION:
            self.skipTest("external ffcalc source is not at the pinned revision")
        script = (
            "import sys\n"
            "from ffcalc.ffrecord import replay\n"
            "replay({300: int(sys.argv[1], 0)})\n"
        )
        for value in (0x00000020, 0xFFFFFFFF):
            with self.subTest(row_value=f"0x{value:08x}"):
                native = subprocess.run(
                    [sys.executable, "-B", "-c", script, f"0x{value:08x}"],
                    cwd=FFCALC_EXTERNAL,
                    check=False, capture_output=True, text=True,
                )
                self.assertNotEqual(native.returncode, 0)
                self.assertIn("not an FF record (IFF bit set)", native.stderr)

    def test_optional_native_simulator_rejects_unqualified_reconfig_record(self):
        if not FFCALC_EXTERNAL.is_dir():
            self.skipTest("pinned external ffcalc source is absent")
        revision = subprocess.run(
            ["git", "-C", str(FFCALC_EXTERNAL), "rev-parse", "HEAD"],
            check=False, capture_output=True, text=True,
        )
        if revision.returncode or revision.stdout.strip() != FFCALC_REVISION:
            self.skipTest("external ffcalc source is not at the pinned revision")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            snapshot = directory / "snapshot.json"
            plan_file = directory / "plan.json"
            snapshot.write_text(json.dumps(_baseline().original), encoding="utf-8")
            plan_file.write_text(
                json.dumps(_unqualified_reconfig_plan()), encoding="utf-8"
            )
            script = (
                "import json,sys\n"
                "from ffcalc.dump import load_dump\n"
                "from ffcalc.simulate import simulate\n"
                "card=load_dump(sys.argv[1])\n"
                "with open(sys.argv[2],encoding='utf-8') as f: plan=json.load(f)\n"
                "print(json.dumps(simulate(card,plan)['errors']))\n"
            )
            native = subprocess.run(
                [sys.executable, "-B", "-c", script, str(snapshot), str(plan_file)],
                cwd=FFCALC_EXTERNAL, check=False, capture_output=True, text=True,
            )
        self.assertEqual(native.returncode, 0, native.stderr)
        self.assertTrue(
            any(
                "RECONFIG" in error and "snapshot cannot check it" in error
                for error in json.loads(native.stdout)
            ),
            native.stdout,
        )


if __name__ == "__main__":
    unittest.main()
