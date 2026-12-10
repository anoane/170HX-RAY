#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bound the current ffcalc target declarations independently of row replay."""

import json
import random
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

import xray_format_ir as ir


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT.parent / "research-sources" / "cmp170hx-ffcalc-2026-12-10"
PIN = "30f46ff663fe6d631a70b42d0399926aab06b943"


def record(chain, block, data):
    return (data << 16) | (block << 6) | chain


def fixture():
    rows = {index: 0 for index in range(512)}
    rows[222] = record(1, 23, 0x002F)
    dump = {
        "sku": "8gb",
        "uuid": "GPU-synthetic",
        "fingerprint": "synthetic",
        "ff_rows": {str(row): "0x%08X" % value for row, value in rows.items()},
        "info": {},
        "option_words": {},
    }
    plan = {
        "uuid": "GPU-synthetic",
        "fingerprint": "synthetic",
        "burn": [
            {
                "row": 223,
                "chain": 1,
                "block": 23,
                "old": "0x002F",
                "new": "0x0028",
                "record": "0x%08X" % record(1, 23, 0x0028),
                "fields": ["nvlink_disable"],
            }
        ],
        "column": [],
        "targets": {"nvlink_disable": "0x0", "sys_pipe_disable": "0x2"},
        "incomplete": [],
    }
    post = dict(rows)
    post[223] = record(1, 23, 0x0028)
    return dump, plan, post


def blank_field_fixture(chain, block, after, fields, targets):
    dump, _, rows = fixture()
    dump["ff_rows"]["222"] = "0x00000000"
    rows[222] = record(chain, block, after)
    rows[223] = 0
    plan = {
        "burn": [
            {
                "row": 222,
                "chain": chain,
                "block": block,
                "old": "0x0000",
                "new": "0x%04X" % after,
                "record": "0x%08X" % rows[222],
                "fields": fields,
            }
        ],
        "targets": targets,
        "column": [],
        "incomplete": [],
    }
    return dump, plan, rows


