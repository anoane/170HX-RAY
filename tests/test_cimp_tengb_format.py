# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic native CiMP 10 GB format/replay and adverse-input tests."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from typing import Any

from xray_cimp_tengb_format import (
    parse_cimp_10g_intake,
    parse_cimp_10g_plan,
    review_cimp_10g_capabilities,
)
from xray_format_ir import FormatIRError


def _intake() -> dict[str, Any]:
    rows = [0] * 512
    rows[222] = (0x0202 << 16) | (39 << 6) | 2
    return {
        "schema": "cmpctl-intake-v2",
        "mode": "driverless",
        "ecid": "synthetic-not-a-card",
        "ecid_hex24": "0" * 24,
        "bdf": "0000:01:00.0",
        "sku_id": 0x2082,
        "iff_lo": 488,
        "iff_record": "0x01fb01e8",
        "rows_512": [f"0x{v:08x}" for v in rows],
        "rir_rows_8": ["0x00000000"] * 8,
        "opt_regs": {"gfw_boot": "0x000003ff"},
        "pci": {"subsys_device": 0x1557},
    }


def _ff() -> dict[str, Any]:
    snap = _intake()
    return {
        "schema": "cmpctl-ff-plan-v2",
        "ecid": snap["ecid"],
        "ecid_hex24": snap["ecid_hex24"],
        "bdf": snap["bdf"],
        "sku_id": snap["sku_id"],
        "iff_lo": 488,
        "options": {},
        "targets": {"disable_gen3_speed": "0x0"},
        "summary": {"record_count": 1},
        "records": [
            {
                "row": 223,
                "chain": 2,
                "offset": 39,
                "old": 0x202,
                "new": 2,
                "record": (2 << 16) | (39 << 6) | 2,
                "supersedes": 222,
                "fields": ["disable_gen3_speed"],
                "all_touched_fields": ["disable_gen3_speed"],
                "burn_phase": "pre_column",
                "preserved": 2,
                "foreign_mask": 0xFDFF,
            }
        ],
    }


def _columns(name: str = "ecc") -> dict[str, Any]:
    rows, bit = {"ecc": ((6, 7), 28), "row_remap": ((48, 49), 5), "fp64": ((6, 7), 27)}[
        name
    ]
    return {
        "schema": "cimp-10g-column-plan-v3",
        "ecc_locked_11": False,
        "selected_targets": [name],
        "skipped": [],
        "problems": [],
        "pending_count": 2,
        "ops": [
            {
                "target": name,
                "role": role,
                "row": row,
                "bit": bit,
                "fields": [f"{name}(b{bit})"],
                "current": 0,
                "wanted_mask": 1 << bit,
                "delta": 1 << bit,
                "expected_after": 1 << bit,
                "already_satisfied": False,
                "rir_check": "synthetic",
            }
            for role, row in zip(("PRI", "RED"), rows)
        ],
    }


