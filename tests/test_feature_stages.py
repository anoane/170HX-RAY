# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline tests for the strict feature-evidence stage model."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_feature_stages as STAGE  # noqa: E402

EXPECTED_FEATURES = {
    "hbm",
    "sm_topology",
    "pcie",
    "a100_identity",
    "nvlink_global",
    "nvlink_per_link",
    "mig",
    "nvdec",
    "nvjpg",
    "ofa",
    "ss0",
    "ss1",
    "dp",
    "ecc",
    "reconfig",
    "speed_selectors",
    "remapper",
    "vgx",
    "opengl",
    "ttu",
    "sriov",
    "oc",
}


def record(
    feature,
    stage,
    *,
    confidence=90,
    coordinate_status="known",
    claims=None,
    disposition="supports",
    supersedes=(),
    source=None,
    reason=None,
    observed_at="2026-12-02T10:00:00+00:00",
    artifact_sha256="a" * 64,
):
    """Build deterministic test evidence without touching a device."""
    return STAGE.EvidenceRecord(
        feature=feature,
        stage=stage,
        source=(
            "test://%s/%s" % (feature, stage) if source is None else source
        ),
        reason=(
            "offline test evidence for %s" % stage if reason is None else reason
        ),
        confidence=confidence,
        observed_at=observed_at,
        coordinate_status=coordinate_status,
        claims=claims or {},
        disposition=disposition,
        supersedes=tuple(supersedes),
        artifact_sha256=artifact_sha256,
        scope="specimen",
    )


def add_observed_and_representable(feature, coordinate_status="known"):
    state = STAGE.FeatureState(feature)
    state = state.with_evidence(
        record(feature, "observed", coordinate_status="unknown")
    )
    return state.with_evidence(
        record(feature, "representable", coordinate_status=coordinate_status)
    )


def advance_to_plannable(feature):
    state = add_observed_and_representable(feature)
    return state.with_evidence(
        record(
            feature,
            "plannable",
            claims={name: True for name in STAGE.GENERIC_PLANNABLE_CLAIMS},
        )
    )


def advance_to_execution(feature):
    state = advance_to_plannable(feature)
    definition = STAGE.FEATURE_CATALOG[feature]
    claims = {
        name: True
        for name in (
            STAGE.GENERIC_EXECUTION_CLAIMS
            | frozenset(definition.execution_claims)
        )
    }
    return state.with_evidence(
        record(feature, "execution-eligible", claims=claims)
    )


class FeatureCatalogTests(unittest.TestCase):
    def test_catalog_is_complete_and_stage_order_is_exact(self):
        self.assertEqual(set(STAGE.FEATURE_CATALOG), EXPECTED_FEATURES)
        self.assertEqual(
            STAGE.STAGES,
            (
                "observed",
                "representable",
                "plannable",
                "execution-eligible",
                "physically-validated",
            ),
        )

    def test_schema_exposes_claims_and_fail_closed_invariants(self):
        schema = STAGE.catalog_schema()
        self.assertEqual(schema["schema"], "170hx-xray-feature-evidence-stages-v1")
        self.assertEqual(set(schema["features"]), EXPECTED_FEATURES)
        self.assertIn(
            "per_link_mapping_proven",
            schema["features"]["nvlink_per_link"]["feature_execution_claims"],
        )
        self.assertIn(
            "ecc_injection_correction",
            schema["features"]["ecc"]["feature_physical_claims"],
        )
        self.assertIn(
            "unknown coordinates remain review-only and cannot become plannable",
            schema["invariants"],
        )


