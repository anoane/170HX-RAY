# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline reference codec and approvals for a complete binary cold intent.

The wire grammar is a candidate for an independently reviewed kernel consumer.
This module has no hardware access, private-key operation, or execution authority.
In particular, caller-supplied clock, trust pin, and rollback floor are not a
trusted host service. A valid signature is not a physical or policy verdict.
"""

from __future__ import annotations

import base64
import binascii
import datetime
import hashlib
import struct
from collections.abc import Mapping, Sequence
from typing import Any, NoReturn

import xray_cold_intent_binary_core as core
import xray_cold_intent_v3 as cold
import xray_crypto as crypto

MAGIC = b"XRAYCIB1"
VERSION = 1
HEADER = struct.Struct("<8sHHIII32s")
MAX_BYTES = 1 << 20
MAX_DEPTH = 20
MAX_NODES = 50000
MAX_STRING = 4096
MAX_ARRAY = 2048
MAX_MAP = 64
MAX_KEY = 64
MAX_APPROVAL_BYTES = 1 << 16
APPROVAL_STATEMENT_SCHEMA = "170hx-xray-binary-cold-intent-approval-statement-v1"
DETACHED_APPROVAL_SCHEMA = "170hx-xray-detached-binary-cold-intent-approval-v1"
APPROVAL_DOMAIN = b"170HX-XRAY\0BINARY-COLD-INTENT-APPROVAL\0V1\0"


class BinaryColdIntentError(ValueError):
    """Malformed, noncanonical, or unauthenticated offline binary artifact."""


def _fail(message: str) -> NoReturn:
    raise BinaryColdIntentError(message)


def _u16(value: int) -> bytes:
    return struct.pack("<H", value)


def _u32(value: int) -> bytes:
    return struct.pack("<I", value)


def _encode_value(value: Any, depth: int, budget: list[int]) -> bytes:
    if depth > MAX_DEPTH:
        _fail("binary value nesting exceeds limit")
    budget[0] += 1
    if budget[0] > MAX_NODES:
        _fail("binary value count exceeds limit")
    if value is None:
        return b"\x00"
    if value is False:
        return b"\x01"
    if value is True:
        return b"\x02"
    if type(value) is int:
        if not 0 <= value < 1 << 63:
            _fail("binary integer is outside unsigned bounded range")
        return b"\x03" + struct.pack("<Q", value)
    if type(value) is str:
        if "\x00" in value:
            _fail("binary strings cannot contain NUL")
        try:
            raw = value.encode("utf-8", "strict")
        except UnicodeError as exc:
            raise BinaryColdIntentError("binary string is not UTF-8 encodable") from exc
        if len(raw) > MAX_STRING:
            _fail("binary string exceeds limit")
        return b"\x04" + _u32(len(raw)) + raw
    if type(value) is list:
        if len(value) > MAX_ARRAY:
            _fail("binary array exceeds limit")
        return (
            b"\x05"
            + _u16(len(value))
            + b"".join(_encode_value(item, depth + 1, budget) for item in value)
        )
    if type(value) is dict:
        if len(value) > MAX_MAP:
            _fail("binary map exceeds limit")
        result = bytearray(b"\x06" + _u16(len(value)))
        for key in sorted(value):
            if type(key) is not str:
                _fail("binary map key must be ASCII text")
            try:
                raw = key.encode("ascii", "strict")
            except UnicodeError as exc:
                raise BinaryColdIntentError("binary map key must be ASCII") from exc
            if not raw or len(raw) > MAX_KEY:
                _fail("binary map key length is invalid")
            if b"\x00" in raw:
                _fail("binary map key cannot contain NUL")
            result += bytes((len(raw),)) + raw
            result += _encode_value(value[key], depth + 1, budget)
        return bytes(result)
    _fail("binary value has an unsupported type")


class _Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.position = 0
        self.nodes = 0

    def take(self, count: int) -> bytes:
        end = self.position + count
        if end > len(self.data):
            _fail("truncated binary value")
        raw = self.data[self.position : end]
        self.position = end
        return raw

    def value(self, depth: int = 0) -> Any:
        if depth > MAX_DEPTH:
            _fail("binary value nesting exceeds limit")
        self.nodes += 1
        if self.nodes > MAX_NODES:
            _fail("binary value count exceeds limit")
        tag = self.take(1)[0]
        if tag == 0:
            return None
        if tag == 1:
            return False
        if tag == 2:
            return True
        if tag == 3:
            value = struct.unpack("<Q", self.take(8))[0]
            if value >= 1 << 63:
                _fail("binary integer exceeds bounded range")
            return value
        if tag == 4:
            size = struct.unpack("<I", self.take(4))[0]
            if size > MAX_STRING:
                _fail("binary string exceeds limit")
            try:
                value = self.take(size).decode("utf-8", "strict")
            except UnicodeError as exc:
                raise BinaryColdIntentError("binary string is not valid UTF-8") from exc
            if "\x00" in value:
                _fail("binary strings cannot contain NUL")
            return value
        if tag == 5:
            count = struct.unpack("<H", self.take(2))[0]
            if count > MAX_ARRAY:
                _fail("binary array exceeds limit")
            return [self.value(depth + 1) for _ in range(count)]
        if tag == 6:
            count = struct.unpack("<H", self.take(2))[0]
            if count > MAX_MAP:
                _fail("binary map exceeds limit")
            result = {}
            previous = b""
            for _ in range(count):
                size = self.take(1)[0]
                if not 0 < size <= MAX_KEY:
                    _fail("binary map key length is invalid")
                raw = self.take(size)
                if raw <= previous:
                    _fail("binary map keys are duplicate or out of order")
                if b"\x00" in raw:
                    _fail("binary map key cannot contain NUL")
                try:
                    key = raw.decode("ascii", "strict")
                except UnicodeError as exc:
                    raise BinaryColdIntentError("binary map key is not ASCII") from exc
                previous = raw
                result[key] = self.value(depth + 1)
            return result
        _fail("unknown binary value tag")


def _validated_document(value: Any) -> bytes:
    if type(value) is not dict:
        _fail("binary document root must be a map")
    try:
        document = crypto.canonical_json_bytes(value)
        cold.load_cold_intent(document)
    except (crypto.NativePlanError, cold.ColdIntentError) as exc:
        raise BinaryColdIntentError(f"cold intent is invalid: {exc}") from exc
    return document


def encode_binary_intent(intent_bytes: bytes) -> bytes:
    """Encode all v3 fields as a bounded canonical typed map plus fixed core."""
    try:
        value = cold.load_cold_intent(intent_bytes)
        _validate_cib1_document_times(value)
        fixed = core.encode_core_fixture(intent_bytes)
    except BinaryColdIntentError:
        raise
    except (cold.ColdIntentError, core.BinaryCoreError) as exc:
        raise BinaryColdIntentError(str(exc)) from exc
    record = _encode_value(value, 0, [0])
    if len(record) + len(fixed) + HEADER.size > MAX_BYTES:
        _fail("binary profile exceeds maximum length")
    payload = fixed + record
    header = HEADER.pack(
        MAGIC,
        VERSION,
        0,
        HEADER.size + len(payload),
        len(fixed),
        len(record),
        hashlib.sha256(payload).digest(),
    )
    output = header + payload
    decode_binary_intent(output)
    return output


def decode_binary_intent(data: bytes) -> dict[str, Any]:
    """Independently parse, re-encode, and semantically validate all fields."""
    if type(data) is not bytes or not HEADER.size <= len(data) <= MAX_BYTES:
        _fail("binary profile length is invalid")
    magic, version, flags, total, fixed_len, record_len, digest = HEADER.unpack_from(
        data
    )
    if (magic, version, flags, total, fixed_len, record_len) != (
        MAGIC,
        VERSION,
        0,
        len(data),
        core.TOTAL_BYTES,
        len(data) - HEADER.size - core.TOTAL_BYTES,
    ):
        _fail("binary profile header is not canonical")
    payload = data[HEADER.size :]
    if hashlib.sha256(payload).digest() != digest:
        _fail("binary profile payload digest differs")
    fixed_bytes = payload[:fixed_len]
    record_bytes = payload[fixed_len:]
    try:
        fixed = core.decode_core_fixture(fixed_bytes)
    except core.BinaryCoreError as exc:
        raise BinaryColdIntentError(str(exc)) from exc
    reader = _Reader(record_bytes)
    value = reader.value()
    if reader.position != len(record_bytes):
        _fail("trailing bytes follow binary document")
    if type(value) is not dict or _encode_value(value, 0, [0]) != record_bytes:
        _fail("binary document is not canonical")
    document = _validated_document(value)
    _validate_cib1_document_times(value)
    if hashlib.sha256(document).hexdigest() != fixed["source_intent_sha256"]:
        _fail("fixed core differs from complete binary document")
    try:
        expected_fixed = core.encode_core_fixture(document)
    except core.BinaryCoreError as exc:
        raise BinaryColdIntentError(str(exc)) from exc
    if expected_fixed != fixed_bytes:
        _fail("fixed core does not equal complete document projection")
    try:
        result = cold.validate_cold_intent(value)
    except cold.ColdIntentError as exc:
        raise BinaryColdIntentError(f"cold intent is invalid: {exc}") from exc
    return {
        "schema": "170hx-xray-binary-cold-intent-v1",
        "binary_sha256": hashlib.sha256(data).hexdigest(),
        "binary_size_bytes": len(data),
        "source_intent_sha256": fixed["source_intent_sha256"],
        "intent": value,
        "typed_replay_verified": result["typed_replay_verified"],
        "transaction_kind": result["transaction_kind"],
        "complete_main_rir_verified": True,
        "exact_bindings_verified": True,
        "execution_eligible": False,
        "physically_validated": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def _utc(value: str, label: str) -> datetime.datetime:
    try:
        return crypto._cib1_timestamp(value, label)
    except crypto.NativePlanError as exc:
        raise BinaryColdIntentError(str(exc)) from exc


def _validate_cib1_document_times(value: dict[str, Any]) -> None:
    """Keep signed v3 typed dates within the unlinked C wire grammar."""
    _utc(value["created_utc"], "intent creation")
    _utc(value["target"]["state"]["captured_utc"], "cold capture")
    _utc(value["validity"]["not_before_utc"], "validity start")
    _utc(value["validity"]["expires_utc"], "validity expiry")


def _digest(value: Any, label: str) -> str:
    try:
        return crypto._digest(value, label)
    except crypto.NativePlanError as exc:
        raise BinaryColdIntentError(str(exc)) from exc


def _bounded_text(value: Any, label: str) -> None:
    if type(value) is not str or not value:
        _fail(f"{label} must be nonempty text")
    if "\x00" in value:
        _fail(f"{label} cannot contain NUL")
    try:
        size = len(value.encode("utf-8", "strict"))
    except UnicodeError as exc:
        raise BinaryColdIntentError(f"{label} is not valid Unicode") from exc
    if size > 256:
        _fail(f"{label} exceeds 256 UTF-8 bytes")


def _approval_statement(statement: Any) -> None:
    try:
        crypto._object(
            statement,
            "$approval",
            (
                "schema",
                "signature_algorithm",
                "trust_domain",
                "policy_id",
                "policy_sha256",
                "minimum_trust_epoch",
                "binary_schema",
                "binary_sha256",
                "binary_size_bytes",
                "source_intent_sha256",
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
    except crypto.NativePlanError as exc:
        raise BinaryColdIntentError(str(exc)) from exc
    if (
        statement["schema"],
        statement["signature_algorithm"],
        statement["binary_schema"],
        statement["decision"],
    ) != (
        APPROVAL_STATEMENT_SCHEMA,
        "Ed25519",
        "170hx-xray-binary-cold-intent-v1",
        "approve-reviewed-binary-cold-intent-v1",
    ):
        _fail("binary approval schema, algorithm, or decision is invalid")
    if statement["role"] not in crypto.REQUIRED_APPROVAL_ROLES:
        _fail("binary approval role is invalid")
    for key in ("policy_sha256", "binary_sha256", "source_intent_sha256"):
        _digest(statement[key], key)
    for key in (
        "trust_domain",
        "policy_id",
        "campaign_id",
        "transaction_kind",
        "principal_id",
    ):
        _bounded_text(statement[key], f"binary approval field {key}")
    if (
        type(statement["key_id"]) is not str
        or crypto.KEY_ID_RE.fullmatch(statement["key_id"]) is None
    ):
        _fail("binary approval key ID is invalid")
    for key, bound in (
        ("minimum_trust_epoch", 1 << 63),
        ("binary_size_bytes", MAX_BYTES + 1),
        ("epoch_index", 1 << 31),
    ):
        value = statement[key]
        if type(value) is not int or not 0 <= value < bound:
            _fail(f"binary approval {key} is out of range")
    if statement["binary_size_bytes"] < HEADER.size:
        _fail("binary approval size is too small")
    if _utc(statement["signed_at_utc"], "approval signing") >= _utc(
        statement["approval_expires_utc"], "approval expiry"
    ):
        _fail("binary approval expiry must follow signature")
    evidence = statement["review_evidence"]
    if type(evidence) is not list or not 1 <= len(evidence) <= 64:
        _fail("binary approval requires review evidence")
    for index, item in enumerate(evidence):
        try:
            crypto._object(
                item,
                f"review_evidence[{index}]",
                ("media_type", "sha256", "size_bytes"),
            )
            crypto._string(item["media_type"], "media_type")
            _bounded_text(item["media_type"], "review evidence media type")
            crypto._digest(item["sha256"], "sha256")
            crypto._integer(item["size_bytes"], "size_bytes", 1, 1 << 40)
        except crypto.NativePlanError as exc:
            raise BinaryColdIntentError(str(exc)) from exc
    if len(crypto.canonical_json_bytes(statement)) > MAX_APPROVAL_BYTES - 256:
        _fail("approval statement exceeds bounded size")


def approval_signing_preimage(statement: Mapping[str, Any]) -> bytes:
    """Binary-only domain, disjoint from all native-plan and v3 JSON domains."""
    _approval_statement(statement)
    canonical = crypto.canonical_json_bytes(statement)
    return APPROVAL_DOMAIN + struct.pack(">Q", len(canonical)) + canonical


def make_approval_statement(
    binary_bytes: bytes,
    role: str,
    principal_id: str,
    key_id: str,
    signed_at_utc: str,
    approval_expires_utc: str,
    review_evidence: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    if (
        isinstance(review_evidence, (bytes, str))
        or not isinstance(review_evidence, Sequence)
        or not 1 <= len(review_evidence) <= 64
    ):
        _fail("review evidence sequence must contain 1..64 items")
    decoded = decode_binary_intent(binary_bytes)
    intent = decoded["intent"]
    policy = intent["authorization_policy"]
    statement = {
        "schema": APPROVAL_STATEMENT_SCHEMA,
        "signature_algorithm": "Ed25519",
        "trust_domain": policy["trust_domain"],
        "policy_id": policy["policy_id"],
        "policy_sha256": policy["policy_sha256"],
        "minimum_trust_epoch": policy["minimum_trust_epoch"],
        "binary_schema": decoded["schema"],
        "binary_sha256": decoded["binary_sha256"],
        "binary_size_bytes": len(binary_bytes),
        "source_intent_sha256": decoded["source_intent_sha256"],
        "campaign_id": intent["campaign"]["campaign_id"],
        "epoch_index": intent["campaign"]["epoch_index"],
        "transaction_kind": decoded["transaction_kind"],
        "role": role,
        "decision": "approve-reviewed-binary-cold-intent-v1",
        "principal_id": principal_id,
        "key_id": key_id,
        "signed_at_utc": signed_at_utc,
        "approval_expires_utc": approval_expires_utc,
        "review_evidence": list(review_evidence),
    }
    _approval_statement(statement)
    if _utc(signed_at_utc, "approval signing") < _utc(
        intent["created_utc"], "intent creation"
    ):
        _fail("binary approval predates intent")
    if _utc(approval_expires_utc, "approval expiry") > _utc(
        intent["validity"]["expires_utc"], "intent expiry"
    ):
        _fail("binary approval outlives intent")
    return statement


def assemble_detached_approval(
    statement: Mapping[str, Any], signature: bytes
) -> dict[str, Any]:
    """Assemble externally produced signature bytes; no signer lives here."""
    _approval_statement(statement)
    if type(signature) is not bytes or len(signature) != 64:
        _fail("Ed25519 signature must be 64 bytes")
    return {
        "schema": DETACHED_APPROVAL_SCHEMA,
        "signature_algorithm": "Ed25519",
        "statement": dict(statement),
        "signature_base64": base64.b64encode(signature).decode("ascii"),
    }


def _load_detached(data: bytes) -> tuple[Mapping[str, Any], bytes]:
    if type(data) is not bytes or len(data) > MAX_APPROVAL_BYTES:
        _fail("detached approval exceeds bounded size")
    try:
        envelope = crypto.load_canonical_json(data, DETACHED_APPROVAL_SCHEMA)
        crypto._object(
            envelope,
            "$detached",
            ("schema", "signature_algorithm", "statement", "signature_base64"),
        )
    except crypto.NativePlanError as exc:
        raise BinaryColdIntentError(str(exc)) from exc
    if envelope["signature_algorithm"] != "Ed25519":
        _fail("detached approval algorithm is invalid")
    statement = envelope["statement"]
    _approval_statement(statement)
    try:
        signature = base64.b64decode(envelope["signature_base64"], validate=True)
    except (TypeError, ValueError, binascii.Error) as exc:
        raise BinaryColdIntentError(
            "detached approval signature is not base64"
        ) from exc
    if (
        len(signature) != 64
        or base64.b64encode(signature).decode("ascii") != envelope["signature_base64"]
    ):
        _fail("detached approval signature is not canonical")
    return statement, signature


def verify_approved_binary(
    binary_bytes: bytes,
    approval_documents: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    *,
    now: datetime.datetime,
    minimum_seen_epoch: int,
) -> dict[str, Any]:
    """Offline crypto/policy consistency only; never execution eligibility."""
    decoded = decode_binary_intent(binary_bytes)
    intent = decoded["intent"]
    if (
        type(approval_documents) not in (list, tuple)
        or len(approval_documents) != 2
        or any(type(item) is not bytes for item in approval_documents)
    ):
        _fail("exactly two detached binary approvals are required")
    if type(root_bytes) is not bytes or type(keyset_bytes) is not bytes:
        _fail("trust documents must be immutable bytes")
    if len(root_bytes) > MAX_APPROVAL_BYTES or len(keyset_bytes) > MAX_BYTES:
        _fail("trust documents exceed bounded size")
    if type(minimum_seen_epoch) is not int or not 0 <= minimum_seen_epoch < 1 << 63:
        _fail("caller-supplied rollback floor is invalid")
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        _fail("caller-supplied verification time must be timezone aware")
    moment = now.astimezone(datetime.timezone.utc)  # noqa: UP017 -- Python 3.9
    pin = _digest(trusted_root_sha256, "trusted root pin")
    if hashlib.sha256(root_bytes).hexdigest() != pin:
        _fail("trust root differs from supplied pin")
    try:
        root = crypto.load_canonical_json(root_bytes, crypto.TRUST_ROOT_SCHEMA)
        keyset = crypto.load_canonical_json(keyset_bytes, crypto.TRUST_KEYSET_SCHEMA)
        crypto.validate_trust_root(root)
        crypto.validate_trust_keyset(keyset)
    except crypto.NativePlanError as exc:
        raise BinaryColdIntentError(str(exc)) from exc
    if (
        root["trust_domain"] != keyset["trust_domain"]
        or root["trusted_keyset_sha256"] != hashlib.sha256(keyset_bytes).hexdigest()
    ):
        _fail("keyset differs from pinned trust root")
    if keyset["epoch"] < max(root["minimum_keyset_epoch"], minimum_seen_epoch):
        _fail("keyset epoch rollback")
    for label, item in (("root", root), ("keyset", keyset)):
        if (
            not _utc(item["valid_from_utc"], label + " start")
            <= moment
            < _utc(item["expires_utc"], label + " expiry")
        ):
            _fail(label + " is outside validity interval")
    policy = intent["authorization_policy"]
    if (
        policy["trust_domain"] != keyset["trust_domain"]
        or keyset["epoch"] < policy["minimum_trust_epoch"]
    ):
        _fail("binary policy trust domain or epoch differs")
    matches = [
        item for item in keyset["policies"] if item["policy_id"] == policy["policy_id"]
    ]
    if len(matches) != 1 or matches[0]["policy_sha256"] != policy["policy_sha256"]:
        _fail("binary policy is not exactly trusted")
    if (
        not _utc(intent["validity"]["not_before_utc"], "intent start")
        <= moment
        < _utc(intent["validity"]["expires_utc"], "intent expiry")
    ):
        _fail("binary intent is outside validity interval")
    keys = {item["key_id"]: item for item in keyset["keys"]}
    revoked = {item["key_id"]: item for item in keyset["revocations"]}
    verified = {}
    for raw in approval_documents:
        statement, signature = _load_detached(raw)
        role = statement["role"]
        if role in verified:
            _fail("duplicate approval role")
        key = keys.get(statement["key_id"])
        if (
            key is None
            or key["principal_id"] != statement["principal_id"]
            or role not in key["roles"]
        ):
            _fail("binary approval key, principal, or role is not trusted")
        try:
            der = base64.b64decode(key["spki_der_base64"], validate=True)
            crypto.verify_ed25519_spki_der(
                der, approval_signing_preimage(statement), signature
            )
        except (TypeError, ValueError, binascii.Error, crypto.NativePlanError) as exc:
            raise BinaryColdIntentError(f"Ed25519 verification failed: {exc}") from exc
        expected = {
            "trust_domain": policy["trust_domain"],
            "policy_id": policy["policy_id"],
            "policy_sha256": policy["policy_sha256"],
            "minimum_trust_epoch": policy["minimum_trust_epoch"],
            "binary_schema": decoded["schema"],
            "binary_sha256": decoded["binary_sha256"],
            "binary_size_bytes": len(binary_bytes),
            "source_intent_sha256": decoded["source_intent_sha256"],
            "campaign_id": intent["campaign"]["campaign_id"],
            "epoch_index": intent["campaign"]["epoch_index"],
            "transaction_kind": decoded["transaction_kind"],
        }
        if any(statement[field] != value for field, value in expected.items()):
            _fail("approval differs from exact binary or signed policy")
        signed = _utc(statement["signed_at_utc"], "approval signed")
        expiry = _utc(statement["approval_expires_utc"], "approval expiry")
        key_start = _utc(key["not_before_utc"], "key start")
        key_end = _utc(key["expires_utc"], "key end")
        if not (
            key_start <= signed < key_end
            and key_start <= moment < key_end
            and _utc(root["valid_from_utc"], "root start")
            <= signed
            < _utc(root["expires_utc"], "root expiry")
            and _utc(keyset["valid_from_utc"], "keyset start")
            <= signed
            < _utc(keyset["expires_utc"], "keyset expiry")
            and _utc(intent["created_utc"], "intent creation")
            <= signed
            <= moment
            < expiry
            <= _utc(intent["validity"]["expires_utc"], "intent expiry")
        ):
            _fail("approval, key, policy, or supplied time is inconsistent")
        revocation = revoked.get(statement["key_id"])
        if revocation is not None and moment >= _utc(
            revocation["effective_utc"], "revocation"
        ):
            _fail("binary approval key is revoked")
        verified[role] = {
            "principal_id": statement["principal_id"],
            "key_id": statement["key_id"],
            "approval_sha256": hashlib.sha256(raw).hexdigest(),
        }
    if set(verified) != set(crypto.REQUIRED_APPROVAL_ROLES):
        _fail("author and independent reviewer approvals are required")
    if (
        len({item["principal_id"] for item in verified.values()}) != 2
        or len({item["key_id"] for item in verified.values()}) != 2
    ):
        _fail("author and reviewer must be distinct principals and keys")
    return {
        "schema": "170hx-xray-binary-cold-intent-verification-v1",
        "binary_sha256": decoded["binary_sha256"],
        "trust_root_sha256": pin,
        "trust_keyset_sha256": hashlib.sha256(keyset_bytes).hexdigest(),
        "trust_keyset_epoch": keyset["epoch"],
        "approval_bindings": verified,
        "typed_replay_consistency_verified": True,
        "cryptographic_validity": True,
        "independent_approval": True,
        "caller_supplied_trust_inputs": True,
        "trusted_identity_verified": False,
        "persistent_rollback_floor_verified": False,
        "trusted_execution_time_verified": False,
        "cold_capture_bytes_verified": False,
        "execution_eligible": False,
        "physically_validated": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }
