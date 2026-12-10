# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned ga100-ff-tools declared-field replay, not defect or hardware proof."""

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
NATIVE = ROOT.parent / "research-sources" / "kprinssu-ga100-ff-tools"
NATIVE_REVISION = "594e83ddd336469aea303d466d0c1d2a1edb2d05"


def _word(chain: int, block: int, data: int) -> int:
    return (data << 16) | (block << 6) | chain


def _dump() -> dict:
    first = _word(1, 7, 0x1234)
    rows = []
    for row in range(512):
        value = first if row == 222 else 0
        rows.append(
            {
                "row": row,
                "raw": "0x%08X" % value,
                "record": (
                    {"chain": 1, "iff": 0, "block": 7, "data": 0x1234}
                    if row == 222
                    else None
                ),
            }
        )
    return {
        "rows": rows,
        "blank_rows": [row for row in range(512) if row != 222],
        "read_errors": [],
        "chains": {"1": {"7": "0x1234"}},
    }


def _plans(baseline: ir.DumpIR) -> dict[str, dict]:
    last, fingerprint = ir._ga100_ff_tools_fingerprint(dict(baseline.rows))
    common = {
        "card": "test",
        "source_dump": "dump.json",
        "source_defects": "defects.json",
        "baseline": {"last_row": last, "fingerprint": fingerprint},
        "unchanged_fields": {
            "OPT_SYS_PIPE_DISABLE": "0x0",
            "OPT_PCIE_DEVIDA": "0x0",
            "OPT_PCIE_DEVIDB": "0x0",
        },
    }
    sm_fields = {
        name: ("0x1" if name == "OPT_FBIO_DISABLE" else "0x0")
        for name, _, _, _ in ir.GA100_FF_TOOLS_SM_HBM_FIELDS
    }
    sm_hbm = {
        **deepcopy(common),
        "mode": "sm_hbm",
        "order": 1,
        "records": [
            {
                "row": 223,
                "chain": 1,
                "block": 5,
                "old_data": "0x0000",
                "new_data": "0x0008",
                "encoded": "0x%08X" % _word(1, 5, 8),
                "sets_bits": "0x0008",
            },
            {
                "row": 224,
                "chain": 1,
                "block": 7,
                "old_data": "0x1234",
                "new_data": "0x0000",
                "encoded": "0x%08X" % _word(1, 7, 0),
            },
        ],
        "expect_fields": sm_fields,
    }
    nvlink = {
        **deepcopy(common),
        "mode": "nvlink",
        "order": 3,
        "records": [
            {
                "row": 225,
                "chain": 1,
                "block": 23,
                "old_data": "0x0000",
                "new_data": "0x0003",
                "encoded": "0x%08X" % _word(1, 23, 3),
                "sets_bits": "0x0003",
            },
        ],
        "expect_fields": {"OPT_NVLINK_DISABLE": "0x3"},
    }
    return {"sm_hbm": sm_hbm, "nvlink": nvlink}


def _expected_rows(base: ir.DumpIR, plan: dict) -> dict[int, int]:
    post = dict(base.rows)
    for record in plan["records"]:
        post[record["row"]] = int(record["encoded"], 16)
    return post


