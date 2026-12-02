#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline compiler and strict inspector for XRAY sealed capsules.

This module bridges an authenticated native plan to the *inert* revision-1
kernel capsule contract.  It never opens a device, issues an ioctl, accesses
PCI/MMIO, or exposes a programming primitive.  Successful compilation proves
only that the source intent was authenticated at the supplied verification
time and that the deterministic capsule is internally consistent.  It does
not establish live execution eligibility or physical safety.
"""

from __future__ import annotations

import datetime
import errno
import fcntl
import hashlib
import os
import re
import struct
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import xray_crypto as crypto

CAPSULE_MAGIC = b"XRAYOTP1"
CAPSULE_FORMAT_VERSION = 1
CAPSULE_MAX_BYTES = 16 * 1024 * 1024
CAPSULE_MAX_SECTIONS = 64
SECTION_FLAG_MANDATORY = 1

# These are byte-for-byte counterparts of xray_otp_capsule_header_v1 and
# xray_otp_capsule_section_v1.  Explicit little-endian formats avoid native
# alignment, endian, and packed-struct ambiguity.
HEADER_STRUCT = struct.Struct("<8sIIQIIQQQ16sII32s32s")
SECTION_STRUCT = struct.Struct("<IIQQ32s")
HEADER_SIZE = 144
SECTION_SIZE = 56
CAPSULE_SHA256_OFFSET = 80
POLICY_SHA256_OFFSET = 112

SECTION_TYPES = {
    1: "target",
    2: "main_pre",
    3: "main_post",
    4: "rir_pre",
    5: "rir_post",
    6: "conditions",
    7: "rchk",
    8: "typed_operations",
    9: "expected_post",
    10: "toolchain",
    11: "waveform",
    12: "authorization_policy",
    13: "commit_groups",
}
SECTION_IDS = {name: number for number, name in SECTION_TYPES.items()}
REQUIRED_SECTION_IDS = tuple(sorted(SECTION_TYPES))

TARGET_SCHEMA = "170hx-xray-capsule-target-v1"
CONDITIONS_SCHEMA = "170hx-xray-capsule-conditions-v1"
RCHK_SCHEMA = "170hx-xray-capsule-rchk-v1"
OPERATIONS_SCHEMA = "170hx-xray-capsule-typed-operations-v1"
EXPECTED_POST_SCHEMA = "170hx-xray-capsule-expected-post-v1"
TOOLCHAIN_SCHEMA = "170hx-xray-capsule-toolchain-v1"
WAVEFORM_SCHEMA = "170hx-xray-capsule-waveform-v1"
AUTHORIZATION_SCHEMA = "170hx-xray-capsule-authorization-policy-v1"
COMMIT_GROUPS_SCHEMA = "170hx-xray-capsule-commit-groups-v1"
INSPECTION_SCHEMA = "170hx-xray-sealed-capsule-inspection-v1"
COMPILER_VERSION = "0.1.0"
SEMANTIC_SCOPE = "native-plan-v1-schema-and-complete-image-structural-replay-only"

CAMPAIGN_DOMAIN = b"170HX-XRAY\0CAPSULE-CAMPAIGN\0V1\0"
U64_MAX = (1 << 64) - 1
U32_MAX = (1 << 32) - 1
ZERO_SHA256 = b"\0" * 32


class CapsuleError(Exception):
    """Capsule authentication, encoding, consistency, or sealing failure."""


@dataclass(frozen=True)
class CapsuleBuild:
    """Immutable result of an authenticated, offline compilation."""

    capsule: bytes
    inspection: Mapping[str, Any]
    authorization_verification: Mapping[str, Any]


@dataclass(frozen=True)
class CapsuleSection:
    """One parsed section-directory entry and its validated payload."""

    type_id: int
    name: str
    flags: int
    offset: int
    length: int
    sha256: bytes
    payload: bytes


def _sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _platform_member(module: object, name: str) -> object | None:
    """Read one optional platform symbol without assuming it exists in stubs."""
    return getattr(module, name, None)


def _platform_int_constant(module: object, name: str) -> int:
    value = _platform_member(module, name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise CapsuleError(f"required platform integer constant {name} is unavailable")
    return value


def _invoke_memfd_create(member: object, name: str, flags: int) -> int:
    if not callable(member):
        raise CapsuleError("memfd_create is unavailable on this platform")
    result = member(name, flags)
    if isinstance(result, bool) or not isinstance(result, int) or result < 0:
        raise CapsuleError("memfd_create returned an invalid descriptor")
    return result


def _expect_keys(
    value: object, path: str, required: Iterable[str]
) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise CapsuleError(f"{path} must be an object")
    expected = set(required)
    actual = set(value)
    if actual != expected:
        raise CapsuleError(
            f"{path} key mismatch; missing={sorted(expected - actual)} extra={sorted(actual - expected)}"
        )
    return value


def _expect_schema(payload: bytes, schema: str, path: str) -> Mapping[str, Any]:
    try:
        value = crypto.load_canonical_json(payload, schema)
    except crypto.NativePlanError as exc:
        raise CapsuleError(f"{path} is not strict canonical JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise CapsuleError(f"{path} root must be an object")
    return value


def _expect_digest(value: object, path: str) -> str:
    if not isinstance(value, str) or crypto.SHA256_RE.fullmatch(value) is None:
        raise CapsuleError(f"{path} must be lowercase SHA-256 hex")
    return value


def _expect_int(
    value: object, path: str, minimum: int = 0, maximum: int = U64_MAX
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise CapsuleError(f"{path} must be an integer")
    if value < minimum or value > maximum:
        raise CapsuleError(f"{path} is outside [{minimum}, {maximum}]")
    return value


def _expect_string(value: object, path: str, *, nullable: bool = False) -> str | None:
    if nullable and value is None:
        return None
    if not isinstance(value, str) or not value:
        raise CapsuleError(f"{path} must be a non-empty string")
    return value


def _expect_word(value: object, path: str) -> int:
    if not isinstance(value, str) or crypto.HEX_WORD_RE.fullmatch(value) is None:
        raise CapsuleError(f"{path} must be lowercase fixed-width 0xXXXXXXXX")
    return int(value, 16)


def _validate_digest_list_entry(value: object, path: str) -> None:
    item = _expect_keys(value, path, ("role", "media_type", "sha256", "size_bytes"))
    _expect_string(item["role"], path + ".role")
    _expect_string(item["media_type"], path + ".media_type")
    _expect_digest(item["sha256"], path + ".sha256")
    _expect_int(item["size_bytes"], path + ".size_bytes", 1, U64_MAX)


def _timestamp_seconds(value: str, path: str) -> int:
    if not isinstance(value, str) or not value:
        raise CapsuleError(f"{path} must be a non-empty ISO-8601 timestamp")
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise CapsuleError(f"{path} must be ISO-8601") from exc
    if parsed.tzinfo is None:
        raise CapsuleError(f"{path} must carry an explicit timezone")
    parsed = parsed.astimezone(datetime.timezone.utc)  # noqa: UP017 -- Python 3.9
    if parsed.microsecond:
        raise CapsuleError(f"{path} must have whole-second precision for capsule v1")
    seconds = int(parsed.timestamp())
    if seconds < 0 or seconds > U64_MAX:
        raise CapsuleError(f"{path} is outside the capsule-v1 timestamp range")
    return seconds


def campaign_id_bytes(campaign_id: str) -> bytes:
    """Derive the fixed 16-byte header identity from the signed string ID."""
    if not isinstance(campaign_id, str) or not campaign_id:
        raise CapsuleError("campaign_id must be a non-empty string")
    try:
        encoded = campaign_id.encode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise CapsuleError("campaign_id is not valid UTF-8") from exc
    return _sha256(CAMPAIGN_DOMAIN + encoded)[:16]


def _words_from_plane(plane: Mapping[str, Any], image: str, count: int) -> list[int]:
    values = plane.get(f"{image}_words")
    if not isinstance(values, list) or len(values) != count:
        raise CapsuleError(f"{image}_words must contain exactly {count} words")
    result = []
    for index, value in enumerate(values):
        if not isinstance(value, str) or crypto.HEX_WORD_RE.fullmatch(value) is None:
            raise CapsuleError(f"{image}_words[{index}] is not 0xXXXXXXXX")
        result.append(int(value, 16))
    return result


def _pack_words(words: Sequence[int]) -> bytes:
    if not words:
        raise CapsuleError("word image must not be empty")
    if any(
        isinstance(word, bool) or not isinstance(word, int) or not 0 <= word <= U32_MAX
        for word in words
    ):
        raise CapsuleError("word image contains a non-u32 value")
    return struct.pack(f"<{len(words)}I", *words)


def _unpack_words(payload: bytes, count: int, name: str) -> list[int]:
    expected = count * 4
    if len(payload) != expected:
        raise CapsuleError(f"{name} must be exactly {expected} bytes")
    return list(struct.unpack(f"<{count}I", payload))


def _source_digest_fields(plan_bytes: bytes) -> dict[str, object]:
    return {
        "source_plan_sha256": _sha256_hex(plan_bytes),
        "source_plan_size_bytes": len(plan_bytes),
    }


def _authorization_payload(
    plan: Mapping[str, Any],
    plan_bytes: bytes,
    approval_documents: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    minimum_seen_epoch: int | None,
    verification: Mapping[str, Any],
) -> dict[str, object]:
    approvals = []
    for item, raw in zip(verification["approvals"], approval_documents):
        if not item.get("verified"):
            raise CapsuleError(
                "an approval unexpectedly failed after authorization PASS"
            )
        statement = item["statement"]
        approvals.append(
            {
                "detached_document_sha256": _sha256_hex(raw),
                "detached_document_size_bytes": len(raw),
                "key_id": item["key_id"],
                "principal_id": item["principal_id"],
                "role": item["role"],
                "statement_sha256": _sha256_hex(crypto.canonical_json_bytes(statement)),
            }
        )
    approvals.sort(key=lambda item: item["role"])
    keyset = crypto.load_canonical_json(keyset_bytes, crypto.TRUST_KEYSET_SCHEMA)
    payload: dict[str, object] = {
        "schema": AUTHORIZATION_SCHEMA,
        **_source_digest_fields(plan_bytes),
        "authorization_policy": plan["authorization_policy"],
        "approval_bindings": approvals,
        "trust_root_sha256": _sha256_hex(root_bytes),
        "independently_pinned_trust_root_sha256": trusted_root_sha256,
        "trust_keyset_sha256": _sha256_hex(keyset_bytes),
        "trust_keyset_epoch": keyset["epoch"],
        "minimum_seen_epoch": minimum_seen_epoch,
        "verdicts_at_compilation": {
            "authorization": "PASS",
            "cryptographic_validity": "PASS",
            "independent_approval": "PASS",
            "semantic_correctness": "PASS",
            "execution_eligibility": "FAIL",
        },
        "semantic_scope": SEMANTIC_SCOPE,
        "execution_authorized": False,
    }
    return payload


def _build_sections(
    plan: Mapping[str, Any],
    plan_bytes: bytes,
    authorization_payload: Mapping[str, Any],
) -> dict[int, bytes]:
    source = _source_digest_fields(plan_bytes)
    main = plan["planes"]["main"]
    rir = plan["planes"]["rir"]
    main_pre = _words_from_plane(main, "pre", 512)
    main_post = _words_from_plane(main, "post", 512)
    rir_pre = _words_from_plane(rir, "pre", 8)
    rir_post = _words_from_plane(rir, "post", 8)

    target = {
        "schema": TARGET_SCHEMA,
        **source,
        "canonicalization": plan["canonicalization"],
        "created_utc": plan["created_utc"],
        "validity": plan["validity"],
        "campaign": plan["campaign"],
        "campaign_id_derivation": "sha256-domain-prefix-16-v1",
        "intent": plan["intent"],
        "target": plan["target"],
        "capture_bindings": plan["capture_bindings"],
    }
    conditions = {
        "schema": CONDITIONS_SCHEMA,
        **source,
        "operation_preconditions": [
            {
                "operation_id": operation["operation_id"],
                "operation_index": operation["index"],
                "plane": operation["plane"],
                "precondition": operation["precondition"],
            }
            for operation in plan["operations"]
        ],
        "masked_post_conditions": plan["expected_post_state"][
            "masked_register_conditions"
        ],
    }
    # Native-plan-v1 has no direct/redundant/adjacent FPF column operation.
    # An empty, explicitly inapplicable RCHK is safer than guessed coordinates.
    rchk = {
        "schema": RCHK_SCHEMA,
        **source,
        "storage_plane": plan["intent"]["storage_plane"],
        "applicability": "not-applicable-to-blank-row-ff-append",
        "checks": [],
        "coordinate_authority": "none",
    }
    operations = {
        "schema": OPERATIONS_SCHEMA,
        **source,
        "operation_grammar": plan["intent"]["operation_grammar"],
        "storage_plane": plan["intent"]["storage_plane"],
        "operations": plan["operations"],
    }
    expected_post = {
        "schema": EXPECTED_POST_SCHEMA,
        **source,
        "expected_post_state": plan["expected_post_state"],
        "proofs": plan["proofs"],
    }
    toolchain = {
        "schema": TOOLCHAIN_SCHEMA,
        **source,
        "target_helper": plan["target"]["helper"],
        "toolchain": plan["toolchain"],
        "capture_bindings": plan["capture_bindings"],
    }
    waveform = {
        "schema": WAVEFORM_SCHEMA,
        **source,
        "campaign_id": plan["campaign"]["campaign_id"],
        "waveform_binding": plan["waveform_binding"],
    }

    groups = []
    previous_prefix = main["pre_sha256"]
    for operation in plan["operations"]:
        index = operation["index"]
        groups.append(
            {
                "group_id": index,
                "operation_indexes": [index],
                "requires_completed_group_ids": [] if index == 0 else [index - 1],
                "source_operation_id": operation["operation_id"],
                "required_pre_main_sha256": previous_prefix,
                "expected_post_main_sha256": operation["prefix_sha256"],
                "permitted_pause_after": True,
                "requires_fresh_revalidation": True,
            }
        )
        previous_prefix = operation["prefix_sha256"]
    commit_groups = {
        "schema": COMMIT_GROUPS_SCHEMA,
        **source,
        "derivation": "fixed-one-operation-per-group-v1",
        "groups": groups,
        "execution_authorized": False,
    }

    return {
        SECTION_IDS["target"]: crypto.canonical_json_bytes(target),
        SECTION_IDS["main_pre"]: _pack_words(main_pre),
        SECTION_IDS["main_post"]: _pack_words(main_post),
        SECTION_IDS["rir_pre"]: _pack_words(rir_pre),
        SECTION_IDS["rir_post"]: _pack_words(rir_post),
        SECTION_IDS["conditions"]: crypto.canonical_json_bytes(conditions),
        SECTION_IDS["rchk"]: crypto.canonical_json_bytes(rchk),
        SECTION_IDS["typed_operations"]: crypto.canonical_json_bytes(operations),
        SECTION_IDS["expected_post"]: crypto.canonical_json_bytes(expected_post),
        SECTION_IDS["toolchain"]: crypto.canonical_json_bytes(toolchain),
        SECTION_IDS["waveform"]: crypto.canonical_json_bytes(waveform),
        SECTION_IDS["authorization_policy"]: crypto.canonical_json_bytes(
            authorization_payload
        ),
        SECTION_IDS["commit_groups"]: crypto.canonical_json_bytes(commit_groups),
    }


def _assemble_capsule(plan: Mapping[str, Any], sections: Mapping[int, bytes]) -> bytes:
    if tuple(sorted(sections)) != REQUIRED_SECTION_IDS:
        raise CapsuleError("compiler section set differs from capsule-v1 contract")
    count = len(sections)
    directory_end = HEADER_STRUCT.size + count * SECTION_STRUCT.size
    directory = bytearray()
    payloads = bytearray()
    offset = directory_end
    section_hashes: dict[int, bytes] = {}
    for type_id in REQUIRED_SECTION_IDS:
        payload = sections[type_id]
        if not isinstance(payload, bytes) or not payload:
            raise CapsuleError(
                f"section {SECTION_TYPES[type_id]} has an empty/non-byte payload"
            )
        digest = _sha256(payload)
        if digest == ZERO_SHA256:
            raise CapsuleError(
                f"section {SECTION_TYPES[type_id]} unexpectedly has a zero digest"
            )
        section_hashes[type_id] = digest
        directory += SECTION_STRUCT.pack(
            type_id,
            SECTION_FLAG_MANDATORY,
            offset,
            len(payload),
            digest,
        )
        payloads += payload
        offset += len(payload)
        if offset > CAPSULE_MAX_BYTES:
            raise CapsuleError("capsule exceeds the kernel 16-MiB limit")

    created = _timestamp_seconds(plan["created_utc"], "$.created_utc")
    not_before = _timestamp_seconds(
        plan["validity"]["not_before_utc"], "$.validity.not_before_utc"
    )
    expires = _timestamp_seconds(
        plan["validity"]["expires_utc"], "$.validity.expires_utc"
    )
    if not_before >= expires:
        raise CapsuleError("capsule validity interval must be non-empty and half-open")
    campaign = campaign_id_bytes(plan["campaign"]["campaign_id"])
    epoch = _expect_int(
        plan["campaign"]["epoch_index"], "$.campaign.epoch_index", 0, U32_MAX
    )
    policy_digest = section_hashes[SECTION_IDS["authorization_policy"]]
    header = HEADER_STRUCT.pack(
        CAPSULE_MAGIC,
        CAPSULE_FORMAT_VERSION,
        HEADER_STRUCT.size,
        offset,
        count,
        0,
        created,
        not_before,
        expires,
        campaign,
        epoch,
        0,
        ZERO_SHA256,
        policy_digest,
    )
    capsule = bytearray(header + directory + payloads)
    digest = _sha256(bytes(capsule))
    capsule[CAPSULE_SHA256_OFFSET : CAPSULE_SHA256_OFFSET + 32] = digest
    return bytes(capsule)


def compile_authenticated_capsule(
    plan_bytes: bytes,
    approval_documents: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    *,
    now: datetime.datetime | None = None,
    minimum_seen_epoch: int | None = None,
) -> CapsuleBuild:
    """Authenticate native-plan intent, then compile an inert sealed capsule.

    Four offline verdicts must pass: semantic correctness, signature validity,
    independent review, and policy authorization.  Execution eligibility is
    expected to remain FAIL and is never promoted by this bridge.
    """
    if not isinstance(plan_bytes, bytes):
        raise CapsuleError("plan_bytes must be bytes")
    approvals = tuple(approval_documents)
    if len(approvals) != 2 or any(not isinstance(item, bytes) for item in approvals):
        raise CapsuleError("exactly two detached approval byte strings are required")
    try:
        plan = crypto.load_canonical_json(plan_bytes, crypto.NATIVE_PLAN_SCHEMA)
        crypto.validate_native_plan(plan)
        verification = crypto.verify_native_authorization(
            plan_bytes,
            approvals,
            root_bytes,
            keyset_bytes,
            trusted_root_sha256,
            now=now,
            minimum_seen_epoch=minimum_seen_epoch,
        )
    except crypto.NativePlanError as exc:
        raise CapsuleError(f"native plan authentication failed: {exc}") from exc
    required = (
        "cryptographic_validity",
        "semantic_correctness",
        "independent_approval",
        "authorization",
    )
    failed = [
        name for name in required if verification["verdicts"][name]["status"] != "PASS"
    ]
    if failed:
        reasons = []
        for name in failed:
            reasons.extend(verification["verdicts"][name]["reasons"])
        raise CapsuleError(
            "native plan is not authenticated/authorized ({}): {}".format(
                ", ".join(failed), "; ".join(reasons)
            )
        )
    if verification["verdicts"]["execution_eligibility"]["status"] == "PASS":
        raise CapsuleError("offline bridge must never assert execution eligibility")
    auth_payload = _authorization_payload(
        plan,
        plan_bytes,
        approvals,
        root_bytes,
        keyset_bytes,
        trusted_root_sha256,
        minimum_seen_epoch,
        verification,
    )
    sections = _build_sections(plan, plan_bytes, auth_payload)
    capsule = _assemble_capsule(plan, sections)
    inspection = inspect_capsule(
        capsule,
        trustworthy_time_seconds=int((now or crypto.utc_now()).timestamp()),
    )
    return CapsuleBuild(capsule, inspection, verification)


def _parse_directory(
    data: bytes, trustworthy_time_seconds: int
) -> tuple[dict[str, Any], list[CapsuleSection]]:
    if not isinstance(data, bytes):
        raise CapsuleError("capsule must be bytes")
    if len(data) < HEADER_STRUCT.size or len(data) > CAPSULE_MAX_BYTES:
        raise CapsuleError("capsule length is outside the kernel contract")
    try:
        (
            magic,
            version,
            header_size,
            total_size,
            count,
            flags,
            created,
            not_before,
            expires,
            campaign,
            epoch,
            reserved0,
            capsule_digest,
            policy_digest,
        ) = HEADER_STRUCT.unpack_from(data, 0)
    except struct.error as exc:
        raise CapsuleError("capsule header is truncated") from exc
    if magic != CAPSULE_MAGIC:
        raise CapsuleError("capsule magic mismatch")
    if version != CAPSULE_FORMAT_VERSION or header_size != HEADER_STRUCT.size:
        raise CapsuleError("capsule version/header_size mismatch")
    if total_size != len(data):
        raise CapsuleError("capsule total_size differs from file length")
    if flags != 0 or reserved0 != 0:
        raise CapsuleError("capsule reserved/flags fields must be zero")
    if capsule_digest == ZERO_SHA256 or policy_digest == ZERO_SHA256:
        raise CapsuleError("capsule and policy digests must be nonzero")
    now_seconds = _expect_int(
        trustworthy_time_seconds, "trustworthy_time_seconds", 0, U64_MAX
    )
    if not_before >= expires or now_seconds < not_before or now_seconds >= expires:
        raise CapsuleError("capsule is outside its validity interval")
    if count < 1 or count > CAPSULE_MAX_SECTIONS:
        raise CapsuleError("capsule section_count is outside the contract")
    if count > (CAPSULE_MAX_BYTES - HEADER_STRUCT.size) // SECTION_STRUCT.size:
        raise CapsuleError("capsule section directory multiplication overflows bounds")
    directory_end = HEADER_STRUCT.size + count * SECTION_STRUCT.size
    if directory_end > len(data):
        raise CapsuleError("capsule section directory is truncated")

    sections = []
    previous_type = 0
    previous_end = directory_end
    seen: set[int] = set()
    for index in range(count):
        entry_offset = HEADER_STRUCT.size + index * SECTION_STRUCT.size
        try:
            type_id, section_flags, offset, length, digest = SECTION_STRUCT.unpack_from(
                data, entry_offset
            )
        except struct.error as exc:
            raise CapsuleError(f"section directory entry {index} is truncated") from exc
        if type_id not in SECTION_TYPES:
            raise CapsuleError(f"unknown mandatory section type {type_id}")
        if type_id <= previous_type or type_id in seen:
            raise CapsuleError("section types are duplicated or noncanonical")
        if section_flags != SECTION_FLAG_MANDATORY:
            raise CapsuleError(f"section {type_id} flags differ from mandatory-only v1")
        if length == 0 or digest == ZERO_SHA256:
            raise CapsuleError(f"section {type_id} has zero length/digest")
        if offset != previous_end:
            raise CapsuleError(
                f"section {type_id} has a gap, overlap, or noncanonical offset"
            )
        if offset > U64_MAX or length > U64_MAX or length > U64_MAX - offset:
            raise CapsuleError(f"section {type_id} offset/length overflows u64")
        end = offset + length
        if end > len(data):
            raise CapsuleError(f"section {type_id} extends past the capsule")
        payload = data[offset:end]
        if _sha256(payload) != digest:
            raise CapsuleError(f"section {type_id} SHA-256 mismatch")
        sections.append(
            CapsuleSection(
                type_id,
                SECTION_TYPES[type_id],
                section_flags,
                offset,
                length,
                digest,
                payload,
            )
        )
        seen.add(type_id)
        previous_type = type_id
        previous_end = end
    if previous_end != len(data):
        raise CapsuleError("capsule has trailing or unreferenced bytes")
    if tuple(sorted(seen)) != REQUIRED_SECTION_IDS:
        missing = [
            SECTION_TYPES[item] for item in REQUIRED_SECTION_IDS if item not in seen
        ]
        raise CapsuleError(f"capsule lacks required sections: {missing}")

    zeroed = bytearray(data)
    zeroed[CAPSULE_SHA256_OFFSET : CAPSULE_SHA256_OFFSET + 32] = ZERO_SHA256
    if _sha256(bytes(zeroed)) != capsule_digest:
        raise CapsuleError("capsule SHA-256 mismatch")
    auth = next(
        item for item in sections if item.type_id == SECTION_IDS["authorization_policy"]
    )
    if auth.sha256 != policy_digest:
        raise CapsuleError(
            "header policy digest does not bind the authorization section"
        )

    header = {
        "magic": magic.decode("ascii"),
        "version": version,
        "header_size": header_size,
        "total_size": total_size,
        "section_count": count,
        "flags": flags,
        "created_seconds": created,
        "not_before_seconds": not_before,
        "expires_seconds": expires,
        "campaign_id_hex": campaign.hex(),
        "epoch_index": epoch,
        "capsule_sha256": capsule_digest.hex(),
        "policy_sha256": policy_digest.hex(),
    }
    return header, sections


def _validate_operations(
    payload: Mapping[str, Any], main_pre: list[int], main_post: list[int]
) -> list[Mapping[str, Any]]:
    _expect_keys(
        payload,
        "typed_operations",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "operation_grammar",
            "storage_plane",
            "operations",
        ),
    )
    if payload["storage_plane"] != "blank-row-ff-append":
        raise CapsuleError("capsule-v1 bridge only accepts blank-row FF append")
    if payload["operation_grammar"] != "xray-ff-append-v1":
        raise CapsuleError("capsule operation grammar mismatch")
    operations = payload["operations"]
    if not isinstance(operations, list) or not operations:
        raise CapsuleError("typed operations must be a non-empty list")
    image = list(main_pre)
    seen_rows: set[int] = set()
    seen_ids: set[str] = set()
    for index, operation in enumerate(operations):
        _expect_keys(
            operation,
            f"typed_operations.operations[{index}]",
            (
                "index",
                "plane",
                "grammar",
                "operation_id",
                "precondition",
                "postcondition",
                "prefix_sha256",
                "typed_payload",
            ),
        )
        if operation["index"] != index:
            raise CapsuleError("operation indexes are not contiguous")
        if operation["plane"] != "main" or operation["grammar"] != "xray-ff-append-v1":
            raise CapsuleError("operation plane/grammar mismatch")
        operation_id = operation["operation_id"]
        if (
            not isinstance(operation_id, str)
            or not operation_id
            or operation_id in seen_ids
        ):
            raise CapsuleError("operation_id is empty or duplicated")
        seen_ids.add(operation_id)
        typed = _expect_keys(
            operation["typed_payload"], "typed_payload", ("row", "word")
        )
        row = _expect_int(typed["row"], "typed_payload.row", 0, 511)
        word_text = typed["word"]
        if (
            not isinstance(word_text, str)
            or crypto.HEX_WORD_RE.fullmatch(word_text) is None
        ):
            raise CapsuleError("typed_payload.word is not 0xXXXXXXXX")
        word = int(word_text, 16)
        if word == 0 or row in seen_rows:
            raise CapsuleError("blank-row append has zero word or duplicate row")
        seen_rows.add(row)
        pre = _expect_keys(operation["precondition"], "precondition", ("row_value",))
        post = _expect_keys(operation["postcondition"], "postcondition", ("row_value",))
        before_text = pre["row_value"]
        after_text = post["row_value"]
        if (
            not isinstance(before_text, str)
            or crypto.HEX_WORD_RE.fullmatch(before_text) is None
        ):
            raise CapsuleError("operation precondition row is not 0xXXXXXXXX")
        if (
            not isinstance(after_text, str)
            or crypto.HEX_WORD_RE.fullmatch(after_text) is None
        ):
            raise CapsuleError("operation postcondition row is not 0xXXXXXXXX")
        before, after = int(before_text, 16), int(after_text, 16)
        if image[row] != before or before != 0 or after != word:
            raise CapsuleError("operation is not an exact blank-row append replay")
        image[row] = after
        if _expect_digest(
            operation["prefix_sha256"], "prefix_sha256"
        ) != crypto.packed_u32le_sha256(image):
            raise CapsuleError("operation prefix digest mismatch")
    if image != main_post:
        raise CapsuleError("operation replay does not equal complete MAIN post-image")
    return operations


def _validate_target_section(
    target_section: Mapping[str, Any], main_pre: Sequence[int], rir_pre: Sequence[int]
) -> tuple[str, Mapping[str, Any]]:
    if target_section["canonicalization"] != crypto.CANONICALIZATION:
        raise CapsuleError("target canonicalization differs from native-plan-v1")
    if target_section["campaign_id_derivation"] != "sha256-domain-prefix-16-v1":
        raise CapsuleError("unknown campaign ID derivation")
    validity = _expect_keys(
        target_section["validity"],
        "target.validity",
        ("not_before_utc", "expires_utc", "max_live_capture_age_seconds"),
    )
    _timestamp_seconds(validity["not_before_utc"], "target.validity.not_before_utc")
    _timestamp_seconds(validity["expires_utc"], "target.validity.expires_utc")
    _expect_int(
        validity["max_live_capture_age_seconds"],
        "target.validity.max_live_capture_age_seconds",
        1,
        3600,
    )
    campaign = _expect_keys(
        target_section["campaign"],
        "target.campaign",
        ("campaign_id", "route_id", "epoch_index", "prior_cold_receipt_sha256"),
    )
    campaign_id = _expect_string(campaign["campaign_id"], "target.campaign.campaign_id")
    if campaign_id is None:
        raise CapsuleError("target campaign ID unexpectedly resolved to null")
    _expect_string(campaign["route_id"], "target.campaign.route_id")
    epoch = _expect_int(
        campaign["epoch_index"], "target.campaign.epoch_index", 0, U32_MAX
    )
    prior = campaign["prior_cold_receipt_sha256"]
    if prior is not None:
        _expect_digest(prior, "target.campaign.prior_cold_receipt_sha256")
    if (epoch == 0 and prior is not None) or (epoch > 0 and prior is None):
        raise CapsuleError("target campaign prior receipt presence differs from epoch")
    intent = _expect_keys(
        target_section["intent"],
        "target.intent",
        (
            "backend_id",
            "backend_version",
            "profile_id",
            "storage_plane",
            "operation_grammar",
        ),
    )
    for key in ("backend_id", "backend_version", "profile_id"):
        _expect_string(intent[key], "target.intent." + key)
    if (
        intent["storage_plane"] != "blank-row-ff-append"
        or intent["operation_grammar"] != "xray-ff-append-v1"
    ):
        raise CapsuleError("target intent is outside native-plan-v1 FF append")

    target = _expect_keys(
        target_section["target"],
        "target.target",
        (
            "pci",
            "physical_path",
            "helper",
            "state",
            "card",
            "expected_post_identity",
            "allowed_identity_changes",
        ),
    )
    pci = _expect_keys(
        target["pci"],
        "target.target.pci",
        (
            "domain_bdf",
            "vendor",
            "device",
            "revision",
            "subsystem_vendor",
            "subsystem_device",
            "pci_class",
        ),
    )
    domain_bdf = _expect_string(pci["domain_bdf"], "target.target.pci.domain_bdf")
    if domain_bdf is None or crypto.BDF_RE.fullmatch(domain_bdf) is None:
        raise CapsuleError("target PCI BDF is not canonical lowercase")
    for key in ("vendor", "device", "subsystem_vendor", "subsystem_device"):
        value = _expect_string(pci[key], "target.target.pci." + key)
        if value is None or crypto.HEX_U16_RE.fullmatch(value) is None:
            raise CapsuleError(f"target PCI {key} must be 0xXXXX")
    revision = _expect_string(pci["revision"], "target.target.pci.revision")
    if revision is None or crypto.HEX_U8_RE.fullmatch(revision) is None:
        raise CapsuleError("target PCI revision must be 0xXX")
    pci_class = _expect_string(pci["pci_class"], "target.target.pci.pci_class")
    if pci_class is None or re.fullmatch(r"0x[0-9a-f]{6}", pci_class) is None:
        raise CapsuleError("target PCI class must be 0xXXXXXX")
    _expect_string(target["physical_path"], "target.target.physical_path")
    helper = _expect_keys(
        target["helper"],
        "target.target.helper",
        ("abi", "module_generation", "build_id", "sha256", "capture_transaction_id"),
    )
    _expect_int(helper["abi"], "target.target.helper.abi", 1, U32_MAX)
    for key in ("module_generation", "build_id", "capture_transaction_id"):
        _expect_string(helper[key], "target.target.helper." + key)
    _expect_digest(helper["sha256"], "target.target.helper.sha256")
    state = _expect_keys(
        target["state"],
        "target.target.state",
        ("main_idv2", "main_sha256", "rir_sha256", "capture_sha256", "captured_utc"),
    )
    for key in ("main_idv2", "main_sha256", "rir_sha256", "capture_sha256"):
        _expect_digest(state[key], "target.target.state." + key)
    _timestamp_seconds(state["captured_utc"], "target.target.state.captured_utc")
    if state["main_sha256"] != crypto.packed_u32le_sha256(main_pre):
        raise CapsuleError("target MAIN digest differs from complete pre-image")
    if state["main_idv2"] != crypto.state_id_v2(main_pre):
        raise CapsuleError("target MAIN IDV2 differs from complete pre-image")
    if state["rir_sha256"] != crypto.packed_u32le_sha256(rir_pre):
        raise CapsuleError("target RIR digest differs from complete pre-image")
    card = _expect_keys(
        target["card"],
        "target.target.card",
        (
            "gpu_uuid",
            "serial",
            "board_id",
            "board_revision",
            "vbios_version",
            "vbios_sha256",
            "spi_rom_sha256",
            "availability",
        ),
    )
    for key in ("gpu_uuid", "serial", "board_id", "board_revision", "vbios_version"):
        _expect_string(card[key], "target.target.card." + key, nullable=True)
    for key in ("vbios_sha256", "spi_rom_sha256"):
        if card[key] is not None:
            _expect_digest(card[key], "target.target.card." + key)
    if not isinstance(card["availability"], dict):
        raise CapsuleError("target card availability must be an object")
    if not isinstance(target["expected_post_identity"], dict):
        raise CapsuleError("target expected_post_identity must be an object")
    allowed = target["allowed_identity_changes"]
    if (
        not isinstance(allowed, list)
        or any(not isinstance(item, str) or not item for item in allowed)
        or len(set(allowed)) != len(allowed)
    ):
        raise CapsuleError(
            "target allowed_identity_changes is not a unique string list"
        )
    captures = target_section["capture_bindings"]
    if not isinstance(captures, list) or not captures:
        raise CapsuleError("target capture_bindings must be a non-empty list")
    roles = []
    for index, item in enumerate(captures):
        _validate_digest_list_entry(item, f"target.capture_bindings[{index}]")
        roles.append(item["role"])
    if len(roles) != len(set(roles)):
        raise CapsuleError("target capture_bindings contains duplicate roles")
    return campaign_id, target


def _validate_toolchain_section(
    value: Mapping[str, Any], target: Mapping[str, Any], captures: object
) -> None:
    _expect_keys(
        value,
        "toolchain",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "target_helper",
            "toolchain",
            "capture_bindings",
        ),
    )
    if value["target_helper"] != target["helper"]:
        raise CapsuleError("toolchain helper differs from target helper")
    if value["capture_bindings"] != captures:
        raise CapsuleError("toolchain capture bindings differ from target section")
    items = value["toolchain"]
    if not isinstance(items, list) or not items:
        raise CapsuleError("toolchain must be a non-empty list")
    roles = []
    for index, item in enumerate(items):
        path = f"toolchain.toolchain[{index}]"
        component = _expect_keys(
            item,
            path,
            ("role", "name", "version", "sha256", "size_bytes", "abi", "build_id"),
        )
        role = _expect_string(component["role"], path + ".role")
        if role is None:
            raise CapsuleError("toolchain role unexpectedly resolved to null")
        roles.append(role)
        _expect_string(component["name"], path + ".name")
        _expect_string(component["version"], path + ".version")
        _expect_digest(component["sha256"], path + ".sha256")
        _expect_int(component["size_bytes"], path + ".size_bytes", 1, U64_MAX)
        _expect_string(component["abi"], path + ".abi", nullable=True)
        _expect_string(component["build_id"], path + ".build_id", nullable=True)
    if len(roles) != len(set(roles)):
        raise CapsuleError("toolchain roles are duplicated")
    missing = sorted(crypto.REQUIRED_TOOLCHAIN_ROLES - set(roles))
    if missing:
        raise CapsuleError(f"toolchain lacks required roles: {missing}")


def _validate_waveform_section(value: Mapping[str, Any], campaign_id: str) -> None:
    _expect_keys(
        value,
        "waveform",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "campaign_id",
            "waveform_binding",
        ),
    )
    if value["campaign_id"] != campaign_id:
        raise CapsuleError("waveform campaign differs from target campaign")
    binding = _expect_keys(
        value["waveform_binding"], "waveform.binding", ("glitch", "programming")
    )
    glitch = _expect_keys(
        binding["glitch"],
        "waveform.binding.glitch",
        (
            "adapter_type",
            "adapter_serial",
            "hardware_revision",
            "firmware_sha256",
            "board_vrm_profile_sha256",
            "waveform_profile_sha256",
            "exact_parameters",
            "telemetry_artifact_sha256",
            "campaign_id",
            "outcome",
            "held_capture_sha256",
        ),
    )
    for key in (
        "adapter_type",
        "adapter_serial",
        "hardware_revision",
        "campaign_id",
        "outcome",
    ):
        _expect_string(glitch[key], "waveform.binding.glitch." + key)
    for key in (
        "firmware_sha256",
        "board_vrm_profile_sha256",
        "waveform_profile_sha256",
        "telemetry_artifact_sha256",
        "held_capture_sha256",
    ):
        _expect_digest(glitch[key], "waveform.binding.glitch." + key)
    if glitch["campaign_id"] != campaign_id:
        raise CapsuleError("glitch campaign differs from target campaign")
    if not isinstance(glitch["exact_parameters"], dict):
        raise CapsuleError("glitch exact_parameters must be an object")
    programming = _expect_keys(
        binding["programming"],
        "waveform.binding.programming",
        (
            "profile_sha256",
            "controller_firmware_sha256",
            "electrical_qualification_artifact_sha256",
            "hardware_interlock_profile_sha256",
        ),
    )
    for key, digest in programming.items():
        _expect_digest(digest, "waveform.binding.programming." + key)


def _validate_authorization_section(value: Mapping[str, Any]) -> None:
    policy = _expect_keys(
        value["authorization_policy"],
        "authorization_policy.policy",
        (
            "trust_domain",
            "policy_id",
            "policy_sha256",
            "minimum_trust_epoch",
            "required_roles",
            "approvals_required",
            "require_distinct_principals",
            "require_distinct_keys",
            "owner_ack_required",
        ),
    )
    _expect_string(policy["trust_domain"], "authorization_policy.policy.trust_domain")
    _expect_string(policy["policy_id"], "authorization_policy.policy.policy_id")
    _expect_digest(policy["policy_sha256"], "authorization_policy.policy.policy_sha256")
    minimum_epoch = _expect_int(
        policy["minimum_trust_epoch"], "authorization_policy.policy.minimum_trust_epoch"
    )
    if policy["required_roles"] != list(crypto.REQUIRED_APPROVAL_ROLES):
        raise CapsuleError("authorization policy roles differ from native-plan-v1")
    if policy["approvals_required"] != 2:
        raise CapsuleError("authorization policy must require exactly two approvals")
    for key in (
        "require_distinct_principals",
        "require_distinct_keys",
        "owner_ack_required",
    ):
        if policy[key] is not True:
            raise CapsuleError(f"authorization policy {key} must be true")
    for key in (
        "trust_root_sha256",
        "independently_pinned_trust_root_sha256",
        "trust_keyset_sha256",
    ):
        _expect_digest(value[key], "authorization_policy." + key)
    if value["trust_root_sha256"] != value["independently_pinned_trust_root_sha256"]:
        raise CapsuleError(
            "embedded trust-root digest differs from the compilation-time pin"
        )
    keyset_epoch = _expect_int(
        value["trust_keyset_epoch"], "authorization_policy.trust_keyset_epoch"
    )
    if keyset_epoch < minimum_epoch:
        raise CapsuleError("trust keyset epoch is below plan policy minimum")
    minimum_seen = value["minimum_seen_epoch"]
    if minimum_seen is not None:
        minimum_seen = _expect_int(
            minimum_seen, "authorization_policy.minimum_seen_epoch"
        )
        if keyset_epoch < minimum_seen:
            raise CapsuleError("trust keyset epoch is below minimum previously seen")
    approvals = value["approval_bindings"]
    if not isinstance(approvals, list) or len(approvals) != 2:
        raise CapsuleError(
            "authorization section requires exactly two approval bindings"
        )
    roles = []
    principals = []
    keys = []
    for index, item in enumerate(approvals):
        path = f"authorization_policy.approval_bindings[{index}]"
        binding = _expect_keys(
            item,
            path,
            (
                "detached_document_sha256",
                "detached_document_size_bytes",
                "key_id",
                "principal_id",
                "role",
                "statement_sha256",
            ),
        )
        role = _expect_string(binding["role"], path + ".role")
        principal = _expect_string(binding["principal_id"], path + ".principal_id")
        key_id = _expect_string(binding["key_id"], path + ".key_id")
        if role is None or principal is None or key_id is None:
            raise CapsuleError("approval identity unexpectedly resolved to null")
        roles.append(role)
        principals.append(principal)
        keys.append(key_id)
        _expect_digest(
            binding["detached_document_sha256"], path + ".detached_document_sha256"
        )
        _expect_digest(binding["statement_sha256"], path + ".statement_sha256")
        _expect_int(
            binding["detached_document_size_bytes"],
            path + ".detached_document_size_bytes",
            1,
            CAPSULE_MAX_BYTES,
        )
    if roles != sorted(crypto.REQUIRED_APPROVAL_ROLES):
        raise CapsuleError("approval binding roles are absent or noncanonical")
    if len(set(principals)) != 2 or len(set(keys)) != 2:
        raise CapsuleError("approval principals and keys must be distinct")


def _cross_validate(
    header: Mapping[str, Any], sections: Sequence[CapsuleSection]
) -> dict[str, Any]:
    by_name = {section.name: section for section in sections}
    main_pre = _unpack_words(by_name["main_pre"].payload, 512, "MAIN pre-image")
    main_post = _unpack_words(by_name["main_post"].payload, 512, "MAIN post-image")
    rir_pre = _unpack_words(by_name["rir_pre"].payload, 8, "RIR pre-image")
    rir_post = _unpack_words(by_name["rir_post"].payload, 8, "RIR post-image")
    if any((after & before) != before for before, after in zip(main_pre, main_post)):
        raise CapsuleError("MAIN post-image clears OTP bits")
    if rir_pre != rir_post:
        raise CapsuleError("RIR must remain unchanged for FF-only native-plan-v1")

    target = _expect_schema(by_name["target"].payload, TARGET_SCHEMA, "target")
    conditions = _expect_schema(
        by_name["conditions"].payload, CONDITIONS_SCHEMA, "conditions"
    )
    rchk = _expect_schema(by_name["rchk"].payload, RCHK_SCHEMA, "rchk")
    operations_payload = _expect_schema(
        by_name["typed_operations"].payload, OPERATIONS_SCHEMA, "typed_operations"
    )
    expected = _expect_schema(
        by_name["expected_post"].payload, EXPECTED_POST_SCHEMA, "expected_post"
    )
    toolchain = _expect_schema(
        by_name["toolchain"].payload, TOOLCHAIN_SCHEMA, "toolchain"
    )
    waveform = _expect_schema(by_name["waveform"].payload, WAVEFORM_SCHEMA, "waveform")
    authorization = _expect_schema(
        by_name["authorization_policy"].payload,
        AUTHORIZATION_SCHEMA,
        "authorization_policy",
    )
    commit_groups = _expect_schema(
        by_name["commit_groups"].payload,
        COMMIT_GROUPS_SCHEMA,
        "commit_groups",
    )
    json_sections = (
        target,
        conditions,
        rchk,
        operations_payload,
        expected,
        toolchain,
        waveform,
        authorization,
        commit_groups,
    )
    source_digest = _expect_digest(
        target.get("source_plan_sha256"), "source_plan_sha256"
    )
    source_size = _expect_int(
        target.get("source_plan_size_bytes"),
        "source_plan_size_bytes",
        1,
        CAPSULE_MAX_BYTES,
    )
    for index, value in enumerate(json_sections):
        if value.get("source_plan_sha256") != source_digest:
            raise CapsuleError(f"JSON section {index} source-plan digest differs")
        if value.get("source_plan_size_bytes") != source_size:
            raise CapsuleError(f"JSON section {index} source-plan size differs")

    _expect_keys(
        target,
        "target",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "canonicalization",
            "created_utc",
            "validity",
            "campaign",
            "campaign_id_derivation",
            "intent",
            "target",
            "capture_bindings",
        ),
    )
    campaign_id, exact_target = _validate_target_section(target, main_pre, rir_pre)
    campaign = target["campaign"]
    if campaign_id_bytes(campaign_id).hex() != header["campaign_id_hex"]:
        raise CapsuleError("header campaign ID differs from signed string derivation")
    if campaign.get("epoch_index") != header["epoch_index"]:
        raise CapsuleError("header epoch differs from target campaign")
    if (
        _timestamp_seconds(target["created_utc"], "target.created_utc")
        != header["created_seconds"]
    ):
        raise CapsuleError("header creation time differs from target section")
    validity = target["validity"]
    if not isinstance(validity, dict):
        raise CapsuleError("target validity must be an object")
    if (
        _timestamp_seconds(validity["not_before_utc"], "target.not_before")
        != header["not_before_seconds"]
    ):
        raise CapsuleError("header not-before differs from target section")
    if (
        _timestamp_seconds(validity["expires_utc"], "target.expires")
        != header["expires_seconds"]
    ):
        raise CapsuleError("header expiry differs from target section")
    operations = _validate_operations(operations_payload, main_pre, main_post)
    _expect_keys(
        conditions,
        "conditions",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "operation_preconditions",
            "masked_post_conditions",
        ),
    )
    expected_preconditions = [
        {
            "operation_id": operation["operation_id"],
            "operation_index": operation["index"],
            "plane": operation["plane"],
            "precondition": operation["precondition"],
        }
        for operation in operations
    ]
    if conditions["operation_preconditions"] != expected_preconditions:
        raise CapsuleError(
            "condition section differs from typed operation preconditions"
        )

    _expect_keys(
        expected,
        "expected_post",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "expected_post_state",
            "proofs",
        ),
    )
    post_state = expected["expected_post_state"]
    if not isinstance(post_state, dict):
        raise CapsuleError("expected_post_state must be an object")
    main_post_hash = crypto.packed_u32le_sha256(main_post)
    rir_post_hash = crypto.packed_u32le_sha256(rir_post)
    for key in ("immediate_main_sha256", "cold_main_sha256"):
        if post_state.get(key) != main_post_hash:
            raise CapsuleError("expected post MAIN digest mismatch")
    for key in ("immediate_rir_sha256", "cold_rir_sha256"):
        if post_state.get(key) != rir_post_hash:
            raise CapsuleError("expected post RIR digest mismatch")
    if post_state.get("post_idv2") != crypto.state_id_v2(main_post):
        raise CapsuleError("expected post IDV2 mismatch")
    if conditions["masked_post_conditions"] != post_state.get(
        "masked_register_conditions"
    ):
        raise CapsuleError("masked conditions differ from expected post-state")
    masked_conditions = conditions["masked_post_conditions"]
    if not isinstance(masked_conditions, list):
        raise CapsuleError("masked post conditions must be a list")
    for index, condition in enumerate(masked_conditions):
        item = _expect_keys(
            condition,
            f"conditions.masked_post_conditions[{index}]",
            ("address", "expected", "mask"),
        )
        address = _expect_word(item["address"], "masked condition address")
        expected_word = _expect_word(item["expected"], "masked condition expected")
        mask = _expect_word(item["mask"], "masked condition mask")
        if address & 3 or mask == 0 or expected_word & ~mask:
            raise CapsuleError("masked post condition is unaligned or invalid")

    _expect_keys(
        rchk,
        "rchk",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "storage_plane",
            "applicability",
            "checks",
            "coordinate_authority",
        ),
    )
    if (
        rchk["storage_plane"] != "blank-row-ff-append"
        or rchk["applicability"] != "not-applicable-to-blank-row-ff-append"
        or rchk["checks"] != []
        or rchk["coordinate_authority"] != "none"
    ):
        raise CapsuleError(
            "FF-only native-plan-v1 must not invent RCHK column coordinates"
        )

    _expect_keys(
        authorization,
        "authorization_policy",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "authorization_policy",
            "approval_bindings",
            "trust_root_sha256",
            "independently_pinned_trust_root_sha256",
            "trust_keyset_sha256",
            "trust_keyset_epoch",
            "minimum_seen_epoch",
            "verdicts_at_compilation",
            "semantic_scope",
            "execution_authorized",
        ),
    )
    if authorization["execution_authorized"] is not False:
        raise CapsuleError("capsule must not assert execution authorization")
    verdicts = authorization["verdicts_at_compilation"]
    expected_verdicts = {
        "authorization": "PASS",
        "cryptographic_validity": "PASS",
        "independent_approval": "PASS",
        "semantic_correctness": "PASS",
        "execution_eligibility": "FAIL",
    }
    if verdicts != expected_verdicts:
        raise CapsuleError("capsule authorization verdict separation was altered")
    if authorization["semantic_scope"] != SEMANTIC_SCOPE:
        raise CapsuleError("capsule semantic scope was broadened or omitted")
    approval_bindings = authorization["approval_bindings"]
    if not isinstance(approval_bindings, list) or [
        item.get("role") for item in approval_bindings if isinstance(item, dict)
    ] != sorted(crypto.REQUIRED_APPROVAL_ROLES):
        raise CapsuleError("capsule must bind exactly author and independent-reviewer")
    _validate_authorization_section(authorization)

    _expect_keys(
        commit_groups,
        "commit_groups",
        (
            "schema",
            "source_plan_sha256",
            "source_plan_size_bytes",
            "derivation",
            "groups",
            "execution_authorized",
        ),
    )
    if commit_groups["execution_authorized"] is not False:
        raise CapsuleError("commit groups must remain execution-authorized=false")
    if commit_groups["derivation"] != "fixed-one-operation-per-group-v1":
        raise CapsuleError("unknown commit-group derivation")
    groups = commit_groups["groups"]
    if not isinstance(groups, list) or len(groups) != len(operations):
        raise CapsuleError("commit groups must cover every operation exactly once")
    prior_prefix = crypto.packed_u32le_sha256(main_pre)
    for index, (group, operation) in enumerate(zip(groups, operations)):
        _expect_keys(
            group,
            f"commit_groups.groups[{index}]",
            (
                "group_id",
                "operation_indexes",
                "requires_completed_group_ids",
                "source_operation_id",
                "required_pre_main_sha256",
                "expected_post_main_sha256",
                "permitted_pause_after",
                "requires_fresh_revalidation",
            ),
        )
        if group["group_id"] != index or group["operation_indexes"] != [index]:
            raise CapsuleError("commit group IDs/operation coverage are not canonical")
        expected_dependency = [] if index == 0 else [index - 1]
        if group["requires_completed_group_ids"] != expected_dependency:
            raise CapsuleError("commit group dependency chain is incomplete")
        if group["source_operation_id"] != operation["operation_id"]:
            raise CapsuleError("commit group source operation differs")
        if group["required_pre_main_sha256"] != prior_prefix:
            raise CapsuleError("commit group pre-image digest differs")
        if group["expected_post_main_sha256"] != operation["prefix_sha256"]:
            raise CapsuleError("commit group post-image digest differs")
        if group["permitted_pause_after"] is not True:
            raise CapsuleError("commit group must permit a safe revalidation pause")
        if group["requires_fresh_revalidation"] is not True:
            raise CapsuleError("commit group must require fresh revalidation")
        prior_prefix = operation["prefix_sha256"]

    _validate_toolchain_section(toolchain, exact_target, target["capture_bindings"])
    _validate_waveform_section(waveform, campaign_id)

    return {
        "source_plan_sha256": source_digest,
        "source_plan_size_bytes": source_size,
        "pre_main_sha256": crypto.packed_u32le_sha256(main_pre),
        "post_main_sha256": main_post_hash,
        "pre_main_idv2": crypto.state_id_v2(main_pre),
        "post_main_idv2": crypto.state_id_v2(main_post),
        "pre_rir_sha256": crypto.packed_u32le_sha256(rir_pre),
        "post_rir_sha256": rir_post_hash,
        "operation_count": len(operations),
        "commit_group_count": len(groups),
        "rchk_applicability": rchk["applicability"],
        "semantic_scope": SEMANTIC_SCOPE,
        "execution_authorized": False,
    }


def inspect_capsule(
    data: bytes, *, trustworthy_time_seconds: int | None = None
) -> dict[str, Any]:
    """Strictly validate hashes, bounds, payloads, replay, and cross-links."""
    if trustworthy_time_seconds is None:
        trustworthy_time_seconds = int(
            datetime.datetime.now(datetime.timezone.utc).timestamp()  # noqa: UP017 -- Python 3.9
        )
    header, sections = _parse_directory(data, trustworthy_time_seconds)
    semantic = _cross_validate(header, sections)
    return {
        "schema": INSPECTION_SCHEMA,
        "compiler_version": COMPILER_VERSION,
        "header": header,
        "sections": [
            {
                "type": section.type_id,
                "name": section.name,
                "flags": section.flags,
                "offset": section.offset,
                "length": section.length,
                "sha256": section.sha256.hex(),
            }
            for section in sections
        ],
        "semantic": semantic,
        "verdicts": {
            "binary_structure": "PASS",
            "section_hashes": "PASS",
            "capsule_hash": "PASS",
            "cross_section_consistency": "PASS",
            "execution_eligibility": "FAIL",
        },
        "hardware_access_performed": False,
        "ioctl_performed": False,
        "execution_authorized": False,
    }


def create_sealed_memfd(data: bytes, *, name: str = "170hx-xray-capsule") -> int:
    """Return a fully sealed Linux memfd containing *data*.

    The caller owns the returned descriptor and must close it.  This helper is
    deliberately limited to anonymous-memory preparation: it performs no
    ioctl and never opens a device.  Unsupported platforms fail closed.
    """
    if not isinstance(data, bytes) or not data:
        raise CapsuleError("sealed memfd data must be non-empty bytes")
    if len(data) > CAPSULE_MAX_BYTES:
        raise CapsuleError("sealed memfd data exceeds the capsule size ceiling")
    required_symbols = (
        "F_ADD_SEALS",
        "F_GET_SEALS",
        "F_SEAL_WRITE",
        "F_SEAL_GROW",
        "F_SEAL_SHRINK",
        "F_SEAL_SEAL",
    )
    memfd_member = _platform_member(os, "memfd_create")
    if not callable(memfd_member) or any(
        _platform_member(fcntl, item) is None for item in required_symbols
    ):
        raise CapsuleError("fully sealed memfd is unavailable on this platform")
    allow_sealing = _platform_int_constant(os, "MFD_ALLOW_SEALING")
    cloexec = _platform_int_constant(os, "MFD_CLOEXEC")
    add_seals = _platform_int_constant(fcntl, "F_ADD_SEALS")
    get_seals = _platform_int_constant(fcntl, "F_GET_SEALS")
    required = (
        _platform_int_constant(fcntl, "F_SEAL_WRITE")
        | _platform_int_constant(fcntl, "F_SEAL_GROW")
        | _platform_int_constant(fcntl, "F_SEAL_SHRINK")
        | _platform_int_constant(fcntl, "F_SEAL_SEAL")
    )
    fd = -1
    try:
        fd = _invoke_memfd_create(memfd_member, name, allow_sealing | cloexec)
        view = memoryview(data)
        written = 0
        while written < len(view):
            count = os.write(fd, view[written:])
            if count <= 0:
                raise CapsuleError("short write while preparing sealed memfd")
            written += count
        os.fsync(fd)
        fcntl.fcntl(fd, add_seals, required)
        actual = int(fcntl.fcntl(fd, get_seals))
        if actual & required != required:
            raise CapsuleError("kernel did not apply all required memfd seals")
        os.lseek(fd, 0, os.SEEK_SET)
        return fd
    except (OSError, ValueError) as exc:
        if fd >= 0:
            os.close(fd)
        if isinstance(exc, OSError) and exc.errno == errno.ENOSYS:
            raise CapsuleError("memfd sealing is unsupported by this kernel") from exc
        raise CapsuleError(f"failed to create fully sealed memfd: {exc}") from exc
    except BaseException:
        if fd >= 0:
            os.close(fd)
        raise


if HEADER_STRUCT.size != HEADER_SIZE or SECTION_STRUCT.size != SECTION_SIZE:
    raise RuntimeError("Python capsule structs drifted from the kernel contract")
if CAPSULE_SHA256_OFFSET != struct.calcsize("<8sIIQIIQQQ16sII"):
    raise RuntimeError("capsule SHA-256 offset assertion failed")
if POLICY_SHA256_OFFSET != CAPSULE_SHA256_OFFSET + 32:
    raise RuntimeError("policy SHA-256 offset assertion failed")
