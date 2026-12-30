# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert regression tests for the five typed storage planes."""

import inspect
import operator
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_storage_planes as PLANES  # noqa: E402


def ff_word(chain, block, data):
    return (data << 16) | (block << 6) | chain


def iff_write(address, value):
    return (((address >> 2) << 6) | 0x3D, value)


def iff_descriptor(image, start, end, active_start, active_last,
                   live_start=None, live_last=None):
    return PLANES.IFFDescriptor(
        fuseless_start=start,
        fuseless_end=end,
        active_start=active_start,
        active_last=active_last,
        image_sha256=PLANES.words_sha256(image),
        suffix_sha256=PLANES.words_sha256(image[active_start:end + 1]),
        source="unit-test exact image",
        live_start=live_start,
        live_last=live_last,
    )


class StoragePlaneTestCase(unittest.TestCase):
    def assert_contract(self, result):
        self.assertEqual(result["schema"], PLANES.RESULT_SCHEMA)
        self.assertIs(result["authority"], False)
        self.assertIs(result["hardware_access_performed"], False)
        self.assertEqual(
            set(result["evidence_stages"]),
            {
                "observed", "representable", "plannable",
                "execution_eligible", "physically_validated",
            },
        )
        self.assertIs(result["evidence_stages"]["execution_eligible"], False)
        self.assertIs(result["evidence_stages"]["physically_validated"], False)


class FFPlaneTests(StoragePlaneTestCase):
    def image_and_descriptor(self):
        image = [0] * PLANES.MAIN_ROWS
        image[10] = ff_word(1, 2, 0xFFFF)
        image[25:27] = iff_write(0x82381C, 0x88888888)
        descriptor = PLANES.FFWindowDescriptor(
            10, 30, 25, PLANES.words_sha256(image), "unit-test live descriptor"
        )
        return image, descriptor

    def test_blank_append_replays_last_wins_and_models_inert_then_arm(self):
        image, descriptor = self.image_and_descriptor()
        result = PLANES.plan_ff_append(
            image,
            descriptor,
            [PLANES.FFRecordIntent(1, 2, 0xFFFE, "clear-logical-bit")],
            PLANES.FFReservePolicy(
                boot_buffer_rows=1, correction_rows=1, recovery_rows=1,
                sm_redisable_rows=1, revert_tail_rows=1,
            ),
            inert_then_arm=True,
        )
        self.assert_contract(result)
        self.assertTrue(result["evidence_stages"]["plannable"])
        operation = result["details"]["operations"][0]
        self.assertEqual(operation["row"], 11)
        self.assertEqual(operation["final_word"], "0xfffe0081")
        self.assertEqual([phase["phase"] for phase in operation["phases"]],
                         ["inert", "arm"])
        self.assertEqual(operation["phases"][0]["after"], "0xfffe0080")
        self.assertEqual(operation["phases"][1]["one_bits_delta"], "0x00000001")
        self.assertEqual(result["details"]["reserved_contiguous_rows"], [12, 16])

    def test_internal_blank_hole_is_not_reused(self):
        image, descriptor = self.image_and_descriptor()
        image[12] = ff_word(1, 3, 0x1234)
        descriptor = PLANES.FFWindowDescriptor(
            10, 30, 25, PLANES.words_sha256(image), "unit-test hole"
        )
        result = PLANES.plan_ff_append(
            image, descriptor,
            [PLANES.FFRecordIntent(1, 2, 0xFFFE, "after-hole")],
            PLANES.FFReservePolicy(recovery_rows=1),
        )
        self.assertEqual(result["details"]["operations"][0]["row"], 13)

    def test_noop_reserve_shortage_and_incomplete_image_refuse(self):
        image, descriptor = self.image_and_descriptor()
        noop = PLANES.plan_ff_append(
            image, descriptor,
            [PLANES.FFRecordIntent(1, 2, 0xFFFF, "noop")],
            PLANES.FFReservePolicy(),
        )
        self.assert_contract(noop)
        self.assertFalse(noop["evidence_stages"]["plannable"])
        short = PLANES.plan_ff_append(
            image, descriptor,
            [PLANES.FFRecordIntent(1, 2, 0xFFFE, "too-large-reserve")],
            PLANES.FFReservePolicy(recovery_rows=14),
        )
        self.assertFalse(short["evidence_stages"]["plannable"])
        with self.assertRaises(PLANES.StoragePlaneError):
            PLANES.plan_ff_append(
                image[:-1], descriptor,
                [PLANES.FFRecordIntent(1, 2, 0, "bad-image")],
                PLANES.FFReservePolicy(),
            )


