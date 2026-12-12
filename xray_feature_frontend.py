# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fail-closed bridge from structured candidate evidence to stage summaries.

The bridge never infers evidence from a profile name.  It accepts only typed
field targets already present in a candidate artifact, their coordinate
evidence, complete-image digests, and the profile's independently replayed
transition proofs.  Missing evidence produces blockers, never a synthetic
zero or a promoted stage.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


_STAGES_PATH = Path(__file__).resolve().with_name("xray_feature_stages.py")
_STAGES_SPEC = importlib.util.spec_from_file_location(
    "xray_feature_stages_frontend", _STAGES_PATH
)
if _STAGES_SPEC is None or _STAGES_SPEC.loader is None:
    raise RuntimeError("cannot load xray_feature_stages.py")
STAGES = importlib.util.module_from_spec(_STAGES_SPEC)
sys.modules[_STAGES_SPEC.name] = STAGES
_STAGES_SPEC.loader.exec_module(STAGES)


SCHEMA = "170hx-xray-feature-stage-frontend-v1"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

FIELD_FEATURES: Mapping[str, Tuple[str, ...]] = {
    "OPT_FBIO_DISABLE": ("hbm",),
    "OPT_FBPA_DISABLE": ("hbm",),
    "OPT_FBP_DISABLE": ("hbm",),
    "OPT_ROP_L2_DISABLE": ("hbm", "sm_topology"),
    "OPT_GPC_DISABLE": ("sm_topology",),
    "OPT_PES_DISABLE": ("sm_topology",),
    "OPT_NVLINK_DISABLE": ("nvlink_global",),
    "OPT_SYS_PIPE_DISABLE": ("mig",),
    "OPT_NVDEC_DISABLE": ("nvdec",),
    "OPT_PCIE_DEVIDA": ("a100_identity",),
    "OPT_PCIE_DEVIDB": ("a100_identity",),
    "NVJPG_OFA_DISABLE_CANDIDATE_BIT146": ("nvjpg", "ofa"),
    "NVJPG_OFA_DISABLE_CANDIDATE_BIT371": ("nvjpg", "ofa"),
}
PAIR_FIELDS = frozenset(
    (
        "NVJPG_OFA_DISABLE_CANDIDATE_BIT146",
        "NVJPG_OFA_DISABLE_CANDIDATE_BIT371",
    )
)
DEFECT_SENSITIVE_FEATURES = frozenset(
    feature
    for features in FIELD_FEATURES.values()
    for feature in features
    if feature != "a100_identity"
)
ROUTE_REQUIREMENTS: Mapping[str, Tuple[str, ...]] = {
    "path-a-a100-identity-vbios-software-sm": (
        "hbm",
        "sm_topology",
        "pcie",
        "a100_identity",
    ),
    "path-b-retain-cmp-software-geometry-gen4": (
        "hbm",
        "sm_topology",
        "pcie",
    ),
}
GOAL_FEATURES: Mapping[str, Tuple[str, ...]] = {
    "80gb_hbm": ("hbm",),
    "more_sms": ("sm_topology", "reconfig"),
    "pcie_gen4_x16": ("pcie",),
    "nvlink": ("nvlink_global", "nvlink_per_link"),
    "ecc": ("ecc",),
    "mig": ("mig",),
    "nvdec_nvjpg": ("nvdec", "nvjpg", "ofa"),
    "a100_identity_vbios": ("a100_identity",),
    "oc_frequencies": ("oc", "speed_selectors", "dp", "ss0", "ss1"),
}


class FeatureFrontendError(ValueError):
    """Structured candidate evidence is malformed or internally inconsistent."""


def _canonical(value: Mapping[str, Any]) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")


def _digest(value: Any, label: str) -> str:
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise FeatureFrontendError("%s must be lowercase SHA-256" % label)
    return value


def _integer(value: Any, label: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise FeatureFrontendError("%s must be an integer" % label)
    if not minimum <= value <= maximum:
        raise FeatureFrontendError("%s is outside %d..%d" % (label, minimum, maximum))
    return value


def _strings(value: Any, label: str) -> Tuple[str, ...]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item for item in value
    ):
        raise FeatureFrontendError("%s must be a list of nonempty strings" % label)
    return tuple(value)