class EvidenceValidationTests(unittest.TestCase):
    def test_record_requires_source_reason_confidence_and_timezone(self):
        with self.assertRaises(STAGE.EvidenceStageError):
            record("hbm", "observed", source="")
        with self.assertRaises(STAGE.EvidenceStageError):
            record("hbm", "observed", reason="")
        with self.assertRaises(STAGE.EvidenceStageError):
            record("hbm", "observed", confidence=101)
        with self.assertRaises(STAGE.EvidenceStageError):
            STAGE.EvidenceRecord(
                feature="hbm",
                stage="observed",
                source="test",
                reason="test",
                confidence=80,
                observed_at="2026-12-02T10:00:00",
            )

    def test_boolean_claims_are_strict_and_ids_are_content_bound(self):
        with self.assertRaises(STAGE.EvidenceStageError):
            record("hbm", "observed", claims={"capture_present": 1})
        first = record("hbm", "observed", confidence=80)
        second = record("hbm", "observed", confidence=81)
        self.assertRegex(first.evidence_id, r"^[0-9a-f]{64}$")
        self.assertNotEqual(first.evidence_id, second.evidence_id)
        with self.assertRaises(TypeError):
            first.claims["later_mutation"] = True

    def test_serialization_preserves_provenance_and_denies_authority(self):
        item = record(
            "hbm",
            "observed",
            confidence=77,
            source="artifact://capture.json",
            reason="same-die offline capture",
        )
        state = STAGE.FeatureState("hbm").with_evidence(item)
        exported = state.as_dict()
        self.assertEqual(exported["evidence"][0]["confidence"], 77)
        self.assertEqual(exported["evidence"][0]["source"], item.source)
        self.assertEqual(exported["evidence"][0]["reason"], item.reason)
        self.assertEqual(exported["evidence"][0]["evidence_id"], item.evidence_id)
        self.assertFalse(exported["authority"]["planning_authority"])
        self.assertFalse(exported["authority"]["execution_authority"])
        self.assertFalse(exported["authority"]["device_access_performed"])


