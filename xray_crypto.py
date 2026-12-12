#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Authenticated, non-executing native-plan primitives for 170HX-XRAY.

This module authenticates immutable intent.  It does not access hardware,
possess private keys, authorize itself, or expose an OTP/MMIO operation.  A
valid signature is kept orthogonal to semantic correctness, independent
review, operational authorization, and exact-current execution eligibility.
"""

from __future__ import print_function

import base64
import binascii
import copy
import datetime
import hashlib
import json
import re
import struct
from typing import Any, Dict, List


NATIVE_PLAN_SCHEMA = "170hx-xray-native-plan-v1"
APPROVAL_STATEMENT_SCHEMA = "170hx-xray-plan-approval-statement-v1"
DETACHED_APPROVAL_SCHEMA = "170hx-xray-detached-plan-approval-v1"
TRUST_ROOT_SCHEMA = "170hx-xray-trust-root-v1"
TRUST_KEYSET_SCHEMA = "170hx-xray-trust-keyset-v1"
CANONICALIZATION = "xray-ascii-integer-json-v1"
APPROVAL_DOMAIN = b"170HX-XRAY\0NATIVE-PLAN-APPROVAL\0V1\0"
IDV2_DOMAIN = b"GA100-OTP-state-v2\0"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
KEY_ID_RE = re.compile(r"^ed25519-spki-sha256:([0-9a-f]{64})$")
BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
HEX_WORD_RE = re.compile(r"^0x[0-9a-f]{8}$")
HEX_U16_RE = re.compile(r"^0x[0-9a-f]{4}$")
HEX_U8_RE = re.compile(r"^0x[0-9a-f]{2}$")
REQUIRED_APPROVAL_ROLES = ("author", "independent-reviewer")
REQUIRED_TOOLCHAIN_ROLES = frozenset((
    "plan-compiler", "semantic-verifier", "execution-frontend",
    "kernel-executor", "glitch-adapter-host", "adapter-firmware",
    "waveform-compiler",
))
_CIB1_TIMESTAMP_RE = re.compile(
    r"^(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{8}|"
    r"[0-9]{4}-W[0-9]{2}-[0-9]|[0-9]{4}W[0-9]{3})"
    r"[T _](?P<hour>[0-9]{2})"
    r"(?:(?P<minute_separator>:?)(?P<minute>[0-9]{2})"
    r"(?:(?P<second_separator>:?)(?P<second>[0-9]{2})"
    r"(?P<fraction>[.,][0-9]+)?)?)?"
    r"(?P<zone>Z|[+-][0-9]{2}(?::?[0-9]{2}"
    r"(?::[0-9]{2}(?:[.,][0-9]+)?)?)?)$"
)
_CIB1_ZONE_RE = re.compile(
    r"^(?P<sign>[+-])(?P<hour>[0-9]{2})"
    r"(?:(?::?)(?P<minute>[0-9]{2})"
    r"(?::(?P<second>[0-9]{2})(?P<fraction>[.,][0-9]+)?)?)?$"
)
_PARTIAL_TIME_FRACTION_RE = re.compile(
    r"^[0-9W-]+[T _][0-9]{2}(?::[0-9]{2})?[.,][0-9]+"
)


class NativePlanError(Exception):
    """Strict schema, canonicalization, cryptographic, or policy failure."""


def _reject_float(value):
    raise NativePlanError("floating-point values are forbidden: %s" % value)


def _reject_constant(value):
    raise NativePlanError("non-finite JSON constants are forbidden: %s" % value)


def _without_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise NativePlanError("duplicate JSON key: %r" % key)
        result[key] = value
    return result


def _validate_json_value(value, path="$", keys_must_be_ascii=True):
    if value is None or isinstance(value, (str, bool)):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float):
        raise NativePlanError("%s contains a floating-point value" % path)
    if isinstance(value, list):
        for index, item in enumerate(value):
            _validate_json_value(item, "%s[%d]" % (path, index), keys_must_be_ascii)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise NativePlanError("%s has a non-string key" % path)
            if keys_must_be_ascii:
                try:
                    key.encode("ascii")
                except UnicodeEncodeError as exc:
                    raise NativePlanError("%s has a non-ASCII key %r" % (path, key)) from exc
            _validate_json_value(item, "%s.%s" % (path, key), keys_must_be_ascii)
        return
    raise NativePlanError("%s contains unsupported JSON type %s" % (path, type(value).__name__))


def strict_json_loads(data):
    """Load canonical-language JSON while rejecting duplicates and floats."""
    if isinstance(data, bytes):
        try:
            text = data.decode("ascii", errors="strict")
        except UnicodeError as exc:
            raise NativePlanError("canonical JSON must be ASCII") from exc
    elif isinstance(data, str):
        try:
            data.encode("ascii")
        except UnicodeError as exc:
            raise NativePlanError("canonical JSON must be ASCII") from exc
        text = data
    else:
        raise NativePlanError("JSON input must be bytes or text")
    try:
        value = json.loads(
            text,
            object_pairs_hook=_without_duplicates,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except NativePlanError:
        raise
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise NativePlanError("invalid JSON: %s" % exc) from exc
    _validate_json_value(value)
    return value


def canonical_json_bytes(value):
    """Return the sole signed JSON representation."""
    _validate_json_value(value)
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
            allow_nan=False,
        ).encode("ascii")
    except (TypeError, ValueError) as exc:
        raise NativePlanError("value cannot be canonicalized: %s" % exc) from exc


def load_canonical_json(data, expected_schema=None):
    value = strict_json_loads(data)
    canonical = canonical_json_bytes(value)
    raw = data.encode("ascii") if isinstance(data, str) else data
    if raw != canonical:
        raise NativePlanError("stored JSON bytes are not canonical %s" % CANONICALIZATION)
    if expected_schema is not None:
        if not isinstance(value, dict) or "schema" not in value:
            raise NativePlanError("canonical JSON root must contain a schema")
        if value["schema"] != expected_schema:
            raise NativePlanError(
                "schema must be %s, got %r" % (expected_schema, value["schema"])
            )
    return value


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _object(value, path, required=(), optional=()):
    if not isinstance(value, dict):
        raise NativePlanError("%s must be an object" % path)
    allowed = set(required) | set(optional)
    missing = sorted(set(required) - set(value))
    extra = sorted(set(value) - allowed)
    if missing or extra:
        raise NativePlanError("%s key mismatch; missing=%s extra=%s" % (path, missing, extra))
    return value


def _string(value, path, nonempty=True):
    if not isinstance(value, str) or (nonempty and not value):
        raise NativePlanError("%s must be %sa string" % (path, "a non-empty " if nonempty else ""))
    return value


def _integer(value, path, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise NativePlanError("%s must be an integer" % path)
    if minimum is not None and value < minimum:
        raise NativePlanError("%s must be >= %d" % (path, minimum))
    if maximum is not None and value > maximum:
        raise NativePlanError("%s must be <= %d" % (path, maximum))
    return value


def _boolean(value, path):
    if not isinstance(value, bool):
        raise NativePlanError("%s must be boolean" % path)
    return value


def _digest(value, path, nullable=False):
    if nullable and value is None:
        return None
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise NativePlanError("%s must be lowercase SHA-256 hex" % path)
    return value


def _fraction_microseconds(value):
    """Use the first six decimal places, as Python 3.15 and CIB1 do."""
    if not value:
        return 0
    return int(value[1:7].ljust(6, "0"))


def _cib1_supported_timestamp(value):
    """Parse the explicit CIB1 subset consistently on Python 3.9 and newer.

    This extends older Python runtimes to the same basic/week dates, basic
    times, and fractional timezone seconds used by the unlinked C parser. Other
    ``fromisoformat`` spellings retain their historical Python behavior;
    this function grants no kernel or hardware authority.
    """
    match = _CIB1_TIMESTAMP_RE.fullmatch(value)
    if match is None:
        return None
    if match.group("second") is not None and (
        match.group("minute_separator") != match.group("second_separator")
    ):
        raise ValueError("mixed basic and extended time separators")
    date_text = match.group("date")
    if "W" in date_text:
        if "-" in date_text:
            year, week, weekday = (
                int(date_text[:4]), int(date_text[6:8]), int(date_text[9])
            )
        else:
            year, week, weekday = (
                int(date_text[:4]), int(date_text[5:7]), int(date_text[7])
            )
        calendar_date = datetime.date.fromisocalendar(year, week, weekday)
    elif "-" in date_text:
        calendar_date = datetime.date(
            int(date_text[:4]), int(date_text[5:7]), int(date_text[8:10])
        )
    else:
        calendar_date = datetime.date(
            int(date_text[:4]), int(date_text[4:6]), int(date_text[6:8])
        )
    zone_text = match.group("zone")
    if zone_text == "Z":
        zone = datetime.timezone.utc
    else:
        offset_match = _CIB1_ZONE_RE.fullmatch(zone_text)
        if offset_match is None:
            raise ValueError("invalid timezone offset")
        hours = int(offset_match.group("hour"))
        minutes = int(offset_match.group("minute") or "0")
        seconds = int(offset_match.group("second") or "0")
        if hours > 23 or minutes > 59 or seconds > 59:
            raise ValueError("timezone offset is out of range")
        delta = datetime.timedelta(
            hours=hours,
            minutes=minutes,
            seconds=seconds,
            microseconds=_fraction_microseconds(offset_match.group("fraction")),
        )
        if offset_match.group("sign") == "-":
            delta = -delta
        zone = datetime.timezone(delta)
    return datetime.datetime(
        calendar_date.year,
        calendar_date.month,
        calendar_date.day,
        int(match.group("hour")),
        int(match.group("minute") or "0"),
        int(match.group("second") or "0"),
        _fraction_microseconds(match.group("fraction")),
        tzinfo=zone,
    )


def _cib1_timestamp(value, path):
    """Use only the timestamp grammar shared with the CIB1 wire parser."""
    _string(value, path)
    try:
        parsed = _cib1_supported_timestamp(value)
        if parsed is None:
            raise ValueError("unsupported CIB1 timestamp spelling")
        return parsed.astimezone(datetime.timezone.utc)
    except (OverflowError, ValueError) as exc:
        raise NativePlanError("%s must be a CIB1 UTC timestamp" % path) from exc


def _timestamp(value, path):
    _string(value, path)
    # Python 3.9 accepts a six-place fraction after only an hour or minute,
    # but Python 3.15 and CIB1 reject it. Reject it on every runtime before
    # falling back to the interpreter's broader ISO parser.
    if _PARTIAL_TIME_FRACTION_RE.match(value):
        raise NativePlanError("%s must be ISO-8601" % path)
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = _cib1_supported_timestamp(value)
        if parsed is None:
            parsed = datetime.datetime.fromisoformat(normalized)
    except (OverflowError, ValueError) as exc:
        raise NativePlanError("%s must be ISO-8601" % path) from exc
    if parsed.tzinfo is None:
        raise NativePlanError("%s must carry an explicit timezone" % path)
    try:
        return parsed.astimezone(datetime.timezone.utc)
    except OverflowError as exc:
        raise NativePlanError("%s is outside supported UTC range" % path) from exc


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


def _word(value, path):
    if not isinstance(value, str) or HEX_WORD_RE.fullmatch(value) is None:
        raise NativePlanError("%s must be lowercase fixed-width 0xXXXXXXXX" % path)
    return int(value, 16)


def _words(values, count, path):
    if not isinstance(values, list) or len(values) != count:
        raise NativePlanError("%s must contain exactly %d words" % (path, count))
    return [_word(value, "%s[%d]" % (path, index)) for index, value in enumerate(values)]


def packed_u32le_sha256(words):
    if any(isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFFFFFF
           for value in words):
        raise NativePlanError("packed hash input contains a non-u32 value")
    return sha256_hex(struct.pack("<%dI" % len(words), *words))


def state_id_v2(words):
    if len(words) != 512:
        raise NativePlanError("IDV2 requires exactly 512 words")
    return sha256_hex(IDV2_DOMAIN + struct.pack("<512I", *words))


def _validate_plane(plane, name, count):
    required = (
        "encoding", "word_count", "pre_words", "post_words", "pre_sha256",
        "post_sha256",
    )
    optional = ("pre_idv2", "post_idv2", "required_unchanged")
    _object(plane, "$.planes.%s" % name, required, optional)
    if plane["encoding"] != "u32le":
        raise NativePlanError("%s plane encoding must be u32le" % name)
    if _integer(plane["word_count"], "$.planes.%s.word_count" % name) != count:
        raise NativePlanError("%s plane word_count must be %d" % (name, count))
    pre = _words(plane["pre_words"], count, "$.planes.%s.pre_words" % name)
    post = _words(plane["post_words"], count, "$.planes.%s.post_words" % name)
    pre_hash = packed_u32le_sha256(pre)
    post_hash = packed_u32le_sha256(post)
    if _digest(plane["pre_sha256"], "$.planes.%s.pre_sha256" % name) != pre_hash:
        raise NativePlanError("%s pre_sha256 mismatch" % name)
    if _digest(plane["post_sha256"], "$.planes.%s.post_sha256" % name) != post_hash:
        raise NativePlanError("%s post_sha256 mismatch" % name)
    if name == "main":
        if "pre_idv2" not in plane or "post_idv2" not in plane:
            raise NativePlanError("MAIN plane requires pre_idv2 and post_idv2")
        if _digest(plane["pre_idv2"], "$.planes.main.pre_idv2") != state_id_v2(pre):
            raise NativePlanError("MAIN pre_idv2 mismatch")
        if _digest(plane["post_idv2"], "$.planes.main.post_idv2") != state_id_v2(post):
            raise NativePlanError("MAIN post_idv2 mismatch")
    elif "pre_idv2" in plane or "post_idv2" in plane:
        raise NativePlanError("RIR plane must not carry MAIN IDV2 fields")
    if "required_unchanged" in plane:
        _boolean(plane["required_unchanged"], "$.planes.%s.required_unchanged" % name)
        if plane["required_unchanged"] and pre != post:
            raise NativePlanError("%s is marked required_unchanged but differs" % name)
    return pre, post


def _validate_pci(pci):
    required = (
        "domain_bdf", "vendor", "device", "revision", "subsystem_vendor",
        "subsystem_device", "pci_class",
    )
    _object(pci, "$.target.pci", required)
    if not isinstance(pci["domain_bdf"], str) or BDF_RE.fullmatch(pci["domain_bdf"]) is None:
        raise NativePlanError("target PCI BDF must be canonical lowercase")
    for key in ("vendor", "device", "subsystem_vendor", "subsystem_device"):
        if not isinstance(pci[key], str) or HEX_U16_RE.fullmatch(pci[key]) is None:
            raise NativePlanError("target.pci.%s must be 0xXXXX" % key)
    if not isinstance(pci["revision"], str) or HEX_U8_RE.fullmatch(pci["revision"]) is None:
        raise NativePlanError("target.pci.revision must be 0xXX")
    if not isinstance(pci["pci_class"], str) or re.fullmatch(r"^0x[0-9a-f]{6}$", pci["pci_class"]) is None:
        raise NativePlanError("target.pci.pci_class must be 0xXXXXXX")


def _nullable_string(value, path):
    if value is not None:
        _string(value, path)


def _validate_target(target, main_pre, rir_pre):
    required = (
        "pci", "physical_path", "helper", "state", "card",
        "expected_post_identity", "allowed_identity_changes",
    )
    _object(target, "$.target", required)
    _validate_pci(target["pci"])
    _string(target["physical_path"], "$.target.physical_path")
    helper_keys = (
        "abi", "module_generation", "build_id", "sha256",
        "capture_transaction_id",
    )
    _object(target["helper"], "$.target.helper", helper_keys)
    _integer(target["helper"]["abi"], "$.target.helper.abi", 1)
    _string(target["helper"]["module_generation"], "$.target.helper.module_generation")
    _string(target["helper"]["build_id"], "$.target.helper.build_id")
    _digest(target["helper"]["sha256"], "$.target.helper.sha256")
    _string(target["helper"]["capture_transaction_id"], "$.target.helper.capture_transaction_id")
    state_keys = (
        "main_idv2", "main_sha256", "rir_sha256", "capture_sha256",
        "captured_utc",
    )
    _object(target["state"], "$.target.state", state_keys)
    if _digest(target["state"]["main_idv2"], "$.target.state.main_idv2") != state_id_v2(main_pre):
        raise NativePlanError("target state MAIN IDV2 differs from plane pre-image")
    if _digest(target["state"]["main_sha256"], "$.target.state.main_sha256") != packed_u32le_sha256(main_pre):
        raise NativePlanError("target state MAIN hash differs from plane pre-image")
    if _digest(target["state"]["rir_sha256"], "$.target.state.rir_sha256") != packed_u32le_sha256(rir_pre):
        raise NativePlanError("target state RIR hash differs from plane pre-image")
    _digest(target["state"]["capture_sha256"], "$.target.state.capture_sha256")
    captured = _timestamp(target["state"]["captured_utc"], "$.target.state.captured_utc")
    card_keys = (
        "gpu_uuid", "serial", "board_id", "board_revision", "vbios_version",
        "vbios_sha256", "spi_rom_sha256", "availability",
    )
    _object(target["card"], "$.target.card", card_keys)
    for key in ("gpu_uuid", "serial", "board_id", "board_revision", "vbios_version"):
        _nullable_string(target["card"][key], "$.target.card.%s" % key)
    for key in ("vbios_sha256", "spi_rom_sha256"):
        _digest(target["card"][key], "$.target.card.%s" % key, nullable=True)
    if not isinstance(target["card"]["availability"], dict):
        raise NativePlanError("target.card.availability must be an object")
    _validate_json_value(target["card"]["availability"], "$.target.card.availability")
    if not isinstance(target["expected_post_identity"], dict):
        raise NativePlanError("target.expected_post_identity must be an object")
    _validate_json_value(target["expected_post_identity"], "$.target.expected_post_identity")
    if not isinstance(target["allowed_identity_changes"], list) or any(
        not isinstance(value, str) or not value for value in target["allowed_identity_changes"]
    ):
        raise NativePlanError("target.allowed_identity_changes must be a string list")
    if len(set(target["allowed_identity_changes"])) != len(target["allowed_identity_changes"]):
        raise NativePlanError("target.allowed_identity_changes contains duplicates")
    return captured


def _validate_toolchain(items):
    if not isinstance(items, list) or not items:
        raise NativePlanError("toolchain must be a non-empty list")
    roles = set()
    keys = ("role", "name", "version", "sha256", "size_bytes", "abi", "build_id")
    for index, item in enumerate(items):
        path = "$.toolchain[%d]" % index
        _object(item, path, keys)
        role = _string(item["role"], path + ".role")
        if role in roles:
            raise NativePlanError("duplicate toolchain role %s" % role)
        roles.add(role)
        _string(item["name"], path + ".name")
        _string(item["version"], path + ".version")
        _digest(item["sha256"], path + ".sha256")
        _integer(item["size_bytes"], path + ".size_bytes", 1)
        _nullable_string(item["abi"], path + ".abi")
        _nullable_string(item["build_id"], path + ".build_id")
    missing = sorted(REQUIRED_TOOLCHAIN_ROLES - roles)
    if missing:
        raise NativePlanError("toolchain lacks required roles: %s" % missing)


def _validate_capture_bindings(items):
    if not isinstance(items, list) or not items:
        raise NativePlanError("capture_bindings must be a non-empty list")
    keys = ("role", "media_type", "sha256", "size_bytes")
    roles = set()
    for index, item in enumerate(items):
        path = "$.capture_bindings[%d]" % index
        _object(item, path, keys)
        role = _string(item["role"], path + ".role")
        if role in roles:
            raise NativePlanError("duplicate capture binding role %s" % role)
        roles.add(role)
        _string(item["media_type"], path + ".media_type")
        _digest(item["sha256"], path + ".sha256")
        _integer(item["size_bytes"], path + ".size_bytes", 1)


def _validate_waveform(value):
    _object(value, "$.waveform_binding", ("glitch", "programming"))
    glitch_keys = (
        "adapter_type", "adapter_serial", "hardware_revision", "firmware_sha256",
        "board_vrm_profile_sha256", "waveform_profile_sha256", "exact_parameters",
        "telemetry_artifact_sha256", "campaign_id", "outcome", "held_capture_sha256",
    )
    _object(value["glitch"], "$.waveform_binding.glitch", glitch_keys)
    for key in ("adapter_type", "adapter_serial", "hardware_revision", "campaign_id", "outcome"):
        _string(value["glitch"][key], "$.waveform_binding.glitch.%s" % key)
    for key in (
        "firmware_sha256", "board_vrm_profile_sha256", "waveform_profile_sha256",
        "telemetry_artifact_sha256", "held_capture_sha256",
    ):
        _digest(value["glitch"][key], "$.waveform_binding.glitch.%s" % key)
    if not isinstance(value["glitch"]["exact_parameters"], dict):
        raise NativePlanError("glitch exact_parameters must be an object")
    _validate_json_value(value["glitch"]["exact_parameters"], "$.waveform_binding.glitch.exact_parameters")
    programming_keys = (
        "profile_sha256", "controller_firmware_sha256",
        "electrical_qualification_artifact_sha256",
        "hardware_interlock_profile_sha256",
    )
    _object(value["programming"], "$.waveform_binding.programming", programming_keys)
    for key in programming_keys:
        _digest(value["programming"][key], "$.waveform_binding.programming.%s" % key)


def _validate_operations(operations, main_pre, main_post, grammar):
    if grammar != "xray-ff-append-v1":
        raise NativePlanError("only xray-ff-append-v1 is representable in native-plan-v1")
    if not isinstance(operations, list) or not operations:
        raise NativePlanError("operations must be a non-empty list")
    image = list(main_pre)
    seen_rows = set()
    seen_operation_ids = set()
    keys = (
        "index", "plane", "grammar", "operation_id", "precondition",
        "postcondition", "prefix_sha256", "typed_payload",
    )
    for index, operation in enumerate(operations):
        path = "$.operations[%d]" % index
        _object(operation, path, keys)
        if _integer(operation["index"], path + ".index", 0) != index:
            raise NativePlanError("operation indexes must be contiguous and ordered")
        if operation["plane"] != "main" or operation["grammar"] != grammar:
            raise NativePlanError("operation plane/grammar differs from intent")
        operation_id = _string(operation["operation_id"], path + ".operation_id")
        if operation_id in seen_operation_ids:
            raise NativePlanError("duplicate operation_id %s" % operation_id)
        seen_operation_ids.add(operation_id)
        _object(operation["typed_payload"], path + ".typed_payload", ("row", "word"))
        row = _integer(operation["typed_payload"]["row"], path + ".typed_payload.row", 0, 511)
        word = _word(operation["typed_payload"]["word"], path + ".typed_payload.word")
        if word == 0:
            raise NativePlanError("blank-row append word cannot be zero")
        if row in seen_rows:
            raise NativePlanError("blank-row append repeats row %d" % row)
        seen_rows.add(row)
        _object(operation["precondition"], path + ".precondition", ("row_value",))
        _object(operation["postcondition"], path + ".postcondition", ("row_value",))
        before = _word(operation["precondition"]["row_value"], path + ".precondition.row_value")
        after = _word(operation["postcondition"]["row_value"], path + ".postcondition.row_value")
        if image[row] != before:
            raise NativePlanError("operation %d precondition differs from replay image" % index)
        if before != 0 or after != word or (after & before) != before:
            raise NativePlanError("operation %d is not a typed blank-row OTP append" % index)
        image[row] = after
        expected_prefix = packed_u32le_sha256(image)
        if _digest(operation["prefix_sha256"], path + ".prefix_sha256") != expected_prefix:
            raise NativePlanError("operation %d prefix digest mismatch" % index)
    if image != main_post:
        raise NativePlanError("ordered operation replay does not equal complete MAIN post-image")


def _validate_expected_post(value, main_post, rir_post):
    keys = (
        "immediate_main_sha256", "cold_main_sha256", "immediate_rir_sha256",
        "cold_rir_sha256", "post_idv2", "masked_register_conditions",
        "iff_frontier", "recovery_reserve", "functional_validation_pending",
    )
    _object(value, "$.expected_post_state", keys)
    main_hash = packed_u32le_sha256(main_post)
    rir_hash = packed_u32le_sha256(rir_post)
    for key in ("immediate_main_sha256", "cold_main_sha256"):
        if _digest(value[key], "$.expected_post_state.%s" % key) != main_hash:
            raise NativePlanError("expected post MAIN digest mismatch")
    for key in ("immediate_rir_sha256", "cold_rir_sha256"):
        if _digest(value[key], "$.expected_post_state.%s" % key) != rir_hash:
            raise NativePlanError("expected post RIR digest mismatch")
    if _digest(value["post_idv2"], "$.expected_post_state.post_idv2") != state_id_v2(main_post):
        raise NativePlanError("expected post IDV2 mismatch")
    if not isinstance(value["masked_register_conditions"], list):
        raise NativePlanError("masked_register_conditions must be a list")
    for index, condition in enumerate(value["masked_register_conditions"]):
        path = "$.expected_post_state.masked_register_conditions[%d]" % index
        _object(condition, path, ("address", "expected", "mask"))
        address = _word(condition["address"], path + ".address")
        expected = _word(condition["expected"], path + ".expected")
        mask = _word(condition["mask"], path + ".mask")
        if address & 3 or mask == 0 or expected & ~mask:
            raise NativePlanError("invalid masked post-state condition at index %d" % index)
    _integer(value["iff_frontier"], "$.expected_post_state.iff_frontier", 0, 512)
    _integer(value["recovery_reserve"], "$.expected_post_state.recovery_reserve", 0, 512)
    if value["functional_validation_pending"] is not True:
        raise NativePlanError("functional_validation_pending must remain true")


def _validate_authorization_policy(value):
    keys = (
        "trust_domain", "policy_id", "policy_sha256", "minimum_trust_epoch",
        "required_roles", "approvals_required", "require_distinct_principals",
        "require_distinct_keys", "owner_ack_required",
    )
    _object(value, "$.authorization_policy", keys)
    _string(value["trust_domain"], "$.authorization_policy.trust_domain")
    _string(value["policy_id"], "$.authorization_policy.policy_id")
    _digest(value["policy_sha256"], "$.authorization_policy.policy_sha256")
    _integer(value["minimum_trust_epoch"], "$.authorization_policy.minimum_trust_epoch", 0)
    roles = value["required_roles"]
    if roles != list(REQUIRED_APPROVAL_ROLES):
        raise NativePlanError("required_roles must be exactly author, independent-reviewer")
    if _integer(value["approvals_required"], "$.authorization_policy.approvals_required") != 2:
        raise NativePlanError("native-plan-v1 requires exactly two approvals")
    for key in ("require_distinct_principals", "require_distinct_keys", "owner_ack_required"):
        if value[key] is not True:
            raise NativePlanError("authorization_policy.%s must be true" % key)


def validate_native_plan(plan):
    """Validate the strict schema and independently replay complete images."""
    top = (
        "schema", "canonicalization", "created_utc", "validity", "campaign",
        "intent", "target", "toolchain", "capture_bindings", "waveform_binding",
        "planes", "operations", "proofs", "expected_post_state",
        "authorization_policy", "execution_authorized",
    )
    _object(plan, "$", top)
    if plan["schema"] != NATIVE_PLAN_SCHEMA or plan["canonicalization"] != CANONICALIZATION:
        raise NativePlanError("native plan schema/canonicalization mismatch")
    created = _timestamp(plan["created_utc"], "$.created_utc")
    _object(plan["validity"], "$.validity", (
        "not_before_utc", "expires_utc", "max_live_capture_age_seconds",
    ))
    not_before = _timestamp(plan["validity"]["not_before_utc"], "$.validity.not_before_utc")
    expires = _timestamp(plan["validity"]["expires_utc"], "$.validity.expires_utc")
    if expires <= not_before:
        raise NativePlanError("plan expiry must be after not-before")
    max_capture_age = _integer(
        plan["validity"]["max_live_capture_age_seconds"],
        "$.validity.max_live_capture_age_seconds", 1, 3600,
    )
    if created >= expires:
        raise NativePlanError("plan creation time must precede expiry")
    _object(plan["campaign"], "$.campaign", (
        "campaign_id", "route_id", "epoch_index", "prior_cold_receipt_sha256",
    ))
    _string(plan["campaign"]["campaign_id"], "$.campaign.campaign_id")
    _string(plan["campaign"]["route_id"], "$.campaign.route_id")
    epoch = _integer(plan["campaign"]["epoch_index"], "$.campaign.epoch_index", 0)
    prior = _digest(plan["campaign"]["prior_cold_receipt_sha256"],
                    "$.campaign.prior_cold_receipt_sha256", nullable=True)
    if (epoch == 0 and prior is not None) or (epoch > 0 and prior is None):
        raise NativePlanError("prior cold receipt presence must match epoch index")
    _object(plan["intent"], "$.intent", (
        "backend_id", "backend_version", "profile_id", "storage_plane",
        "operation_grammar",
    ))
    for key in ("backend_id", "backend_version", "profile_id"):
        _string(plan["intent"][key], "$.intent.%s" % key)
    if plan["intent"]["storage_plane"] != "blank-row-ff-append":
        raise NativePlanError("native-plan-v1 currently represents only blank-row-ff-append")
    grammar = plan["intent"]["operation_grammar"]
    _object(plan["planes"], "$.planes", ("main", "rir"))
    main_pre, main_post = _validate_plane(plan["planes"]["main"], "main", 512)
    rir_pre, rir_post = _validate_plane(plan["planes"]["rir"], "rir", 8)
    if any((post & pre) != pre for pre, post in zip(main_pre, main_post)):
        raise NativePlanError("MAIN post-image attempts to clear an OTP bit")
    captured = _validate_target(plan["target"], main_pre, rir_pre)
    if captured > created:
        raise NativePlanError("target capture time is after plan creation")
    if (created - captured).total_seconds() > max_capture_age:
        raise NativePlanError("target capture was already stale when the plan was created")
    _validate_toolchain(plan["toolchain"])
    _validate_capture_bindings(plan["capture_bindings"])
    _validate_waveform(plan["waveform_binding"])
    _validate_operations(plan["operations"], main_pre, main_post, grammar)
    _object(plan["proofs"], "$.proofs", (
        "complete_image_replay", "monotonicity", "rir_unchanged",
        "allocator_policy_sha256", "semantic_validator_sha256",
    ))
    for key in ("complete_image_replay", "monotonicity", "rir_unchanged"):
        if plan["proofs"][key] is not True:
            raise NativePlanError("proofs.%s must be true" % key)
    _digest(plan["proofs"]["allocator_policy_sha256"], "$.proofs.allocator_policy_sha256")
    _digest(plan["proofs"]["semantic_validator_sha256"], "$.proofs.semantic_validator_sha256")
    if rir_pre != rir_post:
        raise NativePlanError("RIR must remain unchanged for blank-row FF append")
    _validate_expected_post(plan["expected_post_state"], main_post, rir_post)
    _validate_authorization_policy(plan["authorization_policy"])
    if plan["waveform_binding"]["glitch"]["campaign_id"] != plan["campaign"]["campaign_id"]:
        raise NativePlanError("waveform campaign ID differs from plan campaign")
    if plan["execution_authorized"] is not False:
        raise NativePlanError("immutable native plan must keep execution_authorized=false")
    return {
        "schema": NATIVE_PLAN_SCHEMA,
        "campaign_id": plan["campaign"]["campaign_id"],
        "epoch_index": epoch,
        "pre_idv2": state_id_v2(main_pre),
        "post_idv2": state_id_v2(main_post),
        "operation_count": len(plan["operations"]),
        "semantic_correctness": True,
        "execution_authorized": False,
    }


def approval_signing_preimage(statement):
    validate_approval_statement(statement)
    canonical = canonical_json_bytes(statement)
    return APPROVAL_DOMAIN + struct.pack(">Q", len(canonical)) + canonical


def validate_approval_statement(statement):
    keys = (
        "schema", "signature_algorithm", "trust_domain", "policy_id",
        "policy_sha256", "minimum_trust_epoch", "plan_schema", "plan_sha256",
        "plan_size_bytes", "campaign_id", "epoch_index", "role", "decision",
        "principal_id", "key_id", "signed_at_utc", "approval_expires_utc",
        "review_evidence",
    )
    _object(statement, "$approval", keys)
    if statement["schema"] != APPROVAL_STATEMENT_SCHEMA:
        raise NativePlanError("approval statement schema mismatch")
    if statement["signature_algorithm"] != "Ed25519":
        raise NativePlanError("only Ed25519 approvals are supported")
    for key in ("trust_domain", "policy_id", "campaign_id", "principal_id"):
        _string(statement[key], "$approval.%s" % key)
    _digest(statement["policy_sha256"], "$approval.policy_sha256")
    _integer(statement["minimum_trust_epoch"], "$approval.minimum_trust_epoch", 0)
    if statement["plan_schema"] != NATIVE_PLAN_SCHEMA:
        raise NativePlanError("approval plan_schema mismatch")
    _digest(statement["plan_sha256"], "$approval.plan_sha256")
    _integer(statement["plan_size_bytes"], "$approval.plan_size_bytes", 1)
    _integer(statement["epoch_index"], "$approval.epoch_index", 0)
    if statement["role"] not in REQUIRED_APPROVAL_ROLES:
        raise NativePlanError("approval role is not author/independent-reviewer")
    if statement["decision"] != "approve-irreversible-execution":
        raise NativePlanError("approval decision mismatch")
    if not isinstance(statement["key_id"], str) or KEY_ID_RE.fullmatch(statement["key_id"]) is None:
        raise NativePlanError("approval key_id is not an Ed25519 SPKI identity")
    signed = _timestamp(statement["signed_at_utc"], "$approval.signed_at_utc")
    expires = _timestamp(statement["approval_expires_utc"], "$approval.approval_expires_utc")
    if expires <= signed:
        raise NativePlanError("approval expiry must be after signing time")
    if not isinstance(statement["review_evidence"], list) or not statement["review_evidence"]:
        raise NativePlanError("approval requires review_evidence")
    for index, item in enumerate(statement["review_evidence"]):
        path = "$approval.review_evidence[%d]" % index
        _object(item, path, ("media_type", "sha256", "size_bytes"))
        _string(item["media_type"], path + ".media_type")
        _digest(item["sha256"], path + ".sha256")
        _integer(item["size_bytes"], path + ".size_bytes", 1)
    return statement


def make_approval_statement(plan_bytes, role, principal_id, key_id,
                            signed_at_utc, approval_expires_utc,
                            review_evidence):
    plan = load_canonical_json(plan_bytes, NATIVE_PLAN_SCHEMA)
    validate_native_plan(plan)
    policy = plan["authorization_policy"]
    statement = {
        "schema": APPROVAL_STATEMENT_SCHEMA,
        "signature_algorithm": "Ed25519",
        "trust_domain": policy["trust_domain"],
        "policy_id": policy["policy_id"],
        "policy_sha256": policy["policy_sha256"],
        "minimum_trust_epoch": policy["minimum_trust_epoch"],
        "plan_schema": NATIVE_PLAN_SCHEMA,
        "plan_sha256": sha256_hex(plan_bytes),
        "plan_size_bytes": len(plan_bytes),
        "campaign_id": plan["campaign"]["campaign_id"],
        "epoch_index": plan["campaign"]["epoch_index"],
        "role": role,
        "decision": "approve-irreversible-execution",
        "principal_id": principal_id,
        "key_id": key_id,
        "signed_at_utc": signed_at_utc,
        "approval_expires_utc": approval_expires_utc,
        "review_evidence": copy.deepcopy(review_evidence),
    }
    validate_approval_statement(statement)
    signed = _timestamp(statement["signed_at_utc"], "approval signed")
    approval_expiry = _timestamp(
        statement["approval_expires_utc"], "approval expiry"
    )
    if signed < _timestamp(plan["created_utc"], "plan created"):
        raise NativePlanError("approval cannot predate plan creation")
    if approval_expiry > _timestamp(
        plan["validity"]["expires_utc"], "plan expiry"
    ):
        raise NativePlanError("approval cannot outlive the plan")
    return statement


def assemble_detached_approval(statement, signature):
    validate_approval_statement(statement)
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise NativePlanError("Ed25519 signature must be exactly 64 bytes")
    return {
        "schema": DETACHED_APPROVAL_SCHEMA,
        "statement": copy.deepcopy(statement),
        "signature_algorithm": "Ed25519",
        "signature_base64": base64.b64encode(signature).decode("ascii"),
    }


def validate_detached_approval(approval):
    _object(approval, "$detached", (
        "schema", "statement", "signature_algorithm", "signature_base64",
    ))
    if approval["schema"] != DETACHED_APPROVAL_SCHEMA:
        raise NativePlanError("detached approval schema mismatch")
    if approval["signature_algorithm"] != "Ed25519":
        raise NativePlanError("detached approval algorithm mismatch")
    validate_approval_statement(approval["statement"])
    try:
        signature = base64.b64decode(approval["signature_base64"], validate=True)
    except (binascii.Error, ValueError, TypeError) as exc:
        raise NativePlanError("detached signature is not canonical base64") from exc
    if len(signature) != 64 or base64.b64encode(signature).decode("ascii") != approval["signature_base64"]:
        raise NativePlanError("detached Ed25519 signature has invalid encoding/length")
    return signature


def _load_ed25519_from_der(der):
    try:
        from cryptography.exceptions import UnsupportedAlgorithm
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise NativePlanError("cryptography Ed25519 support is unavailable") from exc
    try:
        public = serialization.load_der_public_key(der)
    except (TypeError, ValueError, UnsupportedAlgorithm) as exc:
        raise NativePlanError("invalid SubjectPublicKeyInfo DER") from exc
    if not isinstance(public, Ed25519PublicKey):
        raise NativePlanError("trusted key is not Ed25519")
    canonical = public.public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    if canonical != der:
        raise NativePlanError("public key DER is not canonical SPKI")
    return public


def key_id_from_spki_der(der):
    _load_ed25519_from_der(der)
    return "ed25519-spki-sha256:" + sha256_hex(der)


def verify_ed25519_spki_der(der, message, signature):
    public = _load_ed25519_from_der(der)
    try:
        public.verify(signature, message)
    except Exception as exc:  # cryptography exposes InvalidSignature by backend
        raise NativePlanError("Ed25519 signature verification failed") from exc
    return True


def validate_trust_root(root):
    keys = (
        "schema", "trust_domain", "root_fingerprint", "minimum_keyset_epoch",
        "trusted_keyset_sha256", "valid_from_utc", "expires_utc",
    )
    _object(root, "$root", keys)
    if root["schema"] != TRUST_ROOT_SCHEMA:
        raise NativePlanError("trust root schema mismatch")
    _string(root["trust_domain"], "$root.trust_domain")
    _digest(root["root_fingerprint"], "$root.root_fingerprint")
    _integer(
        root["minimum_keyset_epoch"], "$root.minimum_keyset_epoch", 0,
        (1 << 64) - 1,
    )
    _digest(root["trusted_keyset_sha256"], "$root.trusted_keyset_sha256")
    start = _timestamp(root["valid_from_utc"], "$root.valid_from_utc")
    end = _timestamp(root["expires_utc"], "$root.expires_utc")
    if end <= start:
        raise NativePlanError("trust root expiry must be after validity start")
    return root


def validate_trust_keyset(keyset):
    keys = (
        "schema", "trust_domain", "epoch", "previous_keyset_sha256",
        "valid_from_utc", "expires_utc", "keys", "policies", "revocations",
    )
    _object(keyset, "$keyset", keys)
    if keyset["schema"] != TRUST_KEYSET_SCHEMA:
        raise NativePlanError("trust keyset schema mismatch")
    _string(keyset["trust_domain"], "$keyset.trust_domain")
    _integer(keyset["epoch"], "$keyset.epoch", 0, (1 << 64) - 1)
    _digest(keyset["previous_keyset_sha256"], "$keyset.previous_keyset_sha256", nullable=True)
    start = _timestamp(keyset["valid_from_utc"], "$keyset.valid_from_utc")
    end = _timestamp(keyset["expires_utc"], "$keyset.expires_utc")
    if end <= start:
        raise NativePlanError("keyset expiry must be after validity start")
    if not isinstance(keyset["keys"], list) or not keyset["keys"]:
        raise NativePlanError("trust keyset keys must be non-empty")
    seen_key_ids = set()
    for index, item in enumerate(keyset["keys"]):
        path = "$keyset.keys[%d]" % index
        _object(item, path, (
            "key_id", "principal_id", "organization_id", "roles",
            "not_before_utc", "expires_utc", "spki_der_base64", "status",
        ))
        try:
            der = base64.b64decode(item["spki_der_base64"], validate=True)
        except (binascii.Error, ValueError, TypeError) as exc:
            raise NativePlanError("%s public key is not base64 DER" % path) from exc
        derived = key_id_from_spki_der(der)
        if item["key_id"] != derived:
            raise NativePlanError("%s key_id differs from canonical SPKI" % path)
        if derived in seen_key_ids:
            raise NativePlanError("duplicate trust key ID")
        seen_key_ids.add(derived)
        _string(item["principal_id"], path + ".principal_id")
        _string(item["organization_id"], path + ".organization_id")
        if not isinstance(item["roles"], list) or not item["roles"] or any(
            role not in REQUIRED_APPROVAL_ROLES for role in item["roles"]
        ):
            raise NativePlanError("%s roles are invalid" % path)
        if len(set(item["roles"])) != len(item["roles"]):
            raise NativePlanError("%s roles contain duplicates" % path)
        key_start = _timestamp(item["not_before_utc"], path + ".not_before_utc")
        key_end = _timestamp(item["expires_utc"], path + ".expires_utc")
        if key_end <= key_start:
            raise NativePlanError("%s expiry must follow not-before" % path)
        if item["status"] != "active":
            raise NativePlanError("key status must be active; use revocations to revoke")
    if not isinstance(keyset["policies"], list) or not keyset["policies"]:
        raise NativePlanError("trust keyset policies must be non-empty")
    seen_policies = set()
    for index, policy in enumerate(keyset["policies"]):
        path = "$keyset.policies[%d]" % index
        _object(policy, path, (
            "policy_id", "policy_sha256", "required_roles", "approvals_required",
            "require_distinct_principals", "require_distinct_keys",
        ))
        policy_id = _string(policy["policy_id"], path + ".policy_id")
        if policy_id in seen_policies:
            raise NativePlanError("duplicate policy ID")
        seen_policies.add(policy_id)
        _digest(policy["policy_sha256"], path + ".policy_sha256")
        if policy["required_roles"] != list(REQUIRED_APPROVAL_ROLES):
            raise NativePlanError("trusted policy roles mismatch")
        if policy["approvals_required"] != 2:
            raise NativePlanError("trusted policy must require two approvals")
        if policy["require_distinct_principals"] is not True or policy["require_distinct_keys"] is not True:
            raise NativePlanError("trusted policy must require distinct principals and keys")
    if not isinstance(keyset["revocations"], list):
        raise NativePlanError("revocations must be a list")
    revoked = set()
    for index, item in enumerate(keyset["revocations"]):
        path = "$keyset.revocations[%d]" % index
        _object(item, path, ("key_id", "effective_utc", "reason"))
        if item["key_id"] not in seen_key_ids:
            raise NativePlanError("revocation names an unknown key")
        if item["key_id"] in revoked:
            raise NativePlanError("duplicate key revocation")
        revoked.add(item["key_id"])
        _timestamp(item["effective_utc"], path + ".effective_utc")
        _string(item["reason"], path + ".reason")
    return keyset


def keyset_continuity_errors(keyset, keyset_bytes, retained_epoch=None,
                             retained_keyset_sha256=None,
                             retained_trust_domain=None):
    """Check a caller-retained exact keyset snapshot, without attesting it.

    An epoch floor alone cannot detect a different keyset at the same epoch.
    A one-step advance must name the exact previous keyset; skipped epochs
    require their intermediate snapshots to be checked in order. The caller
    must independently retain and protect all three facts. This grants no root
    transition or hardware authority.
    """
    supplied = (
        retained_epoch is not None, retained_keyset_sha256 is not None,
        retained_trust_domain is not None,
    )
    if any(supplied) and not all(supplied):
        return ["retained keyset epoch, SHA-256 and domain must be supplied together"]
    if retained_epoch is None:
        return []
    retained_epoch = _integer(retained_epoch, "retained_epoch", 0, (1 << 64) - 1)
    retained_keyset_sha256 = _digest(
        retained_keyset_sha256, "retained_keyset_sha256"
    )
    retained_trust_domain = _string(retained_trust_domain, "retained_trust_domain")
    if keyset["trust_domain"] != retained_trust_domain:
        return ["keyset trust domain differs from retained domain"]
    current_epoch = keyset["epoch"]
    if current_epoch == retained_epoch:
        if sha256_hex(keyset_bytes) != retained_keyset_sha256:
            return ["same-epoch keyset replacement differs from retained digest"]
        return []
    if current_epoch == retained_epoch + 1:
        if keyset["previous_keyset_sha256"] != retained_keyset_sha256:
            return ["keyset advance lacks exact retained-keyset backlink"]
        return []
    return ["keyset continuity requires exact replay or one-epoch advance"]


def _verdict(status, reasons):
    return {"status": status, "reasons": list(reasons)}


def verify_native_authorization(plan_bytes, approval_documents, root_bytes,
                                keyset_bytes, trusted_root_sha256, now=None,
                                minimum_seen_epoch=None, retained_epoch=None,
                                retained_keyset_sha256=None,
                                retained_trust_domain=None):
    """Return five orthogonal verdicts; never return execution eligibility."""
    now = now or utc_now()
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise NativePlanError("verification time must be timezone-aware")
    now = now.astimezone(datetime.timezone.utc)
    semantic_errors = []
    plan = None
    try:
        plan = load_canonical_json(plan_bytes, NATIVE_PLAN_SCHEMA)
        validate_native_plan(plan)
    except NativePlanError as exc:
        semantic_errors.append(str(exc))
        try:
            candidate = load_canonical_json(plan_bytes)
            if isinstance(candidate, dict):
                plan = candidate
        except NativePlanError:
            plan = None
    semantic = _verdict("PASS" if not semantic_errors else "FAIL", semantic_errors)

    trust_errors = []
    try:
        trusted_root_sha256 = _digest(
            trusted_root_sha256, "trusted_root_sha256"
        )
    except NativePlanError as exc:
        trust_errors.append(str(exc))
        trusted_root_sha256 = None
    actual_root_sha256 = sha256_hex(root_bytes)
    if (trusted_root_sha256 is not None and
            actual_root_sha256 != trusted_root_sha256):
        trust_errors.append(
            "trust root digest differs from the independently pinned digest"
        )
    try:
        root = load_canonical_json(root_bytes, TRUST_ROOT_SCHEMA)
        keyset = load_canonical_json(keyset_bytes, TRUST_KEYSET_SCHEMA)
        validate_trust_root(root)
        validate_trust_keyset(keyset)
        if root["trust_domain"] != keyset["trust_domain"]:
            trust_errors.append("root/keyset trust domains differ")
        if sha256_hex(keyset_bytes) != root["trusted_keyset_sha256"]:
            trust_errors.append("keyset digest is not pinned by the trust root")
        if keyset["epoch"] < root["minimum_keyset_epoch"]:
            trust_errors.append("keyset epoch is below root minimum")
        if minimum_seen_epoch is not None:
            minimum_seen_epoch = _integer(
                minimum_seen_epoch, "minimum_seen_epoch", 0
            )
        if minimum_seen_epoch is not None and keyset["epoch"] < minimum_seen_epoch:
            trust_errors.append("keyset rollback below highest accepted epoch")
        trust_errors.extend(keyset_continuity_errors(
            keyset, keyset_bytes, retained_epoch, retained_keyset_sha256,
            retained_trust_domain,
        ))
        if not (_timestamp(root["valid_from_utc"], "root start") <= now <
                _timestamp(root["expires_utc"], "root expiry")):
            trust_errors.append("trust root is not currently valid")
        if not (_timestamp(keyset["valid_from_utc"], "keyset start") <= now <
                _timestamp(keyset["expires_utc"], "keyset expiry")):
            trust_errors.append("trust keyset is not currently valid")
    except NativePlanError as exc:
        trust_errors.append(str(exc))
        root, keyset = None, None

    approval_results: List[Dict[str, Any]] = []
    crypto_errors = []
    if not approval_documents:
        crypto_errors.append("no detached approvals supplied")
    trusted_keys = {
        item["key_id"]: item for item in keyset.get("keys", [])
    } if isinstance(keyset, dict) else {}
    revocations = {
        item["key_id"]: item for item in keyset.get("revocations", [])
    } if isinstance(keyset, dict) else {}
    for index, raw in enumerate(approval_documents):
        item_result: Dict[str, Any] = {
            "index": index, "verified": False, "errors": [],
        }
        try:
            approval = load_canonical_json(raw, DETACHED_APPROVAL_SCHEMA)
            signature = validate_detached_approval(approval)
            statement = approval["statement"]
            key = trusted_keys.get(statement["key_id"])
            if key is None:
                raise NativePlanError("approval key is not trusted")
            if key["principal_id"] != statement["principal_id"]:
                raise NativePlanError("approval principal differs from trusted key owner")
            if statement["role"] not in key["roles"]:
                raise NativePlanError("approval role is not allowed for this key")
            der = base64.b64decode(key["spki_der_base64"], validate=True)
            verify_ed25519_spki_der(
                der, approval_signing_preimage(statement), signature
            )
            signed = _timestamp(statement["signed_at_utc"], "approval signed")
            approval_expiry = _timestamp(statement["approval_expires_utc"], "approval expiry")
            key_start = _timestamp(key["not_before_utc"], "key start")
            key_expiry = _timestamp(key["expires_utc"], "key expiry")
            if not key_start <= signed < key_expiry:
                raise NativePlanError("approval was signed outside key validity")
            if not key_start <= now < key_expiry:
                raise NativePlanError("approval key is not active at verification time")
            if not signed <= now < approval_expiry:
                raise NativePlanError("approval is not currently valid")
            revoked = revocations.get(statement["key_id"])
            if revoked is not None and now >= _timestamp(revoked["effective_utc"], "revocation"):
                raise NativePlanError("approval key is revoked at execution time")
            item_result.update({
                "verified": True,
                "role": statement["role"],
                "principal_id": statement["principal_id"],
                "key_id": statement["key_id"],
                "statement": statement,
            })
        except (NativePlanError, binascii.Error, ValueError) as exc:
            item_result["errors"].append(str(exc))
            crypto_errors.append("approval %d: %s" % (index, exc))
        approval_results.append(item_result)
    cryptographic = _verdict("PASS" if approval_results and not crypto_errors else "FAIL", crypto_errors)

    review_errors = []
    verified = [item for item in approval_results if item["verified"]]
    by_role = {role: [item for item in verified if item["role"] == role]
               for role in REQUIRED_APPROVAL_ROLES}
    for role in REQUIRED_APPROVAL_ROLES:
        if len(by_role[role]) != 1:
            review_errors.append("requires exactly one verified %s approval" % role)
    if len({item.get("key_id") for item in verified}) != len(verified):
        review_errors.append("approval keys are not distinct")
    if len({item.get("principal_id") for item in verified}) != len(verified):
        review_errors.append("approval principals are not distinct")
    independent = _verdict("PASS" if not review_errors else "FAIL", review_errors)

    authorization_errors = list(trust_errors)
    if semantic["status"] != "PASS":
        authorization_errors.append("semantic correctness did not pass")
    if cryptographic["status"] != "PASS":
        authorization_errors.append("cryptographic validity did not pass")
    if independent["status"] != "PASS":
        authorization_errors.append("independent approval did not pass")
    if isinstance(plan, dict) and isinstance(keyset, dict):
        try:
            policy = plan["authorization_policy"]
            if policy["trust_domain"] != keyset["trust_domain"]:
                authorization_errors.append("plan trust domain differs from keyset")
            if keyset["epoch"] < policy["minimum_trust_epoch"]:
                authorization_errors.append("keyset epoch is below plan minimum")
            policies = [item for item in keyset["policies"]
                        if item["policy_id"] == policy["policy_id"]]
            if len(policies) != 1 or policies[0]["policy_sha256"] != policy["policy_sha256"]:
                authorization_errors.append("plan policy is not exactly trusted")
            if not (_timestamp(plan["validity"]["not_before_utc"], "plan start") <= now <
                    _timestamp(plan["validity"]["expires_utc"], "plan expiry")):
                authorization_errors.append("plan is not currently valid")
            for item in verified:
                statement = item["statement"]
                expected = {
                    "trust_domain": policy["trust_domain"],
                    "policy_id": policy["policy_id"],
                    "policy_sha256": policy["policy_sha256"],
                    "minimum_trust_epoch": policy["minimum_trust_epoch"],
                    "plan_schema": NATIVE_PLAN_SCHEMA,
                    "plan_sha256": sha256_hex(plan_bytes),
                    "plan_size_bytes": len(plan_bytes),
                    "campaign_id": plan["campaign"]["campaign_id"],
                    "epoch_index": plan["campaign"]["epoch_index"],
                }
                for key, value in expected.items():
                    if statement.get(key) != value:
                        authorization_errors.append(
                            "%s approval binding differs at %s" % (item["role"], key)
                        )
                signed = _timestamp(statement["signed_at_utc"], "approval signed")
                approval_expiry = _timestamp(
                    statement["approval_expires_utc"], "approval expiry"
                )
                if signed < _timestamp(plan["created_utc"], "plan created"):
                    authorization_errors.append(
                        "%s approval predates plan creation" % item["role"]
                    )
                if approval_expiry > _timestamp(
                    plan["validity"]["expires_utc"], "plan expiry"
                ):
                    authorization_errors.append(
                        "%s approval outlives the plan" % item["role"]
                    )
        except (KeyError, TypeError, NativePlanError) as exc:
            authorization_errors.append("authorization binding cannot be evaluated: %s" % exc)
    else:
        authorization_errors.append("plan/trust data unavailable for authorization")
    authorization = _verdict("PASS" if not authorization_errors else "FAIL", authorization_errors)
    execution = _verdict("FAIL", [
        "offline approval cannot prove exact-current live identity/state",
        "kernel ownership and durable journal state were not attested",
        "held glitch state and electrically qualified waveform were not revalidated",
        "owner acknowledgement and immediate pre-command gates remain pending",
    ])
    return {
        "schema": "170hx-xray-native-plan-verification-v1",
        "verified_at_utc": now.isoformat(),
        "plan_sha256": sha256_hex(plan_bytes),
        "trust_root_sha256": actual_root_sha256,
        "trusted_root_sha256": trusted_root_sha256,
        "trust_keyset_sha256": sha256_hex(keyset_bytes),
        "verdicts": {
            "cryptographic_validity": cryptographic,
            "semantic_correctness": semantic,
            "independent_approval": independent,
            "authorization": authorization,
            "execution_eligibility": execution,
        },
        "approvals": approval_results,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def trust_status(root_bytes, keyset_bytes, trusted_root_sha256, now=None,
                 minimum_seen_epoch=None, retained_epoch=None,
                 retained_keyset_sha256=None, retained_trust_domain=None):
    now = now or utc_now()
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise NativePlanError("verification time must be timezone-aware")
    now = now.astimezone(datetime.timezone.utc)
    root = load_canonical_json(root_bytes, TRUST_ROOT_SCHEMA)
    keyset = load_canonical_json(keyset_bytes, TRUST_KEYSET_SCHEMA)
    validate_trust_root(root)
    validate_trust_keyset(keyset)
    errors = []
    trusted_root_sha256 = _digest(
        trusted_root_sha256, "trusted_root_sha256"
    )
    actual_root_sha256 = sha256_hex(root_bytes)
    if actual_root_sha256 != trusted_root_sha256:
        errors.append("trust root digest differs from independently pinned digest")
    if root["trust_domain"] != keyset["trust_domain"]:
        errors.append("trust domain mismatch")
    if root["trusted_keyset_sha256"] != sha256_hex(keyset_bytes):
        errors.append("keyset digest is not root-pinned")
    if minimum_seen_epoch is not None:
        minimum_seen_epoch = _integer(
            minimum_seen_epoch, "minimum_seen_epoch", 0
        )
    minimum = max(root["minimum_keyset_epoch"], minimum_seen_epoch or 0)
    if keyset["epoch"] < minimum:
        errors.append("keyset epoch rollback")
    errors.extend(keyset_continuity_errors(
        keyset, keyset_bytes, retained_epoch, retained_keyset_sha256,
        retained_trust_domain,
    ))
    if not (_timestamp(root["valid_from_utc"], "root start") <= now <
            _timestamp(root["expires_utc"], "root expiry")):
        errors.append("root outside validity window")
    if not (_timestamp(keyset["valid_from_utc"], "keyset start") <= now <
            _timestamp(keyset["expires_utc"], "keyset expiry")):
        errors.append("keyset outside validity window")
    return {
        "schema": "170hx-xray-trust-status-v1",
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "trust_domain": keyset["trust_domain"],
        "trust_root_sha256": actual_root_sha256,
        "trusted_root_sha256": trusted_root_sha256,
        "epoch": keyset["epoch"],
        "minimum_accepted_epoch": minimum,
        "retained_keyset_continuity_checked": retained_epoch is not None
        and retained_keyset_sha256 is not None
        and retained_trust_domain is not None,
        "root_transition_verified": False,
        "key_count": len(keyset["keys"]),
        "revocation_count": len(keyset["revocations"]),
        "hardware_access_performed": False,
    }