class Ga100ToolsDeclaredFieldsTests(unittest.TestCase):
    def setUp(self):
        self.dump = _dump()
        self.base = ir.parse_cmpglitch_dump(self.dump, "ga100-ff-tools")
        self.plans = _plans(self.base)

    def test_complete_native_shaped_sm_hbm_and_nvlink_declarations(self):
        for mode, plan in self.plans.items():
            with self.subTest(mode=mode):
                parsed = ir.parse_ga100_ff_tools_plan(
                    plan, self.base, _expected_rows(self.base, plan)
                )
                self.assertIn("B4", parsed.roundtrip_levels)
                self.assertTrue(
                    parsed.validation["native_declared_fields_replay_verified"]
                )
                self.assertTrue(
                    parsed.validation["native_unchanged_fields_replay_verified"]
                )
                self.assertTrue(parsed.validation["native_sets_bits_shape_verified"])
                self.assertTrue(parsed.validation["native_declared_encoding_verified"])
                self.assertFalse(
                    parsed.validation["native_derivation_targets_verified"]
                )

    def test_contradictory_declared_fields_and_bit_delta_are_refused(self):
        for name, mutate, message in (
            (
                "hbm target",
                lambda p: p["expect_fields"].update(OPT_FBIO_DISABLE="0x0"),
                "expected field OPT_FBIO_DISABLE differs",
            ),
            (
                "unknown target",
                lambda p: p["expect_fields"].update(UNKNOWN="0x1"),
                "unknown expected field",
            ),
            (
                "unchanged identity",
                lambda p: p["unchanged_fields"].update(OPT_PCIE_DEVIDA="0x1"),
                "unchanged field OPT_PCIE_DEVIDA differs",
            ),
            (
                "sets bits",
                lambda p: p["records"][0].update(sets_bits="0x0001"),
                "sets_bits differs",
            ),
        ):
            with self.subTest(name=name):
                plan = deepcopy(self.plans["sm_hbm"])
                mutate(plan)
                with self.assertRaisesRegex(ir.FormatIRError, message):
                    ir.parse_ga100_ff_tools_plan(plan, self.base)

    def test_missing_declarations_are_explicit_losses_not_invented_targets(self):
        plan = deepcopy(self.plans["sm_hbm"])
        plan.pop("expect_fields")
        plan["unchanged_fields"].pop("OPT_PCIE_DEVIDB")
        plan["records"][0].pop("sets_bits")
        parsed = ir.parse_ga100_ff_tools_plan(
            plan, self.base, _expected_rows(self.base, plan)
        )
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertFalse(parsed.validation["native_declared_fields_replay_verified"])
        self.assertFalse(parsed.validation["native_unchanged_fields_replay_verified"])
        self.assertFalse(parsed.validation["native_sets_bits_shape_verified"])
        self.assertTrue(
            any("expect_fields" in text for text in parsed.projection_losses)
        )
        self.assertTrue(
            any("unchanged_fields" in text for text in parsed.projection_losses)
        )
        self.assertTrue(any("sets_bits" in text for text in parsed.projection_losses))
        self.assertFalse(parsed.validation["native_declared_encoding_verified"])

    def test_numeric_equivalence_does_not_claim_native_emitter_spelling(self):
        for name, mutate in (
            (
                "expected field integer",
                lambda p: p["expect_fields"].update(OPT_FBIO_DISABLE=1),
            ),
            (
                "unchanged field integer",
                lambda p: p["unchanged_fields"].update(OPT_PCIE_DEVIDA=0),
            ),
            (
                "set bits integer",
                lambda p: p["records"][0].update(sets_bits=8),
            ),
            (
                "set bits unpadded",
                lambda p: p["records"][0].update(sets_bits="0x8"),
            ),
            (
                "field leading zero",
                lambda p: p["expect_fields"].update(OPT_FBIO_DISABLE="0x01"),
            ),
        ):
            with self.subTest(name=name):
                plan = deepcopy(self.plans["sm_hbm"])
                mutate(plan)
                parsed = ir.parse_ga100_ff_tools_plan(
                    plan, self.base, _expected_rows(self.base, plan)
                )
                self.assertIn("B4", parsed.roundtrip_levels)
                self.assertTrue(
                    parsed.validation["native_declared_fields_replay_verified"]
                )
                self.assertFalse(parsed.validation["native_declared_encoding_verified"])
                self.assertTrue(
                    any(
                        "declaration encoding" in loss
                        for loss in parsed.projection_losses
                    )
                )

    def test_pinned_native_derive_emits_matching_declared_fields(self):
        if not NATIVE.is_dir():
            self.skipTest("pinned ga100-ff-tools source is absent")
        revision = subprocess.run(
            ["git", "-C", str(NATIVE), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
        if revision.returncode or revision.stdout.strip() != NATIVE_REVISION:
            self.skipTest("ga100-ff-tools checkout is not the pinned revision")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            dump_path = directory / "dump.json"
            defects_path = directory / "defects.json"
            dump_path.write_text(json.dumps(self.dump), encoding="utf-8")
            script = (
                "import json,sys,types\n"
                "from planner.ffcard import derive,SM_HBM,NVLINK\n"
                "regs=[{'name':f[4],'value':'0x0'} for f in SM_HBM+NVLINK]\n"
                "regs[0]['value']='0x1'\n"
                "regs[-1]['value']='0x3'\n"
                "json.dump({'registers':regs},open(sys.argv[2],'w'))\n"
                "raise SystemExit(derive(types.SimpleNamespace(dump=sys.argv[1],"
                "defects=sys.argv[2],card='test',plans=['sm_hbm','nvlink'],"
                "skip_rows=0,out_dir=sys.argv[3],force=False)))\n"
            )
            native = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    script,
                    str(dump_path),
                    str(defects_path),
                    temporary,
                ],
                cwd=NATIVE,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(native.returncode, 0, native.stderr)
            for mode in ("sm_hbm", "nvlink"):
                plan = json.loads(
                    (directory / ("test_plan_%s.json" % mode)).read_text()
                )
                expected = self.plans[mode]
                self.assertEqual(plan["records"], expected["records"])
                self.assertEqual(plan["expect_fields"], expected["expect_fields"])
                self.assertEqual(plan["unchanged_fields"], expected["unchanged_fields"])
                parsed = ir.parse_ga100_ff_tools_plan(
                    plan, self.base, _expected_rows(self.base, plan)
                )
                self.assertTrue(
                    parsed.validation["native_declared_fields_replay_verified"]
                )
                self.assertTrue(
                    parsed.validation["native_declared_encoding_verified"]
                )
                self.assertFalse(
                    parsed.validation["native_derivation_targets_verified"]
                )


if __name__ == "__main__":
    unittest.main()