class StageProgressionTests(unittest.TestCase):
    def test_stages_cannot_be_skipped(self):
        state = STAGE.FeatureState("hbm")
        with self.assertRaisesRegex(
            STAGE.EvidenceStageError,
            "cannot add representable evidence before observed passes",
        ):
            state.with_evidence(record("hbm", "representable"))

        state = state.with_evidence(record("hbm", "observed"))
        with self.assertRaisesRegex(
            STAGE.EvidenceStageError,
            "cannot add plannable evidence before representable passes",
        ):
            state.with_evidence(
                record(
                    "hbm",
                    "plannable",
                    claims={
                        name: True for name in STAGE.GENERIC_PLANNABLE_CLAIMS
                    },
                )
            )

    def test_unknown_coordinates_are_review_only_and_cannot_advance(self):
        state = add_observed_and_representable("hbm", coordinate_status="unknown")
        representation = state.evaluate("representable")
        self.assertTrue(representation.passed)
        self.assertTrue(representation.review_only)
        self.assertEqual(state.maximum_stage, "representable")
        self.assertTrue(state.review_only)
        with self.assertRaisesRegex(
            STAGE.EvidenceStageError,
            "cannot advance from review-only representable evidence",
        ):
            state.with_evidence(
                record(
                    "hbm",
                    "plannable",
                    claims={
                        name: True for name in STAGE.GENERIC_PLANNABLE_CLAIMS
                    },
                )
            )

    def test_active_unknown_coordinate_blocks_mixed_support_until_superseded(self):
        state = add_observed_and_representable("hbm")
        unknown = record(
            "hbm",
            "representable",
            coordinate_status="unknown",
            source="test://second-target/unknown",
        )
        state = state.with_evidence(unknown)
        representation = state.evaluate("representable")
        self.assertTrue(representation.passed)
        self.assertTrue(representation.review_only)
        self.assertEqual(state.maximum_stage, "representable")
        with self.assertRaisesRegex(
            STAGE.EvidenceStageError,
            "cannot advance from review-only representable evidence",
        ):
            state.with_evidence(
                record(
                    "hbm",
                    "plannable",
                    claims={name: True for name in STAGE.GENERIC_PLANNABLE_CLAIMS},
                )
            )

        state = state.with_evidence(
            record(
                "hbm",
                "representable",
                source="test://second-target/resolved",
                observed_at="2026-12-02T10:01:00+00:00",
                supersedes=(unknown.evidence_id,),
            )
        )
        self.assertTrue(state.evaluate("representable").passed)
        self.assertFalse(state.evaluate("representable").review_only)

    def test_incomplete_stage_evidence_does_not_pass(self):
        state = add_observed_and_representable("pcie")
        state = state.with_evidence(
            record("pcie", "plannable", claims={"complete_pre_state": True})
        )
        result = state.evaluate("plannable")
        self.assertFalse(result.passed)
        self.assertIn(
            "supporting evidence does not satisfy requirements", result.blockers[0]
        )
        self.assertEqual(state.maximum_stage, "representable")

    def test_stage_claims_compose_across_independent_evidence_records(self):
        state = add_observed_and_representable("pcie")
        claims = sorted(STAGE.GENERIC_PLANNABLE_CLAIMS)
        for index, claim in enumerate(claims):
            state = state.with_evidence(
                record(
                    "pcie",
                    "plannable",
                    claims={claim: True},
                    confidence=90 - index,
                    source="test://independent/%s" % claim,
                )
            )
        result = state.evaluate("plannable")
        self.assertTrue(result.passed)
        self.assertEqual(result.confidence, 87)

    def test_unknown_coordinates_mark_later_evidence_review_only(self):
        state = add_observed_and_representable("pcie")
        state = state.with_evidence(
            record(
                "pcie",
                "plannable",
                coordinate_status="unknown",
                claims={
                    name: True for name in STAGE.GENERIC_PLANNABLE_CLAIMS
                },
            )
        )
        result = state.evaluate("plannable")
        self.assertFalse(result.passed)
        self.assertTrue(result.review_only)
        self.assertIn("known_coordinates", result.blockers[-1])

    def test_full_progression_requires_feature_specific_physical_evidence(self):
        state = advance_to_execution("ecc")
        generic_only = {name: True for name in STAGE.GENERIC_PHYSICAL_CLAIMS}
        state = state.with_evidence(
            record("ecc", "physically-validated", claims=generic_only)
        )
        self.assertFalse(state.evaluate("physically-validated").passed)

        complete_claims = dict(generic_only)
        complete_claims.update(
            {
                name: True
                for name in STAGE.FEATURE_CATALOG["ecc"].physical_claims
            }
        )
        state = state.with_evidence(
            record(
                "ecc",
                "physically-validated",
                claims=complete_claims,
                confidence=82,
                source="test://ecc/injection-counters-scrub",
            )
        )
        result = state.evaluate("physically-validated")
        self.assertTrue(result.passed)
        self.assertEqual(state.maximum_stage, "physically-validated")
        self.assertEqual(result.confidence, 82)

    def test_feature_specific_execution_gate_is_enforced(self):
        state = advance_to_plannable("nvlink_per_link")
        generic_only = {name: True for name in STAGE.GENERIC_EXECUTION_CLAIMS}
        state = state.with_evidence(
            record("nvlink_per_link", "execution-eligible", claims=generic_only)
        )
        self.assertFalse(state.evaluate("execution-eligible").passed)

        complete_claims = dict(generic_only)
        complete_claims.update(
            {
                "per_link_mapping_proven": True,
                "board_routing_proven": True,
            }
        )
        state = state.with_evidence(
            record(
                "nvlink_per_link",
                "execution-eligible",
                claims=complete_claims,
            )
        )
        self.assertTrue(state.evaluate("execution-eligible").passed)

    def test_contradiction_blocks_until_explicitly_superseded(self):
        state = STAGE.FeatureState("dp")
        supporting = record("dp", "observed", confidence=95)
        contradiction = record(
            "dp",
            "observed",
            confidence=88,
            disposition="contradicts",
            source="test://contradiction",
        )
        state = state.with_evidence(supporting).with_evidence(contradiction)
        self.assertFalse(state.evaluate("observed").passed)

        resolution = record(
            "dp",
            "observed",
            confidence=91,
            supersedes=(contradiction.evidence_id,),
            source="test://same-die-resolution",
            observed_at="2026-12-02T10:01:00+00:00",
        )
        state = state.with_evidence(resolution)
        result = state.evaluate("observed")
        self.assertTrue(result.passed)
        self.assertNotIn(contradiction.evidence_id, result.evidence_ids)

    def test_supersession_cannot_cross_stages(self):
        observed = record("dp", "observed")
        state = STAGE.FeatureState("dp").with_evidence(observed)
        with self.assertRaisesRegex(
            STAGE.EvidenceStageError, "supersede only the same stage"
        ):
            state.with_evidence(
                record(
                    "dp",
                    "representable",
                    supersedes=(observed.evidence_id,),
                )
            )

    def test_supersession_must_be_strictly_newer(self):
        contradiction = record(
            "dp", "observed", disposition="contradicts",
            observed_at="2026-12-02T10:00:00+00:00",
        )
        state = STAGE.FeatureState("dp").with_evidence(contradiction)
        with self.assertRaisesRegex(STAGE.EvidenceStageError, "strictly newer"):
            state.with_evidence(record(
                "dp", "observed", supersedes=(contradiction.evidence_id,),
                observed_at="2026-12-02T10:00:00+00:00",
            ))

    def test_plannable_and_later_evidence_requires_artifact_hash(self):
        add_observed_and_representable("hbm")
        with self.assertRaisesRegex(STAGE.EvidenceStageError, "content-addressed"):
            record(
                "hbm", "plannable",
                claims={name: True for name in STAGE.GENERIC_PLANNABLE_CLAIMS},
                artifact_sha256=None,
            )


