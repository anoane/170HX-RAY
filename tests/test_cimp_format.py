# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only CiMP format checks using MIT-licensed upstream synthetic data.

The two retained fixtures came from darkmaniac7/cmp170hx-8gb-vfi-tools at
ea2878da973e41f5e5006a3214693eb108fc13f9, tests/burn_fixtures/.
They demonstrate format compatibility only; no physical action is qualified.
"""

from __future__ import annotations

import hashlib
import json
import unittest
from copy import deepcopy
from pathlib import Path
from typing import Any

from xray_cimp_format import parse_cimp_fuseplan
from xray_format_ir import DumpIR, FormatIRError

FIXTURES = Path(__file__).with_name("fixtures") / "cimp_ea2878d"


def _native_pair():
    raw_plan = (FIXTURES / "synth-plan.json").read_bytes()
    plan = json.loads(raw_plan)
    snap = json.loads((FIXTURES / "synth-snap.json").read_bytes())
    rows = {index: int(value, 0) for index, value in enumerate(snap["rows"])}
    baseline = DumpIR("cimp", "vfi-snap", rows, (), snap, ("B1", "B2"))
    return raw_plan, plan, baseline


def _synthetic_post(plan, baseline):
    # Frozen synthetic fixture result.  This is physical-row parity, not a
    # separate native producer semantic or feature-effect validation.
    post = dict(baseline.rows)
    for operation in plan["burn"]:
        post[operation["row"]] = int(operation["record"], 0)
    image = b"".join(post[row].to_bytes(4, "little") for row in range(512))
    assert hashlib.sha256(image).hexdigest() == (
        "7ad2c035a1845b399547efad492fb63a2e4a2f9d3d10a3220f0afe2fd433cdbd"
    )
    return post


class CiMPFormatTests(unittest.TestCase):
    def test_december_column_policy_is_reported_without_rewriting_old_bytes(self):
        _raw, template, original = _native_pair()
        rows = dict(original.rows)
        for row in (6, 7, 48, 49):
            rows[row] = 0
        baseline = DumpIR("cimp", "synthetic", rows, (), {}, ("B1", "B2"))
        plan = deepcopy(template)
        plan["order"] = (
            "compute (chain 1 block 8 last), memory (chain 1 block 19 last), "
            "PCIe, NVDEC, NVJPG/OFA, SYS_PIPE, speed_select, reconfig, "
            "NVLink, a100_devid (+ one-shot column_writes)"
        )
        remap = [
            {
                "group": "col_row_remap", "name": "OPT_ROW_REMAPPER_EN",
                "row": row, "bit": 5, "delta_mask": "0x20",
                "before": "0x0", "after": "0x20",
            }
            for row in (48, 49)
        ]
        plan["groups"] = [*template["groups"], "col_row_remap"]
        plan["allow_red_groups"] = ["col_row_remap"]
        plan["column_writes"] = remap
        remap_only = parse_cimp_fuseplan(plan, baseline)
        self.assertIn("B3", remap_only.roundtrip_levels)
        self.assertFalse(remap_only.validation["cimp_d7a2332_column_policy_compatible"])
        self.assertIn("col_row_remap", " ".join(
            remap_only.validation["cimp_d7a2332_column_policy_refusals"]
        ))
        self.assertFalse(remap_only.authorization["execution_eligible"])

        ecc = [
            {
                "group": "col_ecc", "name": "OPT_ECC_EN",
                "row": row, "bit": 28, "delta_mask": "0x10000000",
                "before": "0x0", "after": "0x10000000",
            }
            for row in (6, 7)
        ]
        combined = deepcopy(plan)
        combined["groups"] = [*template["groups"], "col_ecc", "col_row_remap"]
        combined["allow_red_groups"] = ["col_ecc", "col_row_remap"]
        combined["column_writes"] = ecc + remap
        both = parse_cimp_fuseplan(combined, baseline)
        self.assertTrue(both.validation["cimp_d7a2332_column_policy_compatible"])
        self.assertEqual(both.validation["cimp_d7a2332_column_policy_refusals"], [])

        locked_rows = dict(rows)
        locked_rows[6] = 1 << 29
        locked = DumpIR("cimp", "locked", locked_rows, (), {}, ("B1", "B2"))
        locked_remap = parse_cimp_fuseplan(plan, locked)
        self.assertFalse(
            locked_remap.validation["cimp_d7a2332_column_policy_compatible"]
        )
        self.assertIn("control bit 29", " ".join(
            locked_remap.validation["cimp_d7a2332_column_policy_refusals"]
        ))

    def test_upstream_fixture_and_complete_post(self):
        raw, plan, baseline = _native_pair()
        parsed = parse_cimp_fuseplan(raw, baseline)
        self.assertEqual(parsed.to_source_bytes(), raw)
        self.assertEqual(parsed.roundtrip_levels, ("B0", "B1", "B3"))
        self.assertEqual(len(parsed.records), len(plan["burn"]))
        self.assertFalse(parsed.validation["producer_targets_verified"])
        self.assertFalse(parsed.authorization["execution_eligible"])
        post = _synthetic_post(plan, baseline)
        with_post = parse_cimp_fuseplan(raw, baseline, post)
        self.assertEqual(with_post.post_rows, post)
        self.assertIn("B4", with_post.roundtrip_levels)

    def test_object_input_obeys_the_same_json_grammar_as_source_bytes(self):
        raw, plan, baseline = _native_pair()
        post = _synthetic_post(plan, baseline)
        # The pinned producer's analysis values are JSON integers. Previously
        # an in-memory NaN earned B1/B4 but serialized to invalid JSON that the
        # byte-input path refused on re-import.
        for value in (float("nan"), float("inf"), 7.5):
            mutant = deepcopy(plan)
            mutant["analysis"]["sm_count"] = value
            with self.subTest(value=value), self.assertRaisesRegex(
                FormatIRError, "strict JSON|floating-point JSON"
            ):
                parse_cimp_fuseplan(mutant, baseline, post)
        for key, mutation in ((7, "coerced key"), ("future", (1, 2))):
            mutant = deepcopy(plan)
            mutant[key] = mutation
            with self.subTest(key=key), self.assertRaisesRegex(
                FormatIRError, "strict JSON|changes when encoded"
            ):
                parse_cimp_fuseplan(mutant, baseline, post)
        imported = parse_cimp_fuseplan(plan, baseline, post)
        self.assertIn("B4", imported.roundtrip_levels)
        self.assertEqual(imported.to_source_document(), plan)
        self.assertEqual(json.loads(imported.to_source_bytes()), plan)
        self.assertEqual(
            parse_cimp_fuseplan(raw, baseline, post).to_source_bytes(), raw
        )

    def test_duplicate_key_and_claimed_record_mutants_refused(self):
        raw, plan, baseline = _native_pair()
        with self.assertRaisesRegex(FormatIRError, "duplicate key"):
            parse_cimp_fuseplan(
                raw.replace(b'"sku": "8gb",', b'"sku": "8gb", "sku": "10gb",'), baseline
            )
        for key, replacement in (
            ("record", "0x00000000"),
            ("old", "0xffff"),
            ("row", 250),
            ("chain", 2),
            ("fields", None),
        ):
            mutated = deepcopy(plan)
            mutated["burn"][0][key] = replacement
            with self.subTest(key=key), self.assertRaises(FormatIRError):
                parse_cimp_fuseplan(mutated, baseline)
        beyond_native_pool = deepcopy(plan)
        beyond_native_pool["burn"][-1]["row"] = 487
        with self.assertRaisesRegex(FormatIRError, "outside the physical FF interval"):
            parse_cimp_fuseplan(beyond_native_pool, baseline)
        reordered_groups = deepcopy(plan)
        reordered_groups["groups"] = ["memory", "compute", "pcie"]
        # This used to earn physical B4 against a matching post despite being
        # impossible output from the pinned native exporter.
        with self.assertRaisesRegex(FormatIRError, "native producer order"):
            parse_cimp_fuseplan(
                reordered_groups, baseline, _synthetic_post(plan, baseline)
            )
        false_order = deepcopy(plan)
        false_order["order"] = "compute, memory, PCIe"
        with self.assertRaisesRegex(FormatIRError, "order label differs"):
            parse_cimp_fuseplan(false_order, baseline, _synthetic_post(plan, baseline))
        false_target = deepcopy(plan)
        false_target["targets"]["fbp_disable"] = True
        with self.assertRaisesRegex(FormatIRError, "producer hex grammar"):
            parse_cimp_fuseplan(false_target, baseline, _synthetic_post(plan, baseline))
        false_analysis = deepcopy(plan)
        false_analysis["analysis"].pop("sm_per_gpc")
        with self.assertRaisesRegex(FormatIRError, "producer shape"):
            parse_cimp_fuseplan(
                false_analysis, baseline, _synthetic_post(plan, baseline)
            )

    def test_incomplete_baseline_and_wrong_post_refused(self):
        raw, _, baseline = _native_pair()
        missing = dict(baseline.rows)
        del missing[300]
        partial = DumpIR("cimp", "partial", missing, (300,), {}, ("B1",))
        with self.assertRaisesRegex(FormatIRError, "complete exact"):
            parse_cimp_fuseplan(raw, partial)
        with self.assertRaisesRegex(FormatIRError, "differs from expected post"):
            parse_cimp_fuseplan(raw, baseline, dict(baseline.rows))
        invalidated = dict(baseline.rows)
        invalidated[300] = 0xFFFFFFFF
        bit5_baseline = DumpIR("cimp", "bit5", invalidated, (), {}, ("B1", "B2"))
        with self.assertRaisesRegex(FormatIRError, "native replay refuses"):
            parse_cimp_fuseplan(raw, bit5_baseline)

    def test_typed_column_replay_and_unknown_operation_loss(self):
        _, _, baseline = _native_pair()
        rows = dict(baseline.rows)
        rows[6] = 0
        rows[7] = 0
        clean = DumpIR("cimp", "synthetic", rows, (), {}, ("B1", "B2"))
        plan: dict[str, Any] = {
            "sku": "8gb",
            "source": "fuseplan.html (synthetic)",
            "order": (
                "compute (chain 1 block 8 last), memory (chain 1 block 19 last), "
                "PCIe, NVDEC, NVJPG/OFA, SYS_PIPE, speed_select, reconfig, "
                "NVLink, a100_devid (+ one-shot column_writes)"
            ),
            "groups": ["col_ecc"],
            "allow_red_groups": ["col_ecc"],
            "burn": [],
            "targets": {},
            "analysis": {
                "usable_fbp": None,
                "fb_gib": None,
                "sm_count": None,
                "sm_per_gpc": [],
            },
            "warnings": [],
            "uuid": None,
            "fingerprint": None,
            "column_writes": [
                {
                    "group": "col_ecc",
                    "name": "OPT_ECC_EN",
                    "row": row,
                    "bit": 28,
                    "delta_mask": "0x10000000",
                    "before": "0x00000000",
                    "after": "0x10000000",
                }
                for row in (6, 7)
            ],
        }
        post = dict(rows)
        post[6] = post[7] = 1 << 28
        parsed = parse_cimp_fuseplan(plan, clean, post)
        self.assertEqual(len(parsed.column_writes), 2)
        self.assertIn("B4", parsed.roundtrip_levels)
        missing_red_optin = deepcopy(plan)
        missing_red_optin.pop("allow_red_groups")
        with self.assertRaisesRegex(FormatIRError, "allow_red_groups"):
            parse_cimp_fuseplan(missing_red_optin, clean, post)
        wrong_red_optin = deepcopy(plan)
        wrong_red_optin["allow_red_groups"] = ["col_row_remap"]
        with self.assertRaisesRegex(FormatIRError, "allow_red_groups"):
            parse_cimp_fuseplan(wrong_red_optin, clean, post)
        wrong_group_order_label = deepcopy(plan)
        wrong_group_order_label["order"] = (
            "compute (chain 1 block 8 last), memory (chain 1 block 19 last), "
            "PCIe, NVLink, SYS_PIPE"
        )
        with self.assertRaisesRegex(FormatIRError, "order label contradicts"):
            parse_cimp_fuseplan(wrong_group_order_label, clean, post)
        stray_media_metadata = deepcopy(plan)
        stray_media_metadata["media_keep_off"] = {"nvdec": 0}
        with self.assertRaisesRegex(FormatIRError, "media metadata is present without"):
            parse_cimp_fuseplan(stray_media_metadata, clean, post)
        duplicate = deepcopy(plan)
        duplicate["column_writes"].append(deepcopy(duplicate["column_writes"][0]))
        with self.assertRaises(FormatIRError):
            parse_cimp_fuseplan(duplicate, clean)
        incomplete_pair = deepcopy(plan)
        incomplete_pair["column_writes"].pop()
        with self.assertRaisesRegex(FormatIRError, "selected-group delta-only"):
            parse_cimp_fuseplan(incomplete_pair, clean, post)
        one_already_set_rows = dict(rows)
        one_already_set_rows[6] = 1 << 28
        one_already_set = DumpIR(
            "cimp",
            "synthetic-one-already-set",
            one_already_set_rows,
            (),
            {},
            ("B1", "B2"),
        )
        single_needed = deepcopy(plan)
        single_needed["column_writes"] = [plan["column_writes"][1]]
        self.assertIn(
            "B4",
            parse_cimp_fuseplan(single_needed, one_already_set, post).roundtrip_levels,
        )
        invalid_group = deepcopy(plan)
        invalid_group["column_writes"][0]["group"] = []
        with self.assertRaises(FormatIRError):
            parse_cimp_fuseplan(invalid_group, clean)
        invalid_claim = deepcopy(plan)
        invalid_claim["groups"] = ["rir"]
        with self.assertRaises(FormatIRError):
            parse_cimp_fuseplan(invalid_claim, clean)
        future = deepcopy(plan)
        future["new_plane_writes"] = [{"row": 5}]
        downgraded = parse_cimp_fuseplan(future, clean, post)
        self.assertNotIn("B4", downgraded.roundtrip_levels)
        self.assertNotIn("B3", downgraded.roundtrip_levels)
        self.assertTrue(downgraded.validation["producer_declared_incomplete"])
        future_column = deepcopy(plan)
        future_column["column_writes"][0]["new_bytecode"] = "0x1234"
        self.assertNotIn(
            "B4", parse_cimp_fuseplan(future_column, clean, post).roundtrip_levels
        )
        _, native, native_base = _native_pair()
        future_burn = deepcopy(native)
        future_burn["burn"][0]["new_bytecode"] = "0x1234"
        self.assertNotIn(
            "B4",
            parse_cimp_fuseplan(
                future_burn, native_base, _synthetic_post(native, native_base)
            ).roundtrip_levels,
        )


if __name__ == "__main__":
    unittest.main()