def _coordinate_evidence(target: Mapping[str, Any]) -> Tuple[int, Tuple[str, ...], str]:
    evidence = target.get("coordinate_evidence")
    if not isinstance(evidence, Mapping):
        raise FeatureFrontendError("field target lacks coordinate_evidence")
    confidence = _integer(
        evidence.get("certainty_percent"), "coordinate certainty", 0, 100
    )
    sources = _strings(evidence.get("sources"), "coordinate sources")
    reason = evidence.get("certainty_reason")
    if not isinstance(reason, str) or not reason:
        raise FeatureFrontendError("coordinate evidence lacks a reason")
    return confidence, sources, reason


def _record(
    feature: str,
    stage: str,
    source: str,
    reason: str,
    confidence: int,
    observed_at: str,
    coordinate_status: str,
    artifact_sha256: Optional[str] = None,
    claims: Optional[Mapping[str, bool]] = None,
) -> Any:
    return STAGES.EvidenceRecord(
        feature=feature,
        stage=stage,
        source=source,
        reason=reason,
        confidence=confidence,
        observed_at=observed_at,
        coordinate_status=coordinate_status,
        artifact_sha256=artifact_sha256,
        claims=dict(claims or {}),
        scope="specimen",
    )


def _summary(
    scope: str,
    scope_id: str,
    records: Mapping[str, Sequence[Any]],
    route_requirements: Sequence[str] = (),
) -> Dict[str, Any]:
    features: Dict[str, Any] = {}
    states: Dict[str, Any] = {}
    for feature in sorted(STAGES.FEATURE_CATALOG):
        unique: Dict[str, Any] = {}
        for record in records.get(feature, ()):
            unique[record.evidence_id] = record
        state = STAGES.FeatureState(feature, tuple(unique.values()))
        states[feature] = state
        features[feature] = state.as_dict()
    result: Dict[str, Any] = {
        "schema": SCHEMA,
        "scope": scope,
        "scope_id": scope_id,
        "catalog_features": sorted(STAGES.FEATURE_CATALOG),
        "feature_count": len(features),
        "features": features,
        "authority": {
            "planning_authority": False,
            "structurally_plannable_is_authority": False,
            "execution_authority": False,
            "execution_eligible": False,
            "physically_validated": False,
            "device_access_performed": False,
        },
        "invariants": [
            "profile names create no evidence",
            "unknown coordinates remain review-only",
            "missing evidence remains missing",
            "candidate planning never implies execution eligibility",
            "catalog planning authority and specimen structural plannability are distinct",
        ],
    }
    if route_requirements:
        definition = STAGES.RouteDefinition(
            route_id=scope_id,
            description="candidate route evidence floor",
            requirements=tuple(
                STAGES.RouteRequirement(feature, "plannable")
                for feature in route_requirements
            ),
        )
        result["route_evaluation"] = STAGES.aggregate_route(definition, states)
    result["content_sha256_excluding_self"] = hashlib.sha256(_canonical(result)).hexdigest()
    return result


def empty_summary(scope: str, scope_id: str) -> Dict[str, Any]:
    """Return a complete catalog with no evidence and explicit blockers."""
    return _summary(scope, scope_id, {})