class RouteAggregationTests(unittest.TestCase):
    def test_route_requires_at_least_one_nonoptional_feature(self):
        with self.assertRaisesRegex(
            STAGE.EvidenceStageError, "at least one required feature"
        ):
            STAGE.RouteDefinition(
                route_id="optional-only",
                description="Invalid optional-only route",
                requirements=(
                    STAGE.RouteRequirement("nvlink_global", "observed", True),
                ),
            )

    def test_required_features_set_route_floor_and_optional_does_not_block(self):
        route = STAGE.RouteDefinition(
            route_id="topology-route",
            description="Offline topology route review",
            requirements=(
                STAGE.RouteRequirement("hbm", "plannable"),
                STAGE.RouteRequirement("sm_topology", "plannable"),
                STAGE.RouteRequirement(
                    "nvlink_per_link", "execution-eligible", optional=True
                ),
            ),
        )
        hbm = advance_to_plannable("hbm")
        sm = advance_to_plannable("sm_topology")
        result = STAGE.aggregate_route(route, {"hbm": hbm, "sm_topology": sm})

        self.assertTrue(result["passed"])
        self.assertEqual(result["maximum_common_required_stage"], "plannable")
        self.assertEqual(result["confidence"], 90)
        self.assertIn("test://hbm/observed", result["sources"])
        self.assertIn("test://hbm/plannable", result["sources"])
        self.assertEqual(len(result["evidence_ids"]), 6)
        optional = result["requirements"][2]
        self.assertTrue(optional["optional"])
        self.assertFalse(optional["passed"])
        self.assertFalse(result["authority"]["planning_authority"])
        self.assertFalse(result["authority"]["execution_authority"])

    def test_missing_or_review_only_required_feature_blocks_route(self):
        route = STAGE.RouteDefinition(
            route_id="hbm-route",
            description="HBM route review",
            requirements=(STAGE.RouteRequirement("hbm", "plannable"),),
        )
        missing = STAGE.aggregate_route(route, {})
        self.assertFalse(missing["passed"])
        self.assertIsNone(missing["maximum_common_required_stage"])

        review_only = add_observed_and_representable(
            "hbm", coordinate_status="unknown"
        )
        result = STAGE.aggregate_route(route, {"hbm": review_only})
        self.assertFalse(result["passed"])
        self.assertEqual(
            result["requirements"][0]["maximum_stage"], "representable"
        )

    def test_route_confidence_uses_weakest_required_evidence(self):
        hbm = STAGE.FeatureState("hbm").with_evidence(
            record("hbm", "observed", confidence=61)
        )
        hbm = hbm.with_evidence(record("hbm", "representable", confidence=95))
        hbm = hbm.with_evidence(
            record(
                "hbm",
                "plannable",
                confidence=94,
                claims={
                    name: True for name in STAGE.GENERIC_PLANNABLE_CLAIMS
                },
            )
        )
        sm = advance_to_plannable("sm_topology")
        sm_low = record(
            "sm_topology",
            "plannable",
            confidence=64,
            claims={name: True for name in STAGE.GENERIC_PLANNABLE_CLAIMS},
            source="test://lower-confidence-independent-review",
        )
        sm = sm.with_evidence(sm_low)
        route = STAGE.RouteDefinition(
            route_id="weakest-link",
            description="Conservative confidence aggregation",
            requirements=(
                STAGE.RouteRequirement("hbm", "plannable"),
                STAGE.RouteRequirement("sm_topology", "plannable"),
            ),
        )
        result = STAGE.aggregate_route(route, {"hbm": hbm, "sm_topology": sm})
        self.assertTrue(result["passed"])
        self.assertEqual(result["confidence"], 61)
        hbm_row = result["requirements"][0]
        self.assertEqual(hbm_row["confidence"], 61)
        self.assertEqual(len(hbm_row["sources"]), 3)
        self.assertEqual(len(hbm_row["reasons"]), 3)


if __name__ == "__main__":
    unittest.main()
