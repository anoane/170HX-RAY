# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert tests for evidence-labeled rate and RECONFIG review."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_rate_reconfig_review as REVIEW  # noqa: E402


class RateReviewTests(unittest.TestCase):
    def test_packed_eight_fives_cross_block_and_keep_private_byte(self):
        blocks = {(2, 78): 0xDB6D, (2, 79): 0x6DB6}
        live = {name: 5 for name in REVIEW.RATE_READOUT_NAMES}
        out = REVIEW.review_rate_select(blocks, live, dp_readout=1)
        self.assertEqual(out["ff_packed_24"], 0xB6DB6D)
        self.assertEqual(out["ff_slots_0_to_7"], [5] * 8)
        self.assertEqual(out["o79_unassigned_upper_byte"], 0x6D)
        self.assertTrue(out["uniform_live_agreement"])
        self.assertEqual(out["dp_readout"], 1)
        self.assertEqual(out["slot_to_operation_mapping"], "unconfirmed")
        self.assertEqual(out["physical_writes"], [])
        self.assertFalse(out["execution_eligible"])

    def test_missing_block_stays_unknown(self):
        out = REVIEW.review_rate_select({(2, 78): 0xDB6D})
        self.assertEqual(out["status"], "incomplete")
        self.assertIsNone(out["ff_slots_0_to_7"])
        self.assertEqual(out["missing"], ["C2/O79"])

    def test_partial_or_nonuniform_live_values_do_not_assign_bit_order(self):
        blocks = {(2, 78): 0xDB6D, (2, 79): 0x6DB6}
        partial = REVIEW.review_rate_select(blocks, {"ss_ffma": 5})
        self.assertIsNone(partial["uniform_live_agreement"])
        nonuniform = REVIEW.review_rate_select(
            blocks,
            {
                name: (0 if i == 0 else 5)
                for i, name in enumerate(REVIEW.RATE_READOUT_NAMES)
            },
        )
        self.assertIsNone(nonuniform["uniform_live_agreement"])

    def test_bad_word_and_bad_readout_fail(self):
        with self.assertRaises(ValueError):
            REVIEW.review_rate_select({(2, 78): 0x10000, (2, 79): 0})
        with self.assertRaises(ValueError):
            REVIEW.review_rate_select({(2, 78): 0, (2, 79): 0}, {"ss_ffma": 8})


class ReconfigReviewTests(unittest.TestCase):
    def test_byte_positions_and_evidence_labels(self):
        blocks = {(1, b): 0 for b in range(24, 29)}
        blocks[(1, 24)] = 0x1200
        blocks[(1, 26)] = 0x0101  # GPC3 and GPC4
        blocks[(1, 28)] = 0xAB01  # GPC7; high byte is not a GPC
        out = REVIEW.review_reconfig(blocks)
        gpcs = out["gpcs"]
        self.assertEqual(
            [(g["block"], g["byte_shift"]) for g in gpcs],
            [(24, 8), (25, 0), (25, 8), (26, 0), (26, 8), (27, 0), (27, 8), (28, 0)],
        )
        self.assertEqual([g["ff_byte"] for g in gpcs], [0x12, 0, 0, 1, 1, 0, 0, 1])
        self.assertEqual(gpcs[3]["coordinate_evidence"], "specimen_supported")
        self.assertEqual(gpcs[7]["coordinate_evidence"], "specimen_supported")
        self.assertEqual(gpcs[0]["coordinate_evidence"], "stride_inferred")
        self.assertEqual(gpcs[6]["coordinate_evidence"], "stride_inferred")
        self.assertEqual(out["unassigned_block28_high"], 0xAB)
        self.assertEqual(out["physical_writes"], [])
        self.assertFalse(out["execution_eligible"])

    def test_missing_block_does_not_become_zero(self):
        out = REVIEW.review_reconfig({(1, 26): 0x0101})
        self.assertIsNone(out["gpcs"][0]["ff_byte"])
        self.assertTrue(out["gpcs"][0]["missing_ff_block"])
        self.assertEqual(out["gpcs"][3]["ff_byte"], 1)
        self.assertIsNone(out["gpcs"][5]["ff_byte"])
        self.assertIsNone(out["unassigned_block28_high"])

    def test_live_mismatch_and_defect_mask_are_visible(self):
        out = REVIEW.review_reconfig(
            {(1, 26): 0x0301},
            {
                3: {
                    "reconfig": 0x02,
                    "tpc_disable": 0,
                    "tpc_defective": 0,
                    "tpc_status": 0x02,
                    "override": 0,
                    "latch": 0,
                    "gpc_disabled": False,
                },
                4: {
                    "reconfig": 0x03,
                    "tpc_disable": 0,
                    "tpc_defective": 0x01,
                    "tpc_status": 0x03,
                    "override": 0,
                    "latch": 0,
                    "gpc_disabled": False,
                },
            },
        )
        g3, g4 = out["gpcs"][3], out["gpcs"][4]
        self.assertFalse(g3["ff_live_equal"])
        self.assertEqual(g3["ff_only"], 1)
        self.assertEqual(g3["live_only"], 2)
        self.assertEqual(g3["status_witness"], 0)
        self.assertEqual(g4["defect_backed"], 1)
        self.assertEqual(g4["potentially_effective_ff"], 2)
        self.assertEqual(g4["status_witness"], 2)

    def test_no_status_witness_for_disabled_or_unknown_gpc(self):
        blocks = {(1, 26): 1}
        base = {
            "reconfig": 1,
            "tpc_disable": 0,
            "tpc_defective": 0,
            "tpc_status": 1,
            "override": 0,
        }
        unknown = REVIEW.review_reconfig(blocks, {3: base})["gpcs"][3]
        disabled = REVIEW.review_reconfig(blocks, {3: dict(base, gpc_disabled=True)})[
            "gpcs"
        ][3]
        self.assertIsNone(unknown["status_witness"])
        self.assertIsNone(disabled["status_witness"])

    def test_bad_word_or_live_value_fails(self):
        with self.assertRaises(ValueError):
            REVIEW.review_reconfig({(1, 26): -1})
        with self.assertRaises(ValueError):
            REVIEW.review_reconfig({(1, 26): 1}, {3: {"reconfig": 0x100}})


if __name__ == "__main__":
    unittest.main()