class FPFPlaneTests(StoragePlaneTestCase):
    @staticmethod
    def native_review_image():
        rows = [0] * PLANES.MAIN_ROWS
        rows[16] = rows[17] = 1 << 31  # post-ECO subrevision 1
        live = {
            "NV_FUSE_OPT_SUBREVISION": 1,
            "OPT_ECC_EN": 0,
            "OPT_ROW_REMAPPER_EN": 0,
            "OPT_SM_TTU_EN": 0,
            "OPT_SM_SPEED_SELECT_DP": 0,
            "OPT_OPENGL_EN": 0,
            "OPT_VGX_EN": 0,
        }
        return rows, live

    @staticmethod
    def native_fields(result):
        return {entry["field_id"]: entry
                for entry in result["details"]["field_reviews"]}

    def test_native_target_review_is_hardware_inert_and_granular(self):
        rows, live = self.native_review_image()
        result = PLANES.review_native_column_targets(
            rows, [0] * PLANES.RIR_ROWS, live, 512)
        self.assert_contract(result)
        self.assertFalse(result["evidence_stages"]["plannable"])
        fields = self.native_fields(result)
        self.assertEqual(fields["OPT_ECC_EN"]["status"], "review-candidate")
        self.assertEqual(fields["OPT_ROW_REMAPPER_EN"]["status"], "review-candidate")
        self.assertEqual(fields["OPT_SM_TTU_EN"]["status"], "at-target")
        self.assertEqual(fields["OPT_SM_SPEED_SELECT_DP"]["status"], "at-target")
        self.assertEqual(fields["OPT_OPENGL_EN"]["status"], "review-candidate")
        self.assertEqual(fields["OPT_VGX_EN"]["status"], "review-candidate")
        self.assertEqual(fields["OPT_ECC_EN"]["burn_columns"],
                         [6 * 32 + 28, 7 * 32 + 28])

    def test_ecc_undo_refuses_ecc_and_remapper_without_blocking_other_features(self):
        rows, live = self.native_review_image()
        rows[6] |= 1 << 29
        rows[7] |= 1 << 29
        result = PLANES.review_native_column_targets(
            rows, [0] * PLANES.RIR_ROWS, live, 512)
        fields = self.native_fields(result)
        self.assertEqual(fields["OPT_ECC_EN"]["status"], "refused")
        self.assertEqual(fields["OPT_ROW_REMAPPER_EN"]["status"], "refused")
        self.assertIn("software ECC", fields["OPT_ROW_REMAPPER_EN"]["field_refusals"][0])
        self.assertEqual(fields["OPT_OPENGL_EN"]["status"], "review-candidate")

    def test_native_target_copy_mismatch_refuses_only_field_and_dependent_remap(self):
        rows, live = self.native_review_image()
        rows[6] |= 1 << 28
        result = PLANES.review_native_column_targets(
            rows, [0] * PLANES.RIR_ROWS, live, 512, features=("ecc",))
        fields = self.native_fields(result)
        self.assertEqual(fields["OPT_ECC_EN"]["status"], "refused")
        self.assertEqual(fields["OPT_ROW_REMAPPER_EN"]["status"], "refused")
        self.assertEqual(fields["OPT_SM_TTU_EN"]["status"], "at-target")

    def test_native_target_existing_iff_conflict_blocks_bundle(self):
        rows, live = self.native_review_image()
        rows[510:512] = iff_write(0x00820228, 0)
        result = PLANES.review_native_column_targets(
            rows, [0] * PLANES.RIR_ROWS, live, 510, features=("ecc",))
        fields = self.native_fields(result)
        self.assertEqual(fields["OPT_ECC_EN"]["status"], "blocked")
        self.assertIn("IFF", fields["OPT_ECC_EN"]["field_blockers"][0])
        self.assertEqual(result["details"]["feature_reviews"][0]["status"], "blocked")

    def test_native_target_rir_collision_and_live_mismatch_are_blockers(self):
        rows, live = self.native_review_image()
        live["OPT_ECC_EN"] = 1
        rir = [0] * PLANES.RIR_ROWS
        rir[0] = ((6 * 32 + 29) << 2) | 1
        result = PLANES.review_native_column_targets(
            rows, rir, live, 512, features=("ecc",))
        fields = self.native_fields(result)
        self.assertEqual(fields["OPT_ECC_EN"]["status"], "blocked")
        self.assertEqual(len(fields["OPT_ECC_EN"]["rir_collisions"]), 1)
        self.assertTrue(any("physical/live" in blocker
                            for blocker in fields["OPT_ECC_EN"]["field_blockers"]))

    def test_native_target_missing_live_and_bad_iff_suffix_fail_closed(self):
        rows, _live = self.native_review_image()
        rows[511] = 0x3D  # truncated WRITE_DW command
        result = PLANES.review_native_column_targets(
            rows, [0] * PLANES.RIR_ROWS,
            {"NV_FUSE_OPT_SUBREVISION": 1}, 511, features=("ecc",))
        fields = self.native_fields(result)
        self.assertEqual(fields["OPT_ECC_EN"]["status"], "blocked")
        self.assertTrue(result["details"]["feature_reviews"][0]["blockers"])

    def test_typed_control_and_rchk_include_both_copies_and_data_neighbors(self):
        result = PLANES.plan_fpf_actions(
            [0] * PLANES.MAIN_ROWS,
            [PLANES.FPFAction("OPT_SM_TTU_EN", "assert-adjacent", "poison-control")],
            [0] * PLANES.RIR_ROWS,
        )
        self.assert_contract(result)
        self.assertTrue(result["evidence_stages"]["plannable"])
        self.assertEqual(
            {(item["row"], item["bit"]) for item in result["details"]["operations"]},
            {(2, 21), (3, 21)},
        )
        self.assertEqual(
            set(result["details"]["rchk_columns"]),
            {2 * 32 + 20, 2 * 32 + 21, 3 * 32 + 20, 3 * 32 + 21},
        )

    def test_no_generic_neighbor_guess_for_row_remapper(self):
        result = PLANES.plan_fpf_actions(
            [0] * PLANES.MAIN_ROWS,
            [PLANES.FPFAction("OPT_ROW_REMAPPER_EN", "assert-primary", "remap")],
            [0] * PLANES.RIR_ROWS,
        )
        self.assertEqual(set(result["details"]["rchk_columns"]),
                         {48 * 32 + 5, 49 * 32 + 5})
        self.assertNotIn(48 * 32 + 4, result["details"]["rchk_columns"])
        self.assertNotIn(48 * 32 + 6, result["details"]["rchk_columns"])

    def test_unknown_coordinate_copy_mismatch_and_rir_collision_are_review_only(self):
        unknown = PLANES.plan_fpf_actions(
            [0] * PLANES.MAIN_ROWS,
            [PLANES.FPFAction("OPT_UNMAPPED", "assert-primary", "unknown")],
            [0] * PLANES.RIR_ROWS,
        )
        self.assert_contract(unknown)
        self.assertFalse(unknown["evidence_stages"]["representable"])
        self.assertEqual(unknown["details"]["operations"], [])

        mismatch_image = [0] * PLANES.MAIN_ROWS
        mismatch_image[2] |= 1 << 21
        mismatch = PLANES.plan_fpf_actions(
            mismatch_image,
            [PLANES.FPFAction("OPT_SM_TTU_EN", "assert-adjacent", "mismatch")],
            [0] * PLANES.RIR_ROWS,
        )
        self.assertFalse(mismatch["evidence_stages"]["plannable"])
        self.assertIn("disagree", mismatch["blockers"][0])

        protected_column = 2 * 32 + 21
        rir = [0] * PLANES.RIR_ROWS
        rir[0] = (protected_column << 2) | 1
        collision = PLANES.plan_fpf_actions(
            [0] * PLANES.MAIN_ROWS,
            [PLANES.FPFAction("OPT_SM_TTU_EN", "assert-adjacent", "rir")],
            rir,
        )
        self.assertFalse(collision["evidence_stages"]["plannable"])
        self.assertEqual(collision["details"]["rir_collisions"][0]["target_column"],
                         protected_column)

    def test_dp_opengl_vgx_and_ecc_roles_are_explicit(self):
        actions = [
            PLANES.FPFAction("OPT_SM_SPEED_SELECT_DP", "assert-adjacent", "dp"),
            PLANES.FPFAction("OPT_OPENGL_EN", "assert-primary", "opengl"),
            PLANES.FPFAction("OPT_VGX_EN", "assert-primary", "vgx"),
            PLANES.FPFAction("OPT_ECC_EN", "assert-primary", "ecc"),
        ]
        result = PLANES.plan_fpf_actions(
            [0] * PLANES.MAIN_ROWS, actions, [0] * PLANES.RIR_ROWS
        )
        self.assertTrue(result["evidence_stages"]["plannable"])
        selected = {(item["field_id"], item["row"], item["bit"])
                    for item in result["details"]["operations"]}
        self.assertIn(("OPT_SM_SPEED_SELECT_DP", 6, 27), selected)
        self.assertIn(("OPT_OPENGL_EN", 6, 18), selected)
        self.assertIn(("OPT_VGX_EN", 22, 19), selected)
        self.assertIn(("OPT_ECC_EN", 6, 28), selected)

        overclaim = PLANES.plan_fpf_actions(
            [0] * PLANES.MAIN_ROWS,
            [PLANES.FPFAction("OPT_ECC_EN", "assert-undo", "not-proven")],
            [0] * PLANES.RIR_ROWS,
        )
        self.assertFalse(overclaim["evidence_stages"]["representable"])
        self.assertEqual(overclaim["details"]["operations"], [])


class IFFPlaneTests(StoragePlaneTestCase):
    def test_set_field_suffix_requires_valid_structure_and_known_effects(self):
        image = [0] * PLANES.MAIN_ROWS
        image[488] = 0x3E  # SET_FIELD with an invalid zero-width field spec.
        descriptor = iff_descriptor(image, 222, 511, 488, 488,
                                    live_start=488, live_last=488)
        decoded = PLANES.decode_iff_suffix(image, descriptor)
        self.assertFalse(decoded["evidence_stages"]["representable"])
        self.assertEqual(decoded["details"]["malformed_set_field_rows"], [488])
        refused = PLANES.plan_iff_prefix(
            image, descriptor,
            [PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "ss0"
            )],
            PLANES.IFFReservePolicy(),
        )
        self.assertFalse(refused["evidence_stages"]["plannable"])

        image[488] = 0x3E | (4 << 6) | (31 << 13)
        descriptor = iff_descriptor(image, 222, 511, 488, 488,
                                    live_start=488, live_last=488)
        decoded = PLANES.decode_iff_suffix(image, descriptor)
        self.assertFalse(decoded["evidence_stages"]["representable"])
        self.assertEqual(decoded["details"]["malformed_set_field_rows"], [488])

        image[488] = 0xBE  # Structurally valid one-bit SET_FIELD, unmapped space.
        descriptor = iff_descriptor(image, 222, 511, 488, 488,
                                    live_start=488, live_last=488)
        decoded = PLANES.decode_iff_suffix(image, descriptor)
        self.assertTrue(decoded["evidence_stages"]["representable"])
        self.assertTrue(decoded["details"]["decoded_records"][0]["structurally_valid"])
        refused = PLANES.plan_iff_prefix(
            image, descriptor,
            [PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "ss0"
            )],
            PLANES.IFFReservePolicy(),
        )
        self.assertFalse(refused["evidence_stages"]["plannable"])
        self.assertIn("SET_FIELD", refused["blockers"][0])

        image[488:490] = PLANES.IFF_RETARGET_POLICIES[
            "P2P_PRIV_FROM_FACTORY_TRAP13"
        ]["source_words"]
        image[490] = 0xBE
        descriptor = iff_descriptor(image, 222, 511, 488, 490,
                                    live_start=488, live_last=490)
        retarget = PLANES.plan_iff_retargets(
            image, descriptor,
            [PLANES.IFFRetargetIntent(
                "P2P_PRIV_FROM_FACTORY_TRAP13", "p2p"
            )],
        )
        self.assertFalse(retarget["evidence_stages"]["plannable"])
        self.assertIn("SET_FIELD", retarget["blockers"][0])

    def test_exact_ss0_ss1_words_decode_with_command_operands(self):
        image = [0] * PLANES.MAIN_ROWS
        image[484:488] = [0x082381FD, 0x88888888, 0x0823823D, 0x00000008]
        descriptor = iff_descriptor(image, 222, 511, 484, 487)
        result = PLANES.decode_iff_suffix(image, descriptor)
        self.assert_contract(result)
        self.assertTrue(result["evidence_stages"]["representable"])
        active = [item for item in result["details"]["decoded_records"]
                  if item["active"]]
        self.assertEqual([item["address"] for item in active],
                         ["0x0082381c", "0x00823820"])
        self.assertEqual([item["value"] for item in active],
                         ["0x88888888", "0x00000008"])

    def test_prefix_allocator_reproduces_conditioned_four_word_recipe(self):
        image = [0] * PLANES.MAIN_ROWS
        image[488:490] = iff_write(0x000D568, 0x0000EF8F)
        descriptor = iff_descriptor(image, 222, 511, 488, 489,
                                    live_start=488, live_last=489)
        result = PLANES.plan_iff_prefix(
            image,
            descriptor,
            [
                PLANES.IFFWriteDwordIntent(
                    "FEAT_OVR_SM_SPD", 0x88888888, "ss0"
                ),
                PLANES.IFFWriteDwordIntent(
                    "FEAT_OVR_SM_SPD_1", 0x00000008, "ss1"
                ),
            ],
            PLANES.IFFReservePolicy(
                ff_future_rows=2, correction_rows=2, recovery_rows=1
            ),
        )
        self.assert_contract(result)
        self.assertTrue(result["evidence_stages"]["plannable"])
        self.assertEqual(result["details"]["final_iff_start"], 484)
        self.assertEqual(
            [operation["row_start"] for operation in result["details"]["operations"]],
            [484, 486],
        )
        self.assertTrue(result["details"]["original_suffix_preserved"])

    def test_prefix_models_physical_boundary_separately_from_live_pointer(self):
        image = [0] * PLANES.MAIN_ROWS
        image[484:488] = [0x082381FD, 0x88888888, 0x0823823D, 0x00000008]
        image[488:490] = iff_write(0x000D568, 0x0000EF8F)
        descriptor = iff_descriptor(image, 222, 511, 484, 489,
                                    live_start=488, live_last=489)
        result = PLANES.decode_iff_suffix(image, descriptor)
        self.assertTrue(result["evidence_stages"]["representable"])
        self.assertEqual(result["details"]["descriptor"]["active_start"], 484)
        self.assertEqual(result["details"]["descriptor"]["live_start"], 488)
        refused = PLANES.plan_iff_prefix(
            image,
            descriptor,
            [PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "another-epoch"
            )],
            PLANES.IFFReservePolicy(),
        )
        self.assertFalse(refused["evidence_stages"]["plannable"])
        self.assertIn("different epochs", refused["blockers"][0])

    def test_whole_stream_allocator_replays_exact_requested_order(self):
        image = [0] * PLANES.MAIN_ROWS
        descriptor = iff_descriptor(image, 222, 511, 512, 511)
        result = PLANES.plan_iff_replacement(
            image,
            descriptor,
            [
                PLANES.IFFWriteDwordIntent(
                    "FEAT_OVR_SM_SPD", 0x88888888, "replace-ss0"
                ),
                PLANES.IFFWriteDwordIntent(
                    "FEAT_OVR_SM_SPD_1", 0x00000008, "replace-ss1"
                ),
            ],
            PLANES.IFFReservePolicy(recovery_rows=5),
        )
        self.assert_contract(result)
        self.assertTrue(result["evidence_stages"]["plannable"])
        self.assertEqual(result["details"]["final_iff_start"], 508)
        self.assertEqual(
            [item["target_id"] for item in result["details"]["compiled_records"]],
            ["FEAT_OVR_SM_SPD", "FEAT_OVR_SM_SPD_1"],
        )
        self.assertEqual(
            [item["row_start"] for item in result["details"]["placements"]],
            [508, 510],
        )

    def test_unknown_target_collision_and_reserve_refuse(self):
        image = [0] * PLANES.MAIN_ROWS
        image[488:490] = iff_write(0x000D568, 0x0000EF8F)
        descriptor = iff_descriptor(image, 222, 511, 488, 489)
        unknown = PLANES.plan_iff_prefix(
            image, descriptor,
            [PLANES.IFFWriteDwordIntent("RAW_0x1234", 1, "raw")],
            PLANES.IFFReservePolicy(),
        )
        self.assertFalse(unknown["evidence_stages"]["representable"])
        self.assertEqual(unknown["details"]["operations"], [])

        collision_image = list(image)
        collision_image[486] = ff_word(1, 7, 0x1111)
        collision_descriptor = iff_descriptor(collision_image, 222, 511, 488, 489)
        collision = PLANES.plan_iff_prefix(
            collision_image, collision_descriptor,
            [PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "ss0"
            )],
            PLANES.IFFReservePolicy(),
        )
        self.assertFalse(collision["evidence_stages"]["plannable"])

        reserve_image = list(image)
        reserve_image[483] = ff_word(1, 7, 0x1111)
        reserve_descriptor = iff_descriptor(reserve_image, 222, 511, 488, 489)
        reserve = PLANES.plan_iff_prefix(
            reserve_image, reserve_descriptor,
            [
                PLANES.IFFWriteDwordIntent(
                    "FEAT_OVR_SM_SPD", 0x88888888, "ss0"
                ),
                PLANES.IFFWriteDwordIntent(
                    "FEAT_OVR_SM_SPD_1", 0x00000008, "ss1"
                ),
            ],
            PLANES.IFFReservePolicy(recovery_rows=1),
        )
        self.assertFalse(reserve["evidence_stages"]["plannable"])

        later_conflict_image = [0] * PLANES.MAIN_ROWS
        later_conflict_image[488:490] = iff_write(0x0082381C, 0x00000001)
        later_conflict_descriptor = iff_descriptor(
            later_conflict_image, 222, 511, 488, 489
        )
        later_conflict = PLANES.plan_iff_prefix(
            later_conflict_image, later_conflict_descriptor,
            [PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "defeated-ss0"
            )],
            PLANES.IFFReservePolicy(),
        )
        self.assertFalse(later_conflict["evidence_stages"]["plannable"])
        self.assertIn("defeat", later_conflict["blockers"][0])

        already_image = [0] * PLANES.MAIN_ROWS
        already_image[488:490] = iff_write(0x0082381C, 0x88888888)
        already_descriptor = iff_descriptor(already_image, 222, 511, 488, 489)
        already = PLANES.plan_iff_prefix(
            already_image, already_descriptor,
            [PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "duplicate-ss0"
            )],
            PLANES.IFFReservePolicy(),
        )
        self.assertFalse(already["evidence_stages"]["plannable"])
        self.assertIn("already", already["blockers"][0])

    def test_whole_stream_initializer_never_replaces_existing_iff_or_ff(self):
        image = [0] * PLANES.MAIN_ROWS
        image[487] = ff_word(1, 7, 0x1111)
        image[488:490] = iff_write(0x000D568, 0x0000EF8F)
        descriptor = iff_descriptor(image, 222, 511, 488, 489)
        refused = PLANES.plan_iff_replacement(
            image,
            descriptor,
            [PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "do-not-replace"
            )],
            PLANES.IFFReservePolicy(),
        )
        self.assertFalse(refused["evidence_stages"]["plannable"])
        self.assertIn("empty physical IFF stream", refused["blockers"][0])

        empty = [0] * PLANES.MAIN_ROWS
        empty[508] = ff_word(1, 7, 0x1111)
        empty_descriptor = iff_descriptor(empty, 222, 511, 512, 511)
        protected = PLANES.plan_iff_replacement(
            empty,
            empty_descriptor,
            [PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "protect-ff"
            )],
            PLANES.IFFReservePolicy(recovery_rows=2),
        )
        self.assertFalse(protected["evidence_stages"]["plannable"])
        self.assertIn("existing FF state", protected["blockers"][0])

    def test_live_last_must_end_a_record_but_may_end_on_null_padding(self):
        image = [0] * PLANES.MAIN_ROWS
        image[488:490] = iff_write(0x000D568, 0x0000EF8F)
        valid = iff_descriptor(image, 222, 511, 488, 489,
                               live_start=488, live_last=507)
        decoded = PLANES.decode_iff_suffix(image, valid)
        self.assertTrue(decoded["evidence_stages"]["representable"])

        bad = iff_descriptor(image, 222, 511, 488, 489,
                             live_start=488, live_last=488)
        refused = PLANES.decode_iff_suffix(image, bad)
        self.assertFalse(refused["evidence_stages"]["representable"])
        self.assertIn("operand", refused["blockers"][0])

    def test_exact_p2p_retarget_is_separate_and_consumes_no_rows(self):
        image = [0] * PLANES.MAIN_ROWS
        policy = PLANES.IFF_RETARGET_POLICIES["P2P_PRIV_FROM_FACTORY_TRAP13"]
        image[488:490] = policy["source_words"]
        descriptor = iff_descriptor(image, 222, 511, 488, 489,
                                    live_start=488, live_last=489)
        result = PLANES.plan_iff_retargets(
            image, descriptor,
            [PLANES.IFFRetargetIntent(
                "P2P_PRIV_FROM_FACTORY_TRAP13", "p2p"
            )],
        )
        self.assert_contract(result)
        self.assertTrue(result["evidence_stages"]["plannable"])
        self.assertEqual(result["details"]["row_count_consumed"], 0)
        operation = result["details"]["operations"][0]
        self.assertEqual(operation["row_start"], 488)
        self.assertEqual(operation["one_bits_deltas"],
                         ["0x00189c80", "0xfffffff7"])

    def test_suffix_digest_mismatch_fails_closed(self):
        image = [0] * PLANES.MAIN_ROWS
        image[488:490] = iff_write(0x000D568, 0x0000EF8F)
        descriptor = iff_descriptor(image, 222, 511, 488, 489)
        bad = PLANES.IFFDescriptor(
            descriptor.fuseless_start, descriptor.fuseless_end,
            descriptor.active_start, descriptor.active_last,
            descriptor.image_sha256, "0" * 64, descriptor.source,
        )
        result = PLANES.decode_iff_suffix(image, bad)
        self.assert_contract(result)
        self.assertFalse(result["evidence_stages"]["representable"])


class SWIFFPlaneTests(StoragePlaneTestCase):
    def saved_snapshot(self, observation_id="save-1"):
        visible = [0] * 20
        return PLANES.SWIFFSnapshot(
            False, 488, 507, False, "physical",
            PLANES.words_sha256(visible), observation_id,
        )

    def intents(self):
        return [
            PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD", 0x88888888, "ss0"
            ),
            PLANES.IFFWriteDwordIntent(
                "FEAT_OVR_SM_SPD_1", 0x00000008, "ss1"
            ),
        ]

    def test_save_apply_readback_restore_transcript(self):
        sandbox = PLANES.SWIFFSandbox(
            PLANES.SWIFFBounds(222, 511, "unit-test descriptor")
        )
        saved_words = [0] * 20
        save = sandbox.save(saved_words, self.saved_snapshot())
        apply = sandbox.apply(self.intents())
        self.assert_contract(save)
        self.assert_contract(apply)
        expected = apply["details"]["expected_snapshot"]
        visible = [int(value, 16) for value in apply["details"]["expected_words"]]
        applied_snapshot = PLANES.SWIFFSnapshot(
            expected["en_sw_override"], expected["iff_start"],
            expected["iff_last"], expected["iff_sw_fusing"],
            expected["row_view"], expected["visible_rows_sha256"], "readback-2",
        )
        readback = sandbox.readback(visible, applied_snapshot)
        restore = sandbox.restore(saved_words, self.saved_snapshot("restore-3"))
        self.assertTrue(readback["evidence_stages"]["plannable"])
        self.assertTrue(restore["evidence_stages"]["plannable"])
        self.assertEqual(sandbox.state, "restored")
        self.assertFalse(restore["details"]["persistence_proven"])

    def test_readback_mismatch_poison_is_terminal(self):
        sandbox = PLANES.SWIFFSandbox(
            PLANES.SWIFFBounds(222, 511, "unit-test descriptor")
        )
        saved_words = [0] * 20
        sandbox.save(saved_words, self.saved_snapshot())
        apply = sandbox.apply(self.intents())
        expected = apply["details"]["expected_snapshot"]
        bad_snapshot = PLANES.SWIFFSnapshot(
            expected["en_sw_override"], expected["iff_start"],
            expected["iff_last"], expected["iff_sw_fusing"],
            expected["row_view"], expected["visible_rows_sha256"], "bad-2",
        )
        visible = [int(value, 16) for value in apply["details"]["expected_words"]]
        visible[-1] ^= 1
        result = sandbox.readback(visible, bad_snapshot)
        self.assertFalse(result["evidence_stages"]["plannable"])
        self.assertEqual(sandbox.state, "poisoned")
        with self.assertRaises(PLANES.StoragePlaneError):
            sandbox.restore(saved_words, self.saved_snapshot("restore-3"))

    def test_saved_digest_and_observation_ids_are_not_trusted_implicitly(self):
        sandbox = PLANES.SWIFFSandbox(
            PLANES.SWIFFBounds(222, 511, "unit-test descriptor")
        )
        with self.assertRaises(PLANES.StoragePlaneError):
            sandbox.save([1] * 20, self.saved_snapshot())

        sandbox.save([0] * 20, self.saved_snapshot())
        apply = sandbox.apply(self.intents())
        expected = apply["details"]["expected_snapshot"]
        visible = [int(value, 16) for value in apply["details"]["expected_words"]]
        reused = PLANES.SWIFFSnapshot(
            expected["en_sw_override"], expected["iff_start"],
            expected["iff_last"], expected["iff_sw_fusing"],
            expected["row_view"], expected["visible_rows_sha256"], "save-1",
        )
        result = sandbox.readback(visible, reused)
        self.assertFalse(result["evidence_stages"]["plannable"])
        self.assertEqual(sandbox.state, "poisoned")