class CiMPTenGbFormatTests(unittest.TestCase):
    def test_retained_native_all_feature_plan_and_fixed_post_hash(self):
        # Pure source-native generator output at 5ae5a44, with entirely
        # synthetic rows. All 38 target fields span 29 appended FF records.
        fixture = Path(__file__).with_name("fixtures") / "cimp_5ae5a44_tengb"
        base = parse_cimp_10g_intake((fixture / "synthetic-intake.json").read_bytes())
        raw = (fixture / "synthetic-pass1-plan.json").read_bytes()
        plan = json.loads(raw)
        post = dict(base.rows)
        for entry in plan["ff"]["records"]:
            post[entry["row"]] = entry["record"]
        image = b"".join(post[row].to_bytes(4, "little") for row in range(512))
        self.assertEqual(
            hashlib.sha256(image).hexdigest(),
            "a4a810289dfdc25ab75a31a715ab562c973f2ac4541dc8bdc3bf8c5d48f8b186",
        )
        result = parse_cimp_10g_plan(raw, base, post)
        self.assertEqual(len(result.records), 29)
        self.assertEqual(len(plan["ff"]["targets"]), 38)
        self.assertIn("B4", result.roundtrip_levels)
        self.assertEqual(result.to_source_bytes(), raw)
        self.assertTrue(result.validation["producer_targets_verified"])
        self.assertFalse(result.authorization["execution_eligible"])

    def test_absent_live_iff_register_preserves_bytes_but_withholds_equivalence(self):
        snap = _intake()
        snap.pop("iff_record")
        base = parse_cimp_10g_intake(snap)
        plan = _ff()
        post = dict(base.rows)
        post[223] = plan["records"][0]["record"]
        result = parse_cimp_10g_plan(json.dumps(plan).encode(), base, post)
        self.assertIn("B0", result.roundtrip_levels)
        self.assertNotIn("B3", result.roundtrip_levels)
        self.assertNotIn("B4", result.roundtrip_levels)
        self.assertFalse(result.validation["live_iff_record_present"])
        self.assertFalse(result.validation["producer_targets_verified"])
        self.assertIn("IFF_RECORD", "; ".join(result.projection_losses))

    def test_gen2_adjacent_bit_mutation_fails_source_policy(self):
        plan = _ff()
        rec = plan["records"][0]
        rec.update(
            new=0,
            record=(39 << 6) | 2,
            preserved=0,
            foreign_mask=0xFDFD,
            fields=["disable_gen2_speed", "disable_gen3_speed"],
            all_touched_fields=["disable_gen2_speed", "disable_gen3_speed"],
        )
        plan["targets"]["disable_gen2_speed"] = "0x0"
        result = parse_cimp_10g_plan(plan, parse_cimp_10g_intake(_intake()))
        self.assertFalse(result.validation["source_ff_policy_compatible"])
        self.assertFalse(result.validation["producer_targets_verified"])
        self.assertTrue(result.validation["replayed_target_values_match"])
        self.assertIn(
            "C2/39 bit 1", "; ".join(result.validation["source_ff_policy_refusals"])
        )

    def test_reversed_native_plan_does_not_hide_identity_first_order(self):
        fixture = Path(__file__).with_name("fixtures") / "cimp_5ae5a44_tengb"
        base = parse_cimp_10g_intake((fixture / "synthetic-intake.json").read_bytes())
        plan = json.loads((fixture / "synthetic-pass1-plan.json").read_bytes())
        records = plan["ff"]["records"]
        first = records[0]["row"]
        records.reverse()
        for index, record in enumerate(records):
            record["row"] = first + index
        result = parse_cimp_10g_plan(plan, base)
        self.assertFalse(result.validation["source_ff_policy_compatible"])
        self.assertFalse(result.validation["producer_targets_verified"])
        self.assertEqual(
            result.validation["actual_physical_ff_phase_order"][0], "identity_last"
        )
        self.assertNotEqual(
            result.validation["execution_sequence_model"],
            result.validation["canonical_source_sequence"],
        )
        self.assertIn(
            "child/parent", "; ".join(result.validation["source_ff_policy_refusals"])
        )

    def test_gpc_parent_before_children_is_diagnosed_inside_same_phase(self):
        fixture = Path(__file__).with_name("fixtures") / "cimp_5ae5a44_tengb"
        base = parse_cimp_10g_intake((fixture / "synthetic-intake.json").read_bytes())
        plan = json.loads((fixture / "synthetic-pass1-plan.json").read_bytes())
        records = plan["ff"]["records"]
        parent = next(
            index
            for index, record in enumerate(records)
            if record["chain"] == 1 and record["offset"] == 8
        )
        records[0], records[parent] = records[parent], records[0]
        first = min(record["row"] for record in records)
        for index, record in enumerate(records):
            record["row"] = first + index
        result = parse_cimp_10g_plan(plan, base)
        self.assertEqual(
            result.validation["actual_physical_ff_phase_order"],
            result.validation["canonical_source_ff_phase_order"],
        )
        self.assertFalse(result.validation["source_ff_policy_compatible"])
        self.assertIn(
            "child/parent", "; ".join(result.validation["source_ff_policy_refusals"])
        )

    def test_mixed_direction_gpc_plan_is_diagnosed(self):
        snap = _intake()
        snap["rows_512"][222] = hex((8 << 16) | (8 << 6) | 1)
        plan = _ff()
        plan["targets"] = {"gpc_disable": "0x2"}
        plan["records"][0].update(
            chain=1,
            offset=8,
            old=8,
            new=16,
            record=(16 << 16) | (8 << 6) | 1,
            fields=["gpc_disable"],
            all_touched_fields=["gpc_disable"],
            preserved=0,
            foreign_mask=0xF807,
        )
        result = parse_cimp_10g_plan(plan, parse_cimp_10g_intake(snap))
        self.assertFalse(result.validation["source_ff_policy_compatible"])
        self.assertIn(
            "mixed enable/disable",
            "; ".join(result.validation["source_ff_policy_refusals"]),
        )

    def test_asymmetric_fp64_requires_external_recovery_evidence(self):
        for prior in (6, 7):
            with self.subTest(prior=prior):
                snap = _intake()
                snap["sku_id"] = 0x20F1
                snap["pci"]["subsys_device"] = 0x145F
                snap["rows_512"][6] = snap["rows_512"][7] = "0x04000000"
                snap["rows_512"][prior] = "0x0c000000"
                plan = _columns("fp64")
                plan["pending_count"] = 1
                for op in plan["ops"]:
                    current = int(snap["rows_512"][op["row"]], 0)
                    delta = (1 << 27) & ~current
                    op.update(
                        current=current,
                        delta=delta,
                        expected_after=current | delta,
                        already_satisfied=not delta,
                    )
                result = parse_cimp_10g_plan(plan, parse_cimp_10g_intake(snap))
                self.assertFalse(result.validation["source_column_policy_compatible"])
                self.assertIn(
                    "asymmetric FP64",
                    "; ".join(result.validation["source_column_policy_refusals"]),
                )
                self.assertFalse(result.authorization["execution_eligible"])

    def test_complete_intake_preserves_main_rir_and_source(self):
        raw = json.dumps(_intake()).encode()
        parsed = parse_cimp_10g_intake(raw)
        self.assertTrue(parsed.complete_main)
        self.assertEqual(len(parsed.metadata["rir_rows"]), 8)
        self.assertEqual(parsed.to_source_bytes(), raw)
        self.assertEqual(parsed.roundtrip_levels, ("B0", "B1", "B2"))
        self.assertFalse(parsed.authorization["execution_eligible"])

    def test_exact_ff_post_and_byte_roundtrip(self):
        base = parse_cimp_10g_intake(_intake())
        raw = json.dumps(_ff()).encode()
        post = dict(base.rows)
        post[223] = _ff()["records"][0]["record"]
        parsed = parse_cimp_10g_plan(raw, base, post)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(parsed.to_source_bytes(), raw)
        self.assertTrue(parsed.validation["producer_targets_verified"])
        self.assertFalse(parsed.authorization["execution_eligible"])
        self.assertEqual(parsed.validation["execution_sequence_model"], ["pre_column"])

    def test_variable_live_iff_boundary(self):
        snap = _intake()
        snap["iff_lo"] = 484
        snap["iff_record"] = "0x01fb01e4"
        plan = _ff()
        plan["iff_lo"] = 484
        parsed = parse_cimp_10g_plan(plan, parse_cimp_10g_intake(snap))
        self.assertEqual(parsed.records[0].row, 223)

    def test_field_coordinate_phase_foreign_and_owner_mutants(self):
        for change in (
            {"fields": ["devidb"]},
            {"all_touched_fields": ["devidb"]},
            {"foreign_mask": 0},
            {"preserved": 0},
            {"supersedes": 221},
            {"burn_phase": "identity_last"},
            {"row": 224},
            {"record": 0},
            {"offset": 47},
            {"old": False},
        ):
            with self.subTest(change=change), self.assertRaises(FormatIRError):
                plan = _ff()
                plan["records"][0].update(change)
                parse_cimp_10g_plan(plan, parse_cimp_10g_intake(_intake()))

    def test_missing_block_stays_unknown(self):
        plan = _ff()
        plan["targets"]["sm_speed"] = "0x0"
        parsed = parse_cimp_10g_plan(plan, parse_cimp_10g_intake(_intake()))
        self.assertEqual(parsed.validation["unresolved_target_fields"], ["sm_speed"])
        self.assertFalse(parsed.validation["producer_targets_verified"])

    def test_target_width_and_value_contradictions(self):
        for value in ("0x1", "0x2"):
            plan = _ff()
            plan["targets"]["disable_gen3_speed"] = value
            with self.subTest(value=value), self.assertRaises(FormatIRError):
                parse_cimp_10g_plan(plan, parse_cimp_10g_intake(_intake()))

    def test_unknown_operation_member_blocks_complete_equivalence(self):
        plan = _ff()
        plan["future_operations"] = [{"plane": "rir"}]
        base = parse_cimp_10g_intake(_intake())
        post = dict(base.rows)
        post[223] = plan["records"][0]["record"]
        parsed = parse_cimp_10g_plan(plan, base, post)
        self.assertNotIn("B3", parsed.roundtrip_levels)
        self.assertNotIn("B4", parsed.roundtrip_levels)
        self.assertTrue(parsed.validation["unknown_operation_grammar"])

    def test_ecc_source_policy_is_not_physical_authority(self):
        snap = _intake()
        snap["sku_id"] = 0x20F1
        snap["pci"]["subsys_device"] = 0x145F
        base = parse_cimp_10g_intake(snap)
        post = dict(base.rows)
        post[6] = post[7] = 1 << 28
        parsed = parse_cimp_10g_plan(_columns(), base, post)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertTrue(parsed.validation["source_column_policy_compatible"])
        self.assertFalse(parsed.validation["native_producer_policy_verified"])
        self.assertFalse(parsed.authorization["execution_eligible"])

    def test_remapper_refusal_and_fp64_gate_are_reported(self):
        base = parse_cimp_10g_intake(_intake())
        remap = parse_cimp_10g_plan(_columns("row_remap"), base)
        self.assertIn(
            "remapper lacks ECC",
            "; ".join(remap.validation["source_column_policy_refusals"]),
        )
        fp64 = parse_cimp_10g_plan(_columns("fp64"), base)
        self.assertFalse(fp64.validation["source_column_policy_compatible"])
        self.assertIn(
            "all 10 GB columns require",
            "; ".join(fp64.validation["source_column_policy_refusals"]),
        )

    def test_ecc_then_fp64_in_same_rows_preserves_both_bits(self):
        snap = _intake()
        snap["rows_512"][6] = snap["rows_512"][7] = "0x04000000"
        plan = _columns()
        plan["selected_targets"] = ["ecc", "fp64"]
        for op in plan["ops"]:
            op["current"] = 1 << 26
            op["expected_after"] |= 1 << 26
        fp64 = _columns("fp64")
        for op in fp64["ops"]:
            op["current"] = (1 << 26) | (1 << 28)
            op["expected_after"] |= op["current"]
        plan["ops"] += fp64["ops"]
        plan["pending_count"] = 4
        base = parse_cimp_10g_intake(snap)
        post = dict(base.rows)
        post[6] = post[7] = (1 << 26) | (1 << 27) | (1 << 28)
        result = parse_cimp_10g_plan(plan, base, post)
        self.assertIn("B4", result.roundtrip_levels)
        self.assertEqual(result.post_rows[6], post[6])

    def test_noop_column_does_not_create_write(self):
        snap = _intake()
        snap["rows_512"][6] = snap["rows_512"][7] = "0x10000000"
        plan = _columns()
        for op in plan["ops"]:
            op.update(current=1 << 28, delta=0, already_satisfied=True)
        plan["pending_count"] = 0
        parsed = parse_cimp_10g_plan(plan, parse_cimp_10g_intake(snap))
        self.assertEqual(parsed.column_writes, ())

    def test_nonallowlisted_or_duplicate_column_refused(self):
        for change in (
            {"bit": 29},
            {"row": 1},
            {"delta": 0xFFFFFFFF},
            {"already_satisfied": 0},
        ):
            plan = _columns()
            plan["ops"][0].update(change)
            with self.subTest(change=change), self.assertRaises(FormatIRError):
                parse_cimp_10g_plan(plan, parse_cimp_10g_intake(_intake()))

    def test_combined_identity_digest_and_pass1_checks(self):
        raw = json.dumps(_intake()).encode()
        base = parse_cimp_10g_intake(raw)
        plan = {
            "schema": "cimp-10g-combined-plan-v3",
            "ff": _ff(),
            "column": _columns(),
            "pass_kind": "pass1_a100_40g_ff",
            "intake_sha256": hashlib.sha256(raw).hexdigest(),
        }
        parsed = parse_cimp_10g_plan(plan, base)
        self.assertIn(
            "Pass 1 requires zero",
            "; ".join(parsed.validation["source_column_policy_refusals"]),
        )
        bad = deepcopy(plan)
        bad["intake_sha256"] = "0" * 64
        with self.assertRaisesRegex(FormatIRError, "intake_sha256"):
            parse_cimp_10g_plan(bad, base)
        bad = deepcopy(plan)
        bad_ff = bad["ff"]
        assert isinstance(bad_ff, dict)
        bad_ff["ecid"] = "wrong-card"
        with self.assertRaisesRegex(FormatIRError, "identity"):
            parse_cimp_10g_plan(bad, base)

    def test_partial_images_duplicate_keys_and_invalid_boundaries_refused(self):
        for key in ("rows_512", "rir_rows_8"):
            snap = _intake()
            snap[key].pop()
            with self.subTest(key=key), self.assertRaises(FormatIRError):
                parse_cimp_10g_intake(snap)
        snap = _intake()
        snap["iff_lo"] = 484
        with self.assertRaisesRegex(FormatIRError, "iff_record"):
            parse_cimp_10g_intake(snap)
        raw = json.dumps(_intake()).replace(
            '"iff_lo": 488', '"iff_lo": 488, "iff_lo": 487'
        )
        with self.assertRaisesRegex(FormatIRError, "duplicate"):
            parse_cimp_10g_intake(raw)


