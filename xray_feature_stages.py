# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Strict, offline evidence-stage model for GA100 unlock features.

This module has no device access, MMIO, glitch, signing or execution surface.
It prevents a feature from advancing past evidence that has actually been
recorded and keeps unknown coordinates review-only.

The only valid progression is::

    observed -> representable -> plannable -> execution-eligible
             -> physically-validated

Passing one stage never implies the next.  A contradictory active record
blocks its stage until a later, explicit record supersedes that exact evidence
ID.  Confidence is reported on a 0..100 scale but is never averaged into a
false consensus.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple


class EvidenceStageError(ValueError):
    """Evidence is malformed, contradictory, out of order or insufficient."""


STAGES = (
    "observed",
    "representable",
    "plannable",
    "execution-eligible",
    "physically-validated",
)
STAGE_RANK = {name: index for index, name in enumerate(STAGES)}
DISPOSITIONS = ("supports", "contradicts")
COORDINATE_STATUS = ("known", "unknown")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

GENERIC_PLANNABLE_CLAIMS = frozenset((
    "complete_pre_state",
    "complete_post_state",
    "defect_floor_preserved",
    "route_scoped",
))
GENERIC_EXECUTION_CLAIMS = frozenset((
    "exact_current",
    "independent_review",
    "two_person_approval",
    "recovery_ready",
    "kernel_owned",
    "electrically_qualified",
    "waveform_bound",
))
GENERIC_PHYSICAL_CLAIMS = frozenset((
    "functional_validation",
    "independent_reproduction",
    "isolated_ab_evidence",
    "repeated_cold_boot",
))


def _feature(
    name: str,
    description: str,
    execution_claims: Sequence[str] = (),
    physical_claims: Sequence[str] = (),
) -> "FeatureDefinition":
    return FeatureDefinition(
        name=name,
        description=description,
        execution_claims=tuple(execution_claims),
        physical_claims=tuple(physical_claims),
    )


@dataclass(frozen=True)
class FeatureDefinition:
    name: str
    description: str
    execution_claims: Tuple[str, ...] = ()
    physical_claims: Tuple[str, ...] = ()
    coordinates_required_for_planning: bool = True

    def __post_init__(self) -> None:
        if not self.name or not re.fullmatch(r"[a-z0-9_]+", self.name):
            raise EvidenceStageError("feature name is not canonical: %r" % self.name)
        if not self.description.strip():
            raise EvidenceStageError("feature %s has no description" % self.name)
        if not isinstance(self.coordinates_required_for_planning, bool):
            raise EvidenceStageError(
                "feature %s has a non-boolean coordinate policy" % self.name
            )
        for group, values in (
            ("execution", self.execution_claims),
            ("physical", self.physical_claims),
        ):
            if len(set(values)) != len(values) or any(
                not isinstance(value, str) or not value for value in values
            ):
                raise EvidenceStageError(
                    "feature %s has invalid %s claim names" % (self.name, group)
                )


