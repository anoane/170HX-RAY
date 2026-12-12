# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Strict, offline multi-epoch route advancement for 170HX-XRAY.

This module never accesses hardware and never authorizes execution.  It accepts
only canonical, signed receipts and complete post-cold captures whose trust
keyset is pinned independently by SHA-256.  A successful transition merely
rebases the next offline planning request on the newly attested image.
"""


import base64
import binascii
import copy
import datetime
import re
import struct
from typing import Sequence, Tuple

import xray_crypto as crypto
import xray_epoch_validation as epoch_validation
import xray_vbios_catalog as vbios_catalog

ROUTE_STATE_SCHEMA = "170hx-xray-epoch-route-state-v2"
PLAN_REQUEST_SCHEMA = "170hx-xray-epoch-plan-request-v2"
TRUST_SCHEMA = "170hx-xray-epoch-artifact-trust-v1"
SIGNED_SCHEMA = "170hx-xray-signed-epoch-artifact-v1"
STATEMENT_SCHEMA = "170hx-xray-epoch-artifact-statement-v1"
RECEIPT_SCHEMA = "170hx-xray-epoch-receipt-v2"
CAPTURE_SCHEMA = "170hx-xray-epoch-capture-v1"
RECOVERY_SCHEMA = "170hx-xray-external-spi-recovery-v1"
TARGET_SCHEMA = "170hx-xray-epoch-target-v2"
SIGNING_DOMAIN = b"170HX-XRAY\0EPOCH-ARTIFACT\0V1\0"
MAX_CAPTURE_AGE_SECONDS = 900
ROUTES = ("retain-cmp-20c2", "convert-a100-20b5")
A100_VBIOS_FILENAME = vbios_catalog.A100_80GB_PCIE_FILENAME
A100_VBIOS_SHA256 = vbios_catalog.A100_80GB_PCIE_SHA256
A100_VBIOS_SIZE_BYTES = vbios_catalog.A100_80GB_PCIE_SIZE_BYTES
ARTIFACT_ROLES = {
    "receipt": "executor-receipt",
    "capture": "capture-attestor",
}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
WORD_RE = re.compile(r"^0x[0-9a-f]{8}$")
BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")


class EpochRouteError(Exception):
    """A route, signature, identity, freshness, or replay check failed."""


def _fail(message):
    raise EpochRouteError(message)


def _object(value, path, required=(), optional=()):
    if not isinstance(value, dict):
        _fail(f"{path} must be an object")
    missing = sorted(set(required) - set(value))
    extra = sorted(set(value) - set(required) - set(optional))
    if missing or extra:
        _fail(f"{path} key mismatch; missing={missing} extra={extra}")
    return value


def _string(value, path):
    if not isinstance(value, str) or not value:
        _fail(f"{path} must be a non-empty string")
    return value


def _integer(value, path, minimum=0, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(f"{path} must be an integer")
    if value < minimum or (maximum is not None and value > maximum):
        _fail(f"{path} is out of range")
    return value


def _bool(value, path):
    if not isinstance(value, bool):
        _fail(f"{path} must be boolean")
    return value


def _digest(value, path, nullable=False):
    if nullable and value is None:
        return None
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        _fail(f"{path} must be lowercase SHA-256 hex")
    return value


def _timestamp(value, path):
    _string(value, path)
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise EpochRouteError(f"{path} must be ISO-8601") from exc
    if parsed.tzinfo is None:
        _fail(f"{path} must carry an explicit timezone")
    return parsed.astimezone(
        datetime.timezone.utc  # noqa: UP017 -- Python 3.9
    )


def canonical_bytes(value):
    try:
        return crypto.canonical_json_bytes(value)
    except crypto.NativePlanError as exc:
        raise EpochRouteError(str(exc)) from exc


def load_canonical(data, schema=None):
    try:
        return crypto.load_canonical_json(data, schema)
    except crypto.NativePlanError as exc:
        raise EpochRouteError(str(exc)) from exc


def sha256_hex(data):
    return crypto.sha256_hex(data)


def _parse_now(now):
    if now is None:
        return crypto.utc_now()
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        _fail("verification time must be a timezone-aware datetime")
    return now.astimezone(datetime.timezone.utc)  # noqa: UP017 -- Python 3.9


def _hex_words(values, count, path):
    if not isinstance(values, list) or len(values) != count:
        _fail(f"{path} must contain exactly {count} words")
    result = []
    for index, value in enumerate(values):
        if not isinstance(value, str) or WORD_RE.fullmatch(value) is None:
            _fail(f"{path}[{index}] must be lowercase fixed-width 0xXXXXXXXX")
        result.append(int(value, 16))
    return result


def _stages(route_type):
    raw: Sequence[Tuple[str, str, str, str, bool]]
    if route_type == "retain-cmp-20c2":
        raw = (
            ("common-topology", "otp-common-topology", "0x20c2", "0x20c2", True),
            ("pcie-policy", "otp-pcie-policy", "0x20c2", "0x20c2", True),
            ("cmp-software-continuation", "efi-driver-continuation", "0x20c2", "0x20c2", True),
        )
    elif route_type == "convert-a100-20b5":
        raw = (
            ("common-topology", "otp-common-topology", "0x20c2", "0x20c2", True),
            ("pcie-policy", "otp-pcie-policy", "0x20c2", "0x20c2", True),
            ("a100-identity", "otp-a100-identity", "0x20c2", "0x20b5", True),
            ("a100-vbios-migration", "signed-vbios-migration", "0x20b5", "0x20b5", True),
            ("a100-software-continuation", "efi-driver-continuation", "0x20b5", "0x20b5", True),
        )
    else:
        _fail(f"unknown route type {route_type!r}")
    return [
        {
            "index": index,
            "stage_id": stage_id,
            "kind": kind,
            "expected_pre_device": pre,
            "expected_post_device": post,
            "requires_cold_power_cycle": cold,
        }
        for index, (stage_id, kind, pre, post, cold) in enumerate(raw)
    ]


def validate_target(target, route_type):
    _object(target, "$.target", (
        "schema", "domain_bdf", "physical_path", "board_id", "board_revision",
        "serial", "initial_device", "expected_final_device",
        "target_hbm_gib", "capacity_projection_sha256",
        "source_vbios_sha256", "target_vbios_filename", "target_vbios_sha256",
        "target_vbios_size_bytes",
    ))
    if target["schema"] != TARGET_SCHEMA:
        _fail("target schema mismatch")
    if (not isinstance(target["domain_bdf"], str) or
            BDF_RE.fullmatch(target["domain_bdf"]) is None):
        _fail("target domain_bdf must be canonical lowercase PCI BDF")
    _string(target["physical_path"], "$.target.physical_path")
    for key in ("board_id", "board_revision", "serial"):
        _string(target[key], f"$.target.{key}")
    if target["initial_device"] != "0x20c2":
        _fail("route initialization requires a CMP 170HX 0x20c2 baseline")
    expected = "0x20b5" if route_type == "convert-a100-20b5" else "0x20c2"
    if target["expected_final_device"] != expected:
        _fail("target final device does not match route")
    target_hbm_gib = _integer(target["target_hbm_gib"], "$.target.target_hbm_gib")
    if target_hbm_gib not in (64, 80, 96):
        _fail("target_hbm_gib must be one of 64, 80 or 96")
    _digest(
        target["capacity_projection_sha256"],
        "$.target.capacity_projection_sha256",
    )
    _digest(target["source_vbios_sha256"], "$.target.source_vbios_sha256")
    if route_type == "convert-a100-20b5":
        filename = _string(
            target["target_vbios_filename"], "$.target.target_vbios_filename"
        )
        if filename in (".", "..") or "/" in filename or "\\" in filename:
            _fail("target VBIOS filename must be a basename")
        _digest(target["target_vbios_sha256"], "$.target.target_vbios_sha256")
        _integer(
            target["target_vbios_size_bytes"],
            "$.target.target_vbios_size_bytes", 1,
        )
        if target_hbm_gib == 80 and (
                filename != A100_VBIOS_FILENAME or
                target["target_vbios_sha256"] != A100_VBIOS_SHA256 or
                target["target_vbios_size_bytes"] != A100_VBIOS_SIZE_BYTES):
            _fail("80-GiB A100 route requires the canonical 92.00.A0.00.03 full-SPI VBIOS identity")
        if target_hbm_gib != 80 and (
                filename == A100_VBIOS_FILENAME or
                target["target_vbios_sha256"] == A100_VBIOS_SHA256):
            _fail("reviewed 80-GiB A100 VBIOS cannot be used for a 64/96-GiB target")
        if target["target_vbios_sha256"] == target["source_vbios_sha256"]:
            _fail("A100 route target VBIOS must differ from source VBIOS")
    elif any(target[key] is not None for key in (
            "target_vbios_filename", "target_vbios_sha256",
            "target_vbios_size_bytes")):
        _fail("retain route must not declare an A100 target VBIOS")
    return target


def validate_recovery(recovery, target):
    _object(recovery, "$.recovery", (
        "schema", "board_id", "spi_backup_sha256", "spi_backup_size_bytes",
        "external_programmer_profile_sha256", "recovery_procedure_sha256",
        "restore_test_artifact_sha256", "restore_test_status",
        "otp_recovery_claimed",
    ))
    if recovery["schema"] != RECOVERY_SCHEMA:
        _fail("recovery schema mismatch")
    if recovery["board_id"] != target["board_id"]:
        _fail("recovery plan board differs from target")
    for key in (
        "spi_backup_sha256", "external_programmer_profile_sha256",
        "recovery_procedure_sha256", "restore_test_artifact_sha256",
    ):
        _digest(recovery[key], f"$.recovery.{key}")
    _integer(recovery["spi_backup_size_bytes"], "$.recovery.spi_backup_size_bytes", 1)
    if recovery["restore_test_status"] != "independently-verified":
        _fail("external SPI recovery requires an independently verified restore test")
    if recovery["otp_recovery_claimed"] is not False:
        _fail("SPI recovery must not claim that it can reverse OTP")
    return recovery


def validate_trust(trust):
    _object(trust, "$trust", (
        "schema", "trust_domain", "valid_from_utc", "expires_utc", "keys",
    ))
    if trust["schema"] != TRUST_SCHEMA:
        _fail("epoch trust schema mismatch")
    _string(trust["trust_domain"], "$trust.trust_domain")
    start = _timestamp(trust["valid_from_utc"], "$trust.valid_from_utc")
    end = _timestamp(trust["expires_utc"], "$trust.expires_utc")
    if end <= start:
        _fail("trust expiry must follow its validity start")
    if not isinstance(trust["keys"], list) or not trust["keys"]:
        _fail("trust keys must be a non-empty list")
    seen = set()
    for index, key in enumerate(trust["keys"]):
        path = f"$trust.keys[{index}]"
        _object(key, path, (
            "key_id", "principal_id", "roles", "spki_der_base64",
            "not_before_utc", "expires_utc", "revoked_at_utc",
        ))
        _string(key["principal_id"], path + ".principal_id")
        if not isinstance(key["roles"], list) or not key["roles"]:
            _fail(path + ".roles must be non-empty")
        if any(role not in ARTIFACT_ROLES.values() for role in key["roles"]):
            _fail(path + ".roles contains an unsupported role")
        if len(set(key["roles"])) != len(key["roles"]):
            _fail(path + ".roles contains a duplicate")
        try:
            der = base64.b64decode(key["spki_der_base64"], validate=True)
            derived = crypto.key_id_from_spki_der(der)
        except (binascii.Error, ValueError, crypto.NativePlanError) as exc:
            raise EpochRouteError(f"{path} has invalid Ed25519 SPKI: {exc}") from exc
        if key["key_id"] != derived or derived in seen:
            _fail(path + ".key_id mismatch or duplicate")
        seen.add(derived)
        key_start = _timestamp(key["not_before_utc"], path + ".not_before_utc")
        key_end = _timestamp(key["expires_utc"], path + ".expires_utc")
        if key_end <= key_start:
            _fail(path + " validity interval is empty")
        if key["revoked_at_utc"] is not None:
            _timestamp(key["revoked_at_utc"], path + ".revoked_at_utc")
    return trust


def validate_statement(statement):
    _object(statement, "$statement", (
        "schema", "trust_domain", "artifact_type", "key_id", "signed_at_utc",
        "payload_sha256", "payload",
    ))
    if statement["schema"] != STATEMENT_SCHEMA:
        _fail("signed statement schema mismatch")
    if statement["artifact_type"] not in ARTIFACT_ROLES:
        _fail("unsupported signed artifact type")
    _string(statement["trust_domain"], "$statement.trust_domain")
    _string(statement["key_id"], "$statement.key_id")
    _timestamp(statement["signed_at_utc"], "$statement.signed_at_utc")
    payload = statement["payload"]
    if not isinstance(payload, dict):
        _fail("statement payload must be an object")
    if _digest(statement["payload_sha256"], "$statement.payload_sha256") != sha256_hex(canonical_bytes(payload)):
        _fail("statement payload SHA-256 mismatch")
    expected_schema = RECEIPT_SCHEMA if statement["artifact_type"] == "receipt" else CAPTURE_SCHEMA
    if payload.get("schema") != expected_schema:
        _fail("artifact type and payload schema differ")
    return statement


def signing_preimage(statement):
    validate_statement(statement)
    body = canonical_bytes(statement)
    return SIGNING_DOMAIN + struct.pack(">Q", len(body)) + body


def make_statement(payload, artifact_type, trust_domain, key_id, signed_at_utc):
    if artifact_type not in ARTIFACT_ROLES:
        _fail("unsupported artifact type")
    statement = {
        "schema": STATEMENT_SCHEMA,
        "trust_domain": trust_domain,
        "artifact_type": artifact_type,
        "key_id": key_id,
        "signed_at_utc": signed_at_utc,
        "payload_sha256": sha256_hex(canonical_bytes(payload)),
        "payload": copy.deepcopy(payload),
    }
    validate_statement(statement)
    return statement


def assemble_signed(statement, signature):
    validate_statement(statement)
    if not isinstance(signature, bytes) or len(signature) != 64:
        _fail("Ed25519 signature must contain exactly 64 raw bytes")
    return {
        "schema": SIGNED_SCHEMA,
        "statement": copy.deepcopy(statement),
        "signature_algorithm": "Ed25519",
        "signature_base64": base64.b64encode(signature).decode("ascii"),
    }


def verify_signed(data, trust_bytes, trusted_keyset_sha256, expected_type,
                  now=None):
    now = _parse_now(now)
    actual_trust_sha256 = sha256_hex(trust_bytes)
    _digest(trusted_keyset_sha256, "trusted_keyset_sha256")
    if actual_trust_sha256 != trusted_keyset_sha256:
        _fail("epoch trust keyset differs from independently pinned SHA-256")
    trust = load_canonical(trust_bytes, TRUST_SCHEMA)
    validate_trust(trust)
    trust_start = _timestamp(trust["valid_from_utc"], "trust start")
    trust_end = _timestamp(trust["expires_utc"], "trust expiry")
    if not trust_start <= now < trust_end:
        _fail("epoch trust keyset is not currently valid")
    envelope = load_canonical(data, SIGNED_SCHEMA)
    _object(envelope, "$signed", (
        "schema", "statement", "signature_algorithm", "signature_base64",
    ))
    if envelope["signature_algorithm"] != "Ed25519":
        _fail("signed artifact algorithm must be Ed25519")
    statement = envelope["statement"]
    validate_statement(statement)
    if statement["artifact_type"] != expected_type:
        _fail("signed artifact has the wrong type")
    if statement["trust_domain"] != trust["trust_domain"]:
        _fail("signed artifact trust domain mismatch")
    matches = [key for key in trust["keys"] if key["key_id"] == statement["key_id"]]
    if len(matches) != 1:
        _fail("signed artifact key is not uniquely trusted")
    key = matches[0]
    required_role = ARTIFACT_ROLES[expected_type]
    if required_role not in key["roles"]:
        _fail(f"signed artifact key lacks role {required_role}")
    signed_at = _timestamp(statement["signed_at_utc"], "signed_at_utc")
    key_start = _timestamp(key["not_before_utc"], "key start")
    key_end = _timestamp(key["expires_utc"], "key expiry")
    if not key_start <= signed_at <= now < key_end:
        _fail("artifact signing/verification time is outside key validity")
    if not trust_start <= signed_at < trust_end:
        _fail("artifact was signed outside trust-keyset validity")
    if key["revoked_at_utc"] is not None and now >= _timestamp(
            key["revoked_at_utc"], "key revocation"):
        _fail("signed artifact key is revoked")
    try:
        signature = base64.b64decode(envelope["signature_base64"], validate=True)
        if len(signature) != 64 or base64.b64encode(signature).decode("ascii") != envelope["signature_base64"]:
            _fail("signature encoding is not canonical 64-byte base64")
        der = base64.b64decode(key["spki_der_base64"], validate=True)
        crypto.verify_ed25519_spki_der(der, signing_preimage(statement), signature)
    except (binascii.Error, ValueError, crypto.NativePlanError) as exc:
        raise EpochRouteError(f"Ed25519 verification failed: {exc}") from exc
    return statement["payload"], {
        "artifact_sha256": sha256_hex(data),
        "payload_sha256": statement["payload_sha256"],
        "key_id": statement["key_id"],
        "principal_id": key["principal_id"],
        "signed_at_utc": statement["signed_at_utc"],
        "trusted_keyset_sha256": actual_trust_sha256,
    }


def validate_capture(capture, now=None):
    _object(capture, "$capture", (
        "schema", "campaign_id", "route_id", "purpose", "stage_index",
        "stage_id", "receipt_sha256", "captured_at_utc", "source_mode",
        "capture_transaction_id", "helper_sha256", "domain_bdf",
        "physical_path", "board_id", "board_revision", "serial", "device",
        "vbios_sha256", "boot_id", "power_cycle_id", "cold_power_cycle",
        "owner_exclusive", "hardware_atomic_snapshot", "main_passes_equal",
        "rir_passes_equal", "main_words", "rir_words", "main_sha256",
        "main_idv2", "rir_sha256",
    ), ("prior_state_sha256", "refresh_origin_capture_sha256"))
    if capture["schema"] != CAPTURE_SCHEMA:
        _fail("capture schema mismatch")
    for key in (
        "campaign_id", "route_id", "purpose", "stage_id", "capture_transaction_id",
        "domain_bdf", "physical_path", "board_id", "board_revision", "serial",
        "device", "vbios_sha256", "boot_id", "power_cycle_id",
    ):
        _string(capture[key], f"$capture.{key}")
    _integer(capture["stage_index"], "$capture.stage_index", -1)
    _digest(capture["helper_sha256"], "$capture.helper_sha256")
    _digest(capture["receipt_sha256"], "$capture.receipt_sha256", nullable=True)
    if capture["purpose"] == "baseline-refresh":
        _digest(capture.get("prior_state_sha256"), "$capture.prior_state_sha256")
        _digest(capture.get("refresh_origin_capture_sha256"),
                "$capture.refresh_origin_capture_sha256")
    elif ("prior_state_sha256" in capture or
          "refresh_origin_capture_sha256" in capture):
        _fail("refresh-only digest is invalid outside a baseline refresh")
    if capture["source_mode"] != "kernel-owned-exclusive-live":
        _fail("historical/imported capture cannot be promoted to exact-current")
    if capture["owner_exclusive"] is not True:
        _fail("capture does not attest exclusive endpoint ownership")
    if capture["hardware_atomic_snapshot"] is not False:
        _fail("GA100 capture must disclose hardware_atomic_snapshot=false")
    if capture["main_passes_equal"] is not True or capture["rir_passes_equal"] is not True:
        _fail("capture double-pass equality is not established")
    _bool(capture["cold_power_cycle"], "$capture.cold_power_cycle")
    main = _hex_words(capture["main_words"], 512, "$capture.main_words")
    rir = _hex_words(capture["rir_words"], 8, "$capture.rir_words")
    if _digest(capture["main_sha256"], "$capture.main_sha256") != crypto.packed_u32le_sha256(main):
        _fail("capture MAIN SHA-256 mismatch")
    if _digest(capture["main_idv2"], "$capture.main_idv2") != crypto.state_id_v2(main):
        _fail("capture MAIN IDV2 mismatch")
    if _digest(capture["rir_sha256"], "$capture.rir_sha256") != crypto.packed_u32le_sha256(rir):
        _fail("capture RIR SHA-256 mismatch")
    now = _parse_now(now)
    captured = _timestamp(capture["captured_at_utc"], "$capture.captured_at_utc")
    age = (now - captured).total_seconds()
    if age < 0 or age > MAX_CAPTURE_AGE_SECONDS:
        _fail("capture is outside the signed exact-current freshness window")
    return main, rir


def validate_receipt(receipt):
    _object(receipt, "$receipt", (
        "schema", "campaign_id", "route_id", "stage_index", "stage_id",
        "stage_kind", "prior_state_sha256", "plan_sha256", "journal_sha256",
        "attestation_sha256", "completed_at_utc", "pre_state", "expected_post",
        "operation_bindings", "command_outcome", "source_proven_low",
        "controller_poisoned", "ambiguous_attempt",
    ))
    if receipt["schema"] != RECEIPT_SCHEMA:
        _fail("receipt schema mismatch")
    for key in ("campaign_id", "route_id", "stage_id", "stage_kind"):
        _string(receipt[key], f"$receipt.{key}")
    _integer(receipt["stage_index"], "$receipt.stage_index")
    for key in ("prior_state_sha256", "plan_sha256", "journal_sha256", "attestation_sha256"):
        _digest(receipt[key], f"$receipt.{key}")
    _timestamp(receipt["completed_at_utc"], "$receipt.completed_at_utc")
    state_keys = (
        "main_sha256", "main_idv2", "rir_sha256", "device", "vbios_sha256",
        "boot_id", "power_cycle_id",
    )
    for name in ("pre_state", "expected_post"):
        value = receipt[name]
        _object(value, f"$receipt.{name}", state_keys)
        for key in ("main_sha256", "main_idv2", "rir_sha256", "vbios_sha256"):
            _digest(value[key], f"$receipt.{name}.{key}")
        for key in ("device", "boot_id", "power_cycle_id"):
            _string(value[key], f"$receipt.{name}.{key}")
    if not isinstance(receipt["operation_bindings"], dict):
        _fail("receipt operation_bindings must be an object")
    if receipt["command_outcome"] != "unambiguous-complete":
        _fail("route cannot advance from a non-complete command outcome")
    if receipt["source_proven_low"] is not True:
        _fail("route cannot advance before the source is independently low")
    if receipt["controller_poisoned"] is not False or receipt["ambiguous_attempt"] is not False:
        _fail("route cannot advance from a poisoned or ambiguous transaction")
    return receipt


def _capture_snapshot(capture):
    return {
        "capture_sha256": None,
        "captured_at_utc": capture["captured_at_utc"],
        "capture_transaction_id": capture["capture_transaction_id"],
        "helper_sha256": capture["helper_sha256"],
        "domain_bdf": capture["domain_bdf"],
        "physical_path": capture["physical_path"],
        "board_id": capture["board_id"],
        "board_revision": capture["board_revision"],
        "serial": capture["serial"],
        "device": capture["device"],
        "vbios_sha256": capture["vbios_sha256"],
        "boot_id": capture["boot_id"],
        "power_cycle_id": capture["power_cycle_id"],
        "main_words": list(capture["main_words"]),
        "rir_words": list(capture["rir_words"]),
        "main_sha256": capture["main_sha256"],
        "main_idv2": capture["main_idv2"],
        "rir_sha256": capture["rir_sha256"],
    }


def _validate_binding(capture, target, campaign_id, route_id):
    expected = {
        "campaign_id": campaign_id,
        "route_id": route_id,
        "domain_bdf": target["domain_bdf"],
        "physical_path": target["physical_path"],
        "board_id": target["board_id"],
        "board_revision": target["board_revision"],
        "serial": target["serial"],
    }
    for key, value in expected.items():
        if capture[key] != value:
            _fail(f"capture binding differs at {key}")


def initialize_route(route_type, campaign_id, target, recovery,
                     signed_baseline_bytes, trust_bytes,
                     trusted_keyset_sha256, now=None):
    if route_type not in ROUTES:
        _fail("unsupported route type")
    _string(campaign_id, "campaign_id")
    validate_target(target, route_type)
    validate_recovery(recovery, target)
    baseline, signature = verify_signed(
        signed_baseline_bytes, trust_bytes, trusted_keyset_sha256, "capture", now
    )
    validate_capture(baseline, now)
    if _timestamp(baseline["captured_at_utc"], "baseline capture time") > _timestamp(
            signature["signed_at_utc"], "baseline signature time"):
        _fail("baseline capture claims to occur after its signature")
    _validate_binding(baseline, target, campaign_id, route_type)
    if baseline["purpose"] != "baseline" or baseline["stage_index"] != -1 or baseline["stage_id"] != "baseline":
        _fail("route initialization requires a signed baseline capture")
    if baseline["receipt_sha256"] is not None:
        _fail("baseline capture must not name an execution receipt")
    if baseline["device"] != target["initial_device"]:
        _fail("baseline device differs from target initial identity")
    if baseline["vbios_sha256"] != target["source_vbios_sha256"]:
        _fail("baseline VBIOS differs from target source VBIOS")
    snapshot = _capture_snapshot(baseline)
    snapshot["capture_sha256"] = signature["artifact_sha256"]
    return {
        "schema": ROUTE_STATE_SCHEMA,
        "campaign_id": campaign_id,
        "route_id": route_type,
        "generation": 0,
        "previous_state_sha256": None,
        "current_stage_index": 0,
        "stages": _stages(route_type),
        "target": copy.deepcopy(target),
        "recovery": copy.deepcopy(recovery),
        "baseline": snapshot,
        "completed_epochs": [],
        "validation_pending": False,
        "trust_keyset_sha256": trusted_keyset_sha256,
        "route_complete": False,
        "next_epoch_execution_eligible": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def validate_state(state):
    _object(state, "$state", (
        "schema", "campaign_id", "route_id", "generation",
        "previous_state_sha256", "current_stage_index", "stages", "target",
        "recovery", "baseline", "completed_epochs", "validation_pending",
        "trust_keyset_sha256",
        "route_complete", "next_epoch_execution_eligible",
        "execution_authorized", "hardware_access_performed",
    ))
    if state["schema"] != ROUTE_STATE_SCHEMA or state["route_id"] not in ROUTES:
        _fail("route state schema/type mismatch")
    _string(state["campaign_id"], "$state.campaign_id")
    generation = _integer(state["generation"], "$state.generation")
    _digest(state["previous_state_sha256"], "$state.previous_state_sha256", nullable=True)
    expected_stages = _stages(state["route_id"])
    if state["stages"] != expected_stages:
        _fail("route stage graph differs from the fixed route definition")
    index = _integer(state["current_stage_index"], "$state.current_stage_index", 0, len(expected_stages))
    validate_target(state["target"], state["route_id"])
    validate_recovery(state["recovery"], state["target"])
    _digest(state["trust_keyset_sha256"], "$state.trust_keyset_sha256")
    if not isinstance(state["completed_epochs"], list) or len(state["completed_epochs"]) != index:
        _fail("completed epoch count differs from current stage index")
    if generation != index:
        _fail("route generation must equal completed epoch count")
    if (generation == 0) is not (state["previous_state_sha256"] is None):
        _fail("previous-state digest presence must match route generation")
    _bool(state["validation_pending"], "$.validation_pending")
    expected_complete = index == len(expected_stages) and not state["validation_pending"]
    if state["route_complete"] is not expected_complete:
        _fail("route_complete differs from stage position")
    for key in ("next_epoch_execution_eligible", "execution_authorized", "hardware_access_performed"):
        if state[key] is not False:
            _fail(f"{key} must remain false")
    completed_keys = (
        "index", "stage_id", "kind", "prior_state_sha256", "plan_sha256",
        "signed_receipt_sha256", "signed_capture_sha256", "journal_sha256",
        "attestation_sha256", "post_main_idv2", "post_device",
        "post_vbios_sha256", "functional_validation_manifest_sha256",
        "functional_validation_binding_sha256",
    )
    for completed_index, completed in enumerate(state["completed_epochs"]):
        path = f"$state.completed_epochs[{completed_index}]"
        _object(completed, path, completed_keys)
        stage = expected_stages[completed_index]
        if (completed["index"] != completed_index or
                completed["stage_id"] != stage["stage_id"] or
                completed["kind"] != stage["kind"] or
                completed["post_device"] != stage["expected_post_device"]):
            _fail(f"{path} differs from the fixed stage graph")
        for key in (
            "prior_state_sha256", "plan_sha256", "signed_receipt_sha256",
            "signed_capture_sha256", "journal_sha256", "attestation_sha256",
            "post_main_idv2", "post_vbios_sha256",
        ):
            _digest(completed[key], f"{path}.{key}")
        for key in (
            "functional_validation_manifest_sha256",
            "functional_validation_binding_sha256",
        ):
            _digest(completed[key], f"{path}.{key}", nullable=True)
        should_be_pending = (
            state["validation_pending"] and completed_index == len(state["completed_epochs"]) - 1
        )
        if should_be_pending is not (
                completed["functional_validation_manifest_sha256"] is None
                and completed["functional_validation_binding_sha256"] is None):
            _fail(f"{path} functional-validation state differs from pending gate")
    baseline = state["baseline"]
    required = (
        "capture_sha256", "captured_at_utc", "capture_transaction_id", "helper_sha256",
        "domain_bdf", "physical_path", "board_id", "board_revision", "serial",
        "device", "vbios_sha256", "boot_id", "power_cycle_id", "main_words",
        "rir_words", "main_sha256", "main_idv2", "rir_sha256",
    )
    refresh_keys = (
        "refresh_origin_capture_sha256", "refresh_artifact_base64",
        "refresh_trust_base64",
    )
    _object(baseline, "$state.baseline", required, refresh_keys)
    if any(key in baseline for key in refresh_keys) and not all(
            key in baseline for key in refresh_keys):
        _fail("refreshed baseline requires its complete signed proof")
    _timestamp(baseline["captured_at_utc"], "$state.baseline.captured_at_utc")
    main = _hex_words(baseline["main_words"], 512, "$state.baseline.main_words")
    rir = _hex_words(baseline["rir_words"], 8, "$state.baseline.rir_words")
    if baseline["main_sha256"] != crypto.packed_u32le_sha256(main) or baseline["main_idv2"] != crypto.state_id_v2(main):
        _fail("state baseline MAIN digest mismatch")
    if baseline["rir_sha256"] != crypto.packed_u32le_sha256(rir):
        _fail("state baseline RIR digest mismatch")
    for key in ("capture_sha256", "helper_sha256", "vbios_sha256", "main_sha256", "main_idv2", "rir_sha256"):
        _digest(baseline[key], f"$state.baseline.{key}")
    if "refresh_origin_capture_sha256" in baseline:
        _digest(baseline["refresh_origin_capture_sha256"],
                "$state.baseline.refresh_origin_capture_sha256")
        if baseline["capture_sha256"] == baseline["refresh_origin_capture_sha256"]:
            _fail("refreshed baseline must name a distinct signed capture")
        try:
            artifact_b64 = baseline["refresh_artifact_base64"]
            trust_b64 = baseline["refresh_trust_base64"]
            if not isinstance(artifact_b64, str) or len(artifact_b64) > 1024 * 1024:
                _fail("refreshed capture proof exceeds its size limit")
            if not isinstance(trust_b64, str) or len(trust_b64) > 64 * 1024:
                _fail("refreshed trust proof exceeds its size limit")
            artifact_bytes = base64.b64decode(artifact_b64, validate=True)
            trust_bytes = base64.b64decode(trust_b64, validate=True)
            if (base64.b64encode(artifact_bytes).decode("ascii") != artifact_b64 or
                    base64.b64encode(trust_bytes).decode("ascii") != trust_b64):
                _fail("refreshed proof base64 is not canonical")
        except (binascii.Error, ValueError) as exc:
            raise EpochRouteError("refreshed proof base64 is invalid") from exc
        envelope = load_canonical(artifact_bytes, SIGNED_SCHEMA)
        proof_time = _timestamp(
            envelope["statement"]["signed_at_utc"],
            "refreshed capture signature time",
        )
        proof_capture, proof_signature = verify_signed(
            artifact_bytes, trust_bytes, state["trust_keyset_sha256"],
            "capture", proof_time,
        )
        validate_capture(proof_capture, proof_time)
        if proof_capture["purpose"] != "baseline-refresh":
            _fail("refreshed proof has the wrong capture purpose")
        _validate_binding(
            proof_capture, state["target"], state["campaign_id"],
            state["route_id"],
        )
        if (proof_capture["stage_index"] != index or
                proof_capture["stage_id"] != expected_stages[index]["stage_id"] or
                proof_capture["receipt_sha256"] is not None or
                proof_capture["cold_power_cycle"] is not False):
            _fail("refreshed proof does not bind the open stage")
        proof_snapshot = _capture_snapshot(proof_capture)
        proof_snapshot["capture_sha256"] = proof_signature["artifact_sha256"]
        proof_snapshot["refresh_origin_capture_sha256"] = proof_capture[
            "refresh_origin_capture_sha256"
        ]
        proof_snapshot["refresh_artifact_base64"] = artifact_b64
        proof_snapshot["refresh_trust_base64"] = trust_b64
        if proof_snapshot != baseline:
            _fail("refreshed baseline differs from its signed capture proof")
    expected_binding = state["target"]
    for state_key, target_key in (
        ("domain_bdf", "domain_bdf"), ("physical_path", "physical_path"),
        ("board_id", "board_id"), ("board_revision", "board_revision"),
        ("serial", "serial"),
    ):
        if baseline[state_key] != expected_binding[target_key]:
            _fail(f"state baseline target binding mismatch at {state_key}")
    expected_device = (
        expected_stages[index]["expected_pre_device"]
        if index < len(expected_stages)
        else state["target"]["expected_final_device"]
    )
    if baseline["device"] != expected_device:
        _fail("state baseline device differs from the current route epoch")
    if state["route_id"] == "convert-a100-20b5":
        vbios_stage = next(
            item["index"] for item in expected_stages
            if item["kind"] == "signed-vbios-migration"
        )
        expected_vbios = (
            state["target"]["target_vbios_sha256"]
            if index > vbios_stage else state["target"]["source_vbios_sha256"]
        )
    else:
        expected_vbios = state["target"]["source_vbios_sha256"]
    if baseline["vbios_sha256"] != expected_vbios:
        _fail("state baseline VBIOS differs from the current route epoch")
    if generation:
        latest = state["completed_epochs"][-1]
        if state["previous_state_sha256"] != latest["prior_state_sha256"]:
            _fail("latest completed epoch does not bind previous_state_sha256")
        if baseline.get("refresh_origin_capture_sha256", baseline["capture_sha256"]) != latest["signed_capture_sha256"]:
            _fail("current baseline is not the latest signed capture")
        if baseline["main_idv2"] != latest["post_main_idv2"]:
            _fail("current baseline MAIN IDV2 differs from latest epoch")
        if baseline["device"] != latest["post_device"]:
            _fail("current baseline device differs from latest epoch")
        if baseline["vbios_sha256"] != latest["post_vbios_sha256"]:
            _fail("current baseline VBIOS differs from latest epoch")
    return state


def refresh_baseline(state_bytes, signed_capture_bytes, trust_bytes,
                     trusted_keyset_sha256, now=None):
    """Re-observe an unchanged exact baseline after its freshness window expires.

    A refresh is an offline attestation transition. It never advances an epoch,
    accepts a cold-cycle claim, or grants hardware execution eligibility.
    """
    state = load_canonical(state_bytes, ROUTE_STATE_SCHEMA)
    validate_state(state)
    if state["route_complete"] or state["validation_pending"]:
        _fail("baseline refresh requires an open route with closed validation")
    if trusted_keyset_sha256 != state["trust_keyset_sha256"]:
        _fail("route trust keyset cannot change during baseline refresh")
    capture, signature = verify_signed(
        signed_capture_bytes, trust_bytes, trusted_keyset_sha256, "capture", now
    )
    validate_capture(capture, now)
    if _timestamp(capture["captured_at_utc"], "capture time") > _timestamp(
            signature["signed_at_utc"], "capture signature time"):
        _fail("refresh capture claims to occur after its signature")
    stage = state["stages"][state["current_stage_index"]]
    if (capture["purpose"] != "baseline-refresh" or
            capture["stage_index"] != stage["index"] or
            capture["stage_id"] != stage["stage_id"]):
        _fail("refresh capture does not bind the exact current stage")
    if capture["receipt_sha256"] is not None:
        _fail("baseline refresh must not name an execution receipt")
    if capture["prior_state_sha256"] != sha256_hex(state_bytes):
        _fail("refresh capture does not bind the exact prior route-state bytes")
    origin_capture_sha256 = state["baseline"].get(
        "refresh_origin_capture_sha256", state["baseline"]["capture_sha256"]
    )
    if capture["refresh_origin_capture_sha256"] != origin_capture_sha256:
        _fail("refresh capture does not bind the original stage capture")
    if capture["cold_power_cycle"] is not False:
        _fail("baseline refresh must not claim a cold power cycle")
    _validate_binding(capture, state["target"], state["campaign_id"],
                      state["route_id"])
    baseline = state["baseline"]
    if capture["capture_transaction_id"] == baseline["capture_transaction_id"]:
        _fail("baseline refresh reused the prior capture transaction ID")
    if _timestamp(capture["captured_at_utc"], "refresh capture time") <= _timestamp(
            baseline["captured_at_utc"], "prior baseline capture time"):
        _fail("baseline refresh is not newer than the prior capture")
    for key in (
            "device", "vbios_sha256", "boot_id", "power_cycle_id",
            "main_words", "rir_words", "main_sha256", "main_idv2",
            "rir_sha256", "helper_sha256"):
        if capture[key] != baseline[key]:
            _fail(f"baseline refresh changed exact-current state at {key}")
    new_state = copy.deepcopy(state)
    snapshot = _capture_snapshot(capture)
    snapshot["capture_sha256"] = signature["artifact_sha256"]
    snapshot["refresh_origin_capture_sha256"] = capture[
        "refresh_origin_capture_sha256"
    ]
    snapshot["refresh_artifact_base64"] = base64.b64encode(
        signed_capture_bytes
    ).decode("ascii")
    snapshot["refresh_trust_base64"] = base64.b64encode(trust_bytes).decode("ascii")
    new_state["baseline"] = snapshot
    validate_state(new_state)
    return new_state


def next_plan_request(state, now=None):
    validate_state(state)
    if state["validation_pending"]:
        _fail("post-epoch functional validation is pending")
    if state["route_complete"]:
        _fail("route is complete; no next epoch exists")
    age = (
        _parse_now(now)
        - _timestamp(state["baseline"]["captured_at_utc"], "exact baseline capture")
    ).total_seconds()
    if age < 0 or age > MAX_CAPTURE_AGE_SECONDS:
        _fail("exact baseline capture is outside the current freshness window")
    stage = state["stages"][state["current_stage_index"]]
    baseline = state["baseline"]
    request = {
        "schema": PLAN_REQUEST_SCHEMA,
        "campaign_id": state["campaign_id"],
        "route_id": state["route_id"],
        "stage": copy.deepcopy(stage),
        "prior_state_sha256": sha256_hex(canonical_bytes(state)),
        "exact_baseline": copy.deepcopy(baseline),
        "target": copy.deepcopy(state["target"]),
        "external_spi_recovery": copy.deepcopy(state["recovery"]),
        "required_post_capture": {
            "complete_main_words": 512,
            "complete_rir_words": 8,
            "two_equal_passes": True,
            "kernel_owned_exclusive_live": True,
            "cold_power_cycle": stage["requires_cold_power_cycle"],
            "expected_device": stage["expected_post_device"],
        },
        "required_post_epoch_validation": {
            "schema": epoch_validation.MANIFEST_SCHEMA,
            "all_required_test_families": len(epoch_validation.TEST_ASSERTIONS),
            "closed_evidence_root": True,
            "overall_status": "PASS",
            "physical_validation_inferred": False,
        },
        "planning_only": True,
        "execution_authorized": False,
    }
    if stage["kind"] == "signed-vbios-migration":
        request["vbios_migration_binding"] = {
            "board_id": state["target"]["board_id"],
            "source_vbios_sha256": baseline["vbios_sha256"],
            "target_hbm_gib": state["target"]["target_hbm_gib"],
            "capacity_projection_sha256": state["target"][
                "capacity_projection_sha256"
            ],
            "target_vbios_filename": state["target"]["target_vbios_filename"],
            "target_vbios_sha256": state["target"]["target_vbios_sha256"],
            "target_vbios_size_bytes": state["target"]["target_vbios_size_bytes"],
            "spi_backup_sha256": state["recovery"]["spi_backup_sha256"],
            "recovery_procedure_sha256": state["recovery"]["recovery_procedure_sha256"],
        }
    return request


def _receipt_pre_matches(receipt, baseline):
    mapping = (
        ("main_sha256", "main_sha256"), ("main_idv2", "main_idv2"),
        ("rir_sha256", "rir_sha256"), ("device", "device"),
        ("vbios_sha256", "vbios_sha256"), ("boot_id", "boot_id"),
        ("power_cycle_id", "power_cycle_id"),
    )
    for receipt_key, baseline_key in mapping:
        if receipt["pre_state"][receipt_key] != baseline[baseline_key]:
            _fail(f"receipt pre-state differs from exact baseline at {receipt_key}")


def _validate_stage_bindings(stage, receipt, state):
    bindings = receipt["operation_bindings"]
    if stage["kind"] == "signed-vbios-migration":
        required = (
            "board_id", "source_vbios_sha256", "target_hbm_gib",
            "capacity_projection_sha256", "target_vbios_filename",
            "target_vbios_sha256", "target_vbios_size_bytes",
            "spi_backup_sha256", "external_programmer_profile_sha256",
            "recovery_procedure_sha256", "restore_test_artifact_sha256",
        )
        _object(bindings, "$receipt.operation_bindings", required)
        expected = {
            "board_id": state["target"]["board_id"],
            "source_vbios_sha256": state["baseline"]["vbios_sha256"],
            "target_hbm_gib": state["target"]["target_hbm_gib"],
            "capacity_projection_sha256": state["target"][
                "capacity_projection_sha256"
            ],
            "target_vbios_filename": state["target"]["target_vbios_filename"],
            "target_vbios_sha256": state["target"]["target_vbios_sha256"],
            "target_vbios_size_bytes": state["target"]["target_vbios_size_bytes"],
            "spi_backup_sha256": state["recovery"]["spi_backup_sha256"],
            "external_programmer_profile_sha256": state["recovery"]["external_programmer_profile_sha256"],
            "recovery_procedure_sha256": state["recovery"]["recovery_procedure_sha256"],
            "restore_test_artifact_sha256": state["recovery"]["restore_test_artifact_sha256"],
        }
        if bindings != expected:
            _fail("VBIOS migration bindings differ from board/recovery policy")
    elif stage["kind"] == "efi-driver-continuation":
        _object(bindings, "$receipt.operation_bindings", (
            "efi_artifact_sha256", "driver_artifact_sha256",
            "driver_patch_manifest_sha256", "software_validation_sha256",
        ))
        for key, value in bindings.items():
            _digest(value, f"$receipt.operation_bindings.{key}")
    else:
        _object(bindings, "$receipt.operation_bindings", (
            "native_plan_sha256", "authorization_bundle_sha256",
            "waveform_profile_sha256", "electrical_qualification_sha256",
        ))
        for key, value in bindings.items():
            _digest(value, f"$receipt.operation_bindings.{key}")
        if bindings["native_plan_sha256"] != receipt["plan_sha256"]:
            _fail("receipt native plan binding differs from plan_sha256")


def advance_route(state_bytes, signed_receipt_bytes, signed_capture_bytes,
                  trust_bytes, trusted_keyset_sha256, now=None):
    state = load_canonical(state_bytes, ROUTE_STATE_SCHEMA)
    validate_state(state)
    if state["route_complete"]:
        _fail("completed route cannot advance")
    if state["validation_pending"]:
        _fail("post-epoch functional validation is pending")
    receipt, receipt_signature = verify_signed(
        signed_receipt_bytes, trust_bytes, trusted_keyset_sha256, "receipt", now
    )
    capture, capture_signature = verify_signed(
        signed_capture_bytes, trust_bytes, trusted_keyset_sha256, "capture", now
    )
    if trusted_keyset_sha256 != state["trust_keyset_sha256"]:
        _fail("route trust keyset cannot change during an epoch transition")
    validate_receipt(receipt)
    validate_capture(capture, now)
    if receipt_signature["key_id"] == capture_signature["key_id"] or receipt_signature["principal_id"] == capture_signature["principal_id"]:
        _fail("executor receipt and capture attestation require independent keys and principals")
    if _timestamp(receipt["completed_at_utc"], "receipt completion") > _timestamp(
            receipt_signature["signed_at_utc"], "receipt signature time"):
        _fail("receipt completion claims to occur after its signature")
    if _timestamp(capture["captured_at_utc"], "capture time") > _timestamp(
            capture_signature["signed_at_utc"], "capture signature time"):
        _fail("capture claims to occur after its signature")
    stage = state["stages"][state["current_stage_index"]]
    prior_sha = sha256_hex(state_bytes)
    expected_common = {
        "campaign_id": state["campaign_id"],
        "route_id": state["route_id"],
        "stage_index": stage["index"],
        "stage_id": stage["stage_id"],
    }
    for key, value in expected_common.items():
        if receipt[key] != value or capture[key] != value:
            _fail(f"receipt/capture stage binding differs at {key}")
    if receipt["stage_kind"] != stage["kind"]:
        _fail("receipt stage kind mismatch")
    if receipt["prior_state_sha256"] != prior_sha:
        _fail("receipt does not bind the exact prior route-state bytes")
    _validate_binding(capture, state["target"], state["campaign_id"], state["route_id"])
    _receipt_pre_matches(receipt, state["baseline"])
    baseline_age_at_completion = (
        _timestamp(receipt["completed_at_utc"], "receipt completion")
        - _timestamp(state["baseline"]["captured_at_utc"], "exact baseline capture")
    ).total_seconds()
    if baseline_age_at_completion < 0:
        _fail("receipt completion predates exact baseline capture")
    if baseline_age_at_completion > MAX_CAPTURE_AGE_SECONDS:
        _fail("exact baseline is outside the freshness window at receipt completion")
    _validate_stage_bindings(stage, receipt, state)
    if receipt["pre_state"]["device"] != stage["expected_pre_device"]:
        _fail("stage pre-device mismatch")
    if receipt["expected_post"]["device"] != stage["expected_post_device"]:
        _fail("stage post-device mismatch")
    if capture["purpose"] != "post-stage-live":
        _fail("epoch advancement requires a fresh post-stage capture")
    if capture["receipt_sha256"] != receipt_signature["artifact_sha256"]:
        _fail("capture does not bind the exact signed receipt")
    if _timestamp(capture["captured_at_utc"], "capture time") < _timestamp(receipt["completed_at_utc"], "receipt time"):
        _fail("capture predates the transaction receipt")
    if stage["requires_cold_power_cycle"]:
        if capture["cold_power_cycle"] is not True:
            _fail("stage requires a cold power cycle")
        if capture["boot_id"] == state["baseline"]["boot_id"] or capture["power_cycle_id"] == state["baseline"]["power_cycle_id"]:
            _fail("cold capture did not change boot and power-cycle identity")
    elif capture["cold_power_cycle"] is not False:
        _fail("software continuation capture must not claim a required cold epoch")
    elif capture["power_cycle_id"] != state["baseline"]["power_cycle_id"]:
        _fail("non-cold stage changed the physical power-cycle identity")
    post = receipt["expected_post"]
    capture_map = {
        "main_sha256": capture["main_sha256"],
        "main_idv2": capture["main_idv2"],
        "rir_sha256": capture["rir_sha256"],
        "device": capture["device"],
        "vbios_sha256": capture["vbios_sha256"],
        "boot_id": capture["boot_id"],
        "power_cycle_id": capture["power_cycle_id"],
    }
    if post != capture_map:
        _fail("fresh complete capture differs from signed expected post-state")
    if capture["rir_sha256"] != state["baseline"]["rir_sha256"]:
        _fail("multi-epoch routes do not authorize RIR modification")
    before_main = [int(word, 16) for word in state["baseline"]["main_words"]]
    after_main = [int(word, 16) for word in capture["main_words"]]
    if stage["kind"].startswith("otp-"):
        if before_main == after_main:
            _fail("OTP epoch produced no MAIN image change")
        if any((after & before) != before for before, after in zip(before_main, after_main)):
            _fail("OTP epoch attempts to clear a MAIN bit")
    elif before_main != after_main:
        _fail("non-OTP epoch unexpectedly changed the MAIN image")
    if stage["kind"] != "signed-vbios-migration" and capture["vbios_sha256"] != state["baseline"]["vbios_sha256"]:
        _fail("VBIOS changed outside the signed migration epoch")
    if stage["kind"] == "signed-vbios-migration" and capture["vbios_sha256"] != state["target"]["target_vbios_sha256"]:
        _fail("post-cold VBIOS does not match the board-bound migration target")
    if stage["kind"] == "efi-driver-continuation":
        for key in ("main_sha256", "main_idv2", "rir_sha256", "device", "vbios_sha256"):
            if capture_map[key] != state["baseline"][key]:
                _fail(f"software continuation unexpectedly changed immutable state at {key}")
    new_state = copy.deepcopy(state)
    snapshot = _capture_snapshot(capture)
    snapshot["capture_sha256"] = capture_signature["artifact_sha256"]
    new_state["baseline"] = snapshot
    new_state["completed_epochs"].append({
        "index": stage["index"],
        "stage_id": stage["stage_id"],
        "kind": stage["kind"],
        "prior_state_sha256": prior_sha,
        "plan_sha256": receipt["plan_sha256"],
        "signed_receipt_sha256": receipt_signature["artifact_sha256"],
        "signed_capture_sha256": capture_signature["artifact_sha256"],
        "journal_sha256": receipt["journal_sha256"],
        "attestation_sha256": receipt["attestation_sha256"],
        "post_main_idv2": capture["main_idv2"],
        "post_device": capture["device"],
        "post_vbios_sha256": capture["vbios_sha256"],
        "functional_validation_manifest_sha256": None,
        "functional_validation_binding_sha256": None,
    })
    new_state["previous_state_sha256"] = prior_sha
    new_state["generation"] += 1
    new_state["current_stage_index"] += 1
    new_state["validation_pending"] = True
    new_state["route_complete"] = False
    new_state["next_epoch_execution_eligible"] = False
    new_state["execution_authorized"] = False
    new_state["hardware_access_performed"] = False
    validate_state(new_state)
    return new_state


def accept_epoch_validation(state_bytes, manifest_bytes, evidence_root):
    """Close the latest epoch's functional gate from a complete evidence tree.

    This is an offline evidence transition.  It neither upgrades
    ``physically_validated`` nor makes the next epoch execution-eligible.
    """
    state = load_canonical(state_bytes, ROUTE_STATE_SCHEMA)
    validate_state(state)
    if not state["validation_pending"] or not state["completed_epochs"]:
        _fail("route has no pending post-epoch functional validation")
    try:
        manifest = epoch_validation.load_manifest(manifest_bytes)
        report = epoch_validation.aggregate_manifest(
            manifest, raw_bytes=manifest_bytes, evidence_root=evidence_root
        )
    except (epoch_validation.EpochValidationError, OSError) as exc:
        raise EpochRouteError(f"functional validation bundle is invalid: {exc}") from exc
    if report["overall_status"] != "PASS" or not report["functional_validation_complete"]:
        _fail("functional validation bundle is not a closed all-pass epoch")
    latest = state["completed_epochs"][-1]
    previous_validation = (
        None if len(state["completed_epochs"]) == 1
        else state["completed_epochs"][-2]["functional_validation_manifest_sha256"]
    )
    expected = {
        "campaign_id": state["campaign_id"],
        "route_id": state["route_id"],
        "epoch_index": latest["index"],
        "epoch_label": latest["stage_id"],
    }
    for key, value in expected.items():
        if manifest[key] != value:
            _fail(f"functional validation differs from route at {key}")
    binding = manifest["state_binding"]
    expected_binding = {
        "main_idv2": state["baseline"]["main_idv2"],
        "main_sha256": state["baseline"]["main_sha256"],
        "rir_sha256": state["baseline"]["rir_sha256"],
        "capture_artifact_sha256": latest["signed_capture_sha256"],
        "cold_receipt_artifact_sha256": latest["signed_receipt_sha256"],
        "prior_epoch_validation_sha256": previous_validation,
    }
    if binding != expected_binding:
        _fail("functional validation state binding differs from the completed epoch")
    target = manifest["target"]
    expected_target = {
        "bdf": state["target"]["domain_bdf"],
        "vendor": "0x10de",
        "device": state["baseline"]["device"],
        "serial": state["target"]["serial"],
        "board_id": state["target"]["board_id"],
        "board_revision": state["target"]["board_revision"],
    }
    for key, value in expected_target.items():
        if target[key] != value:
            _fail(f"functional validation target differs from route at {key}")
    if manifest["cold_cycle"]["boot_id"] != state["baseline"]["boot_id"]:
        _fail("functional validation cold boot differs from the post-stage baseline")
    new_state = copy.deepcopy(state)
    new_state["completed_epochs"][-1][
        "functional_validation_manifest_sha256"
    ] = report["manifest_sha256"]
    new_state["completed_epochs"][-1][
        "functional_validation_binding_sha256"
    ] = report["epoch_binding_sha256"]
    new_state["validation_pending"] = False
    new_state["route_complete"] = (
        new_state["current_stage_index"] == len(new_state["stages"])
    )
    new_state["next_epoch_execution_eligible"] = False
    new_state["execution_authorized"] = False
    new_state["hardware_access_performed"] = False
    validate_state(new_state)
    return new_state, report


def inspect_state(state_bytes):
    state = load_canonical(state_bytes, ROUTE_STATE_SCHEMA)
    validate_state(state)
    next_stage = None if state["route_complete"] else state["stages"][state["current_stage_index"]]
    return {
        "schema": "170hx-xray-epoch-route-inspection-v2",
        "state_sha256": sha256_hex(state_bytes),
        "campaign_id": state["campaign_id"],
        "route_id": state["route_id"],
        "generation": state["generation"],
        "completed_epoch_count": len(state["completed_epochs"]),
        "validation_pending": state["validation_pending"],
        "route_complete": state["route_complete"],
        "next_stage": copy.deepcopy(next_stage),
        "baseline_main_idv2": state["baseline"]["main_idv2"],
        "baseline_device": state["baseline"]["device"],
        "baseline_vbios_sha256": state["baseline"]["vbios_sha256"],
        "next_epoch_execution_eligible": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }
