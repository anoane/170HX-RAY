# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later

import copy
from typing import Any
import unittest

import xray_feature_frontend as frontend


SHA_A = "a" * 64
SHA_B = "b" * 64
WHEN = "2026-12-02T12:00:00+00:00"


def profile(field="OPT_FBP_DISABLE", confidence=93) -> dict[str, Any]:
    return {
        "model_id": "structured-evidence-not-name-derived",
        "baseline_complete_image_u32le_sha256": SHA_A,
        "proposed_complete_image_u32le_sha256": SHA_B,
        "field_targets": [{
            "field": field,
            "current": "0x3",
            "target": "0x1",
            "final": "0x1",
            "target_reached": True,
            "all_observed_defects_remain_disabled": True,
            "coordinate_evidence": {
                "certainty_percent": confidence,
                "certainty_reason": "typed synthetic coordinate evidence",
                "sources": ["unit-test-source"],
            },
        }],
        "pcie_bit_targets": [],
        "operations": [],
        "review_only": None,
        "completeness_state": "prefix-analyzed",
        "every_prefix_structurally_valid": True,
        "active_iff_unchanged_at_every_prefix": True,
        "physical_transition_proof": {
            "all_target_rows_were_zero": True,
            "all_operations_are_zero_to_programmed_word": True,
            "no_existing_physical_row_is_modified": True,
        },
        "rir_preservation_proof": {
            "physical_rir_words_changed": False,
            "baseline_rir_u32le_sha256": SHA_A,
            "proposed_rir_u32le_sha256": SHA_A,
        },
    }


def capture_proof():
    return {
        "status": "PASS",
        "capture_artifact_sha256": "c" * 64,
        "baseline_main_sha256": SHA_A,
        "field_crosscheck_verified": True,
    }