class CiMPTenGbReviewTests(unittest.TestCase):
    def complete(self) -> dict[str, Any]:
        snap = _intake()
        for name in (
            "gpc_defective",
            "pes_defective",
            "fbp_defective",
            "fbpa_defective",
            "fbio_defective",
            "rop_l2_defective",
            "nvlink_defective",
            "sys_pipe_defective",
        ):
            snap["opt_regs"][name] = "0x0"
        for g in range(8):
            snap["opt_regs"][f"tpc_gpc{g}_defective"] = "0x0"
        return snap

    def test_complete_clean_bound_and_explicit_routes(self):
        snap = self.complete()
        base = parse_cimp_10g_intake(snap)
        review = review_cimp_10g_capabilities(base)
        self.assertEqual(review["theoretical_sm_ceiling"], 128)
        self.assertEqual(review["theoretical_hbm_gib"], 48)
        self.assertFalse(review["capacity_is_physical_health_proof"])
        self.assertFalse(review["authorization"]["execution_eligible"])
        self.assertNotIn("devida", review["field_targets"])
        converted = review_cimp_10g_capabilities(base, route="a100-40g")
        self.assertEqual(converted["field_targets"]["devida"]["value"], 0x20F1)
        self.assertEqual(converted["field_targets"]["devidb"]["value"], 0x20F1)
        self.assertEqual(
            [s["stage"] for s in converted["stages"]][-4:],
            ["a100_pass1", "vbios", "a100_pass2_columns", "qualification"],
        )

    def test_hbm_child_and_raw_defects_are_preserved(self):
        snap = self.complete()
        snap["opt_regs"]["fbpa_defective"] = "0x4000"  # FBP7 child => pair 7/8.
        snap["rows_512"][26] = "0x00010000"  # source raw guard FBP0 => pair0/3.
        result = review_cimp_10g_capabilities(snap)
        expected = (1 << 0) | (1 << 3) | (1 << 7) | (1 << 8)
        self.assertEqual(result["preserved_fbp_defect_mask"], expected)
        self.assertEqual(result["theoretical_hbm_gib"], 32)
        with self.assertRaisesRegex(FormatIRError, "unmasks"):
            review_cimp_10g_capabilities(snap, fbp_mask=0)
        with self.assertRaisesRegex(FormatIRError, "pair"):
            review_cimp_10g_capabilities(self.complete(), fbp_mask=1)

    def test_all_fbps_defective_is_blocked_even_if_capacity_formula_is_zero(self):
        snap = self.complete()
        snap["opt_regs"]["fbp_defective"] = "0xfff"
        result = review_cimp_10g_capabilities(snap)
        self.assertEqual(result["theoretical_hbm_gib"], 0)
        self.assertIn("all FBPs", "; ".join(result["blockers"]))

    def test_pes_and_manual_exclusions_reduce_sm_bound(self):
        snap = self.complete()
        snap["opt_regs"]["pes_defective"] = "0x1"  # GPC0 TPC0/1/2.
        result = review_cimp_10g_capabilities(
            snap, exclude_gpcs=[7], exclude_tpcs=[[1, 0]]
        )
        self.assertEqual(result["theoretical_sm_ceiling"], 104)
        self.assertEqual(result["field_targets"]["tpc_gpc0_disable"]["value"], 7)
        self.assertEqual(result["field_targets"]["tpc_gpc7_disable"]["value"], 255)
        self.assertFalse(result["authorization"]["correct"])

    def test_missing_registers_never_become_zero(self):
        snap = _intake()
        snap.pop("opt_regs")
        result = review_cimp_10g_capabilities(snap)
        self.assertIsNone(result["theoretical_sm_ceiling"])
        self.assertIsNone(result["theoretical_hbm_gib"])
        self.assertIn("fbp_defective", result["missing_defect_registers"])
        self.assertIsNone(result["optional_features"]["nvlink"]["target"])

    def test_ecc_locked_and_sys_pipe0_remain_refused(self):
        snap = self.complete()
        snap["rows_512"][7] = "0x20000000"
        snap["opt_regs"]["sys_pipe_defective"] = "0x1"
        result = review_cimp_10g_capabilities(snap)
        self.assertIn("refused", result["optional_features"]["mig"])
        self.assertTrue(
            all(not c["source_applicable"] for c in result["column_targets"])
        )

    def test_asymmetric_raw_column_pair_blocks_finished_inference(self):
        for name, row, bit in (("ecc", 6, 28), ("row_remap", 48, 5), ("fp64", 7, 27)):
            with self.subTest(name=name):
                snap = self.complete()
                snap["rows_512"][row] = f"0x{1 << bit:08x}"
                review = review_cimp_10g_capabilities(snap, route="a100-40g")
                state = review["column_pair_consistency"]
                self.assertFalse(state["all_symmetric"])
                self.assertFalse(state["per_target"][name]["symmetric"])
                self.assertFalse(state["per_target"][name]["both_set"])
                self.assertIn(name, "; ".join(review["blockers"]))
                target = next(item for item in review["column_targets"] if item["target"] == name)
                self.assertFalse(target["review_applicable"])
                self.assertFalse(review["authorization"]["execution_eligible"])

    def test_column_pair_parity_needs_all_512_raw_rows(self):
        snap = self.complete()
        snap["rows_512"] = snap["rows_512"][:-1]
        with self.assertRaisesRegex(FormatIRError, "exactly 512 words"):
            review_cimp_10g_capabilities(snap)

    def test_symmetric_programmed_pair_is_observed_without_feature_claim(self):
        snap = self.complete()
        snap["rows_512"][6] = snap["rows_512"][7] = "0x10000000"
        review = review_cimp_10g_capabilities(snap)
        ecc = review["column_pair_consistency"]["per_target"]["ecc"]
        self.assertTrue(review["column_pair_consistency"]["all_symmetric"])
        self.assertTrue(ecc["both_set"])
        self.assertEqual(ecc["authority"], "raw source-declared column bits only")
        self.assertFalse(review["authorization"]["correct"])

    def test_invalid_manual_exclusions_and_sku_refused(self):
        for kwargs in (
            {"exclude_gpcs": [True]},
            {"exclude_tpcs": [[0, 8]]},
            {"full_magic_d": 1},
            {"route": "a100-80g"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(FormatIRError):
                review_cimp_10g_capabilities(self.complete(), **kwargs)
        snap = self.complete()
        snap["sku_id"] = 0x20C2
        with self.assertRaises(FormatIRError):
            review_cimp_10g_capabilities(snap)

    def test_new_public_cli_dump_plan_and_route_commands(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            snap = folder / "intake.json"
            plan = folder / "plan.json"
            snap.write_text(json.dumps(self.complete()), encoding="utf-8")
            plan.write_text(json.dumps(_ff()), encoding="utf-8")
            commands = [
                [
                    "inspect-public-format",
                    str(snap),
                    "--kind",
                    "dump",
                    "--variant",
                    "cimp-10g-intake-json-5ae5a44",
                ],
                [
                    "inspect-public-format",
                    str(plan),
                    "--kind",
                    "plan",
                    "--variant",
                    "cimp-10g-plan-json-5ae5a44",
                    "--baseline",
                    str(snap),
                    "--baseline-variant",
                    "cimp-10g-intake-json-5ae5a44",
                ],
                [
                    "cimp-10g-review",
                    "--input",
                    str(snap),
                    "--route",
                    "a100-40g",
                    "--exclude-tpc",
                    "1:0",
                ],
            ]
            for command in commands:
                with self.subTest(command=command):
                    result = subprocess.run(
                        [sys.executable, "-B", str(root / "170HX-XRAY.py"), *command],
                        capture_output=True,
                        text=True,
                        timeout=30,
                        check=False,
                    )
                    self.assertEqual(
                        result.returncode, 0, result.stderr + result.stdout
                    )
                    self.assertIsInstance(json.loads(result.stdout), dict)


if __name__ == "__main__":
    unittest.main()