FEATURE_CATALOG: Dict[str, FeatureDefinition] = {
    item.name: item for item in (
        _feature(
            "hbm", "HBM/FBP/FBPA/FBIO/ROP-L2 topology and usable capacity",
            physical_claims=("hbm_address_data_test", "hbm_ecc_test", "long_duration_stability"),
        ),
        _feature(
            "sm_topology", "GPC/TPC/PES/SM topology and defect-floor closure",
            physical_claims=("per_sm_id_stress", "operation_class_test", "long_duration_stability"),
        ),
        _feature(
            "pcie", "Endpoint and root-port link width/generation policy",
            physical_claims=("endpoint_rootport_training", "pcie_traffic_test"),
        ),
        _feature(
            "a100_identity", "A100 device identity, board binding and VBIOS migration",
            execution_claims=("vbios_board_digest_bound", "external_spi_recovery"),
            physical_claims=("driver_bind", "vbios_cold_boot"),
        ),
        _feature(
            "nvlink_global", "Global NVLink floorsweep/policy state",
            execution_claims=("board_nvlink_present",),
            physical_claims=("nvlink_training", "nvlink_traffic"),
        ),
        _feature(
            "nvlink_per_link", "Per-link NVLink mapping and routing",
            execution_claims=("per_link_mapping_proven", "board_routing_proven"),
            physical_claims=("per_link_training", "per_link_traffic"),
        ),
        _feature("mig", "MIG capability and partition lifecycle", physical_claims=("mig_lifecycle",)),
        _feature("nvdec", "NVDEC enablement", physical_claims=("media_workload",)),
        _feature("nvjpg", "NVJPG enablement", physical_claims=("media_workload",)),
        _feature("ofa", "Optical Flow Accelerator enablement", physical_claims=("media_workload",)),
        _feature("ss0", "SM speed-select override group 0", physical_claims=("operation_class_test", "performance_envelope")),
        _feature("ss1", "SM speed-select override group 1 / IMLA4", physical_claims=("operation_class_test", "performance_envelope")),
        _feature("dp", "Double-precision compute speed selector", physical_claims=("fp64_correctness", "performance_envelope")),
        _feature(
            "ecc", "ECC enablement and actual correction behavior",
            physical_claims=("ecc_injection_correction", "ecc_counter_validation", "ecc_scrub_validation"),
        ),
        _feature("reconfig", "TPC/GPC reconfiguration masks", physical_claims=("topology_enumeration", "per_sm_id_stress")),
        _feature("speed_selectors", "Integer/floating/tensor rate selectors", physical_claims=("operation_class_test", "performance_envelope")),
        _feature("remapper", "Row-remapper control and behavior", physical_claims=("remapper_behavior",)),
        _feature("vgx", "VGX/vGPU-related policy", physical_claims=("vgx_workload",)),
        _feature("opengl", "OpenGL/graphics policy", physical_claims=("graphics_workload",)),
        _feature("ttu", "TTU control", physical_claims=("ttu_workload",)),
        _feature("sriov", "SR-IOV capability and VF lifecycle", physical_claims=("vf_lifecycle",)),
        _feature(
            "oc", "Clock/voltage/overclock policy",
            physical_claims=("power_clock_thermal_envelope", "long_duration_stability"),
        ),
    )
}


def _canonical(value: Mapping[str, Any]) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")


def _iso8601(value: str, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise EvidenceStageError("%s must be a timezone-aware timestamp" % label)
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise EvidenceStageError("%s is not ISO-8601" % label) from exc
    if parsed.tzinfo is None:
        raise EvidenceStageError("%s lacks a timezone" % label)
    return value


def _strict_bool_claims(value: Mapping[str, Any]) -> Dict[str, bool]:
    if not isinstance(value, Mapping):
        raise EvidenceStageError("claims must be an object")
    result: Dict[str, bool] = {}
    for name, raw in value.items():
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_]+", name):
            raise EvidenceStageError("claim name is not canonical: %r" % name)
        if not isinstance(raw, bool):
            raise EvidenceStageError("claim %s must be boolean" % name)
        result[name] = raw
    return result


@dataclass(frozen=True)
class EvidenceRecord:
    feature: str
    stage: str
    source: str
    reason: str
    confidence: int
    observed_at: str
    coordinate_status: str = "unknown"
    claims: Mapping[str, bool] = field(default_factory=dict)
    disposition: str = "supports"
    artifact_sha256: Optional[str] = None
    scope: str = "specimen"
    supersedes: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "supersedes", tuple(self.supersedes))
        if self.feature not in FEATURE_CATALOG:
            raise EvidenceStageError("unknown feature: %s" % self.feature)
        if self.stage not in STAGE_RANK:
            raise EvidenceStageError("unknown evidence stage: %s" % self.stage)
        if not isinstance(self.source, str) or not self.source.strip():
            raise EvidenceStageError("evidence source must be nonempty")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise EvidenceStageError("evidence reason must be nonempty")
        if isinstance(self.confidence, bool) or not isinstance(self.confidence, int):
            raise EvidenceStageError("confidence must be an integer from 0 to 100")
        if not 0 <= self.confidence <= 100:
            raise EvidenceStageError("confidence is outside 0..100")
        _iso8601(self.observed_at, "observed_at")
        if self.coordinate_status not in COORDINATE_STATUS:
            raise EvidenceStageError("invalid coordinate status")
        if self.disposition not in DISPOSITIONS:
            raise EvidenceStageError("invalid evidence disposition")
        if self.artifact_sha256 is not None and (
            not isinstance(self.artifact_sha256, str)
            or SHA256_RE.fullmatch(self.artifact_sha256) is None
        ):
            raise EvidenceStageError("artifact_sha256 is not lowercase SHA-256")
        if (
            STAGE_RANK[self.stage] >= STAGE_RANK["plannable"]
            and self.artifact_sha256 is None
        ):
            raise EvidenceStageError(
                "%s evidence requires a content-addressed artifact" % self.stage
            )
        if self.scope not in ("specimen", "board", "architecture", "software"):
            raise EvidenceStageError("invalid evidence scope")
        if len(set(self.supersedes)) != len(self.supersedes) or any(
            not isinstance(value, str) or SHA256_RE.fullmatch(value) is None
            for value in self.supersedes
        ):
            raise EvidenceStageError("supersedes must contain unique SHA-256 IDs")
        object.__setattr__(
            self,
            "claims",
            MappingProxyType(_strict_bool_claims(self.claims)),
        )

    def semantic_document(self) -> Dict[str, Any]:
        return {
            "feature": self.feature,
            "stage": self.stage,
            "source": self.source,
            "reason": self.reason,
            "confidence": self.confidence,
            "observed_at": self.observed_at,
            "coordinate_status": self.coordinate_status,
            "claims": dict(sorted(self.claims.items())),
            "disposition": self.disposition,
            "artifact_sha256": self.artifact_sha256,
            "scope": self.scope,
            "supersedes": list(self.supersedes),
        }

    @property
    def evidence_id(self) -> str:
        return hashlib.sha256(_canonical(self.semantic_document())).hexdigest()


