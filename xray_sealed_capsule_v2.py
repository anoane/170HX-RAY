#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Authenticated native-plan-v2 to sealed-capsule bridge (offline only).

The outer byte envelope is deliberately the existing revision-1 kernel ABI;
the payload profile is an explicitly different, strictly reconstructed v2
contract.  This module does not alter the v1 compiler or inspector.  It has no
device, ioctl, MMIO, serial, flash, signing-key, or OTP execution surface.

Compilation first verifies both detached v2 approvals, the independently
pinned trust root, revocations, and keyset rollback policy.  The resulting
capsule is still unauthorized and ineligible for execution.  A later inspect
must be given the detached trust material again before it may report policy
authorization PASS; embedded historical PASS strings are never trusted.
"""

from __future__ import annotations

import copy
import datetime
import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import xray_crypto as crypto
import xray_native_plan_v2 as native
import xray_sealed_capsule as outer

TARGET_SCHEMA = "170hx-xray-capsule-target-v2"
CONDITIONS_SCHEMA = "170hx-xray-capsule-conditions-v2"
RCHK_SCHEMA = "170hx-xray-capsule-rchk-v2"
OPERATIONS_SCHEMA = "170hx-xray-capsule-typed-operations-v2"
EXPECTED_POST_SCHEMA = "170hx-xray-capsule-expected-post-v2"
TOOLCHAIN_SCHEMA = "170hx-xray-capsule-toolchain-v2"
WAVEFORM_SCHEMA = "170hx-xray-capsule-waveform-v2"
AUTHORIZATION_SCHEMA = "170hx-xray-capsule-authorization-policy-v2"
COMMIT_GROUPS_SCHEMA = "170hx-xray-capsule-commit-groups-v2"
INSPECTION_SCHEMA = "170hx-xray-sealed-capsule-inspection-v2"
CAPSULE_PROFILE = "authenticated-native-plan-v2-offline-inert"
COMPILER_VERSION = "0.1.0"
SEMANTIC_SCOPE = (
    "native-plan-v2-exact-reconstruction-complete-image-and-typed-plane-replay"
)
GROUP_DOMAIN = b"170HX-XRAY\0CAPSULE-TYPED-REVIEW-GROUP\0V2\0"

OTP_KINDS = native.OTP_MAIN_KINDS
SUPPORTED_KINDS = frozenset(tuple(OTP_KINDS) + ("sw-iff-sandbox", "vbios-migration"))


class CapsuleV2Error(Exception):
    """V2 authentication, compilation, replay, or consistency failure."""


@dataclass(frozen=True)
class CapsuleBuildV2:
    """One immutable offline result; never an execution authorization."""

    capsule: bytes
    inspection: Mapping[str, Any]
    authorization_verification: Mapping[str, Any]


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: object) -> bytes:
    return crypto.canonical_json_bytes(value)


def _clone(value: Any) -> Any:
    return copy.deepcopy(value)


def _source(plan_bytes: bytes) -> dict[str, object]:
    return {
        "source_plan_schema": native.NATIVE_PLAN_V2_SCHEMA,
        "source_plan_sha256": _sha256(plan_bytes),
        "source_plan_size_bytes": len(plan_bytes),
    }


def _capsule_class(kind: str) -> str:
    if kind in OTP_KINDS:
        return "otp-main-typed-review-only"
    if kind == "sw-iff-sandbox":
        return "volatile-sw-iff-sandbox-review-only"
    if kind == "vbios-migration":
        return "vbios-migration-review-only"
    raise CapsuleV2Error("transaction kind cannot be compiled into a v2 capsule")


def _plane_tag(kind: str) -> str:
    if kind in OTP_KINDS:
        return "main-otp"
    if kind == "sw-iff-sandbox":
        return "sw-iff-volatile"
    if kind == "vbios-migration":
        return "spi-vbios-migration"
    raise CapsuleV2Error("transaction kind has no capsule plane tag")


def _words(plane: Mapping[str, Any], image: str, count: int) -> list[int]:
    raw = plane.get(image + "_words")
    if not isinstance(raw, list) or len(raw) != count:
        raise CapsuleV2Error(f"{image}_words must contain exactly {count} words")
    result = []
    for index, word in enumerate(raw):
        if not isinstance(word, str) or crypto.HEX_WORD_RE.fullmatch(word) is None:
            raise CapsuleV2Error(f"{image}_words[{index}] is not 0xXXXXXXXX")
        result.append(int(word, 16))
    return result


def _pack(words: Sequence[int]) -> bytes:
    return outer._pack_words(words)


def _unpack(payload: bytes, count: int, label: str) -> list[int]:
    return outer._unpack_words(payload, count, label)


def _plane(pre: Sequence[int], post: Sequence[int], *, main: bool) -> dict[str, Any]:
    value: dict[str, Any] = {
        "encoding": "u32le",
        "word_count": len(pre),
        "pre_words": [f"0x{word:08x}" for word in pre],
        "post_words": [f"0x{word:08x}" for word in post],
        "pre_sha256": crypto.packed_u32le_sha256(pre),
        "post_sha256": crypto.packed_u32le_sha256(post),
    }
    if main:
        value["pre_idv2"] = crypto.state_id_v2(pre)
        value["post_idv2"] = crypto.state_id_v2(post)
    else:
        value["required_unchanged"] = list(pre) == list(post)
    return value


def _conditions(
    plan: Mapping[str, Any], source: Mapping[str, object]
) -> dict[str, Any]:
    transaction = plan["transaction"]
    kind = plan["intent"]["transaction_kind"]
    descriptor = transaction.get("descriptor")
    typed: dict[str, Any] = {
        "pre_main_sha256": plan["planes"]["main"]["pre_sha256"],
        "pre_main_idv2": plan["planes"]["main"]["pre_idv2"],
        "pre_rir_sha256": plan["planes"]["rir"]["pre_sha256"],
        "transaction_sha256": _sha256(_canonical(transaction)),
    }
    if isinstance(descriptor, dict):
        typed["descriptor_sha256"] = _sha256(_canonical(descriptor))
        if "suffix_sha256" in descriptor:
            typed["iff_suffix_sha256"] = descriptor["suffix_sha256"]
    if kind == "fpf-columns":
        typed["rchk_columns_sha256"] = _sha256(_canonical(transaction["rchk_columns"]))
    return {
        "schema": CONDITIONS_SCHEMA,
        **source,
        "transaction_kind": kind,
        "typed_preconditions": typed,
        "masked_runtime_conditions": _clone(
            plan["expected_post_state"]["masked_runtime_conditions"]
        ),
        "cold_rebase_required": True,
        "functional_validation_pending": True,
    }


def _rchk(plan: Mapping[str, Any], source: Mapping[str, object]) -> dict[str, Any]:
    kind = plan["intent"]["transaction_kind"]
    if kind == "fpf-columns":
        transaction = plan["transaction"]
        return {
            "schema": RCHK_SCHEMA,
            **source,
            "transaction_kind": kind,
            "applicability": "required-complete-primary-redundant-adjacent-set",
            "actions": _clone(transaction["actions"]),
            "physical_columns": _clone(transaction["rchk_columns"]),
            "coordinate_authority": "native-v2-typed-fpf-policy-replay",
        }
    return {
        "schema": RCHK_SCHEMA,
        **source,
        "transaction_kind": kind,
        "applicability": "not-applicable-to-this-typed-plane",
        "actions": [],
        "physical_columns": [],
        "coordinate_authority": "none-no-guessed-columns",
    }


def _typed_items(kind: str, transaction: Mapping[str, Any]) -> list[dict[str, Any]]:
    if kind == "ff-append":
        return [
            {"type": "ff-intent", "value": _clone(item)}
            for item in transaction["intents"]
        ]
    if kind == "fpf-columns":
        return [
            {"type": "fpf-action", "value": _clone(item)}
            for item in transaction["actions"]
        ]
    if kind in ("iff-prefix", "iff-retarget", "iff-empty-initialize"):
        return [
            {"type": "iff-intent", "value": _clone(item)}
            for item in transaction["intents"]
        ]
    if kind == "sw-iff-sandbox":
        return [
            {
                "type": "sw-iff-save",
                "value": {
                    "bounds": _clone(transaction["bounds"]),
                    "words": _clone(transaction["saved_words"]),
                    "snapshot": _clone(transaction["saved_snapshot"]),
                },
            },
            {"type": "sw-iff-apply", "value": _clone(transaction["intents"])},
            {
                "type": "sw-iff-readback",
                "value": {
                    "words": _clone(transaction["readback_words"]),
                    "snapshot": _clone(transaction["readback_snapshot"]),
                },
            },
            {
                "type": "sw-iff-restore",
                "value": {
                    "words": _clone(transaction["restored_words"]),
                    "snapshot": _clone(transaction["restored_snapshot"]),
                },
            },
        ]
    if kind == "vbios-migration":
        return [{"type": "vbios-migration", "value": _clone(transaction)}]
    raise CapsuleV2Error("unsupported typed item grammar")


def _commit_groups(
    plan: Mapping[str, Any], source: Mapping[str, object]
) -> dict[str, Any]:
    kind = plan["intent"]["transaction_kind"]
    tag = _plane_tag(kind)
    previous: str | None = None
    groups = []
    for index, item in enumerate(_typed_items(kind, plan["transaction"])):
        base = {
            "group_id": index,
            "sequence": index,
            "transaction_kind": kind,
            "plane_tag": tag,
            "typed_item": item,
            "typed_item_sha256": _sha256(_canonical(item)),
            "depends_on_group_sha256": previous,
            "requires_fresh_exact_current_revalidation": True,
            "execution_eligible": False,
            "execution_authorized": False,
        }
        group_hash = _sha256(GROUP_DOMAIN + _canonical(base))
        groups.append({**base, "group_sha256": group_hash})
        previous = group_hash
    if not groups:
        raise CapsuleV2Error("typed transaction produced no review groups")
    return {
        "schema": COMMIT_GROUPS_SCHEMA,
        **source,
        "derivation": "ordered-typed-item-review-chain-v2-no-execution-semantics",
        "groups": groups,
        "execution_eligible": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def _authorization_payload(
    plan: Mapping[str, Any],
    plan_bytes: bytes,
    approvals: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    minimum_seen_epoch: int | None,
    verification: Mapping[str, Any],
) -> dict[str, Any]:
    bindings = []
    for result, raw in zip(verification["approvals"], approvals):
        if result.get("verified") is not True:
            raise CapsuleV2Error("approval unexpectedly failed after policy PASS")
        statement = result["statement"]
        bindings.append(
            {
                "role": result["role"],
                "principal_id": result["principal_id"],
                "key_id": result["key_id"],
                "detached_document_sha256": _sha256(raw),
                "detached_document_size_bytes": len(raw),
                "statement_sha256": _sha256(_canonical(statement)),
            }
        )
    bindings.sort(key=lambda item: item["role"])
    try:
        keyset = crypto.load_canonical_json(keyset_bytes, crypto.TRUST_KEYSET_SCHEMA)
    except crypto.NativePlanError as exc:
        raise CapsuleV2Error(str(exc)) from exc
    return {
        "schema": AUTHORIZATION_SCHEMA,
        **_source(plan_bytes),
        "authorization_policy": _clone(plan["authorization_policy"]),
        "approval_bindings": bindings,
        "trust_root_sha256": _sha256(root_bytes),
        "independently_pinned_trust_root_sha256": trusted_root_sha256,
        "trust_keyset_sha256": _sha256(keyset_bytes),
        "trust_keyset_epoch": keyset["epoch"],
        "minimum_seen_epoch": minimum_seen_epoch,
        "verdicts_at_compilation": {
            "cryptographic_validity": "PASS",
            "semantic_correctness": "PASS",
            "independent_approval": "PASS",
            "policy_authorization": "PASS",
            "execution_eligibility": "FAIL",
            "physical_validation": "FAIL",
        },
        "semantic_scope": SEMANTIC_SCOPE,
        "execution_eligible": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def _sections(
    plan: Mapping[str, Any], plan_bytes: bytes, authorization: Mapping[str, Any]
) -> dict[int, bytes]:
    source = _source(plan_bytes)
    kind = plan["intent"]["transaction_kind"]
    main = plan["planes"]["main"]
    rir = plan["planes"]["rir"]
    target = {
        "schema": TARGET_SCHEMA,
        **source,
        "capsule_profile": CAPSULE_PROFILE,
        "capsule_class": _capsule_class(kind),
        "outer_abi": "xray-otp-capsule-envelope-v1",
        "canonicalization": plan["canonicalization"],
        "created_utc": plan["created_utc"],
        "validity": _clone(plan["validity"]),
        "campaign": _clone(plan["campaign"]),
        "intent": _clone(plan["intent"]),
        "target": _clone(plan["target"]),
        "execution_eligible": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }
    operations = {
        "schema": OPERATIONS_SCHEMA,
        **source,
        "transaction_kind": kind,
        "operation_grammar": plan["intent"]["operation_grammar"],
        "plane_tag": _plane_tag(kind),
        "transaction": _clone(plan["transaction"]),
        "proofs": _clone(plan["proofs"]),
        "execution_eligible": False,
        "execution_authorized": False,
    }
    expected = {
        "schema": EXPECTED_POST_SCHEMA,
        **source,
        "expected_post_state": _clone(plan["expected_post_state"]),
    }
    toolchain = {
        "schema": TOOLCHAIN_SCHEMA,
        **source,
        "toolchain": _clone(plan["toolchain"]),
        "capture_bindings": _clone(plan["capture_bindings"]),
    }
    waveform = {
        "schema": WAVEFORM_SCHEMA,
        **source,
        "campaign_id": plan["campaign"]["campaign_id"],
        "waveform_binding": _clone(plan["waveform_binding"]),
    }
    return {
        outer.SECTION_IDS["target"]: _canonical(target),
        outer.SECTION_IDS["main_pre"]: _pack(_words(main, "pre", 512)),
        outer.SECTION_IDS["main_post"]: _pack(_words(main, "post", 512)),
        outer.SECTION_IDS["rir_pre"]: _pack(_words(rir, "pre", 8)),
        outer.SECTION_IDS["rir_post"]: _pack(_words(rir, "post", 8)),
        outer.SECTION_IDS["conditions"]: _canonical(_conditions(plan, source)),
        outer.SECTION_IDS["rchk"]: _canonical(_rchk(plan, source)),
        outer.SECTION_IDS["typed_operations"]: _canonical(operations),
        outer.SECTION_IDS["expected_post"]: _canonical(expected),
        outer.SECTION_IDS["toolchain"]: _canonical(toolchain),
        outer.SECTION_IDS["waveform"]: _canonical(waveform),
        outer.SECTION_IDS["authorization_policy"]: _canonical(authorization),
        outer.SECTION_IDS["commit_groups"]: _canonical(_commit_groups(plan, source)),
    }


def _require_authorized_verification(verification: Mapping[str, Any]) -> None:
    required = (
        "cryptographic_validity",
        "semantic_correctness",
        "independent_approval",
        "policy_authorization",
    )
    failed = [
        name for name in required if verification["verdicts"][name]["status"] != "PASS"
    ]
    if failed:
        reasons = []
        for name in failed:
            reasons.extend(verification["verdicts"][name]["reasons"])
        failed_text = ", ".join(failed)
        reason_text = "; ".join(reasons)
        raise CapsuleV2Error(
            f"native-plan-v2 authentication failed ({failed_text}): {reason_text}"
        )
    for name in ("execution_eligibility", "physical_validation"):
        if verification["verdicts"][name]["status"] != "FAIL":
            raise CapsuleV2Error(f"offline bridge requires {name}=FAIL")
    if verification.get("execution_authorized") is not False:
        raise CapsuleV2Error("authorization verification promoted execution")
    if verification.get("hardware_access_performed") is not False:
        raise CapsuleV2Error("authorization verification claimed hardware access")


def compile_authenticated_capsule_v2(
    plan_bytes: bytes,
    approval_documents: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    *,
    now: datetime.datetime | None = None,
    minimum_seen_epoch: int | None = None,
) -> CapsuleBuildV2:
    """Verify v2 trust first, then compile an inert capsule profile."""
    if not isinstance(plan_bytes, bytes):
        raise CapsuleV2Error("plan_bytes must be bytes")
    approvals = tuple(approval_documents)
    if len(approvals) != 2 or any(not isinstance(item, bytes) for item in approvals):
        raise CapsuleV2Error("exactly two detached v2 approval documents are required")
    try:
        verification = native.verify_authorization(
            plan_bytes,
            approvals,
            root_bytes,
            keyset_bytes,
            trusted_root_sha256,
            now=now,
            minimum_seen_epoch=minimum_seen_epoch,
        )
    except crypto.NativePlanError as exc:
        raise CapsuleV2Error(f"native-plan-v2 authentication failed: {exc}") from exc
    _require_authorized_verification(verification)
    try:
        plan = native.load_plan(plan_bytes)
        summary = native.validate_plan(plan)
    except crypto.NativePlanError as exc:
        raise CapsuleV2Error(str(exc)) from exc
    kind = summary["transaction_kind"]
    if kind == "rir-review-only":
        raise CapsuleV2Error(
            "RIR is review-only and is refused for execution-capsule compilation"
        )
    if kind not in SUPPORTED_KINDS:
        raise CapsuleV2Error("transaction kind is not supported by the v2 bridge")
    authorization = _authorization_payload(
        plan,
        plan_bytes,
        approvals,
        root_bytes,
        keyset_bytes,
        trusted_root_sha256,
        minimum_seen_epoch,
        verification,
    )
    capsule = outer._assemble_capsule(plan, _sections(plan, plan_bytes, authorization))
    inspection = inspect_authenticated_capsule_v2(
        capsule,
        approvals,
        root_bytes,
        keyset_bytes,
        trusted_root_sha256,
        now=now,
        minimum_seen_epoch=minimum_seen_epoch,
    )
    return CapsuleBuildV2(capsule, inspection, verification)


def _json_section(section: outer.CapsuleSection, schema: str) -> Mapping[str, Any]:
    try:
        value = crypto.load_canonical_json(section.payload, schema)
    except crypto.NativePlanError as exc:
        raise CapsuleV2Error(f"{section.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise CapsuleV2Error(f"{section.name} section must contain an object")
    return value


def _reconstruct(
    sections: Sequence[outer.CapsuleSection], header: Mapping[str, Any]
) -> tuple[dict[str, Any], bytes, Mapping[str, Any]]:
    by_name = {item.name: item for item in sections}
    target = _json_section(by_name["target"], TARGET_SCHEMA)
    conditions = _json_section(by_name["conditions"], CONDITIONS_SCHEMA)
    rchk = _json_section(by_name["rchk"], RCHK_SCHEMA)
    operations = _json_section(by_name["typed_operations"], OPERATIONS_SCHEMA)
    expected = _json_section(by_name["expected_post"], EXPECTED_POST_SCHEMA)
    toolchain = _json_section(by_name["toolchain"], TOOLCHAIN_SCHEMA)
    waveform = _json_section(by_name["waveform"], WAVEFORM_SCHEMA)
    authorization = _json_section(by_name["authorization_policy"], AUTHORIZATION_SCHEMA)
    groups = _json_section(by_name["commit_groups"], COMMIT_GROUPS_SCHEMA)
    json_values = (
        target,
        conditions,
        rchk,
        operations,
        expected,
        toolchain,
        waveform,
        authorization,
        groups,
    )
    source = {
        "source_plan_schema": target.get("source_plan_schema"),
        "source_plan_sha256": target.get("source_plan_sha256"),
        "source_plan_size_bytes": target.get("source_plan_size_bytes"),
    }
    if source["source_plan_schema"] != native.NATIVE_PLAN_V2_SCHEMA:
        raise CapsuleV2Error("capsule source-plan schema is not native-plan-v2")
    if (
        not isinstance(source["source_plan_sha256"], str)
        or crypto.SHA256_RE.fullmatch(source["source_plan_sha256"]) is None
        or isinstance(source["source_plan_size_bytes"], bool)
        or not isinstance(source["source_plan_size_bytes"], int)
        or source["source_plan_size_bytes"] < 1
    ):
        raise CapsuleV2Error("capsule source-plan digest/size binding is invalid")
    for value in json_values:
        for key, expected_value in source.items():
            if value.get(key) != expected_value:
                raise CapsuleV2Error(f"capsule JSON sections disagree at {key}")

    main_pre = _unpack(by_name["main_pre"].payload, 512, "MAIN pre-image")
    main_post = _unpack(by_name["main_post"].payload, 512, "MAIN post-image")
    rir_pre = _unpack(by_name["rir_pre"].payload, 8, "RIR pre-image")
    rir_post = _unpack(by_name["rir_post"].payload, 8, "RIR post-image")
    plan = {
        "schema": native.NATIVE_PLAN_V2_SCHEMA,
        "canonicalization": target.get("canonicalization"),
        "created_utc": target.get("created_utc"),
        "validity": _clone(target.get("validity")),
        "campaign": _clone(target.get("campaign")),
        "intent": _clone(target.get("intent")),
        "target": _clone(target.get("target")),
        "toolchain": _clone(toolchain.get("toolchain")),
        "capture_bindings": _clone(toolchain.get("capture_bindings")),
        "waveform_binding": _clone(waveform.get("waveform_binding")),
        "planes": {
            "main": _plane(main_pre, main_post, main=True),
            "rir": _plane(rir_pre, rir_post, main=False),
        },
        "transaction": _clone(operations.get("transaction")),
        "proofs": _clone(operations.get("proofs")),
        "expected_post_state": _clone(expected.get("expected_post_state")),
        "authorization_policy": _clone(authorization.get("authorization_policy")),
        "execution_authorized": False,
    }
    plan_bytes = _canonical(plan)
    if len(plan_bytes) != source["source_plan_size_bytes"]:
        raise CapsuleV2Error("reconstructed source-plan size mismatch")
    if _sha256(plan_bytes) != source["source_plan_sha256"]:
        raise CapsuleV2Error("reconstructed source-plan digest mismatch")
    try:
        summary = native.validate_plan(plan)
    except crypto.NativePlanError as exc:
        raise CapsuleV2Error(f"typed native-plan replay failed: {exc}") from exc
    kind = summary["transaction_kind"]
    if kind not in SUPPORTED_KINDS or kind == "rir-review-only":
        raise CapsuleV2Error("capsule contains a refused transaction kind")
    if target.get("capsule_profile") != CAPSULE_PROFILE:
        raise CapsuleV2Error("capsule profile mismatch")
    expected_target = {
        "schema": TARGET_SCHEMA,
        **source,
        "capsule_profile": CAPSULE_PROFILE,
        "capsule_class": _capsule_class(kind),
        "outer_abi": "xray-otp-capsule-envelope-v1",
        "canonicalization": plan["canonicalization"],
        "created_utc": plan["created_utc"],
        "validity": plan["validity"],
        "campaign": plan["campaign"],
        "intent": plan["intent"],
        "target": plan["target"],
        "execution_eligible": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }
    if target != expected_target:
        raise CapsuleV2Error("target section is malformed or differs from source plan")
    if target.get("capsule_class") != _capsule_class(kind):
        raise CapsuleV2Error("capsule class does not match typed transaction")
    if target.get("outer_abi") != "xray-otp-capsule-envelope-v1":
        raise CapsuleV2Error("capsule outer ABI declaration mismatch")
    for flag in (
        "execution_eligible",
        "execution_authorized",
        "hardware_access_performed",
    ):
        if target.get(flag) is not False:
            raise CapsuleV2Error(f"target section promoted {flag}")
    if operations.get("transaction_kind") != kind:
        raise CapsuleV2Error("typed operation kind mismatch")
    if operations.get("operation_grammar") != plan["intent"]["operation_grammar"]:
        raise CapsuleV2Error("typed operation grammar mismatch")
    if operations.get("plane_tag") != _plane_tag(kind):
        raise CapsuleV2Error("typed operation plane/tag smuggling detected")
    expected_operations = {
        "schema": OPERATIONS_SCHEMA,
        **source,
        "transaction_kind": kind,
        "operation_grammar": plan["intent"]["operation_grammar"],
        "plane_tag": _plane_tag(kind),
        "transaction": plan["transaction"],
        "proofs": plan["proofs"],
        "execution_eligible": False,
        "execution_authorized": False,
    }
    if operations != expected_operations:
        raise CapsuleV2Error(
            "typed operations are malformed or differ from source plan"
        )
    if conditions != _conditions(plan, source):
        raise CapsuleV2Error("conditions differ from exact reconstructed plan")
    if rchk != _rchk(plan, source):
        raise CapsuleV2Error("RCHK is incomplete, invented, or mismatched")
    if expected != {
        "schema": EXPECTED_POST_SCHEMA,
        **source,
        "expected_post_state": plan["expected_post_state"],
    }:
        raise CapsuleV2Error("expected-post section differs from reconstructed plan")
    if toolchain != {
        "schema": TOOLCHAIN_SCHEMA,
        **source,
        "toolchain": plan["toolchain"],
        "capture_bindings": plan["capture_bindings"],
    }:
        raise CapsuleV2Error("toolchain/capture binding section mismatch")
    if waveform != {
        "schema": WAVEFORM_SCHEMA,
        **source,
        "campaign_id": plan["campaign"]["campaign_id"],
        "waveform_binding": plan["waveform_binding"],
    }:
        raise CapsuleV2Error("waveform section mismatch")
    expected_groups = _commit_groups(plan, source)
    if groups != expected_groups:
        raise CapsuleV2Error("commit-group dependency chain or typed item mismatch")

    if (
        header["campaign_id_hex"]
        != outer.campaign_id_bytes(plan["campaign"]["campaign_id"]).hex()
    ):
        raise CapsuleV2Error("header campaign binding mismatch")
    if header["epoch_index"] != plan["campaign"]["epoch_index"]:
        raise CapsuleV2Error("header epoch binding mismatch")
    if header["created_seconds"] != outer._timestamp_seconds(
        plan["created_utc"], "created_utc"
    ):
        raise CapsuleV2Error("header creation time mismatch")
    if header["not_before_seconds"] != outer._timestamp_seconds(
        plan["validity"]["not_before_utc"], "not_before_utc"
    ):
        raise CapsuleV2Error("header not-before mismatch")
    if header["expires_seconds"] != outer._timestamp_seconds(
        plan["validity"]["expires_utc"], "expires_utc"
    ):
        raise CapsuleV2Error("header expiry mismatch")
    _validate_embedded_authorization(authorization, plan, source)
    return plan, plan_bytes, authorization


def _validate_embedded_authorization(
    value: Mapping[str, Any], plan: Mapping[str, Any], source: Mapping[str, object]
) -> None:
    expected_keys = {
        "schema",
        *source.keys(),
        "authorization_policy",
        "approval_bindings",
        "trust_root_sha256",
        "independently_pinned_trust_root_sha256",
        "trust_keyset_sha256",
        "trust_keyset_epoch",
        "minimum_seen_epoch",
        "verdicts_at_compilation",
        "semantic_scope",
        "execution_eligible",
        "execution_authorized",
        "hardware_access_performed",
    }
    if set(value) != expected_keys:
        raise CapsuleV2Error("authorization section keys are malformed")
    if value["authorization_policy"] != plan["authorization_policy"]:
        raise CapsuleV2Error("authorization policy drift detected")
    if value["trust_root_sha256"] != value["independently_pinned_trust_root_sha256"]:
        raise CapsuleV2Error("embedded trust root differs from independent pin")
    for key in (
        "trust_root_sha256",
        "independently_pinned_trust_root_sha256",
        "trust_keyset_sha256",
    ):
        if (
            not isinstance(value[key], str)
            or crypto.SHA256_RE.fullmatch(value[key]) is None
        ):
            raise CapsuleV2Error(f"authorization digest {key} is invalid")
    bindings = value["approval_bindings"]
    if not isinstance(bindings, list) or len(bindings) != 2:
        raise CapsuleV2Error("authorization must bind exactly two approvals")
    binding_keys = {
        "role",
        "principal_id",
        "key_id",
        "detached_document_sha256",
        "detached_document_size_bytes",
        "statement_sha256",
    }
    for binding in bindings:
        if not isinstance(binding, dict) or set(binding) != binding_keys:
            raise CapsuleV2Error("authorization approval binding is malformed")
        for key in ("role", "principal_id", "key_id"):
            if not isinstance(binding[key], str) or not binding[key]:
                raise CapsuleV2Error("authorization approval identity is malformed")
        for key in ("detached_document_sha256", "statement_sha256"):
            if (
                not isinstance(binding[key], str)
                or crypto.SHA256_RE.fullmatch(binding[key]) is None
            ):
                raise CapsuleV2Error("authorization approval digest is malformed")
        if (
            isinstance(binding["detached_document_size_bytes"], bool)
            or not isinstance(binding["detached_document_size_bytes"], int)
            or binding["detached_document_size_bytes"] < 1
        ):
            raise CapsuleV2Error("authorization approval size is malformed")
    if [item.get("role") for item in bindings if isinstance(item, dict)] != sorted(
        crypto.REQUIRED_APPROVAL_ROLES
    ):
        raise CapsuleV2Error("authorization approval roles are incomplete/noncanonical")
    if (
        len({item.get("principal_id") for item in bindings}) != 2
        or len({item.get("key_id") for item in bindings}) != 2
    ):
        raise CapsuleV2Error("authorization approvals are not independent")
    keyset_epoch = value["trust_keyset_epoch"]
    minimum_seen = value["minimum_seen_epoch"]
    if (
        isinstance(keyset_epoch, bool)
        or not isinstance(keyset_epoch, int)
        or keyset_epoch < 0
    ):
        raise CapsuleV2Error("authorization keyset epoch is malformed")
    if minimum_seen is not None and (
        isinstance(minimum_seen, bool)
        or not isinstance(minimum_seen, int)
        or minimum_seen < 0
    ):
        raise CapsuleV2Error("authorization minimum-seen epoch is malformed")
    if keyset_epoch < plan["authorization_policy"]["minimum_trust_epoch"] or (
        minimum_seen is not None and keyset_epoch < minimum_seen
    ):
        raise CapsuleV2Error("authorization keyset epoch violates rollback policy")
    expected_verdicts = {
        "cryptographic_validity": "PASS",
        "semantic_correctness": "PASS",
        "independent_approval": "PASS",
        "policy_authorization": "PASS",
        "execution_eligibility": "FAIL",
        "physical_validation": "FAIL",
    }
    if value["verdicts_at_compilation"] != expected_verdicts:
        raise CapsuleV2Error("embedded verdict separation was altered")
    if value["semantic_scope"] != SEMANTIC_SCOPE:
        raise CapsuleV2Error("authorization semantic scope mismatch")
    for flag in (
        "execution_eligible",
        "execution_authorized",
        "hardware_access_performed",
    ):
        if value[flag] is not False:
            raise CapsuleV2Error(f"authorization section promoted {flag}")


def inspect_capsule_v2(
    data: bytes, *, trustworthy_time_seconds: int | None = None
) -> dict[str, Any]:
    """Strict structural replay; detached authorization is not re-trusted."""
    if trustworthy_time_seconds is None:
        trustworthy_time_seconds = int(crypto.utc_now().timestamp())
    try:
        header, sections = outer._parse_directory(data, trustworthy_time_seconds)
        plan, plan_bytes, authorization = _reconstruct(sections, header)
        summary = native.validate_plan(plan)
    except (outer.CapsuleError, crypto.NativePlanError) as exc:
        raise CapsuleV2Error(str(exc)) from exc
    return {
        "schema": INSPECTION_SCHEMA,
        "compiler_version": COMPILER_VERSION,
        "outer_abi": "xray-otp-capsule-envelope-v1",
        "capsule_profile": CAPSULE_PROFILE,
        "header": header,
        "sections": [
            {
                "type": item.type_id,
                "name": item.name,
                "offset": item.offset,
                "length": item.length,
                "sha256": item.sha256.hex(),
            }
            for item in sections
        ],
        "source_plan_sha256": _sha256(plan_bytes),
        "source_plan_size_bytes": len(plan_bytes),
        "summary": summary,
        "embedded_authorization": {
            "trust_root_sha256": authorization["trust_root_sha256"],
            "trust_keyset_sha256": authorization["trust_keyset_sha256"],
            "trust_keyset_epoch": authorization["trust_keyset_epoch"],
            "approval_bindings": authorization["approval_bindings"],
            "historical_verdicts_untrusted_without_detached_material": authorization[
                "verdicts_at_compilation"
            ],
        },
        "verdicts": {
            "semantic_correctness": {"status": "PASS", "reasons": []},
            "policy_authorization": {
                "status": "NOT_REVERIFIED",
                "reasons": [
                    "detached approvals and pinned trust documents were not supplied"
                ],
            },
            "execution_eligibility": {
                "status": "FAIL",
                "reasons": ["offline capsule replay is not live execution eligibility"],
            },
            "physical_validation": {
                "status": "FAIL",
                "reasons": ["physical qualification remains external and pending"],
            },
        },
        "execution_eligible": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def inspect_authenticated_capsule_v2(
    data: bytes,
    approval_documents: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    *,
    now: datetime.datetime | None = None,
    minimum_seen_epoch: int | None = None,
) -> dict[str, Any]:
    """Replay and independently reverify the exact reconstructed v2 source."""
    timestamp = int((now or crypto.utc_now()).timestamp())
    report = inspect_capsule_v2(data, trustworthy_time_seconds=timestamp)
    header, sections = outer._parse_directory(data, timestamp)
    plan, plan_bytes, embedded = _reconstruct(sections, header)
    approvals = tuple(approval_documents)
    if len(approvals) != 2:
        raise CapsuleV2Error("authenticated inspect requires exactly two approvals")
    verification = native.verify_authorization(
        plan_bytes,
        approvals,
        root_bytes,
        keyset_bytes,
        trusted_root_sha256,
        now=now,
        minimum_seen_epoch=minimum_seen_epoch,
    )
    _require_authorized_verification(verification)
    expected_auth = _authorization_payload(
        plan,
        plan_bytes,
        approvals,
        root_bytes,
        keyset_bytes,
        trusted_root_sha256,
        minimum_seen_epoch,
        verification,
    )
    if embedded != expected_auth:
        raise CapsuleV2Error(
            "capsule authorization bindings differ from supplied detached trust material"
        )
    report = copy.deepcopy(report)
    report["verdicts"] = _clone(verification["verdicts"])
    report["authorization_reverified"] = True
    report["execution_eligible"] = False
    report["execution_authorized"] = False
    report["hardware_access_performed"] = False
    return report


__all__ = [
    "CAPSULE_PROFILE",
    "CapsuleBuildV2",
    "CapsuleV2Error",
    "compile_authenticated_capsule_v2",
    "inspect_authenticated_capsule_v2",
    "inspect_capsule_v2",
]
