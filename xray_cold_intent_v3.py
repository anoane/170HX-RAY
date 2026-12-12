#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline cold-intent approval and held-capture consistency checks.

This module cannot access hardware. Its held attestation is caller-supplied
data, not a trusted kernel observation. No successful result authorizes a
glitch, volatile write, OTP operation, VBIOS flash, or controller command.
"""

from __future__ import annotations

import base64
import binascii
import copy
import datetime
import hashlib
import re
import struct
from collections.abc import Mapping, Sequence
from typing import Any, NoReturn

import xray_crypto as crypto
import xray_native_plan_v2 as native
import xray_storage_planes as storage

INTENT_SCHEMA = "170hx-xray-cold-intent-v3"
STATEMENT_SCHEMA = "170hx-xray-cold-intent-approval-statement-v3"
APPROVAL_SCHEMA = "170hx-xray-detached-cold-intent-approval-v3"
HELD_SCHEMA = "170hx-xray-held-attestation-v1"
APPROVAL_DOMAIN = b"170HX-XRAY\0COLD-INTENT-APPROVAL\0V3\0"
PARAMETER_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
ALLOWED_ADAPTERS = frozenset(("pico2", "pico", "esp32", "pmbus"))
ALLOWED_UNITS = frozenset(("ns", "us", "mv", "count", "raw"))
_HELD_PLACEHOLDER = hashlib.sha256(b"170HX-XRAY\0V3-UNOBSERVED-HELD\0").hexdigest()
_TRACE_PLACEHOLDER = hashlib.sha256(b"170HX-XRAY\0V3-UNOBSERVED-TRACE\0").hexdigest()
_EARLIEST_CIB1_UTC = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)


class ColdIntentError(crypto.NativePlanError):
    """The offline v3 contract, approval, or held evidence is invalid."""


def _fail(message: str) -> NoReturn:
    raise ColdIntentError(message)


def _object(value: Any, path: str, keys: tuple[str, ...]) -> Mapping[str, Any]:
    try:
        return crypto._object(value, path, keys)
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc


def _string(value: Any, path: str) -> str:
    try:
        return crypto._string(value, path)
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc


def _integer(value: Any, path: str, low: int, high: int) -> int:
    try:
        return crypto._integer(value, path, low, high)
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc


def _digest(value: Any, path: str) -> str:
    try:
        return crypto._digest(value, path)
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc


def _time(value: Any, path: str) -> datetime.datetime:
    try:
        return crypto._timestamp(value, path)
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc


def _canonical(data: bytes, schema: str) -> dict[str, Any]:
    if not isinstance(data, bytes):
        _fail("canonical artifact must be immutable bytes")
    try:
        value = crypto.load_canonical_json(data, schema)
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc
    if not isinstance(value, dict):
        _fail("canonical artifact root must be an object")
    return value


def _parameter_bounds(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not value or len(value) > 16:
        _fail("glitch parameter bounds need 1..16 entries")
    names: list[str] = []
    for index, item in enumerate(value):
        path = f"$.glitch_constraints.parameter_bounds[{index}]"
        _object(item, path, ("name", "unit", "minimum", "maximum", "step"))
        name = _string(item["name"], path + ".name")
        if PARAMETER_RE.fullmatch(name) is None:
            _fail(f"{path}.name is not canonical")
        if not isinstance(item["unit"], str) or item["unit"] not in ALLOWED_UNITS:
            _fail(f"{path}.unit is unsupported")
        minimum = _integer(item["minimum"], path + ".minimum", 0, 0x7FFFFFFF)
        maximum = _integer(item["maximum"], path + ".maximum", 0, 0x7FFFFFFF)
        step = _integer(item["step"], path + ".step", 1, 0x7FFFFFFF)
        if maximum < minimum or (maximum - minimum) % step:
            _fail(f"{path} has a reversed or unaligned range")
        names.append(name)
    if names != sorted(set(names)):
        _fail("glitch parameter bounds must have unique sorted names")
    return value


def _validate_intent_extensions(intent: Mapping[str, Any]) -> None:
    campaign = _object(
        intent["campaign"],
        "$.campaign",
        ("campaign_id", "route_id", "epoch_index", "prior_cold_receipt_sha256"),
    )
    target = _object(
        intent["target"],
        "$.target",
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
    state = _object(
        target["state"],
        "$.target.state",
        ("main_idv2", "main_sha256", "rir_sha256", "capture_sha256", "captured_utc"),
    )
    card = _object(
        target["card"],
        "$.target.card",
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
    try:
        crypto._validate_pci(target["pci"])
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc
    cold = _object(
        intent["cold_capture_binding"],
        "$.cold_capture_binding",
        ("role", "media_type", "sha256", "size_bytes"),
    )
    if cold["role"] != "post-restore-cold-baseline":
        _fail("intent must bind the post-restore cold baseline, not a held capture")
    _string(cold["media_type"], "$.cold_capture_binding.media_type")
    _integer(cold["size_bytes"], "$.cold_capture_binding.size_bytes", 1, 1 << 30)
    if (
        _digest(cold["sha256"], "$.cold_capture_binding.sha256")
        != state["capture_sha256"]
    ):
        _fail("cold capture binding differs from the signed target")
    context = _object(
        intent["cold_context"],
        "$.cold_context",
        ("boot_id", "power_cycle_id"),
    )
    for key in context:
        _string(context[key], "$.cold_context." + key)
    for key in (
        "gpu_uuid",
        "serial",
        "board_id",
        "board_revision",
        "vbios_version",
    ):
        _string(card[key], "$.target.card." + key)
    for key in ("vbios_sha256", "spi_rom_sha256"):
        _digest(card[key], "$.target.card." + key)
    glitch = _object(
        intent["glitch_constraints"],
        "$.glitch_constraints",
        (
            "campaign_id",
            "adapter_type",
            "adapter_serial",
            "hardware_revision",
            "firmware_sha256",
            "board_vrm_profile_sha256",
            "waveform_profile_sha256",
            "parameter_bounds",
        ),
    )
    if glitch["campaign_id"] != campaign["campaign_id"]:
        _fail("glitch constraint campaign differs from signed plan campaign")
    if (
        not isinstance(glitch["adapter_type"], str)
        or glitch["adapter_type"] not in ALLOWED_ADAPTERS
    ):
        _fail("glitch adapter type is unsupported")
    for key in ("adapter_serial", "hardware_revision"):
        _string(glitch[key], "$.glitch_constraints." + key)
    for key in (
        "firmware_sha256",
        "board_vrm_profile_sha256",
        "waveform_profile_sha256",
    ):
        _digest(glitch[key], "$.glitch_constraints." + key)
    _parameter_bounds(glitch["parameter_bounds"])
    programming = _object(
        intent["programming_binding"],
        "$.programming_binding",
        (
            "profile_sha256",
            "controller_firmware_sha256",
            "electrical_qualification_artifact_sha256",
            "hardware_interlock_profile_sha256",
        ),
    )
    for key in programming:
        _digest(programming[key], "$.programming_binding." + key)
    runtime = _object(
        intent["runtime_requirements"],
        "$.runtime_requirements",
        (
            "expected_held_pci",
            "max_held_capture_age_seconds",
            "required_dsov",
            "required_crc_status",
            "controller_idle",
            "link_present",
            "d0",
            "source_low",
            "double_pass",
            "same_boot",
            "same_power_cycle",
        ),
    )
    try:
        crypto._validate_pci(runtime["expected_held_pci"])
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc
    cold_pci = target["pci"]
    held_pci = runtime["expected_held_pci"]
    if cold_pci["vendor"] != "0x10de" or held_pci["vendor"] != "0x10de":
        _fail("cold and held PCI vendor must be NVIDIA")
    if cold_pci["device"] != "0x20c2":
        _fail("this cold-intent profile requires CMP 170HX device 0x20c2")
    if held_pci["device"] != "0x2080":
        _fail("this held-state profile requires device 0x2080")
    for key in (
        "domain_bdf",
        "revision",
        "subsystem_vendor",
        "subsystem_device",
        "pci_class",
    ):
        if held_pci[key] != cold_pci[key]:
            _fail(f"held PCI {key} differs from cold target")
    _integer(
        runtime["max_held_capture_age_seconds"],
        "$.runtime_requirements.max_held_capture_age_seconds",
        1,
        300,
    )
    if runtime["required_dsov"] != 0 or type(runtime["required_dsov"]) is not int:
        _fail("held-state DSOV requirement must be integer zero")
    if (
        runtime["required_crc_status"] != 0x55
        or type(runtime["required_crc_status"]) is not int
    ):
        _fail("held-state CRC requirement must be integer 0x55")
    for key in (
        "controller_idle",
        "link_present",
        "d0",
        "source_low",
        "double_pass",
        "same_boot",
        "same_power_cycle",
    ):
        if runtime[key] is not True:
            _fail("held-state requirement %s cannot be weakened" % key)


def _semantic_projection(intent: Mapping[str, Any]) -> dict[str, Any]:
    """Exercise v2 typed replay with private, never-signed placeholder fields."""
    projection = copy.deepcopy(dict(intent))
    projection["schema"] = native.NATIVE_PLAN_V2_SCHEMA
    for key in (
        "cold_capture_binding",
        "cold_context",
        "glitch_constraints",
        "programming_binding",
        "runtime_requirements",
    ):
        del projection[key]
    cold = intent["cold_capture_binding"]
    glitch = intent["glitch_constraints"]
    projection["capture_bindings"] = [copy.deepcopy(cold)]
    projection["waveform_binding"] = {
        "glitch": {
            "adapter_type": glitch["adapter_type"],
            "adapter_serial": glitch["adapter_serial"],
            "hardware_revision": glitch["hardware_revision"],
            "firmware_sha256": glitch["firmware_sha256"],
            "board_vrm_profile_sha256": glitch["board_vrm_profile_sha256"],
            "waveform_profile_sha256": glitch["waveform_profile_sha256"],
            "exact_parameters": {
                item["name"]: item["minimum"] for item in glitch["parameter_bounds"]
            },
            "telemetry_artifact_sha256": _TRACE_PLACEHOLDER,
            "campaign_id": glitch["campaign_id"],
            "outcome": "unobserved-private-semantic-projection",
            "held_capture_sha256": _HELD_PLACEHOLDER,
        },
        "programming": copy.deepcopy(intent["programming_binding"]),
    }
    return projection


def validate_cold_intent(intent: Mapping[str, Any]) -> dict[str, Any]:
    """Validate complete cold images and typed replay without future shot data."""
    _object(
        intent,
        "$",
        (
            "schema",
            "canonicalization",
            "created_utc",
            "validity",
            "campaign",
            "intent",
            "target",
            "toolchain",
            "cold_capture_binding",
            "cold_context",
            "glitch_constraints",
            "programming_binding",
            "runtime_requirements",
            "planes",
            "transaction",
            "proofs",
            "expected_post_state",
            "authorization_policy",
            "execution_authorized",
        ),
    )
    if intent["schema"] != INTENT_SCHEMA:
        _fail("cold intent schema mismatch")
    if intent["canonicalization"] != crypto.CANONICALIZATION:
        _fail("cold intent canonicalization mismatch")
    _validate_intent_extensions(intent)
    validity = _object(
        intent["validity"],
        "$.validity",
        ("not_before_utc", "expires_utc", "max_live_capture_age_seconds"),
    )
    # CIB1 carries unsigned UTC instants. Its validity bounds additionally
    # occupy whole-second fields. Apply both wire limits to the normalized UTC
    # instant so signed JSON admission agrees with its binary projection.
    for path, value, whole_seconds in (
        ("$.created_utc", intent["created_utc"], False),
        ("$.validity.not_before_utc", validity["not_before_utc"], True),
        ("$.validity.expires_utc", validity["expires_utc"], True),
        (
            "$.target.state.captured_utc",
            intent["target"]["state"]["captured_utc"],
            False,
        ),
    ):
        instant = _time(value, path)
        if instant < _EARLIEST_CIB1_UTC:
            _fail("%s predates the CIB1 UTC epoch" % path)
        if whole_seconds and instant.microsecond:
            _fail("%s has subsecond UTC precision not represented by CIB1" % path)
    try:
        typed = native.validate_plan(_semantic_projection(intent))
    except (crypto.NativePlanError, storage.StoragePlaneError) as exc:
        raise ColdIntentError("typed cold intent replay failed: %s" % exc) from exc
    # These four hashes are embedded in the fixed CIB1 core.  The binary
    # encoder and C reader reject a zero digest, so signed v3 JSON must not
    # claim a plan is valid when that core cannot represent it.
    for digest_path in (
        ("cold_capture_binding", "sha256"),
        ("authorization_policy", "policy_sha256"),
        ("glitch_constraints", "waveform_profile_sha256"),
        ("programming_binding", "profile_sha256"),
    ):
        digest_value = intent[digest_path[0]][digest_path[1]]
        if _digest(digest_value, "$." + ".".join(digest_path)) == "0" * 64:
            _fail("$.%s cannot be the zero CIB1 digest" % ".".join(digest_path))
    if (
        typed["transaction_kind"] not in native.OTP_MAIN_KINDS
        or typed["maximum_evidence_stage"] != "plannable"
    ):
        _fail("second-window cold intent accepts only plannable typed MAIN OTP planes")
    return {
        "schema": INTENT_SCHEMA,
        "transaction_kind": typed["transaction_kind"],
        "pre_idv2": typed["pre_idv2"],
        "post_idv2": typed["post_idv2"],
        "typed_replay_verified": True,
        "required_future_observations_separated": True,
        "execution_eligible": False,
        "physically_validated": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def load_cold_intent(data: bytes) -> dict[str, Any]:
    intent = _canonical(data, INTENT_SCHEMA)
    validate_cold_intent(intent)
    return intent


def validate_approval_statement(statement: Mapping[str, Any]) -> None:
    _object(
        statement,
        "$approval",
        (
            "schema",
            "signature_algorithm",
            "trust_domain",
            "policy_id",
            "policy_sha256",
            "minimum_trust_epoch",
            "intent_schema",
            "intent_sha256",
            "intent_size_bytes",
            "campaign_id",
            "epoch_index",
            "transaction_kind",
            "role",
            "decision",
            "principal_id",
            "key_id",
            "signed_at_utc",
            "approval_expires_utc",
            "review_evidence",
        ),
    )
    if statement["schema"] != STATEMENT_SCHEMA:
        _fail("cold-intent approval statement schema mismatch")
    if statement["signature_algorithm"] != "Ed25519":
        _fail("cold-intent approval requires Ed25519")
    if statement["intent_schema"] != INTENT_SCHEMA:
        _fail("approval cannot sign a v1/v2 plan or another schema")
    if statement["decision"] != "approve-reviewed-cold-intent-v3":
        _fail("approval decision differs from cold-intent-only scope")
    if statement["role"] not in crypto.REQUIRED_APPROVAL_ROLES:
        _fail("approval role must be author or independent-reviewer")
    for key in (
        "trust_domain",
        "policy_id",
        "campaign_id",
        "transaction_kind",
        "principal_id",
    ):
        _string(statement[key], "$approval." + key)
    for key in ("policy_sha256", "intent_sha256"):
        _digest(statement[key], "$approval." + key)
    _integer(
        statement["minimum_trust_epoch"], "$approval.minimum_trust_epoch", 0, 1 << 63
    )
    _integer(statement["intent_size_bytes"], "$approval.intent_size_bytes", 1, 1 << 24)
    _integer(statement["epoch_index"], "$approval.epoch_index", 0, 1 << 31)
    key_id = statement["key_id"]
    if not isinstance(key_id, str) or crypto.KEY_ID_RE.fullmatch(key_id) is None:
        _fail("approval key ID is not a canonical Ed25519 SPKI identity")
    signed = _time(statement["signed_at_utc"], "$approval.signed_at_utc")
    expires = _time(statement["approval_expires_utc"], "$approval.approval_expires_utc")
    if signed >= expires:
        _fail("approval expiry must follow its signature time")
    evidence = statement["review_evidence"]
    if not isinstance(evidence, list) or not evidence:
        _fail("approval requires independent review evidence")
    for index, item in enumerate(evidence):
        path = f"$approval.review_evidence[{index}]"
        _object(item, path, ("media_type", "sha256", "size_bytes"))
        _string(item["media_type"], path + ".media_type")
        _digest(item["sha256"], path + ".sha256")
        _integer(item["size_bytes"], path + ".size_bytes", 1, 1 << 40)


def approval_signing_preimage(statement: Mapping[str, Any]) -> bytes:
    """Use a v3-only domain; v1/v2 signatures cannot authenticate this."""
    validate_approval_statement(statement)
    canonical = crypto.canonical_json_bytes(statement)
    return APPROVAL_DOMAIN + struct.pack(">Q", len(canonical)) + canonical


def make_approval_statement(
    intent_bytes: bytes,
    role: str,
    principal_id: str,
    key_id: str,
    signed_at_utc: str,
    approval_expires_utc: str,
    review_evidence: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    intent = load_cold_intent(intent_bytes)
    policy = intent["authorization_policy"]
    statement = {
        "schema": STATEMENT_SCHEMA,
        "signature_algorithm": "Ed25519",
        "trust_domain": policy["trust_domain"],
        "policy_id": policy["policy_id"],
        "policy_sha256": policy["policy_sha256"],
        "minimum_trust_epoch": policy["minimum_trust_epoch"],
        "intent_schema": INTENT_SCHEMA,
        "intent_sha256": crypto.sha256_hex(intent_bytes),
        "intent_size_bytes": len(intent_bytes),
        "campaign_id": intent["campaign"]["campaign_id"],
        "epoch_index": intent["campaign"]["epoch_index"],
        "transaction_kind": intent["intent"]["transaction_kind"],
        "role": role,
        "decision": "approve-reviewed-cold-intent-v3",
        "principal_id": principal_id,
        "key_id": key_id,
        "signed_at_utc": signed_at_utc,
        "approval_expires_utc": approval_expires_utc,
        "review_evidence": copy.deepcopy(list(review_evidence)),
    }
    validate_approval_statement(statement)
    if _time(signed_at_utc, "approval signing") < _time(
        intent["created_utc"], "intent creation"
    ):
        _fail("approval predates cold intent")
    if _time(approval_expires_utc, "approval expiry") > _time(
        intent["validity"]["expires_utc"], "intent expiry"
    ):
        _fail("approval outlives cold intent")
    return statement


def assemble_detached_approval(
    statement: Mapping[str, Any], signature: bytes
) -> dict[str, Any]:
    validate_approval_statement(statement)
    if not isinstance(signature, bytes) or len(signature) != 64:
        _fail("detached Ed25519 signature must be exactly 64 bytes")
    return {
        "schema": APPROVAL_SCHEMA,
        "statement": copy.deepcopy(dict(statement)),
        "signature_algorithm": "Ed25519",
        "signature_base64": base64.b64encode(signature).decode("ascii"),
    }


def _load_detached(data: bytes) -> tuple[Mapping[str, Any], bytes]:
    envelope = _canonical(data, APPROVAL_SCHEMA)
    _object(
        envelope,
        "$detached",
        ("schema", "statement", "signature_algorithm", "signature_base64"),
    )
    if envelope["signature_algorithm"] != "Ed25519":
        _fail("detached approval algorithm mismatch")
    statement = envelope["statement"]
    validate_approval_statement(statement)
    try:
        signature = base64.b64decode(envelope["signature_base64"], validate=True)
    except (binascii.Error, TypeError, ValueError) as exc:
        raise ColdIntentError("detached signature is not canonical base64") from exc
    if (
        len(signature) != 64
        or base64.b64encode(signature).decode("ascii") != envelope["signature_base64"]
    ):
        _fail("detached signature must be canonical 64-byte base64")
    return statement, signature


def _now_utc(now: datetime.datetime | None) -> datetime.datetime:
    if now is None:
        return crypto.utc_now()
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        _fail("offline verification time must be timezone aware")
    return now.astimezone(datetime.timezone.utc)


def verify_approved_intent(
    intent_bytes: bytes,
    approval_documents: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    *,
    now: datetime.datetime | None = None,
    minimum_seen_epoch: int,
) -> dict[str, Any]:
    """Verify two pre-glitch approvals; execution remains unavailable."""
    moment = _now_utc(now)
    intent = load_cold_intent(intent_bytes)
    if (
        not isinstance(approval_documents, Sequence)
        or isinstance(approval_documents, (bytes, str))
        or len(approval_documents) != 2
        or any(not isinstance(item, bytes) for item in approval_documents)
    ):
        _fail("exactly two detached v3 approvals are required")
    if not isinstance(root_bytes, bytes) or not isinstance(keyset_bytes, bytes):
        _fail("trust root and keyset must be immutable bytes")
    _integer(minimum_seen_epoch, "minimum_seen_epoch", 0, 1 << 63)
    pin = _digest(trusted_root_sha256, "trusted_root_sha256")
    actual_root = crypto.sha256_hex(root_bytes)
    if actual_root != pin:
        _fail("trust root differs from independently supplied pin")
    root = _canonical(root_bytes, crypto.TRUST_ROOT_SCHEMA)
    keyset = _canonical(keyset_bytes, crypto.TRUST_KEYSET_SCHEMA)
    try:
        crypto.validate_trust_root(root)
        crypto.validate_trust_keyset(keyset)
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc
    if root["trust_domain"] != keyset["trust_domain"]:
        _fail("trust root and keyset domains differ")
    if root["trusted_keyset_sha256"] != crypto.sha256_hex(keyset_bytes):
        _fail("keyset is not bound to the independent trust root")
    if keyset["epoch"] < max(root["minimum_keyset_epoch"], minimum_seen_epoch):
        _fail("trust keyset epoch rollback")
    for label, item in (("trust root", root), ("trust keyset", keyset)):
        if not (
            _time(item["valid_from_utc"], label + " start")
            <= moment
            < _time(item["expires_utc"], label + " expiry")
        ):
            _fail(label + " is outside its validity interval")
    policy = intent["authorization_policy"]
    if policy["trust_domain"] != keyset["trust_domain"]:
        _fail("intent trust domain differs from pinned keyset")
    if keyset["epoch"] < policy["minimum_trust_epoch"]:
        _fail("keyset epoch is below signed intent minimum")
    trusted_policies = [
        item for item in keyset["policies"] if item["policy_id"] == policy["policy_id"]
    ]
    if (
        len(trusted_policies) != 1
        or trusted_policies[0]["policy_sha256"] != policy["policy_sha256"]
    ):
        _fail("cold-intent policy is not exactly trusted")
    if not (
        _time(intent["validity"]["not_before_utc"], "intent start")
        <= moment
        < _time(intent["validity"]["expires_utc"], "intent expiry")
    ):
        _fail("cold intent is not currently valid")
    trusted_keys = {item["key_id"]: item for item in keyset["keys"]}
    revocations = {item["key_id"]: item for item in keyset["revocations"]}
    verified: dict[str, dict[str, Any]] = {}
    for raw in approval_documents:
        statement, signature = _load_detached(raw)
        role = statement["role"]
        if role in verified:
            _fail("duplicate approval role")
        key = trusted_keys.get(statement["key_id"])
        if key is None:
            _fail("approval key is not trusted")
        if key["principal_id"] != statement["principal_id"]:
            _fail("approval principal differs from trusted key owner")
        if role not in key["roles"]:
            _fail("approval role is not allowed for its key")
        try:
            der = base64.b64decode(key["spki_der_base64"], validate=True)
            crypto.verify_ed25519_spki_der(
                der, approval_signing_preimage(statement), signature
            )
        except (binascii.Error, TypeError, ValueError, crypto.NativePlanError) as exc:
            raise ColdIntentError(
                "Ed25519 approval verification failed: %s" % exc
            ) from exc
        expected = {
            "trust_domain": policy["trust_domain"],
            "policy_id": policy["policy_id"],
            "policy_sha256": policy["policy_sha256"],
            "minimum_trust_epoch": policy["minimum_trust_epoch"],
            "intent_schema": INTENT_SCHEMA,
            "intent_sha256": crypto.sha256_hex(intent_bytes),
            "intent_size_bytes": len(intent_bytes),
            "campaign_id": intent["campaign"]["campaign_id"],
            "epoch_index": intent["campaign"]["epoch_index"],
            "transaction_kind": intent["intent"]["transaction_kind"],
        }
        for field, value in expected.items():
            if statement[field] != value:
                _fail("approval differs from exact signed intent at " + field)
        signed = _time(statement["signed_at_utc"], "approval signed")
        expiry = _time(statement["approval_expires_utc"], "approval expiry")
        key_start = _time(key["not_before_utc"], "key validity start")
        key_end = _time(key["expires_utc"], "key validity end")
        if not (
            key_start <= signed < key_end
            and key_start <= moment < key_end
            and _time(root["valid_from_utc"], "trust root start")
            <= signed
            < _time(root["expires_utc"], "trust root expiry")
            and _time(keyset["valid_from_utc"], "keyset start")
            <= signed
            < _time(keyset["expires_utc"], "keyset expiry")
            and _time(intent["created_utc"], "intent creation")
            <= signed
            <= moment
            < expiry
            and expiry <= _time(intent["validity"]["expires_utc"], "intent expiry")
        ):
            _fail("approval, key, intent, or verification time is inconsistent")
        revoked = revocations.get(statement["key_id"])
        if revoked is not None and moment >= _time(
            revoked["effective_utc"], "key revocation"
        ):
            _fail("approval key is revoked")
        verified[role] = {
            "principal_id": statement["principal_id"],
            "key_id": statement["key_id"],
            "signed_at_utc": signed.isoformat(),
            "approval_sha256": crypto.sha256_hex(raw),
        }
    if set(verified) != set(crypto.REQUIRED_APPROVAL_ROLES):
        _fail("author and independent-reviewer approvals are both required")
    if (
        len({item["principal_id"] for item in verified.values()}) != 2
        or len({item["key_id"] for item in verified.values()}) != 2
    ):
        _fail("author and reviewer must have distinct principals and keys")
    return {
        "schema": "170hx-xray-cold-intent-verification-v3",
        "intent_sha256": crypto.sha256_hex(intent_bytes),
        "verified_at_utc": moment.isoformat(),
        "trust_root_sha256": actual_root,
        "trust_keyset_sha256": crypto.sha256_hex(keyset_bytes),
        "trust_keyset_epoch": keyset["epoch"],
        "approval_bindings": verified,
        "typed_replay_consistency_verified": True,
        "cryptographic_validity": True,
        "independent_approval": True,
        "offline_approval_consistency_verified": True,
        "caller_supplied_trust_inputs": True,
        "cold_capture_bytes_verified": False,
        "trusted_identity_verified": False,
        "persistent_rollback_floor_verified": False,
        "trusted_execution_time_verified": False,
        "execution_eligible": False,
        "physically_validated": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def bind_held_attestation(
    intent_bytes: bytes,
    approval_documents: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    held_bytes: bytes,
    waveform_bytes: bytes,
    *,
    now: datetime.datetime | None = None,
    minimum_seen_epoch: int,
    previous_session_nonces: Sequence[str] = (),
) -> dict[str, Any]:
    """Check a caller-supplied held artifact against preapproved cold intent.

    This is an offline consistency check. It cannot authenticate the device
    origin of ``held_bytes`` or measure the rail, and grants no live authority.
    """
    moment = _now_utc(now)
    approved = verify_approved_intent(
        intent_bytes,
        approval_documents,
        root_bytes,
        keyset_bytes,
        trusted_root_sha256,
        now=moment,
        minimum_seen_epoch=minimum_seen_epoch,
    )
    intent = load_cold_intent(intent_bytes)
    held = _canonical(held_bytes, HELD_SCHEMA)
    _object(
        held,
        "$held",
        (
            "schema",
            "source_mode",
            "intent_sha256",
            "captured_utc",
            "campaign_id",
            "route_id",
            "epoch_index",
            "session_nonce",
            "owner_generation",
            "device_epoch",
            "boot_id",
            "power_cycle_id",
            "physical_path",
            "pci",
            "card",
            "helper",
            "main_passes",
            "rir_passes",
            "controller",
            "glitch",
        ),
    )
    if held["source_mode"] != "offline-supplied-untrusted":
        _fail("offline binder accepts only explicitly untrusted held evidence")
    if (
        _digest(held["intent_sha256"], "$held.intent_sha256")
        != approved["intent_sha256"]
    ):
        _fail("held artifact does not bind exact signed cold-intent bytes")
    _integer(held["epoch_index"], "$held.epoch_index", 0, 1 << 31)
    for key in ("campaign_id", "route_id", "epoch_index"):
        if held[key] != intent["campaign"][key]:
            _fail("held artifact differs from signed campaign at " + key)
    session_nonce = _digest(held["session_nonce"], "$held.session_nonce")
    if not isinstance(previous_session_nonces, Sequence) or isinstance(
        previous_session_nonces, (bytes, str)
    ):
        _fail("previous session nonce collection must be a sequence")
    for index, previous in enumerate(previous_session_nonces):
        _digest(previous, f"previous_session_nonces[{index}]")
    if session_nonce in previous_session_nonces:
        _fail("held artifact repeats a caller-known session nonce")
    _digest(held["owner_generation"], "$held.owner_generation")
    _integer(held["device_epoch"], "$held.device_epoch", 1, 1 << 63)
    if held["boot_id"] != intent["cold_context"]["boot_id"]:
        _fail("held boot differs from approved post-restore cold baseline")
    if held["power_cycle_id"] != intent["cold_context"]["power_cycle_id"]:
        _fail("held power-cycle identity differs from approved baseline")
    if held["physical_path"] != intent["target"]["physical_path"]:
        _fail("held physical path differs from approved target")
    try:
        crypto._validate_pci(held["pci"])
    except crypto.NativePlanError as exc:
        raise ColdIntentError(str(exc)) from exc
    if held["pci"] != intent["runtime_requirements"]["expected_held_pci"]:
        _fail("held PCI tuple differs from the signed exact transition")
    card = _object(
        held["card"],
        "$held.card",
        (
            "gpu_uuid",
            "serial",
            "board_id",
            "board_revision",
            "vbios_version",
            "vbios_sha256",
            "spi_rom_sha256",
        ),
    )
    for key in card:
        if card[key] != intent["target"]["card"][key]:
            _fail("held card identity differs at " + key)
    helper = _object(
        held["helper"],
        "$held.helper",
        (
            "abi",
            "module_generation",
            "build_id",
            "sha256",
            "capture_transaction_id",
        ),
    )
    _integer(helper["abi"], "$held.helper.abi", 1, 1 << 31)
    _digest(helper["sha256"], "$held.helper.sha256")
    for key in ("abi", "module_generation", "build_id", "sha256"):
        if helper[key] != intent["target"]["helper"][key]:
            _fail("held helper differs at " + key)
    _string(helper["capture_transaction_id"], "$held.helper.capture_transaction_id")
    if (
        helper["capture_transaction_id"]
        == intent["target"]["helper"]["capture_transaction_id"]
    ):
        _fail("held capture reuses the cold-baseline transaction identifier")
    captured = _time(held["captured_utc"], "$held.captured_utc")
    latest_approval = max(
        _time(item["signed_at_utc"], "approval signed")
        for item in approved["approval_bindings"].values()
    )
    cold_captured = _time(intent["target"]["state"]["captured_utc"], "cold capture")
    max_age = intent["runtime_requirements"]["max_held_capture_age_seconds"]
    if not (cold_captured <= latest_approval < captured <= moment):
        _fail("held capture does not follow cold baseline and both approvals")
    if (moment - captured).total_seconds() > max_age:
        _fail("held capture is too old for the signed runtime limit")
    for plane, count in (("main", 512), ("rir", 8)):
        passes = held[plane + "_passes"]
        if not isinstance(passes, list) or len(passes) != 2:
            _fail(f"held {plane} requires two complete read passes")
        try:
            read0 = crypto._words(passes[0], count, f"$held.{plane}_passes[0]")
            read1 = crypto._words(passes[1], count, f"$held.{plane}_passes[1]")
            baseline = crypto._words(
                intent["planes"][plane]["pre_words"],
                count,
                f"$.planes.{plane}.pre_words",
            )
        except crypto.NativePlanError as exc:
            raise ColdIntentError(str(exc)) from exc
        if read0 != read1 or read0 != baseline:
            _fail(f"held {plane} double-pass differs from signed cold preimage")
    controller = _object(
        held["controller"],
        "$held.controller",
        ("dsov", "crc_status", "controller_idle", "link_present", "d0", "source_low"),
    )
    runtime = intent["runtime_requirements"]
    for key in controller:
        signed_key = (
            "required_dsov"
            if key == "dsov"
            else "required_crc_status"
            if key == "crc_status"
            else key
        )
        if (
            type(controller[key]) is not type(runtime[signed_key])
            or controller[key] != runtime[signed_key]
        ):
            _fail("held controller condition differs at " + key)
    glitch = _object(
        held["glitch"],
        "$held.glitch",
        (
            "adapter_type",
            "adapter_serial",
            "hardware_revision",
            "firmware_sha256",
            "board_vrm_profile_sha256",
            "waveform_profile_sha256",
            "exact_parameters",
            "telemetry_artifact_sha256",
            "outcome",
        ),
    )
    signed_glitch = intent["glitch_constraints"]
    for key in (
        "adapter_type",
        "adapter_serial",
        "hardware_revision",
        "firmware_sha256",
        "board_vrm_profile_sha256",
        "waveform_profile_sha256",
    ):
        if glitch[key] != signed_glitch[key]:
            _fail("held glitch profile differs at " + key)
    if glitch["outcome"] != "goldilocks":
        _fail("held glitch outcome is not Goldilocks")
    if not isinstance(waveform_bytes, bytes) or not waveform_bytes:
        _fail("raw waveform artifact bytes are required for digest binding")
    if _digest(
        glitch["telemetry_artifact_sha256"], "$held.glitch.telemetry_artifact_sha256"
    ) != crypto.sha256_hex(waveform_bytes):
        _fail("held waveform telemetry digest differs from supplied raw bytes")
    exact = glitch["exact_parameters"]
    bounds = signed_glitch["parameter_bounds"]
    if not isinstance(exact, list) or len(exact) != len(bounds):
        _fail("held waveform parameter list differs from signed bounds")
    for index, (parameter, bound) in enumerate(zip(exact, bounds)):
        path = f"$held.glitch.exact_parameters[{index}]"
        _object(parameter, path, ("name", "unit", "value"))
        if parameter["name"] != bound["name"] or parameter["unit"] != bound["unit"]:
            _fail("held waveform parameter identity differs from signed range")
        value = _integer(parameter["value"], path + ".value", 0, 0x7FFFFFFF)
        if not (
            bound["minimum"] <= value <= bound["maximum"]
            and (value - bound["minimum"]) % bound["step"] == 0
        ):
            _fail("held waveform parameter is outside approved discrete range")
    return {
        "schema": "170hx-xray-held-binding-report-v1",
        "intent_sha256": approved["intent_sha256"],
        "held_attestation_sha256": crypto.sha256_hex(held_bytes),
        "waveform_artifact_sha256": crypto.sha256_hex(waveform_bytes),
        "approval_bindings": approved["approval_bindings"],
        "offline_consistency_verified": True,
        "self_asserted_device_origin": True,
        "trusted_kernel_held_capture": False,
        "trusted_runtime_time": False,
        "persistent_nonce_replay_protection": False,
        "electrical_measurement_qualified": False,
        "execution_eligible": False,
        "physically_validated": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


__all__ = [
    "INTENT_SCHEMA",
    "STATEMENT_SCHEMA",
    "APPROVAL_SCHEMA",
    "HELD_SCHEMA",
    "APPROVAL_DOMAIN",
    "ColdIntentError",
    "validate_cold_intent",
    "load_cold_intent",
    "validate_approval_statement",
    "approval_signing_preimage",
    "make_approval_statement",
    "assemble_detached_approval",
    "verify_approved_intent",
    "bind_held_attestation",
]
