#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Differential and retained-evidence tests for DEC-01 through DEC-04."""

import importlib.util
import random
import unittest
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "170HX-XRAY.py"


def load_xray() -> ModuleType:
    spec = importlib.util.spec_from_file_location("xray_decoder_test_target", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DecoderHardeningTests(unittest.TestCase):
    xray: ModuleType

    @classmethod
    def setUpClass(cls):
        cls.xray = load_xray()

    def test_ecc_domain_readout_bits_do_not_alias_ecc_option(self):
        register = self.xray.REGISTER_BY_NAME["FEATURE_READOUT"]
        for raw in (0xEF8FF100, 0xEC8FF233):
            fields = self.xray.decode_fields(register, raw)
            self.assertEqual(fields["ECC_LTC"], 1)
            self.assertEqual(fields["ECC_DRAM"], 1)
        self.assertFalse(register["planning_allowed"])

    def test_public_model_exposes_fact_observation_unknown_boundaries(self):
        self.assertEqual(
            (self.xray.GA100_GPC_COUNT, self.xray.GA100_TPCS_PER_GPC,
             self.xray.GA100_SMS_PER_TPC),
            (8, 8, 2),
        )
        self.assertEqual(
            self.xray.IFF_LENGTHS,
            {0x00: 1, 0x1B: 3, 0x1C: 3, 0x1D: 2, 0x1E: 1, 0x1F: 1},
        )
        separation = self.xray.IFF_MACHINE_SPEC["evidence_separation"]
        self.assertTrue(separation["authoritative_facts"])
        self.assertTrue(separation["empirical_observations"])
        self.assertTrue(separation["unresolved"])
        self.assertFalse(
            self.xray.IFF_MACHINE_SPEC["shared_interval"]["official_ga100_bounds_known"]
        )
        decoded = self.xray.decode_ga100_rir_words(
            [0, 0, 0, 0, 0, 0, 0, 0xFFFF0923]
        )
        self.assertEqual(
            [(item["slot"], item["absolute_bit_address"], item["forced_data"])
             for item in decoded["enabled_records"]],
            [(14, 584, 1)],
        )

    def test_rir_linear_round_trip_exhaustive_and_fail_closed_duplicates(self):
        for address in range(1 << 14):
            for data in (0, 1):
                raw = (address << 2) | (data << 1) | 1
                decoded = self.xray.decode_ga100_rir_words([raw] + [0] * 7)
                if raw == 0xFFFF:
                    self.assertEqual(decoded["entries"][0]["state"], "invalidated_spent")
                    continue
                record = decoded["enabled_records"][0]
                self.assertEqual(record["absolute_bit_address"], address)
                self.assertEqual(record["forced_data"], data)

        address = 0x123
        same = (address << 2) | 1
        conflict = (address << 2) | 3
        same_group = self.xray.decode_ga100_rir_words([same | (same << 16)] + [0] * 7)
        self.assertFalse(same_group["effective_replay_available"])
        self.assertTrue(same_group["duplicate_address_groups"][0]["values_consistent"])
        conflict_group = self.xray.decode_ga100_rir_words(
            [same | (conflict << 16)] + [0] * 7
        )
        self.assertFalse(conflict_group["effective_replay_available"])
        self.assertTrue(conflict_group["duplicate_address_groups"][0]["conflicting_values"])

    def test_rir_input_validation_and_slot_states(self):
        for bad in (None, [0] * 7, [0] * 9, [0] * 7 + [-1], [0] * 7 + [1 << 32],
                    [0] * 7 + [True]):
            with self.assertRaises(self.xray.AuditError):
                self.xray.decode_ga100_rir_words(bad)
        inactive = self.xray.decode_ga100_rir_words([0x0002] + [0] * 7)
        self.assertEqual(inactive["entries"][0]["state"], "disabled_record")
        self.assertEqual(inactive["used_slots"], 1)
        self.assertEqual(inactive["blank_slots"], 15)

    @staticmethod
    def reference_ff(rows, start, end):
        boundary = end + 1
        frontier = start
        effective = {}
        for index in range(start, end + 1):
            value = rows[index]
            if value == 0xFFFFFFFF:
                frontier = index + 1
                continue
            if value & 0x20:
                boundary = index
                break
            if value:
                frontier = index + 1
            chain = value & 0x1F
            if value and chain not in (0, 0x1F):
                block = (value >> 6) & 0x3FF
                effective[(chain, block)] = ((value >> 16) & 0xFFFF, index)
        return boundary, frontier, effective

    def test_ff_frontier_boundary_and_replay_differential(self):
        rng = random.Random(0x170DEC01)
        for _ in range(250):
            length = rng.randint(8, 96)
            boundary = rng.randint(1, length)
            rows = [0] * length
            for index in range(boundary):
                kind = rng.randrange(6)
                if kind == 0:
                    value = 0
                elif kind == 1:
                    value = 0xFFFFFFFF
                elif kind == 2:
                    value = (rng.randrange(1, 0x10000) << 16) | (rng.randrange(1024) << 6)
                elif kind == 3:
                    value = (rng.randrange(0x10000) << 16) | (rng.randrange(1024) << 6) | 0x1F
                else:
                    chain = rng.randint(1, 30)
                    value = (rng.randrange(0x10000) << 16) | (rng.randrange(1024) << 6) | chain
                rows[index] = value
            if boundary < length:
                rows[boundary:] = [0x20] * (length - boundary)
            expected_b, expected_f, expected_effective = self.reference_ff(
                rows, 0, length - 1
            )
            decoded = self.xray.decode_ff_iff(rows, 0, length - 1)
            self.assertTrue(decoded["structurally_complete"], decoded["errors"])
            self.assertEqual(
                decoded["boundary"]["iff_start"],
                expected_b if expected_b <= length - 1 else None,
            )
            self.assertEqual(decoded["boundary"]["first_available_ff_row"], expected_f)
            observed_effective = {
                (item["chain"], item["block"]): (int(item["data"], 0), item["row"])
                for item in decoded["effective_ff_records"]
            }
            self.assertEqual(observed_effective, expected_effective)
            capacity = decoded["capacity_snapshot"]
            self.assertEqual(capacity["iff_boundary_B"], expected_b)
            self.assertEqual(capacity["ff_frontier_F"], expected_f)
            self.assertEqual(capacity["zero_gap_rows"], expected_b - expected_f)
            self.assertTrue(capacity["physical_partition"]["partition_matches"])
            self.assertEqual(
                capacity["physical_partition"]["iff_side_span_rows_including_spent_suffix"],
                length - expected_b,
            )

    def test_iff_opcode_lengths_order_and_operand_properties(self):
        set0 = 0x20 | 0x1E | (0x03 << 6)
        set1 = 0x20 | 0x1E | (0x03 << 6) | (1 << 18)
        rows = [
            set0,
            0x20 | 0x1D, 0xA5A5A5A5,
            0x20 | 0x1C, 0x0F0F0F0F, 0x10101010,
            0x20 | 0x1B, 0x11111111, 0x22222222,
            0x20,
            0xFFFFFFFF,
            set1,
        ]
        decoded = self.xray.decode_ff_iff(rows, 0, len(rows) - 1)
        self.assertTrue(decoded["structurally_complete"])
        self.assertFalse(decoded["ga100_semantically_valid"])
        self.assertEqual(
            [item["length"] for item in decoded["iff_records"]],
            [1, 2, 3, 3, 1, 1, 1],
        )
        self.assertEqual(
            [item["physical_order_index"] for item in decoded["iff_records"]],
            list(range(7)),
        )
        self.assertEqual(
            [item["execution_order_index"] for item in decoded["iff_records"]],
            [0, 1, 2, 3, None, None, 4],
        )

        for space, info in self.xray.IFF_SET_FIELD_SPACES.items():
            offsets = [
                max(0, info["valid_min"] - info["base"]),
                min(0xFFC, info["valid_max"] - info["base"]),
            ]
            for offset in offsets:
                offset &= ~3
                for field_spec in (1, 2, 3, 0x7F):
                    width = field_spec.bit_length() - 1
                    bit_index = 31 - width
                    word = (
                        0x20 | 0x1E | (field_spec << 6) | (bit_index << 13)
                        | (space << 18) | ((offset >> 2) << 22)
                    )
                    result = self.xray.decode_iff_operands(0x1E, [word])
                    self.assertEqual(result["space"], space)
                    self.assertEqual(result["field_width_bits"], width)
                    self.assertTrue(result["target_in_advertised_space_range"])
                    self.assertNotIn("malformed", result)

    def test_malformed_vectors_and_incomplete_capacity_fail_closed(self):
        for bad_rows, start, end in ((None, 0, 0), ([], 0, 0), ([True], 0, 0),
                                     ([-1], 0, 0), ([1 << 32], 0, 0)):
            with self.assertRaises(self.xray.AuditError):
                self.xray.decode_ff_iff(bad_rows, start, end)
        with self.assertRaises(self.xray.AuditError):
            self.xray.scan_shared_ff_iff_capacity([0], 0, 0, reserve=-1)
        with self.assertRaises(self.xray.AuditError):
            self.xray.scan_shared_ff_iff_capacity([0], 0, 0, reserve=True)
        for opcode, words in ((0x1D, [0x3D]), (0x1E, []), (0x01, [0x21]),
                              (0x1E, [0x3D]), (0x1E, [-1])):
            with self.assertRaises(self.xray.AuditError):
                self.xray.decode_iff_operands(opcode, words)

        unknown_opcode = self.xray.decode_ff_iff([0x21], 0, 0)
        self.assertFalse(unknown_opcode["structurally_complete"])
        self.assertIn("unknown IFF opcode", unknown_opcode["structural_errors"][0])
        truncated = self.xray.decode_ff_iff([0x3D], 0, 0)
        self.assertFalse(truncated["structurally_complete"])
        self.assertIn("overruns explicit end", truncated["structural_errors"][0])
        type_clear = self.xray.decode_ff_iff([0x20, 0], 0, 1)
        self.assertFalse(type_clear["structurally_complete"])
        self.assertIn("type bit 5 clear", type_clear["structural_errors"][0])
        malformed_set = self.xray.decode_ff_iff([0x3E], 0, 0)
        self.assertTrue(malformed_set["structurally_complete"])
        self.assertFalse(malformed_set["ga100_semantically_valid"])
        self.assertIn("FIELDSPEC is zero", malformed_set["validation_errors"][0])

        rows = [1, 0, 0, 0, 0, 0, 0, 0x20, None, None]
        capacity = self.xray.scan_shared_ff_iff_capacity(rows, 0, 9, reserve=5)
        self.assertTrue(capacity["frontier_complete"])
        self.assertFalse(capacity["entire_interval_known"])
        self.assertTrue(capacity["observed_gap_meets_reserve"])
        self.assertIsNone(capacity["reserve_satisfied"])
        self.assertFalse(capacity["allocation_proof_complete"])
        unknown_before_b = list(rows)
        unknown_before_b[3] = None
        early = self.xray.scan_shared_ff_iff_capacity(unknown_before_b, 0, 9)
        self.assertFalse(early["frontier_complete"])
        self.assertIsNone(early["observed_gap_meets_reserve"])

    def test_public_synthetic_ff_iff_rir_geometry(self):
        # The public source package deliberately does not redistribute raw
        # specimen rows.  Exercise the four retained F/B/gap observations with
        # self-contained synthetic images instead of reaching outside the
        # repository.  This proves decoder behavior, not specimen provenance.
        for frontier, boundary, gap in (
            (296, 488, 192),
            (297, 488, 191),
            (298, 488, 190),
            (297, 488, 191),
        ):
            rows = [0] * 512
            for index in range(222, frontier):
                rows[index] = 0x00010001
            for index in range(boundary, 512):
                rows[index] = 0x0000003F
            decoded = self.xray.decode_ff_iff(rows, 222, 511)
            capacity = decoded["capacity_snapshot"]
            self.assertEqual(
                (capacity["ff_frontier_F"], capacity["iff_boundary_B"], capacity["zero_gap_rows"]),
                (frontier, boundary, gap),
            )
            self.assertTrue(capacity["allocation_proof_complete"])
            self.assertTrue(capacity["physical_partition"]["partition_matches"])
            self.assertEqual(
                capacity["physical_partition"]["iff_side_span_rows_including_spent_suffix"],
                24,
            )
            self.assertTrue(decoded["ga100_semantically_valid"])
            rir = self.xray.decode_ga100_rir_words(
                [0, 0, 0, 0, 0, 0, 0, 0xFFFF0923]
            )
            self.assertEqual(
                [(item["slot"], item["absolute_bit_address"], item["forced_data"])
                 for item in rir["enabled_records"]],
                [(14, 584, 1)],
            )

    def test_public_topology_formula_and_unresolved_control_state(self):
        disable_masks = [0xFF, 0xFF, 0x01, 0x00, 0x00, 0xFF, 0x01, 0x01]
        fixture = {
            name: {"status": "ok", "raw": "0x00000000"}
            for name in (
                "GPC_DEFECTIVE", "OPT_GPC_DISABLE", "OPT_GPC_DISABLE_CP",
                "CTRL_OPT_GPC", "STATUS_OPT_GPC", "PES_DEFECTIVE",
                "OPT_PES_DISABLE",
            )
        }
        for gpc, disable in enumerate(disable_masks):
            values = {
                "TPC_GPC%d_DEFECTIVE" % gpc: 0,
                "OPT_TPC_GPC%d_DISABLE" % gpc: disable,
                "OPT_TPC_GPC%d_RECONFIG" % gpc: 0x04,
                "CTRL_OPT_TPC_GPC%d" % gpc: 0,
                "RECONFIG_OVERRIDE_TPC_GPC%d" % gpc: 0x04,
                "DISABLE_EXTEND_TPC_GPC%d" % gpc: 0,
                "STATUS_OPT_TPC_GPC%d" % gpc: disable,
            }
            for name, value in values.items():
                fixture[name] = {"status": "ok", "raw": "0x%08x" % value}

        result = self.xray.analyze_tpc_layers(fixture)
        self.assertEqual(result["state"], "complete")
        self.assertEqual(result["totals"]["effective_enabled_tpcs"], 37)
        self.assertEqual(result["sm_count_if_two_sms_per_tpc"]["effective_sms"], 74)
        self.assertEqual(
            (result["architecture_capacity"]["maximum_tpcs"],
             result["architecture_capacity"]["maximum_sms"]),
            (64, 128),
        )
        self.assertTrue(all(item["base_formula_assessable"] for item in result["per_gpc"]))
        self.assertTrue(all(item["base_formula_matches"] for item in result["per_gpc"]))
        self.assertEqual(
            result["evidence_separation"]["empirical_observations"],
            ["the restricted base formula matches all assessable retained samples"],
        )

        fixture["CTRL_OPT_TPC_GPC0"] = {
            "status": "ok", "raw": "0x00000001"
        }
        unresolved = self.xray.analyze_tpc_layers(fixture)
        self.assertFalse(unresolved["per_gpc"][0]["base_formula_assessable"])
        self.assertIsNone(unresolved["per_gpc"][0]["base_formula_matches"])
        self.assertEqual(unresolved["state"], "incomplete")
        self.assertIn(
            "nonzero_control_or_disable_extend", unresolved["capacity_blockers"]
        )
        self.assertIsNone(unresolved["sm_count_if_two_sms_per_tpc"])

    def test_memory_capacity_layers_cover_64_80_96_and_reject_pair_mismatch(self):
        def expand(mask):
            value = 0
            for bit in range(12):
                if mask & (1 << bit):
                    value |= 3 << (2 * bit)
            return value

        def reading(value):
            return {"status": "ok", "raw": "0x%08x" % value}

        def fixture(defect_fbp, disable_fbp):
            defect_sub = expand(defect_fbp)
            disable_sub = expand(disable_fbp)
            values = {
                "FBP_DEFECTIVE": defect_fbp,
                "OPT_FBP_DISABLE": disable_fbp,
                "OPT_FBP_DISABLE_CP": 0,
                "CTRL_OPT_FBP": 0,
                "STATUS_OPT_FBP": disable_fbp,
                "FBPA_DEFECTIVE": defect_sub,
                "OPT_FBPA_DISABLE": disable_sub,
                "OPT_FBPA_DISABLE_CP": 0,
                "CTRL_OPT_FBPA": 0,
                "STATUS_OPT_FBPA": disable_sub,
                "FBIO_DEFECTIVE": defect_sub,
                "OPT_FBIO_DISABLE": disable_sub,
                "OPT_FBIO_DISABLE_CP": 0,
                "CTRL_OPT_FBIO": 0,
                "STATUS_OPT_FBIO": disable_sub,
                "ROP_L2_DEFECTIVE": defect_sub,
                "OPT_ROP_L2_DISABLE": disable_sub,
                "OPT_ROP_L2_DISABLE_CP": 0,
            }
            return {name: reading(value) for name, value in values.items()}

        for defect, expected_target in ((0x00F, 64), (0x840, 80), (0x000, 96)):
            current_disable = defect | 0x012
            result = self.xray.analyze_memory_layers(fixture(defect, current_disable))
            self.assertTrue(result["capacity_projection"]["target_admissible"])
            self.assertEqual(
                result["capacity_projection"]["defect_preserving_target_gib"],
                expected_target,
            )
            self.assertIn(
                result["capacity_projection"]["current_effective_gib"],
                (48, 56, 64, 72, 80, 88, 96),
            )

        inconsistent = fixture(0x840, 0x852)
        inconsistent["FBPA_DEFECTIVE"] = reading(expand(0x840) ^ 1)
        result = self.xray.analyze_memory_layers(inconsistent)
        self.assertFalse(result["capacity_projection"]["target_admissible"])
        self.assertIsNone(result["capacity_projection"]["defect_preserving_target_gib"])
        self.assertEqual(result["state"], "incomplete_or_inconsistent")

    def test_normalized_topology_rejects_unsupported_capacity_classes(self):
        def reading(value):
            return {"status": "ok", "raw": "0x%08x" % value}

        def expand(mask):
            return sum(
                (3 << (2 * bit)) for bit in range(12)
                if mask & (1 << bit)
            )

        def fixture(defect_fbp):
            defect_subpartitions = expand(defect_fbp)
            values = {
                "GPC_DEFECTIVE": 0, "OPT_GPC_DISABLE": 0,
                "STATUS_OPT_GPC": 0,
                "PES_DEFECTIVE": 0, "OPT_PES_DISABLE": 0,
                "FBP_DEFECTIVE": defect_fbp,
                "OPT_FBP_DISABLE": defect_fbp,
                "STATUS_OPT_FBP": defect_fbp,
                "FBPA_DEFECTIVE": defect_subpartitions,
                "OPT_FBPA_DISABLE": defect_subpartitions,
                "STATUS_OPT_FBPA": defect_subpartitions,
                "FBIO_DEFECTIVE": defect_subpartitions,
                "OPT_FBIO_DISABLE": defect_subpartitions,
                "STATUS_OPT_FBIO": defect_subpartitions,
                "ROP_L2_DEFECTIVE": defect_subpartitions,
                "OPT_ROP_L2_DISABLE": defect_subpartitions,
                "OPT_HALF_FBPA_ENABLE": 0,
                "CTRL_OPT_HALF_FBPA": 0,
                "STATUS_HALF_FBPA": 0,
            }
            for gpc in range(self.xray.GA100_GPC_COUNT):
                values.update({
                    "TPC_GPC%d_DEFECTIVE" % gpc: 0,
                    "OPT_TPC_GPC%d_DISABLE" % gpc: 0,
                    "STATUS_OPT_TPC_GPC%d" % gpc: 0,
                    "STATUS_OPT_PES_GPC[%d]" % gpc: 0,
                    "OPT_TPC_GPC%d_RECONFIG" % gpc: 0,
                    "RECONFIG_OVERRIDE_TPC_GPC%d" % gpc: 0,
                    "CTRL_OPT_TPC_GPC%d" % gpc: 0,
                    "DISABLE_EXTEND_TPC_GPC%d" % gpc: 0,
                })
            return {name: reading(value) for name, value in values.items()}

        density = {"qualified": True, "gib_per_subpartition": 4}
        for defect, capacity in ((0x00F, 64), (0x003, 80), (0x000, 96)):
            result = self.xray.normalize_ga100_topology(
                fixture(defect), 4, density
            )
            self.assertTrue(result["memory"]["target_admissible"])
            self.assertEqual(
                result["memory"]["layers"]["defect"]["capacity_gib"],
                capacity,
            )
            self.assertEqual(
                result["memory"]["supported_exact_subpartition_counts"],
                [16, 20, 24],
            )
            self.assertEqual(
                result["memory"]["supported_exact_capacity_classes_gib"],
                [64, 80, 96],
            )

        for defect, diagnostic_capacity in ((0x007, 72), (0x001, 88)):
            result = self.xray.normalize_ga100_topology(
                fixture(defect), 4, density
            )
            self.assertEqual(
                result["memory"]["layers"]["defect"]["capacity_gib"],
                diagnostic_capacity,
            )
            self.assertFalse(result["memory"]["target_admissible"])
            self.assertEqual(result["state"], "incomplete_or_inconsistent")
            self.assertTrue(any(
                "supported exact capacity classes require 16, 20 or 24"
                in violation
                for violation in result["memory"]["invariant_violations"]
            ))

        scaled_density = {"qualified": True, "gib_per_subpartition": 5}
        scaled = self.xray.normalize_ga100_topology(
            fixture(0x003), 5, scaled_density
        )
        self.assertTrue(scaled["memory"]["target_admissible"])
        self.assertEqual(
            scaled["memory"]["layers"]["defect"]["capacity_gib"], 100
        )
        self.assertEqual(
            scaled["memory"]["supported_exact_capacity_classes_gib"],
            [80, 100, 120],
        )

    def test_compute_ceiling_gates_tpcs_by_gpc_defect_disable_and_status(self):
        def reading(value):
            return {"status": "ok", "raw": "0x%08x" % value}

        values = {
            "GPC_DEFECTIVE": reading(0x01),
            "OPT_GPC_DISABLE": reading(0x03),
            "PES_DEFECTIVE": reading(0),
            "OPT_PES_DISABLE": reading(0),
            "OPT_GPC_DISABLE_CP": reading(0),
            "CTRL_OPT_GPC": reading(0),
            "STATUS_OPT_GPC": reading(0x07),
        }
        for gpc in range(8):
            layer_values = {
                "TPC_GPC%d_DEFECTIVE" % gpc: 0,
                "OPT_TPC_GPC%d_DISABLE" % gpc: 0,
                "OPT_TPC_GPC%d_RECONFIG" % gpc: 0,
                "CTRL_OPT_TPC_GPC%d" % gpc: 0,
                "RECONFIG_OVERRIDE_TPC_GPC%d" % gpc: 0xFF,
                "DISABLE_EXTEND_TPC_GPC%d" % gpc: 0,
                "STATUS_OPT_TPC_GPC%d" % gpc: 0,
            }
            values.update({name: reading(value) for name, value in layer_values.items()})
        result = self.xray.analyze_tpc_layers(values)
        counts = result["sm_count_if_two_sms_per_tpc"]
        self.assertEqual(counts["defect_ceiling_sms"], 112)
        self.assertEqual(counts["disable_layer_sms"], 96)
        self.assertEqual(counts["effective_sms"], 80)

    def test_tpc_report_refuses_ceiling_without_pes_parent_witness(self):
        def reading(value):
            return {"status": "ok", "raw": "0x%08x" % value}

        values = {
            name: reading(0)
            for name in (
                "GPC_DEFECTIVE", "OPT_GPC_DISABLE", "OPT_GPC_DISABLE_CP",
                "CTRL_OPT_GPC", "STATUS_OPT_GPC",
            )
        }
        for gpc in range(8):
            values.update({
                "TPC_GPC%d_DEFECTIVE" % gpc: reading(0),
                "OPT_TPC_GPC%d_DISABLE" % gpc: reading(0),
                "OPT_TPC_GPC%d_RECONFIG" % gpc: reading(0),
                "CTRL_OPT_TPC_GPC%d" % gpc: reading(0),
                "RECONFIG_OVERRIDE_TPC_GPC%d" % gpc: reading(0),
                "DISABLE_EXTEND_TPC_GPC%d" % gpc: reading(0),
                "STATUS_OPT_TPC_GPC%d" % gpc: reading(0),
            })

        missing_parent = self.xray.analyze_tpc_layers(values)
        self.assertEqual(missing_parent["state"], "incomplete")
        self.assertIsNone(missing_parent["totals"])
        self.assertIsNone(missing_parent["sm_count_if_two_sms_per_tpc"])
        self.assertEqual(
            missing_parent["legacy_gpc_tpc_only_diagnostic"]["totals"]
            ["defect_ceiling_tpcs"], 64,
        )
        self.assertFalse(missing_parent["legacy_gpc_tpc_only_diagnostic"]
                         ["authoritative_capacity"])
        self.assertIn("PES_DEFECTIVE", missing_parent["parent_closure_missing"])
        self.assertNotIn(
            "defect_ceiling_enabled_tpcs", missing_parent["per_gpc"][0]
        )
        self.assertFalse(
            missing_parent["per_gpc"][0]["legacy_gpc_tpc_only_diagnostic"]
            ["authoritative_capacity"]
        )

        values["PES_DEFECTIVE"] = reading(1)
        values["OPT_PES_DISABLE"] = reading(1)
        values["STATUS_OPT_TPC_GPC0"] = reading(0x07)
        with_parent = self.xray.analyze_tpc_layers(values)
        self.assertEqual(with_parent["state"], "complete")
        self.assertEqual(with_parent["sm_count_if_two_sms_per_tpc"]
                         ["defect_ceiling_sms"], 122)

        contradictory = dict(values)
        contradictory["OPT_PES_DISABLE"] = reading(0)
        inconsistent = self.xray.analyze_tpc_layers(contradictory)
        self.assertEqual(inconsistent["state"], "inconsistent")
        self.assertIsNone(inconsistent["sm_count_if_two_sms_per_tpc"])
        self.assertFalse(inconsistent["capacity_authoritative"])
        self.assertFalse(inconsistent["gpc_layers"]
                         ["complete_for_capacity_gating"])
        self.assertTrue(inconsistent["invariant_violations"])
        self.assertNotIn(
            "defect_ceiling_enabled_tpcs", inconsistent["per_gpc"][0]
        )

        contradictory = dict(values)
        contradictory["STATUS_OPT_TPC_GPC0"] = reading(0)
        normalized = self.xray.normalize_ga100_topology(contradictory)
        self.assertTrue(any(
            "effective status" in issue
            for issue in normalized["compute"]["invariant_violations"]
        ))
        self.assertEqual(normalized["state"], "inconsistent")
        inconsistent = self.xray.analyze_tpc_layers(contradictory)
        self.assertEqual(inconsistent["state"], "inconsistent")
        self.assertIsNone(inconsistent["sm_count_if_two_sms_per_tpc"])
        self.assertIn(
            "compute_topology_invariant_violation",
            inconsistent["capacity_blockers"],
        )

        del values["OPT_TPC_GPC0_RECONFIG"]
        del values["RECONFIG_OVERRIDE_TPC_GPC0"]
        without_policy = self.xray.analyze_tpc_layers(values)
        self.assertEqual(without_policy["state"], "incomplete")
        self.assertEqual(without_policy["sm_count_if_two_sms_per_tpc"]
                         ["defect_ceiling_sms"], 122)
        self.assertIsNone(without_policy["sm_count_if_two_sms_per_tpc"]
                          ["current_reconfig_marked_sms"])

        values["TPC_GPC0_DEFECTIVE"] = {"status": "ok", "raw": "bad"}
        malformed = self.xray.analyze_tpc_layers(values)
        self.assertEqual(malformed["state"], "incomplete")
        self.assertIsNone(malformed["sm_count_if_two_sms_per_tpc"])
        self.assertIn("TPC_GPC0_DEFECTIVE", malformed["missing_or_unusable"])


if __name__ == "__main__":
    unittest.main()