def candidate_profile_summary(
    profile: Mapping[str, Any], observed_at: str, baseline_main_sha256: str,
    capture_proof: Mapping[str, Any],
) -> Dict[str, Any]:
    """Build a 22-feature stage matrix from one structured candidate profile."""
    if not isinstance(profile, Mapping):
        raise FeatureFrontendError("profile must be an object")
    profile_id = profile.get("model_id")
    if not isinstance(profile_id, str) or not profile_id:
        raise FeatureFrontendError("profile lacks model_id")
    baseline_main_sha256 = _digest(
        baseline_main_sha256, "baseline MAIN digest"
    )
    if not isinstance(capture_proof, Mapping):
        raise FeatureFrontendError("candidate profile requires typed capture proof")
    capture_artifact_sha256 = _digest(
        capture_proof.get("capture_artifact_sha256"),
        "capture artifact digest",
    )
    if (
        capture_proof.get("status") != "PASS"
        or capture_proof.get("baseline_main_sha256") != baseline_main_sha256
        or capture_proof.get("field_crosscheck_verified") is not True
    ):
        raise FeatureFrontendError(
            "candidate profile capture/baseline cross-check did not pass"
        )
    baseline_sha = _digest(
        profile.get("baseline_complete_image_u32le_sha256"), "baseline digest"
    )
    proposed_sha = _digest(
        profile.get("proposed_complete_image_u32le_sha256"), "proposed digest"
    )
    if baseline_sha != baseline_main_sha256:
        raise FeatureFrontendError(
            "profile baseline differs from the bound complete MAIN image"
        )
    targets = profile.get("field_targets")
    pcie_targets = profile.get("pcie_bit_targets")
    operations = profile.get("operations")
    if (
        not isinstance(targets, list)
        or not isinstance(pcie_targets, list)
        or not isinstance(operations, list)
    ):
        raise FeatureFrontendError("profile target inventories must be lists")
    pcie_operation_fields = set()
    for operation in operations:
        if not isinstance(operation, Mapping):
            raise FeatureFrontendError("profile operation must be an object")
        fields = operation.get("fields_intentionally_changed")
        if not isinstance(fields, list):
            raise FeatureFrontendError("profile operation lacks typed changed fields")
        for field in fields:
            if isinstance(field, str):
                pcie_operation_fields.add(field)
    records: Dict[str, List[Any]] = {
        feature: [] for feature in STAGES.FEATURE_CATALOG
    }
    per_feature_targets: Dict[str, List[Tuple[Mapping[str, Any], int, bool]]] = {}
    unknown_field_targets: List[str] = []
    defect_floor_proven = True
    for target in targets:
        if not isinstance(target, Mapping):
            raise FeatureFrontendError("field target must be an object")
        field = target.get("field")
        if not isinstance(field, str):
            raise FeatureFrontendError("field target lacks a name")
        for required in ("current", "target", "final"):
            value = target.get(required)
            if not isinstance(value, str) or not value.startswith("0x"):
                raise FeatureFrontendError(
                    "field target lacks bound captured/current/final values"
                )
        if target.get("target_reached") is not True:
            raise FeatureFrontendError("field target was not reached in replay")
        mapped = FIELD_FEATURES.get(field)
        if mapped is None and re.fullmatch(r"OPT_TPC_GPC[0-7]_DISABLE", field):
            mapped = ("sm_topology",)
        if mapped is None:
            unknown_field_targets.append(field)
            continue
        if any(feature in DEFECT_SENSITIVE_FEATURES for feature in mapped):
            defect_floor_proven = (
                target.get("all_observed_defects_remain_disabled") is True
                and defect_floor_proven
            )
        confidence, sources, coordinate_reason = _coordinate_evidence(target)
        ambiguous_pair = field in PAIR_FIELDS
        for feature in mapped:
            coordinate_known = confidence > 0 and not ambiguous_pair
            per_feature_targets.setdefault(feature, []).append(
                (target, confidence, coordinate_known)
            )
            source = "capture:%s; baseline-main:%s; %s" % (
                capture_artifact_sha256, baseline_main_sha256, "; ".join(sources)
            )
            records[feature].append(_record(
                feature, "observed", source,
                "captured field %s is cross-checked against the candidate baseline: %s"
                % (field, coordinate_reason),
                confidence, observed_at, "known" if coordinate_known else "unknown",
            ))
            records[feature].append(_record(
                feature, "representable", "candidate:%s" % profile_id,
                "typed field %s is represented in complete baseline/proposed images"
                % field,
                confidence, observed_at, "known" if coordinate_known else "unknown",
                artifact_sha256=proposed_sha,
            ))
    for target in pcie_targets:
        if not isinstance(target, Mapping):
            raise FeatureFrontendError("PCIe target must be an object")
        field = target.get("field")
        confidence = _integer(
            target.get("certainty_percent"), "PCIe certainty", 0, 100
        )
        reason = target.get("reason")
        if not isinstance(field, str) or not isinstance(reason, str) or not reason:
            raise FeatureFrontendError("PCIe target is missing field/reason")
        current = target.get("current")
        final = target.get("final")
        intended = target.get("target")
        if any(
            isinstance(value, bool) or not isinstance(value, int) or value not in (0, 1)
            for value in (current, final, intended)
        ) or target.get("target_reached") is not True:
            raise FeatureFrontendError(
                "PCIe target lacks bound current/target/final bit values"
            )
        if field not in pcie_operation_fields and not (
            current == intended == final == 0
        ):
            raise FeatureFrontendError(
                "PCIe target lacks a bound baseline-to-operation proof"
            )
        per_feature_targets.setdefault("pcie", []).append(
            (target, confidence, confidence > 0)
        )
        records["pcie"].append(_record(
            "pcie", "observed", "XRAY PCIe coordinate catalog",
            "captured PCIe field %s is present: %s" % (field, reason),
            confidence, observed_at, "known" if confidence > 0 else "unknown",
        ))
        records["pcie"].append(_record(
            "pcie", "representable", "candidate:%s" % profile_id,
            "typed PCIe target %s is represented in complete images" % field,
            confidence, observed_at, "known" if confidence > 0 else "unknown",
            artifact_sha256=proposed_sha,
        ))

    transition = profile.get("physical_transition_proof")
    rir = profile.get("rir_preservation_proof")
    structurally_plannable = (
        profile.get("review_only") is None
        and not unknown_field_targets
        and defect_floor_proven
        and profile.get("completeness_state") == "prefix-analyzed"
        and profile.get("every_prefix_structurally_valid") is True
        and profile.get("active_iff_unchanged_at_every_prefix") is True
        and isinstance(transition, Mapping)
        and transition.get("all_target_rows_were_zero") is True
        and transition.get("all_operations_are_zero_to_programmed_word") is True
        and transition.get("no_existing_physical_row_is_modified") is True
        and isinstance(rir, Mapping)
        and rir.get("physical_rir_words_changed") is False
        and rir.get("baseline_rir_u32le_sha256") == rir.get("proposed_rir_u32le_sha256")
        and baseline_sha == baseline_main_sha256
    )
    for feature, feature_targets in per_feature_targets.items():
        known = all(item[2] for item in feature_targets)
        reached = all(item[0].get("target_reached", True) is True for item in feature_targets)
        defects = (
            all(
                item[0].get("all_observed_defects_remain_disabled") is True
                for item in feature_targets
            )
            if feature in DEFECT_SENSITIVE_FEATURES
            else True
        )
        confidence = min(item[1] for item in feature_targets)
        if structurally_plannable and known and reached and defects:
            records[feature].append(_record(
                feature, "plannable", "candidate:%s" % profile_id,
                "complete-image replay and typed transition checks pass for this specimen-bound profile",
                confidence, observed_at, "known", artifact_sha256=proposed_sha,
                claims={
                    "complete_pre_state": True,
                    "complete_post_state": True,
                    "defect_floor_preserved": True,
                    "route_scoped": True,
                },
            ))
    return _summary("profile", profile_id, records)