@dataclass(frozen=True)
class StageEvaluation:
    stage: str
    passed: bool
    review_only: bool
    confidence: Optional[int]
    sources: Tuple[str, ...]
    reasons: Tuple[str, ...]
    blockers: Tuple[str, ...]
    evidence_ids: Tuple[str, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "passed": self.passed,
            "review_only": self.review_only,
            "confidence": self.confidence,
            "sources": list(self.sources),
            "reasons": list(self.reasons),
            "blockers": list(self.blockers),
            "evidence_ids": list(self.evidence_ids),
        }


def _required_claims(definition: FeatureDefinition, stage: str) -> frozenset:
    if stage == "plannable":
        return GENERIC_PLANNABLE_CLAIMS
    if stage == "execution-eligible":
        return GENERIC_EXECUTION_CLAIMS | frozenset(definition.execution_claims)
    if stage == "physically-validated":
        return GENERIC_PHYSICAL_CLAIMS | frozenset(definition.physical_claims)
    return frozenset()


@dataclass(frozen=True)
class FeatureState:
    feature: str
    evidence: Tuple[EvidenceRecord, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "evidence", tuple(self.evidence))
        if self.feature not in FEATURE_CATALOG:
            raise EvidenceStageError("unknown feature state: %s" % self.feature)
        if any(record.feature != self.feature for record in self.evidence):
            raise EvidenceStageError("feature state contains evidence for another feature")
        ids = [record.evidence_id for record in self.evidence]
        if len(ids) != len(set(ids)):
            raise EvidenceStageError("feature state repeats one evidence record")

    @property
    def definition(self) -> FeatureDefinition:
        return FEATURE_CATALOG[self.feature]

    def _active_records(self, stage: str) -> Tuple[EvidenceRecord, ...]:
        candidates = [record for record in self.evidence if record.stage == stage]
        superseded = {
            evidence_id
            for record in candidates
            for evidence_id in record.supersedes
        }
        return tuple(
            record for record in candidates if record.evidence_id not in superseded
        )

    def evaluate(self, stage: str) -> StageEvaluation:
        if stage not in STAGE_RANK:
            raise EvidenceStageError("unknown stage: %s" % stage)
        blockers = []
        if STAGE_RANK[stage] > 0:
            previous = STAGES[STAGE_RANK[stage] - 1]
            previous_result = self.evaluate(previous)
            if not previous_result.passed:
                blockers.append("previous stage %s has not passed" % previous)
            if previous_result.review_only:
                blockers.append("previous stage %s is review-only" % previous)
        active = self._active_records(stage)
        supports = [record for record in active if record.disposition == "supports"]
        contradicts = [record for record in active if record.disposition == "contradicts"]
        if not supports:
            blockers.append("no active supporting evidence")
        if contradicts:
            blockers.append("active contradictory evidence remains unresolved")
        required = _required_claims(self.definition, stage)
        proven_claims = {
            name
            for record in supports
            for name, value in record.claims.items()
            if value is True
        }
        missing = set(required) - proven_claims
        # A known record cannot launder a second, still-active unknown target
        # into a merged card or route.  The latter needs an explicit same-stage
        # supersession before the feature can advance.
        known_coordinates = bool(supports) and all(
            record.coordinate_status == "known" for record in supports
        )
        if (
            stage in ("plannable", "execution-eligible", "physically-validated")
            and self.definition.coordinates_required_for_planning
            and not known_coordinates
        ):
            missing.add("known_coordinates")
        if supports and missing:
            blockers.append(
                "supporting evidence does not satisfy requirements: %s"
                % ", ".join(sorted(missing))
            )
        review_only = (
            STAGE_RANK[stage] >= STAGE_RANK["representable"]
            and bool(supports)
            and not known_coordinates
        )
        passed = not blockers and bool(supports)
        confidence = min((record.confidence for record in supports), default=None)
        return StageEvaluation(
            stage=stage,
            passed=passed,
            review_only=review_only,
            confidence=confidence,
            sources=tuple(record.source for record in active),
            reasons=tuple(record.reason for record in active),
            blockers=tuple(blockers),
            evidence_ids=tuple(record.evidence_id for record in active),
        )

    def with_evidence(self, record: EvidenceRecord) -> "FeatureState":
        if record.feature != self.feature:
            raise EvidenceStageError("evidence feature does not match state")
        existing = {item.evidence_id: item for item in self.evidence}
        if record.evidence_id in existing:
            raise EvidenceStageError("duplicate evidence record")
        for evidence_id in record.supersedes:
            target = existing.get(evidence_id)
            if target is None:
                raise EvidenceStageError("supersedes references unknown evidence")
            if target.stage != record.stage:
                raise EvidenceStageError("evidence may supersede only the same stage")
            target_time = datetime.datetime.fromisoformat(
                target.observed_at[:-1] + "+00:00"
                if target.observed_at.endswith("Z")
                else target.observed_at
            ).astimezone(datetime.timezone.utc)
            record_time = datetime.datetime.fromisoformat(
                record.observed_at[:-1] + "+00:00"
                if record.observed_at.endswith("Z")
                else record.observed_at
            ).astimezone(datetime.timezone.utc)
            if record_time <= target_time:
                raise EvidenceStageError(
                    "superseding evidence must be strictly newer than its target"
                )
        rank = STAGE_RANK[record.stage]
        if rank > 0:
            previous = self.evaluate(STAGES[rank - 1])
            if not previous.passed:
                raise EvidenceStageError(
                    "cannot add %s evidence before %s passes"
                    % (record.stage, STAGES[rank - 1])
                )
            if previous.review_only:
                raise EvidenceStageError(
                    "cannot advance from review-only %s evidence"
                    % STAGES[rank - 1]
                )
        return FeatureState(self.feature, self.evidence + (record,))

    @property
    def maximum_stage(self) -> Optional[str]:
        result = None
        for stage in STAGES:
            evaluation = self.evaluate(stage)
            if not evaluation.passed:
                break
            result = stage
            if evaluation.review_only:
                break
        return result

    @property
    def review_only(self) -> bool:
        maximum = self.maximum_stage
        return maximum == "representable" and self.evaluate(maximum).review_only

    def as_dict(self) -> Dict[str, Any]:
        return {
            "feature": self.feature,
            "description": self.definition.description,
            "maximum_stage": self.maximum_stage,
            "review_only": self.review_only,
            "stages": {
                stage: self.evaluate(stage).as_dict() for stage in STAGES
            },
            "evidence": [
                dict(record.semantic_document(), evidence_id=record.evidence_id)
                for record in self.evidence
            ],
            "authority": {
                "planning_authority": False,
                "execution_authority": False,
                "device_access_performed": False,
            },
        }