class FFCalcDeclaredFieldTests(unittest.TestCase):
    def _pinned_native(self):
        if not NATIVE.is_dir():
            self.skipTest("pinned producer checkout is absent")
        revision = subprocess.run(
            ["git", "-C", str(NATIVE), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        if revision.returncode or revision.stdout.strip() != PIN:
            self.skipTest("pinned producer checkout revision is absent")

    def test_exact_physical_post_and_declared_targets_are_separate(self):
        dump, plan, post = fixture()
        parsed = ir.parse_ffcalc_plan(plan, ir.parse_ffcalc_snapshot(dump), post)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertTrue(parsed.validation["declared_target_values_verified"])
        self.assertTrue(parsed.validation["declared_record_field_overlap_verified"])
        self.assertFalse(parsed.validation["emitter_field_list_complete_verified"])
        self.assertEqual(
            parsed.validation["declared_target_values"]["nvlink_disable"]["replayed"],
            "0x0",
        )
        self.assertFalse(parsed.authorization["execution_eligible"])

        wrong = deepcopy(plan)
        wrong["targets"]["nvlink_disable"] = "0x1"
        with self.assertRaisesRegex(ir.FormatIRError, "native simulation rejects"):
            ir.parse_ffcalc_plan(wrong, ir.parse_ffcalc_snapshot(dump), post)

        pending = deepcopy(plan)
        pending["targets"]["fbp_disable"] = "0x1"
        checked = ir.parse_ffcalc_plan(pending, ir.parse_ffcalc_snapshot(dump), post)
        self.assertIn("B4", checked.roundtrip_levels)
        self.assertFalse(checked.validation["declared_target_values_verified"])
        self.assertIn("fbp_disable", checked.validation["pending_declared_targets"])
        self.assertIn("remain pending", " ".join(checked.projection_losses))

    def test_unknown_target_and_irrelevant_field_attribution_are_losses(self):
        dump, plan, post = fixture()
        plan["targets"]["fictional_feature"] = "0x1"
        plan["burn"][0]["fields"].append("fbp_disable")
        checked = ir.parse_ffcalc_plan(plan, ir.parse_ffcalc_snapshot(dump), post)
        self.assertIn("B4", checked.roundtrip_levels)
        self.assertFalse(checked.validation["declared_target_values_verified"])
        self.assertFalse(checked.validation["declared_record_field_overlap_verified"])
        self.assertIn("fictional_feature", checked.validation["unknown_declared_targets"])
        self.assertTrue(
            any("fbp_disable has no changed bit" in entry for entry in checked.validation["unbound_record_fields"])
        )

    def test_listed_field_overlap_does_not_prove_emitter_completeness(self):
        dump, plan, post = blank_field_fixture(
            1,
            23,
            0x0011,
            ["nvlink_disable"],
            {"nvlink_disable": "0x1", "sys_pipe_disable": "0x1"},
        )
        checked = ir.parse_ffcalc_plan(plan, ir.parse_ffcalc_snapshot(dump), post)
        self.assertIn("B4", checked.roundtrip_levels)
        self.assertTrue(checked.validation["declared_target_values_verified"])
        self.assertTrue(checked.validation["declared_record_field_overlap_verified"])
        self.assertFalse(checked.validation["emitter_field_list_complete_verified"])

    def test_pinned_registry_and_bit_decoder_match_native_source(self):
        self._pinned_native()
        script = (
            "import json\n"
            "from ffcalc.optionmap import FIELDS,decode_field\n"
            "spec={f.key:[f.chain,f.bit,f.width] for f in FIELDS}\n"
            "opt_in=sorted(f.key for f in FIELDS if f.opt_in)\n"
            "blocks={1:{23:0x002F},2:{46:0xA000,47:0x0059,49:0x00E4,78:0xDB6D}}\n"
            "decoded={f.key:decode_field(blocks,f) for f in FIELDS}\n"
            "print(json.dumps({'spec':spec,'decoded':decoded,'opt_in':opt_in},sort_keys=True))\n"
        )
        native = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=NATIVE,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(native.returncode, 0, native.stderr)
        reference = json.loads(native.stdout)
        self.assertEqual(
            {name: list(value) for name, value in ir._FFCALC_TARGET_FIELDS.items()},
            reference["spec"],
        )
        self.assertEqual(sorted(ir._FFCALC_OPT_IN_FIELDS), reference["opt_in"])
        state = {
            (chain, block): value
            for chain, blocks in {
                1: {23: 0x002F},
                2: {46: 0xA000, 47: 0x0059, 49: 0x00E4, 78: 0xDB6D},
            }.items()
            for block, value in blocks.items()
        }
        self.assertEqual(
            {
                name: ir._extract_ff_bits(state, *specification)
                for name, specification in ir._FFCALC_TARGET_FIELDS.items()
            },
            reference["decoded"],
        )

    def test_native_simulation_distinguishes_match_error_and_pending(self):
        self._pinned_native()
        dump, plan, post = fixture()
        wrong = deepcopy(plan)
        wrong["targets"]["nvlink_disable"] = "0x1"
        pending = deepcopy(plan)
        pending["targets"]["fbp_disable"] = "0x1"
        script = (
            "import json,sys\n"
            "from ffcalc.simulate import simulate\n"
            "payload=json.load(sys.stdin)\n"
            "dump=payload['dump']\n"
            "dump['ff_rows']={int(k):int(v,16) for k,v in dump['ff_rows'].items()}\n"
            "results=[simulate(dump,plan) for plan in payload['plans']]\n"
            "print(json.dumps([{'errors':r['errors'],'pending':r['pending']} "
            "for r in results]))\n"
        )
        native = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=NATIVE,
            input=json.dumps({"dump": dump, "plans": [plan, wrong, pending]}),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(native.returncode, 0, native.stderr)
        cases = json.loads(native.stdout)
        self.assertEqual(cases[0], {"errors": [], "pending": []})
        self.assertTrue(any("nvlink_disable" in item for item in cases[1]["errors"]))
        self.assertEqual(cases[1]["pending"], [])
        self.assertEqual(cases[2], {"errors": [], "pending": ["fbp_disable"]})
        baseline = ir.parse_ffcalc_snapshot(dump)
        self.assertTrue(
            ir.parse_ffcalc_plan(plan, baseline, post)
            .validation["declared_target_values_verified"]
        )
        with self.assertRaises(ir.FormatIRError):
            ir.parse_ffcalc_plan(wrong, baseline, post)
        self.assertEqual(
            ir.parse_ffcalc_plan(pending, baseline, post)
            .validation["pending_declared_targets"],
            ("fbp_disable",),
        )

    def test_native_rejects_non_opt_in_collateral_and_new_fb_geometry_break(self):
        self._pinned_native()
        cases = [
            blank_field_fixture(1, 23, 0x0001, [], {}),
            blank_field_fixture(1, 19, 0x0008, ["fbp_disable"], {"fbp_disable": "0x1"}),
        ]
        script = (
            "import json,sys\n"
            "from ffcalc.simulate import simulate\n"
            "out=[]\n"
            "for dump,plan in json.load(sys.stdin):\n"
            " dump['ff_rows']={int(k):int(v,16) for k,v in dump['ff_rows'].items()}\n"
            " result=simulate(dump,plan)\n"
            " out.append(result['errors'])\n"
            "print(json.dumps(out))\n"
        )
        native = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=NATIVE,
            input=json.dumps([[dump, plan] for dump, plan, _post in cases]),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(native.returncode, 0, native.stderr)
        native_errors = json.loads(native.stdout)
        self.assertTrue(any("collateral change" in item for item in native_errors[0]))
        self.assertTrue(any("FB disable words" in item for item in native_errors[1]))
        for dump, plan, post in cases:
            with self.subTest(plan=plan):
                with self.assertRaisesRegex(
                    ir.FormatIRError, "collateral field changes|FB disable geometry"
                ):
                    ir.parse_ffcalc_plan(plan, ir.parse_ffcalc_snapshot(dump), post)

    def test_seeded_one_record_native_acceptance_differential(self):
        self._pinned_native()
        rng = random.Random(17010211)
        blocks = sorted(
            {
                (chain, (bit + offset) // 16)
                for chain, bit, width in ir._FFCALC_TARGET_FIELDS.values()
                for offset in range(width)
                if not (chain == 1 and 24 <= (bit + offset) // 16 <= 28)
            }
        )
        cases = []
        for _attempt in range(240):
            chain, block = rng.choice(blocks)
            new = 1 << rng.randrange(16)
            changed = [
                name
                for name, (field_chain, field_bit, field_width)
                in ir._FFCALC_TARGET_FIELDS.items()
                if field_chain == chain
                and any(
                    position // 16 == block and new & (1 << (position % 16))
                    for position in range(field_bit, field_bit + field_width)
                )
            ]
            declared = changed if rng.randrange(3) else changed[:1]
            if rng.randrange(7) == 0:
                declared = []
            state = {(chain, block): new}
            targets = {
                name: "0x%X" % ir._extract_ff_bits(
                    state, *ir._FFCALC_TARGET_FIELDS[name]
                )
                for name in declared
            }
            if targets and rng.randrange(9) == 0:
                targets[rng.choice(list(targets))] = "0xFFFFFFFF"
            cases.append((chain, block, new, declared, targets))
        script = (
            "import json,sys\n"
            "from ffcalc.simulate import simulate\n"
            "out=[]\n"
            "for chain,block,new,fields,targets in json.load(sys.stdin):\n"
            " rows={i:0 for i in range(512)}\n"
            " dump={'sku':'8gb','ff_rows':rows,'info':{},'option_words':{}}\n"
            " encoded=(new<<16)|(block<<6)|chain\n"
            " plan={'burn':[{'row':222,'chain':chain,'block':block,'old':'0x0',"
            "'new':hex(new),'record':hex(encoded),'fields':fields}],"
            "'targets':targets,'column':[],'incomplete':[]}\n"
            " out.append(not simulate(dump,plan)['errors'])\n"
            "print(json.dumps(out))\n"
        )
        native = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=NATIVE,
            input=json.dumps(cases),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(native.returncode, 0, native.stderr)
        native_accepts = json.loads(native.stdout)
        self.assertEqual(len(native_accepts), len(cases))
        rows = {index: 0 for index in range(512)}
        dump = {
            "sku": "8gb",
            "ff_rows": {str(row): "0x00000000" for row in rows},
            "info": {},
            "option_words": {},
        }
        baseline = ir.parse_ffcalc_snapshot(dump)
        for case, native_accepts_case in zip(cases, native_accepts):
            chain, block, new, declared, targets = case
            encoded = record(chain, block, new)
            plan = {
                "burn": [
                    {
                        "row": 222,
                        "chain": chain,
                        "block": block,
                        "old": "0x0",
                        "new": hex(new),
                        "record": hex(encoded),
                        "fields": declared,
                    }
                ],
                "targets": targets,
                "column": [],
                "incomplete": [],
            }
            post = dict(rows)
            post[222] = encoded
            with self.subTest(case=case):
                try:
                    parsed = ir.parse_ffcalc_plan(plan, baseline, post)
                    xray_accepts = "B4" in parsed.roundtrip_levels
                except ir.FormatIRError:
                    xray_accepts = False
                self.assertEqual(xray_accepts, native_accepts_case)

    def test_seeded_two_record_native_acceptance_differential(self):
        self._pinned_native()
        rng = random.Random(17010212)
        blocks = sorted(
            {
                (chain, (bit + offset) // 16)
                for chain, bit, width in ir._FFCALC_TARGET_FIELDS.values()
                for offset in range(width)
                if not (chain == 1 and 24 <= (bit + offset) // 16 <= 28)
            }
        )
        cases = []
        for _attempt in range(300):
            pair = rng.sample(blocks, 2)
            values = [1 << rng.randrange(16) for _ in pair]
            state = {
                (chain, block): value
                for (chain, block), value in zip(pair, values)
            }
            fields = []
            names = set()
            for (chain, block), value in zip(pair, values):
                declared = [
                    name
                    for name, (field_chain, field_bit, field_width)
                    in ir._FFCALC_TARGET_FIELDS.items()
                    if field_chain == chain
                    and any(
                        position // 16 == block
                        and value & (1 << (position % 16))
                        for position in range(field_bit, field_bit + field_width)
                    )
                ]
                if rng.randrange(6) == 0:
                    declared = []
                fields.append(declared)
                names.update(declared)
            targets = {
                name: "0x%X" % ir._extract_ff_bits(
                    state, *ir._FFCALC_TARGET_FIELDS[name]
                )
                for name in sorted(names)
            }
            if targets and rng.randrange(11) == 0:
                targets[rng.choice(list(targets))] = "0xFFFFFFFF"
            cases.append((pair, values, fields, targets))
        script = (
            "import json,sys\n"
            "from ffcalc.simulate import simulate\n"
            "out=[]\n"
            "for pair,values,field_lists,targets in json.load(sys.stdin):\n"
            " rows={i:0 for i in range(512)}\n"
            " dump={'sku':'8gb','ff_rows':rows,'info':{},'option_words':{}}\n"
            " burn=[]\n"
            " for index,((chain,block),new,fields) in enumerate(zip(pair,values,field_lists)):\n"
            "  encoded=(new<<16)|(block<<6)|chain\n"
            "  burn.append({'row':222+index,'chain':chain,'block':block,"
            "'old':'0x0','new':hex(new),'record':hex(encoded),'fields':fields})\n"
            " out.append(not simulate(dump,{'burn':burn,'targets':targets,"
            "'column':[],'incomplete':[]})['errors'])\n"
            "print(json.dumps(out))\n"
        )
        native = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=NATIVE,
            input=json.dumps(cases),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(native.returncode, 0, native.stderr)
        native_accepts = json.loads(native.stdout)
        self.assertEqual(len(native_accepts), len(cases))
        rows = {index: 0 for index in range(512)}
        baseline = ir.parse_ffcalc_snapshot(
            {
                "sku": "8gb",
                "ff_rows": {str(row): "0x00000000" for row in rows},
                "info": {},
                "option_words": {},
            }
        )
        for case, native_accepts_case in zip(cases, native_accepts):
            pair, values, fields, targets = case
            burn = []
            post = dict(rows)
            for index, ((chain, block), new, declared) in enumerate(
                zip(pair, values, fields)
            ):
                encoded = record(chain, block, new)
                burn.append(
                    {
                        "row": 222 + index,
                        "chain": chain,
                        "block": block,
                        "old": "0x0",
                        "new": hex(new),
                        "record": hex(encoded),
                        "fields": declared,
                    }
                )
                post[222 + index] = encoded
            plan = {"burn": burn, "targets": targets, "column": [], "incomplete": []}
            with self.subTest(case=case):
                try:
                    parsed = ir.parse_ffcalc_plan(plan, baseline, post)
                    xray_accepts = "B4" in parsed.roundtrip_levels
                except ir.FormatIRError:
                    xray_accepts = False
                self.assertEqual(xray_accepts, native_accepts_case)


if __name__ == "__main__":
    unittest.main()