def merge_summaries(
    scope: str,
    scope_id: str,
    summaries: Iterable[Mapping[str, Any]],
    route_requirements: Sequence[str] = (),
) -> Dict[str, Any]:
    records: Dict[str, List[Any]] = {
        feature: [] for feature in STAGES.FEATURE_CATALOG
    }
    for summary in summaries:
        if not isinstance(summary, Mapping) or summary.get("schema") != SCHEMA:
            raise FeatureFrontendError("cannot merge a non-frontend summary")
        features = summary.get("features")
        if not isinstance(features, Mapping) or set(features) != set(STAGES.FEATURE_CATALOG):
            raise FeatureFrontendError("summary feature inventory differs from catalog")
        for feature, state in features.items():
            if not isinstance(state, Mapping) or not isinstance(state.get("evidence"), list):
                raise FeatureFrontendError("summary feature state is malformed")
            for document in state["evidence"]:
                if not isinstance(document, Mapping):
                    raise FeatureFrontendError("summary evidence is malformed")
                semantic = dict(document)
                evidence_id = semantic.pop("evidence_id", None)
                record = STAGES.EvidenceRecord(**semantic)
                if evidence_id != record.evidence_id:
                    raise FeatureFrontendError("summary evidence ID mismatch")
                records[feature].append(record)
    return _summary(scope, scope_id, records, route_requirements)