@dataclass(frozen=True)
class RouteRequirement:
    feature: str
    minimum_stage: str
    optional: bool = False

    def __post_init__(self) -> None:
        if self.feature not in FEATURE_CATALOG:
            raise EvidenceStageError("route requires unknown feature: %s" % self.feature)
        if self.minimum_stage not in STAGE_RANK:
            raise EvidenceStageError("route requires unknown stage: %s" % self.minimum_stage)
        if not isinstance(self.optional, bool):
            raise EvidenceStageError("route optional flag must be boolean")


@dataclass(frozen=True)
class RouteDefinition:
    route_id: str
    requirements: Tuple[RouteRequirement, ...]
    description: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "requirements", tuple(self.requirements))
        if not re.fullmatch(r"[a-z0-9_-]+", self.route_id):
            raise EvidenceStageError("route ID is not canonical")
        if not self.description.strip() or not self.requirements:
            raise EvidenceStageError("route needs a description and requirements")
        features = [item.feature for item in self.requirements]
        if len(features) != len(set(features)):
            raise EvidenceStageError("route repeats a feature")
        if not any(not item.optional for item in self.requirements):
            raise EvidenceStageError("route needs at least one required feature")


def aggregate_route(
    route: RouteDefinition,
    states: Mapping[str, FeatureState],
) -> Dict[str, Any]:
    if not isinstance(states, Mapping):
        raise EvidenceStageError("route states must be an object")
    rows: List[Dict[str, Any]] = []
    required_pass = True
    required_ranks: List[int] = []
    required_confidences: List[int] = []
    route_sources: List[str] = []
    route_reasons: List[str] = []
    route_evidence_ids: List[str] = []
    for requirement in route.requirements:
        maximum: Optional[str]
        confidence: Optional[int]
        blockers: Tuple[str, ...]
        sources: Tuple[str, ...]
        reasons: Tuple[str, ...]
        evidence_ids: Tuple[str, ...]
        state = states.get(requirement.feature)
        if state is None:
            passed = False
            maximum = None
            confidence = None
            blockers = ("feature state is missing",)
            sources = ()
            reasons = ()
            evidence_ids = ()
        else:
            if state.feature != requirement.feature:
                raise EvidenceStageError("route feature key/state mismatch")
            evaluation = state.evaluate(requirement.minimum_stage)
            passed = evaluation.passed and not evaluation.review_only
            maximum = state.maximum_stage
            chain = tuple(
                state.evaluate(stage)
                for stage in STAGES[: STAGE_RANK[requirement.minimum_stage] + 1]
            )
            chain_confidences = tuple(
                item.confidence for item in chain if item.confidence is not None
            )
            confidence = min(chain_confidences) if chain_confidences else None
            blockers = tuple(
                "%s: %s" % (item.stage, blocker)
                for item in chain
                for blocker in item.blockers
            ) + (
                ("%s: feature remains review-only" % evaluation.stage,)
                if evaluation.review_only
                else ()
            )
            sources = tuple(
                dict.fromkeys(source for item in chain for source in item.sources)
            )
            reasons = tuple(
                dict.fromkeys(reason for item in chain for reason in item.reasons)
            )
            evidence_ids = tuple(
                dict.fromkeys(
                    evidence_id
                    for item in chain
                    for evidence_id in item.evidence_ids
                )
            )
        route_sources.extend(sources)
        route_reasons.extend(reasons)
        route_evidence_ids.extend(evidence_ids)
        if not requirement.optional:
            required_pass = required_pass and passed
            required_ranks.append(
                STAGE_RANK[maximum] if maximum is not None else -1
            )
            if confidence is not None:
                required_confidences.append(confidence)
        rows.append({
            "feature": requirement.feature,
            "required_stage": requirement.minimum_stage,
            "optional": requirement.optional,
            "maximum_stage": maximum,
            "passed": passed,
            "confidence": confidence,
            "sources": list(sources),
            "reasons": list(reasons),
            "evidence_ids": list(evidence_ids),
            "blockers": list(blockers),
        })
    route_stage = (
        STAGES[min(required_ranks)]
        if required_ranks and min(required_ranks) >= 0
        else None
    )
    return {
        "route_id": route.route_id,
        "description": route.description,
        "passed": required_pass,
        "maximum_common_required_stage": route_stage,
        "confidence": min(required_confidences) if required_confidences else None,
        "sources": list(dict.fromkeys(route_sources)),
        "reasons": list(dict.fromkeys(route_reasons)),
        "evidence_ids": list(dict.fromkeys(route_evidence_ids)),
        "requirements": rows,
        "authority": {
            "planning_authority": False,
            "execution_authority": False,
            "device_access_performed": False,
        },
    }


def catalog_schema() -> Dict[str, Any]:
    return {
        "schema": "170hx-xray-feature-evidence-stages-v1",
        "stages": list(STAGES),
        "features": {
            name: {
                "description": definition.description,
                "coordinates_required_for_planning": definition.coordinates_required_for_planning,
                "generic_plannable_claims": sorted(GENERIC_PLANNABLE_CLAIMS),
                "generic_execution_claims": sorted(GENERIC_EXECUTION_CLAIMS),
                "feature_execution_claims": list(definition.execution_claims),
                "generic_physical_claims": sorted(GENERIC_PHYSICAL_CLAIMS),
                "feature_physical_claims": list(definition.physical_claims),
            }
            for name, definition in sorted(FEATURE_CATALOG.items())
        },
        "invariants": [
            "stages cannot be skipped",
            "unknown coordinates remain review-only and cannot become plannable",
            "active contradictory evidence blocks its stage",
            "confidence is reported conservatively and never averaged into consensus",
            "stage evidence never creates planning or execution authority",
        ],
    }