class RIRPlaneTests(StoragePlaneTestCase):
    def test_rir_is_representable_but_structurally_never_plannable(self):
        base = [0] * PLANES.RIR_ROWS
        proposed = list(base)
        proposed[2] = 1
        result = PLANES.review_rir_change(
            base, proposed, "review a polarity hypothesis", ["evidence/test.json"]
        )
        self.assert_contract(result)
        self.assertTrue(result["evidence_stages"]["representable"])
        self.assertFalse(result["evidence_stages"]["plannable"])
        self.assertIsNone(result["details"]["execution_surface"])
        self.assertEqual(result["details"]["review_only_changes"][0]["row"], 2)


class SurfaceTests(unittest.TestCase):
    def test_module_exposes_no_generic_writer_or_hardware_transport(self):
        public_callables = {
            name for name in PLANES.__all__
            if callable(getattr(PLANES, name, None))
        }
        self.assertFalse(any(name.startswith(("write", "program"))
                             for name in public_callables))
        source = inspect.getsource(PLANES)
        for forbidden in ("import mmap", "resource0", "CMD_PROGRAM", "FUSEADDR"):
            self.assertNotIn(forbidden, source)
        # Exercise the forbidden runtime mutation dynamically: the static types
        # intentionally expose these policies as read-only mappings.
        setitem = getattr(operator, "setitem")
        with self.assertRaises(TypeError):
            setitem(PLANES.FPF_FIELD_POLICIES["OPT_SM_TTU_EN"], "primary", ((0, 0),))
        with self.assertRaises(TypeError):
            setitem(PLANES.IFF_TARGET_POLICIES, "RAW", {"address": 0})


if __name__ == "__main__":
    unittest.main()