def goal_plan_summary(
    goal_plans: Sequence[Mapping[str, Any]],
    observed_at: str,
    source_sha256: str,
    scope_id: str,
) -> Dict[str, Any]:
    """Classify the legacy offline goal inventory without promoting it.

    Direct register observation supports only ``observed``.  A typed logical
    mapping can support ``representable``, but remains review-only because the
    legacy goal planner explicitly says the physical programming coordinate is
    non-authoritative and emits no physical operation.
    """
    source_sha256 = _digest(source_sha256, "goal-plan source digest")
    records: Dict[str, List[Any]] = {
        feature: [] for feature in STAGES.FEATURE_CATALOG
    }
    for plan in goal_plans:
        if not isinstance(plan, Mapping):
            raise FeatureFrontendError("goal plan must be an object")
        goal = plan.get("goal")
        if not isinstance(goal, str):
            raise FeatureFrontendError("goal plan lacks a string goal")
        mapped = GOAL_FEATURES.get(goal, ())
        if not mapped:
            continue
        observed = plan.get("observed_registers")
        likely = plan.get("likely_fields")
        if not isinstance(observed, list) or not isinstance(likely, list):
            raise FeatureFrontendError("goal plan observation inventories are malformed")
        observed_names = [name for name in observed if isinstance(name, str) and name]
        represented = [
            item for item in likely
            if isinstance(item, Mapping)
            and item.get("logical_mapping") is not None
            and item.get("mapping_confirmed_for_programming") is False
        ]
        for feature in mapped:
            if observed_names:
                records[feature].append(_record(
                    feature, "observed", "source-artifact:%s" % source_sha256,
                    "query/capture contains %d named observations for goal %s"
                    % (len(observed_names), goal),
                    50, observed_at, "unknown",
                ))
            if represented:
                records[feature].append(_record(
                    feature, "representable", "legacy-goal-planner:%s" % goal,
                    (
                        "%d typed logical candidates are represented, but their "
                        "programming coordinates remain explicitly non-authoritative"
                    ) % len(represented),
                    40, observed_at, "unknown", artifact_sha256=source_sha256,
                ))
    return _summary("offline-goal-plan", scope_id, records)


def _route_components(steps: Any) -> Tuple[List[str], List[Mapping[str, Any]]]:
    if not isinstance(steps, list):
        raise FeatureFrontendError("route lacks a step list")
    component_ids: List[str] = []
    components: List[Mapping[str, Any]] = []

    def collect(value: Any) -> None:
        if isinstance(value, Mapping):
            if "profile_id" in value:
                profile_id = value["profile_id"]
                if not isinstance(profile_id, str) or not profile_id:
                    raise FeatureFrontendError(
                        "route component has an invalid profile ID"
                    )
                component_ids.append(profile_id)
                components.append(value)
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    collect(steps)
    if not component_ids:
        raise FeatureFrontendError("route has no profile components")
    return component_ids, components