class FeatureFrontendTests(unittest.TestCase):
    def test_known_structured_target_reaches_plannable_only(self):
        summary = frontend.candidate_profile_summary(
            profile(), WHEN, SHA_A, capture_proof()
        )
        self.assertEqual(summary["feature_count"], 22)
        hbm = summary["features"]["hbm"]
        self.assertEqual(hbm["maximum_stage"], "plannable")
        self.assertFalse(hbm["review_only"])
        self.assertFalse(hbm["stages"]["execution-eligible"]["passed"])
        self.assertFalse(summary["authority"]["execution_authority"])
        self.assertFalse(
            summary["authority"]["structurally_plannable_is_authority"]
        )
        self.assertFalse(summary["authority"]["physically_validated"])

    def test_defect_sensitive_fields_need_explicit_preservation_proof(self):
        cases = (
            ("OPT_FBP_DISABLE", "hbm"),
            ("OPT_GPC_DISABLE", "sm_topology"),
            ("OPT_NVLINK_DISABLE", "nvlink_global"),
            ("OPT_SYS_PIPE_DISABLE", "mig"),
            ("OPT_NVDEC_DISABLE", "nvdec"),
        )
        for field, feature in cases:
            for missing_value in (None, "absent"):
                with self.subTest(field=field, missing_value=missing_value):
                    value = profile(field)
                    if missing_value == "absent":
                        value["field_targets"][0].pop(
                            "all_observed_defects_remain_disabled"
                        )
                    else:
                        value["field_targets"][0][
                            "all_observed_defects_remain_disabled"
                        ] = None
                    summary = frontend.candidate_profile_summary(
                        value, WHEN, SHA_A, capture_proof()
                    )
                    state = summary["features"][feature]
                    self.assertEqual(state["maximum_stage"], "representable")
                    self.assertFalse(state["stages"]["plannable"]["passed"])
                    self.assertFalse(summary["authority"]["execution_authority"])

        identity = profile("OPT_PCIE_DEVIDA")
        identity["field_targets"][0].pop(
            "all_observed_defects_remain_disabled"
        )
        summary = frontend.candidate_profile_summary(
            identity, WHEN, SHA_A, capture_proof()
        )
        self.assertEqual(
            summary["features"]["a100_identity"]["maximum_stage"],
            "plannable",
        )

    def test_mixed_profile_cannot_hide_missing_defect_or_unknown_field(self):
        value = profile("OPT_FBP_DISABLE")
        identity = copy.deepcopy(value["field_targets"][0])
        identity["field"] = "OPT_PCIE_DEVIDA"
        identity.pop("all_observed_defects_remain_disabled")
        value["field_targets"].append(identity)
        baseline = frontend.candidate_profile_summary(
            value, WHEN, SHA_A, capture_proof()
        )
        for feature in ("hbm", "a100_identity"):
            self.assertEqual(
                baseline["features"][feature]["maximum_stage"], "plannable"
            )

        value["field_targets"][0].pop("all_observed_defects_remain_disabled")
        missing_defect = frontend.candidate_profile_summary(
            value, WHEN, SHA_A, capture_proof()
        )
        for feature in ("hbm", "a100_identity"):
            self.assertEqual(
                missing_defect["features"][feature]["maximum_stage"],
                "representable",
            )

        value["field_targets"][0][
            "all_observed_defects_remain_disabled"
        ] = True
        unknown = copy.deepcopy(identity)
        unknown["field"] = "OPT_TPC_GPC9_DISABLE"
        value["field_targets"].append(unknown)
        unrecognized = frontend.candidate_profile_summary(
            value, WHEN, SHA_A, capture_proof()
        )
        for feature in ("hbm", "a100_identity"):
            self.assertEqual(
                unrecognized["features"][feature]["maximum_stage"],
                "representable",
            )

        value["field_targets"][-1]["field"] = "OPT_TPC_GPC7_DISABLE"
        value["field_targets"][-1][
            "all_observed_defects_remain_disabled"
        ] = True
        valid_tpc = frontend.candidate_profile_summary(
            value, WHEN, SHA_A, capture_proof()
        )
        self.assertEqual(
            valid_tpc["features"]["sm_topology"]["maximum_stage"],
            "plannable",
        )

        value["field_targets"][-1].pop("target_reached")
        with self.assertRaisesRegex(
            frontend.FeatureFrontendError, "field target was not reached"
        ):
            frontend.candidate_profile_summary(
                value, WHEN, SHA_A, capture_proof()
            )

    def test_ambiguous_media_pair_stays_review_only(self):
        value = profile("NVJPG_OFA_DISABLE_CANDIDATE_BIT146", 88)
        summary = frontend.candidate_profile_summary(
            value, WHEN, SHA_A, capture_proof()
        )
        for feature in ("nvjpg", "ofa"):
            state = summary["features"][feature]
            self.assertEqual(state["maximum_stage"], "representable")
            self.assertTrue(state["review_only"])
            self.assertFalse(state["stages"]["plannable"]["passed"])
            self.assertIn(
                "review-only",
                " ".join(state["stages"]["plannable"]["blockers"]),
            )

    def test_route_merge_cannot_launder_unknown_coordinate_from_second_profile(self):
        known_profile = profile("OPT_FBP_DISABLE", 93)
        known_profile["model_id"] = "known-fbp-coordinate"
        unknown_profile = profile("OPT_FBP_DISABLE", 0)
        unknown_profile["model_id"] = "unresolved-fbp-coordinate"
        known = frontend.candidate_profile_summary(
            known_profile, WHEN, SHA_A, capture_proof()
        )
        unknown = frontend.candidate_profile_summary(
            unknown_profile, WHEN, SHA_A, capture_proof()
        )
        self.assertEqual(known["features"]["hbm"]["maximum_stage"], "plannable")
        self.assertTrue(unknown["features"]["hbm"]["review_only"])

        merged = frontend.merge_summaries(
            "route",
            "known-and-unresolved-hbm",
            (known, unknown),
            route_requirements=("hbm",),
        )
        self.assertFalse(merged["route_evaluation"]["passed"])
        self.assertEqual(merged["features"]["hbm"]["maximum_stage"], "representable")
        self.assertTrue(merged["features"]["hbm"]["review_only"])
        self.assertIn(
            "review-only",
            " ".join(merged["route_evaluation"]["requirements"][0]["blockers"]),
        )

    def test_attached_route_refuses_unknown_included_hbm_component(self):
        known_profile = profile("OPT_FBP_DISABLE", 93)
        known_profile["model_id"] = "fully-mapped-topology"
        compute = copy.deepcopy(known_profile["field_targets"][0])
        compute["field"] = "OPT_GPC_DISABLE"
        known_profile["field_targets"].append(compute)
        known_profile["pcie_bit_targets"] = [
            {
                "field": "OPT_PCIE_GEN4_DISABLE",
                "certainty_percent": 93,
                "reason": "typed synthetic coordinate evidence",
                "current": 1,
                "target": 0,
                "final": 0,
                "target_reached": True,
            }
        ]
        known_profile["operations"] = [
            {
                "fields_intentionally_changed": ["OPT_PCIE_GEN4_DISABLE"],
            }
        ]
        unknown_profile = profile("OPT_FBP_DISABLE", 0)
        unknown_profile["model_id"] = "unresolved-hbm-epoch"
        card: dict[str, Any] = {
            "bdf": "0000:01:00.0",
            "physical_capture": {"sha256": "c" * 64, "generated_utc": WHEN},
            "baseline": {"complete_main_u32le_sha256": SHA_A},
            "physical_to_same_capture_field_crosscheck": {"status": "PASS"},
            "profiles": [known_profile, unknown_profile],
            "dual_path_plans": [
                {
                    "id": "path-b-retain-cmp-software-geometry-gen4",
                    "steps": [
                        {"component": {"profile_id": known_profile["model_id"]}},
                        {"component": {"profile_id": unknown_profile["model_id"]}},
                    ],
                }
            ],
        }
        frontend.attach_candidate_card_summaries(card, WHEN)
        route = card["dual_path_plans"][0]["feature_evidence_stages"]
        self.assertEqual(
            card["profiles"][0]["feature_evidence_stages"]["features"]["hbm"][
                "maximum_stage"
            ],
            "plannable",
        )
        self.assertTrue(
            card["profiles"][1]["feature_evidence_stages"]["features"]["hbm"][
                "review_only"
            ]
        )
        self.assertFalse(route["route_evaluation"]["passed"])
        self.assertEqual(route["features"]["hbm"]["maximum_stage"], "representable")
        frontend.validate_attached_card(card)

    def test_profile_name_alone_creates_no_evidence(self):
        value = profile()
        value["model_id"] = "specimen-pcie-gen4-isolated"
        value["field_targets"] = []
        summary = frontend.candidate_profile_summary(
            value, WHEN, SHA_A, capture_proof()
        )
        self.assertIsNone(summary["features"]["pcie"]["maximum_stage"])
        self.assertEqual(summary["features"]["pcie"]["evidence"], [])

    def test_goal_inventory_never_becomes_plannable(self):
        summary = frontend.goal_plan_summary([{
            "goal": "ecc",
            "observed_registers": ["OPT_ECC_EN"],
            "likely_fields": [{
                "logical_mapping": {"plane": "conventional"},
                "mapping_confirmed_for_programming": False,
            }],
        }], WHEN, SHA_A, "specimen-0-evidence-only")
        ecc = summary["features"]["ecc"]
        self.assertEqual(ecc["maximum_stage"], "representable")
        self.assertTrue(ecc["review_only"])
        self.assertFalse(ecc["stages"]["plannable"]["passed"])

    def test_catalog_target_without_bound_current_capture_is_rejected(self):
        value = profile()
        value["field_targets"][0].pop("current")
        with self.assertRaisesRegex(
            frontend.FeatureFrontendError, "captured/current/final"
        ):
            frontend.candidate_profile_summary(
                value, WHEN, SHA_A, capture_proof()
            )

    def test_tampered_attached_summary_fails_recomputation(self):
        value = profile()
        card: dict[str, Any] = {
            "bdf": "0000:01:00.0",
            "physical_capture": {"sha256": "c" * 64, "generated_utc": WHEN},
            "baseline": {"complete_main_u32le_sha256": SHA_A},
            "physical_to_same_capture_field_crosscheck": {"status": "PASS"},
            "profiles": [value],
            "dual_path_plans": [{
                "id": "path-b-retain-cmp-software-geometry-gen4",
                "steps": [{"component": {"profile_id": value["model_id"]}}],
            }],
        }
        frontend.attach_candidate_card_summaries(card, WHEN)
        frontend.validate_attached_card(card)
        tampered = copy.deepcopy(card)
        tampered["feature_evidence_stages"]["authority"][
            "execution_authority"
        ] = True
        with self.assertRaises(frontend.FeatureFrontendError):
            frontend.validate_attached_card(tampered)

    def test_card_attachment_rejects_unhashed_capture(self):
        value = profile()
        card: dict[str, Any] = {
            "bdf": "0000:01:00.0",
            "physical_capture": {"sha256": "not-a-digest", "generated_utc": WHEN},
            "baseline": {"complete_main_u32le_sha256": SHA_A},
            "physical_to_same_capture_field_crosscheck": {"status": "PASS"},
            "profiles": [value],
            "dual_path_plans": [{
                "id": "path-b-retain-cmp-software-geometry-gen4",
                "steps": [{"component": {"profile_id": value["model_id"]}}],
            }],
        }
        with self.assertRaisesRegex(
            frontend.FeatureFrontendError, "capture artifact digest"
        ):
            frontend.attach_candidate_card_summaries(card, WHEN)

    def test_missing_route_component_blocks_an_otherwise_plannable_route(self):
        value = profile()
        compute = copy.deepcopy(value["field_targets"][0])
        compute["field"] = "OPT_GPC_DISABLE"
        value["field_targets"].append(compute)
        value["pcie_bit_targets"] = [{
            "field": "OPT_PCIE_GEN4_DISABLE",
            "certainty_percent": 93,
            "reason": "typed synthetic coordinate evidence",
            "current": 1,
            "target": 0,
            "final": 0,
            "target_reached": True,
        }]
        value["operations"] = [{
            "fields_intentionally_changed": ["OPT_PCIE_GEN4_DISABLE"],
        }]
        card: dict[str, Any] = {
            "bdf": "0000:01:00.0",
            "physical_capture": {"sha256": "c" * 64, "generated_utc": WHEN},
            "baseline": {"complete_main_u32le_sha256": SHA_A},
            "physical_to_same_capture_field_crosscheck": {"status": "PASS"},
            "profiles": [value],
            "dual_path_plans": [{
                "id": "path-b-retain-cmp-software-geometry-gen4",
                "steps": [
                    {"component": {"profile_id": value["model_id"]}},
                    {"component": {
                        "profile_id": "missing-pcie-epoch",
                        "present_in_this_report": False,
                    }},
                ],
            }],
        }
        frontend.attach_candidate_card_summaries(card, WHEN)
        route = card["dual_path_plans"][0]["feature_evidence_stages"]
        for feature in ("hbm", "sm_topology", "pcie"):
            self.assertEqual(
                card["profiles"][0]["feature_evidence_stages"]["features"]
                [feature]["maximum_stage"], "plannable"
            )
        self.assertFalse(route["route_evaluation"]["passed"])
        self.assertIn(
            "missing-pcie-epoch",
            " ".join(route["route_evaluation"]["component_blockers"]),
        )
        frontend.validate_attached_card(card)

    def test_duplicate_profile_ids_and_stale_route_metadata_are_rejected(self):
        value = profile()
        card: dict[str, Any] = {
            "bdf": "0000:01:00.0",
            "physical_capture": {"sha256": "c" * 64, "generated_utc": WHEN},
            "baseline": {"complete_main_u32le_sha256": SHA_A},
            "physical_to_same_capture_field_crosscheck": {"status": "PASS"},
            "profiles": [value, copy.deepcopy(value)],
            "dual_path_plans": [{
                "id": "path-b-retain-cmp-software-geometry-gen4",
                "steps": [{"component": {"profile_id": value["model_id"]}}],
            }],
        }
        with self.assertRaisesRegex(
            frontend.FeatureFrontendError, "repeats profile ID"
        ):
            frontend.attach_candidate_card_summaries(card, WHEN)
        card["profiles"].pop()
        component = card["dual_path_plans"][0]["steps"][0]["component"]
        component["present_in_this_report"] = False
        with self.assertRaisesRegex(
            frontend.FeatureFrontendError, "presence disagrees"
        ):
            frontend.attach_candidate_card_summaries(card, WHEN)
        component["present_in_this_report"] = True
        component["proposed_image_sha256"] = SHA_A
        with self.assertRaisesRegex(frontend.FeatureFrontendError, "image disagrees"):
            frontend.attach_candidate_card_summaries(card, WHEN)
        component["proposed_image_sha256"] = SHA_B
        component["operation_count"] = True
        value["operation_count"] = 1
        with self.assertRaisesRegex(frontend.FeatureFrontendError, "count disagrees"):
            frontend.attach_candidate_card_summaries(card, WHEN)

    def test_duplicate_route_ids_are_rejected(self):
        value = profile()
        route = {
            "id": "path-b-retain-cmp-software-geometry-gen4",
            "steps": [{"component": {"profile_id": value["model_id"]}}],
        }
        card: dict[str, Any] = {
            "bdf": "0000:01:00.0",
            "physical_capture": {"sha256": "c" * 64, "generated_utc": WHEN},
            "baseline": {"complete_main_u32le_sha256": SHA_A},
            "physical_to_same_capture_field_crosscheck": {"status": "PASS"},
            "profiles": [value],
            "dual_path_plans": [route, copy.deepcopy(route)],
        }
        with self.assertRaisesRegex(
            frontend.FeatureFrontendError, "repeats route ID"
        ):
            frontend.attach_candidate_card_summaries(card, WHEN)

    def test_validate_attached_card_rejects_nonobject_inventory_entries(self):
        for malformed in (
            {"profiles": [1], "dual_path_plans": []},
            {"profiles": [], "dual_path_plans": [1]},
            {"profiles": [], "dual_path_plans": [], "physical_capture": 1},
        ):
            with self.subTest(malformed=malformed):
                with self.assertRaises(frontend.FeatureFrontendError):
                    frontend.validate_attached_card(malformed)


if __name__ == "__main__":
    unittest.main()