def attach_candidate_card_summaries(card: Dict[str, Any], observed_at: str) -> None:
    """Attach profile, card, and route summaries to one mutable card document."""
    if not isinstance(card, dict):
        raise FeatureFrontendError("card must be an object")
    capture = card.get("physical_capture")
    baseline = card.get("baseline")
    profiles = card.get("profiles")
    routes = card.get("dual_path_plans")
    if not isinstance(capture, Mapping) or not isinstance(baseline, Mapping):
        raise FeatureFrontendError("card lacks capture/baseline bindings")
    if not isinstance(profiles, list) or not isinstance(routes, list):
        raise FeatureFrontendError("card lacks profile/route inventories")
    capture_sha = _digest(
        baseline.get("complete_main_u32le_sha256"), "card baseline digest"
    )
    capture_artifact_sha = _digest(
        capture.get("sha256"), "card capture artifact digest"
    )
    crosscheck = card.get(
        "physical_to_same_capture_field_crosscheck",
        card.get("physical_to_live_field_crosscheck"),
    )
    if not isinstance(crosscheck, Mapping) or crosscheck.get("status") != "PASS":
        raise FeatureFrontendError("card lacks a passing typed field cross-check")
    capture_proof = {
        "status": "PASS",
        "capture_artifact_sha256": capture_artifact_sha,
        "baseline_main_sha256": capture_sha,
        "field_crosscheck_verified": True,
    }
    profile_summaries: Dict[str, Dict[str, Any]] = {}
    profile_documents: Dict[str, Mapping[str, Any]] = {}
    for profile in profiles:
        summary = candidate_profile_summary(
            profile, observed_at, capture_sha, capture_proof
        )
        profile_id = profile["model_id"]
        if profile_id in profile_summaries:
            raise FeatureFrontendError(
                "candidate card repeats profile ID %s" % profile_id
            )
        profile["feature_evidence_stages"] = summary
        profile_summaries[profile_id] = summary
        profile_documents[profile_id] = profile
    card_id = card.get("bdf")
    if not isinstance(card_id, str) or not card_id:
        raise FeatureFrontendError("card lacks BDF")
    card["feature_evidence_stages"] = merge_summaries(
        "card", card_id, profile_summaries.values()
    )
    seen_route_ids = set()
    for route in routes:
        if not isinstance(route, dict):
            raise FeatureFrontendError("route must be an object")
        route_id = route.get("id")
        if not isinstance(route_id, str) or route_id not in ROUTE_REQUIREMENTS:
            raise FeatureFrontendError("unknown candidate route %r" % route_id)
        if route_id in seen_route_ids:
            raise FeatureFrontendError("candidate card repeats route ID %s" % route_id)
        seen_route_ids.add(route_id)
        component_ids, components = _route_components(route.get("steps"))
        for component in components:
            profile_id = component["profile_id"]
            profile = profile_documents.get(profile_id)
            present = profile is not None
            if (
                "present_in_this_report" in component
                and component["present_in_this_report"] is not present
            ):
                raise FeatureFrontendError(
                    "route component presence disagrees with profile inventory"
                )
            expected_image = (
                profile.get("proposed_complete_image_u32le_sha256")
                if profile is not None else None
            )
            if (
                "proposed_image_sha256" in component
                and component["proposed_image_sha256"] != expected_image
            ):
                raise FeatureFrontendError(
                    "route component image disagrees with profile inventory"
                )
            expected_operations = (
                profile.get("operation_count") if profile is not None else None
            )
            if (
                "operation_count" in component
                and (
                    type(component["operation_count"]) is not type(expected_operations)
                    or component["operation_count"] != expected_operations
                )
            ):
                raise FeatureFrontendError(
                    "route component count disagrees with profile inventory"
                )
        missing_ids = sorted(set(component_ids) - set(profile_summaries))
        selected = [
            profile_summaries[profile_id]
            for profile_id in dict.fromkeys(component_ids)
            if profile_id in profile_summaries
        ]
        summary = merge_summaries(
            "route", route_id, selected, ROUTE_REQUIREMENTS[route_id]
        )
        if missing_ids:
            summary["route_evaluation"]["passed"] = False
            summary["route_evaluation"]["component_blockers"] = [
                "route references absent profile %s" % profile_id
                for profile_id in missing_ids
            ]
            summary["content_sha256_excluding_self"] = hashlib.sha256(
                _canonical({
                    key: value for key, value in summary.items()
                    if key != "content_sha256_excluding_self"
                })
            ).hexdigest()
        route["feature_evidence_stages"] = summary


def validate_attached_card(card: Mapping[str, Any]) -> Dict[str, Any]:
    """Recompute attached summaries and require exact semantic equality."""
    if not isinstance(card, Mapping):
        raise FeatureFrontendError("card must be an object")
    clone = json.loads(json.dumps(card, allow_nan=False))
    profiles = clone.get("profiles")
    routes = clone.get("dual_path_plans")
    if not isinstance(profiles, list) or any(
        not isinstance(profile, dict) for profile in profiles
    ):
        raise FeatureFrontendError("card profile inventory must contain objects")
    if not isinstance(routes, list) or any(
        not isinstance(route, dict) for route in routes
    ):
        raise FeatureFrontendError("card route inventory must contain objects")
    for profile in profiles:
        profile.pop("feature_evidence_stages", None)
    clone.pop("feature_evidence_stages", None)
    for route in routes:
        route.pop("feature_evidence_stages", None)
    capture = clone.get("physical_capture", {})
    if not isinstance(capture, Mapping):
        raise FeatureFrontendError("card physical capture must be an object")
    observed_at = capture.get("generated_utc")
    if not isinstance(observed_at, str):
        raise FeatureFrontendError("card capture lacks generated_utc")
    attach_candidate_card_summaries(clone, observed_at)
    expected = {
        "card": clone["feature_evidence_stages"],
        "profiles": {
            item["model_id"]: item["feature_evidence_stages"]
            for item in clone["profiles"]
        },
        "routes": {
            item["id"]: item["feature_evidence_stages"]
            for item in clone["dual_path_plans"]
        },
    }
    actual = {
        "card": card.get("feature_evidence_stages"),
        "profiles": {
            item.get("model_id"): item.get("feature_evidence_stages")
            for item in card.get("profiles", []) if isinstance(item, Mapping)
        },
        "routes": {
            item.get("id"): item.get("feature_evidence_stages")
            for item in card.get("dual_path_plans", []) if isinstance(item, Mapping)
        },
    }
    if actual != expected:
        raise FeatureFrontendError("attached feature-stage summaries do not recompute")
    return expected
