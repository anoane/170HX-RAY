#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline intake gate for physical GA100/CMP 170HX evidence packages.

This module validates declarations and content-addressed files already produced
by a laboratory.  It performs no hardware access and deliberately cannot turn
a self-authored claim into physical truth or execution authority.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import stat
from pathlib import Path, PurePosixPath
from typing import Mapping

MANIFEST_SCHEMA = "170hx-xray-physical-evidence-manifest-v1"
REPORT_SCHEMA = "170hx-xray-physical-evidence-report-v1"
TEMPLATE_SCHEMA = "170hx-xray-physical-evidence-template-v1"
CATALOG_SCHEMA = "170hx-xray-physical-evidence-catalog-v1"
CANONICALIZATION = "xray-ascii-integer-json-v1"
MAX_MANIFEST_BYTES = 16 * 1024 * 1024
MAX_ARTIFACT_BYTES = 1 << 50
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
HEX16_RE = re.compile(r"^0x[0-9a-f]{4}$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@+-]{0,127}$")
ROLE_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]{0,127}$")

CAMPAIGN_REQUIRED_ROLES = {
    "held-2080": (
        "held-main-pass-1", "held-main-pass-2", "held-rir-pass-1",
        "held-rir-pass-2", "held-registers-pass-1",
        "held-registers-pass-2", "ordinary-control", "partial-control",
        "link-loss-control", "waveform-raw", "controller-log",
    ),
    "converted-20b5": (
        "pre-main-rir", "immediate-post-main-rir", "post-cold-main-rir",
        "identity-record", "vbios-bytes", "durable-journal",
        "cold-power-attestation", "full-hbm-validation",
    ),
    "electrical-programming": (
        "voltage-waveform-raw", "current-waveform-raw",
        "reset-waveform-raw", "rail-waveforms-raw", "calibration-records",
        "probe-placement-record", "timing-envelope", "source-low-evidence",
    ),
    "power-loss": (
        "boundary-catalog", "fault-event-index", "raw-fault-waveforms",
        "durable-journals", "poison-persistence", "cold-recovery-results",
    ),
    "plane-cold-recovery": (
        "pre-state", "immediate-post-state", "post-cold-state",
        "blank-control", "noop-control", "partial-control",
        "complete-control", "cold-boot-log", "functional-validation",
    ),
    "feature-ab": (
        "a-state", "b-state", "coordinate-diff", "workload-definition",
        "a-result", "b-result", "post-cold-result",
    ),
    "swiff-volatile-ab": (
        "normal-main-rir-pass-1", "normal-main-rir-pass-2",
        "baseline-workload", "swiff-intent", "waveform-raw", "controller-log",
        "held-main-rir-pass-1", "held-main-rir-pass-2", "held-registers",
        "swiff-saved-image", "swiff-apply-command", "swiff-applied-readback",
        "post-transition-readback", "applied-workload",
        "swiff-restore-command", "swiff-restored-readback",
        "swiff-command-transcript",
        "cold-power-attestation", "post-cold-main-rir-pass-1",
        "post-cold-main-rir-pass-2",
    ),
    "nvlink-routing": (
        "logical-physical-map", "board-routing", "bridge-power-routing",
        "training-results", "bidirectional-traffic", "per-link-counters",
    ),
    "independent-reproduction": (
        "published-source-manifest", "published-policy",
        "published-firmware", "published-waveform-profile",
        "independent-run-manifest", "independent-raw-results",
        "negative-partial-results",
    ),
}
CAMPAIGN_REQUIRED_ROLES = {
    key: roles + ("independent-review",)
    for key, roles in CAMPAIGN_REQUIRED_ROLES.items()
}

PLANES = ("FF", "FPF", "IFF")
CONTROL_CLASSES = ("ordinary", "partial", "link-loss")
COLD_CONTROLS = ("blank", "noop", "partial", "complete")
SWIFF_DECLARED_TIME_ORDER = (
    ("normal-main-rir-pass-1", "normal-main-rir-pass-2", False),
    ("normal-main-rir-pass-2", "baseline-workload", False),
    ("baseline-workload", "held-main-rir-pass-1", True),
    ("swiff-intent", "waveform-raw", False),
    ("swiff-intent", "held-main-rir-pass-1", False),
    ("waveform-raw", "held-main-rir-pass-2", False),
    ("controller-log", "held-main-rir-pass-2", False),
    ("held-main-rir-pass-1", "held-main-rir-pass-2", False),
    ("held-main-rir-pass-2", "held-registers", False),
    ("held-registers", "swiff-saved-image", True),
    ("swiff-intent", "swiff-applied-readback", False),
    ("swiff-saved-image", "swiff-apply-command", True),
    ("swiff-apply-command", "swiff-applied-readback", False),
    ("swiff-applied-readback", "swiff-transition-log", False),
    ("swiff-transition-log", "post-transition-readback", False),
    ("swiff-applied-readback", "post-transition-readback", False),
    ("post-transition-readback", "applied-workload", False),
    ("applied-workload", "swiff-restore-command", True),
    ("swiff-restore-command", "swiff-restored-readback", True),
    ("swiff-restored-readback", "swiff-command-transcript", False),
    ("swiff-command-transcript", "cold-power-attestation", False),
    ("swiff-restored-readback", "cold-power-attestation", True),
    ("cold-power-attestation", "post-cold-main-rir-pass-1", True),
    ("post-cold-main-rir-pass-1", "post-cold-main-rir-pass-2", False),
    ("post-cold-main-rir-pass-2", "independent-review", True),
)


class PhysicalEvidenceError(ValueError):
    """Malformed, ambiguous, noncanonical, or unbound evidence."""


def _duplicate_free(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PhysicalEvidenceError("duplicate JSON key %r" % key)
        result[key] = value
    return result


def _reject_float(value):
    raise PhysicalEvidenceError("floating-point JSON is forbidden: %s" % value)


def _reject_constant(value):
    raise PhysicalEvidenceError("non-finite JSON is forbidden: %s" % value)


def strict_json_loads(data):
    if isinstance(data, bytes):
        if len(data) > MAX_MANIFEST_BYTES:
            raise PhysicalEvidenceError("manifest exceeds the size limit")
        try:
            data = data.decode("ascii", errors="strict")
        except UnicodeError as exc:
            raise PhysicalEvidenceError("manifest must be ASCII") from exc
    if not isinstance(data, str):
        raise PhysicalEvidenceError("manifest must be bytes or text")
    try:
        encoded = data.encode("ascii", errors="strict")
    except UnicodeError as exc:
        raise PhysicalEvidenceError("manifest must be ASCII") from exc
    if len(encoded) > MAX_MANIFEST_BYTES:
        raise PhysicalEvidenceError("manifest exceeds the size limit")
    try:
        return json.loads(
            data,
            object_pairs_hook=_duplicate_free,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except PhysicalEvidenceError:
        raise
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise PhysicalEvidenceError("invalid JSON: %s" % exc) from exc


def canonical_json(value):
    try:
        return json.dumps(
            value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise PhysicalEvidenceError("value is not canonical JSON: %s" % exc) from exc


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _mapping(value, label):
    if not isinstance(value, Mapping):
        raise PhysicalEvidenceError("%s must be an object" % label)
    return value


def _exact_keys(value, required, optional, label):
    keys = set(value)
    missing = sorted(set(required) - keys)
    extra = sorted(keys - set(required) - set(optional))
    if missing or extra:
        raise PhysicalEvidenceError(
            "%s key mismatch; missing=%s extra=%s" % (label, missing, extra)
        )


def _string(value, label, maximum=512):
    if not isinstance(value, str) or not value or len(value) > maximum:
        raise PhysicalEvidenceError("%s must be a nonempty bounded string" % label)
    if any(ord(character) < 0x20 or ord(character) > 0x7E for character in value):
        raise PhysicalEvidenceError("%s must contain printable ASCII" % label)
    return value


def _identifier(value, label):
    value = _string(value, label, maximum=128)
    if not SAFE_ID_RE.fullmatch(value):
        raise PhysicalEvidenceError("%s has an invalid identifier" % label)
    return value


def _integer(value, label, minimum=0, maximum=0x7FFFFFFFFFFFFFFF):
    if isinstance(value, bool) or not isinstance(value, int):
        raise PhysicalEvidenceError("%s must be an integer" % label)
    if value < minimum or value > maximum:
        raise PhysicalEvidenceError("%s is out of range" % label)
    return value


def _boolean(value, label):
    if not isinstance(value, bool):
        raise PhysicalEvidenceError("%s must be boolean" % label)
    return value


def _digest(value, label):
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        raise PhysicalEvidenceError("%s must be lowercase SHA-256" % label)
    if value == "0" * 64:
        raise PhysicalEvidenceError("%s must not be the all-zero placeholder" % label)
    return value


def _timestamp(value, label):
    value = _string(value, label, maximum=64)
    if not value.endswith("+00:00"):
        raise PhysicalEvidenceError("%s must use explicit UTC +00:00" % label)
    try:
        parsed = datetime.datetime.fromisoformat(value)
    except ValueError as exc:
        raise PhysicalEvidenceError("%s is not ISO-8601" % label) from exc
    if parsed.tzinfo is None or parsed.utcoffset() != datetime.timedelta(0):
        raise PhysicalEvidenceError("%s must be UTC" % label)
    if parsed.isoformat() != value:
        raise PhysicalEvidenceError("%s must use canonical ISO-8601 text" % label)
    return parsed


def _relative_path(value, label):
    value = _string(value, label, maximum=512)
    if "\\" in value:
        raise PhysicalEvidenceError("%s contains a nonportable separator" % label)
    path = PurePosixPath(value)
    if path.is_absolute() or value != path.as_posix():
        raise PhysicalEvidenceError("%s must be a canonical relative path" % label)
    if not path.parts or any(part in ("", ".", "..") for part in path.parts):
        raise PhysicalEvidenceError("%s contains an unsafe component" % label)
    return value


def _validate_actor(value, label):
    value = _mapping(value, label)
    _exact_keys(value, ("id", "team", "role"), (), label)
    return {
        "id": _identifier(value["id"], label + ".id"),
        "team": _identifier(value["team"], label + ".team"),
        "role": _identifier(value["role"], label + ".role"),
    }


def _validate_actors(value):
    value = _mapping(value, "actors")
    _exact_keys(value, ("operator", "witness", "reviewer"), (), "actors")
    actors = {key: _validate_actor(value[key], "actors.%s" % key) for key in value}
    ids = [actor["id"] for actor in actors.values()]
    teams = [actor["team"] for actor in actors.values()]
    if len(set(ids)) != len(ids):
        raise PhysicalEvidenceError("operator, witness, and reviewer identities must differ")
    if len(set(teams)) != len(teams):
        raise PhysicalEvidenceError("operator, witness, and reviewer teams must differ")
    for key, actor in actors.items():
        if actor["role"] != key:
            raise PhysicalEvidenceError("actors.%s.role must equal %s" % (key, key))
    return actors


def _validate_target(value):
    value = _mapping(value, "target")
    required = (
        "bdf", "vendor", "device", "subsystem_vendor", "subsystem_device",
        "gpu_uuid", "serial", "die_identity_sha256", "board_identity_sha256",
        "board_revision",
    )
    _exact_keys(value, required, (), "target")
    if not isinstance(value["bdf"], str) or not BDF_RE.fullmatch(value["bdf"]):
        raise PhysicalEvidenceError("target.bdf must be a canonical PCI BDF")
    for key in ("vendor", "device", "subsystem_vendor", "subsystem_device"):
        if not isinstance(value[key], str) or not HEX16_RE.fullmatch(value[key]):
            raise PhysicalEvidenceError("target.%s must be lowercase 16-bit hex" % key)
    for key in ("gpu_uuid", "serial", "board_revision"):
        _string(value[key], "target.%s" % key, maximum=128)
    _digest(value["die_identity_sha256"], "target.die_identity_sha256")
    _digest(value["board_identity_sha256"], "target.board_identity_sha256")
    return value


def _validate_environment(value):
    value = _mapping(value, "environment")
    required = (
        "host_boot_id_sha256", "kernel_sha256", "driver_sha256",
        "tool_sha256", "helper_sha256", "firmware_sha256", "vbios_sha256",
        "spi_sha256", "board_profile_sha256", "waveform_profile_sha256",
    )
    _exact_keys(value, required, (), "environment")
    for key in required:
        _digest(value[key], "environment.%s" % key)
    return value


def _validate_artifacts(items, actors, interval_start, interval_end):
    if not isinstance(items, list) or not items:
        raise PhysicalEvidenceError("artifacts must be a nonempty array")
    paths = {}
    roles = {}
    actor_ids = {actor["id"] for actor in actors.values()}
    for index, item in enumerate(items):
        label = "artifacts[%d]" % index
        item = _mapping(item, label)
        _exact_keys(
            item,
            ("path", "role", "media_type", "sha256", "size_bytes",
             "producer_id", "capture_utc"),
            (), label,
        )
        path = _relative_path(item["path"], label + ".path")
        role = _string(item["role"], label + ".role", maximum=128)
        if not ROLE_RE.fullmatch(role):
            raise PhysicalEvidenceError("%s.role is invalid" % label)
        if path in paths:
            raise PhysicalEvidenceError("duplicate artifact path %s" % path)
        if role in roles:
            raise PhysicalEvidenceError("duplicate artifact role %s" % role)
        producer_id = _identifier(item["producer_id"], label + ".producer_id")
        if producer_id not in actor_ids:
            raise PhysicalEvidenceError("%s producer is not a declared actor" % label)
        if role == "independent-review" and producer_id != actors["reviewer"]["id"]:
            raise PhysicalEvidenceError("independent-review must be produced by the reviewer")
        _string(item["media_type"], label + ".media_type", maximum=128)
        _digest(item["sha256"], label + ".sha256")
        _integer(
            item["size_bytes"], label + ".size_bytes", 1, MAX_ARTIFACT_BYTES
        )
        captured = _timestamp(item["capture_utc"], label + ".capture_utc")
        if captured < interval_start or captured > interval_end:
            raise PhysicalEvidenceError("%s capture is outside the campaign interval" % label)
        paths[path] = item
        roles[role] = item
    return paths, roles


def _validate_swiff_declared_chronology(roles):
    """Check only timestamp claims; artifact contents remain unparsed here."""
    for earlier, later, strict in SWIFF_DECLARED_TIME_ORDER:
        if earlier not in roles or later not in roles:
            continue  # The transition log is conditional on a declared transition.
        left = _timestamp(roles[earlier]["capture_utc"], earlier + ".capture_utc")
        right = _timestamp(roles[later]["capture_utc"], later + ".capture_utc")
        inverted = left >= right if strict else left > right
        if inverted:
            raise PhysicalEvidenceError(
                "SW-IFF declared chronology is inverted: %s before %s"
                % (earlier, later)
            )


def _validate_converted_declared_chronology(roles):
    """Require the three named state captures to follow their claimed epochs."""
    sequence = (
        "pre-main-rir", "immediate-post-main-rir", "post-cold-main-rir"
    )
    times = [
        _timestamp(roles[role]["capture_utc"], role + ".capture_utc")
        for role in sequence
    ]
    if not (times[0] < times[1] < times[2]):
        raise PhysicalEvidenceError(
            "converted-20b5 declared pre/immediate/post-cold chronology is inverted"
        )


def _claim_keys(claims, required, campaign_type):
    _exact_keys(claims, required, (), "claims[%s]" % campaign_type)


def _string_list(value, label, required_values=None):
    if not isinstance(value, list) or not value:
        raise PhysicalEvidenceError("%s must be a nonempty array" % label)
    result = [_identifier(item, "%s[%d]" % (label, index)) for index, item in enumerate(value)]
    if len(result) != len(set(result)):
        raise PhysicalEvidenceError("%s contains duplicates" % label)
    if required_values is not None and set(result) != set(required_values):
        raise PhysicalEvidenceError("%s must equal %s" % (label, list(required_values)))
    return result


def _validate_claims(campaign_type, value, actors):
    claims = _mapping(value, "claims")
    conditions: list[bool] = []
    required: tuple[str, ...]
    if campaign_type == "held-2080":
        required = (
            "observed_device_id", "independent_held_reads", "control_classes",
            "same_device_epoch", "dsov_observed_zero", "controller_idle_observed",
            "crc_valid_observed", "main_rir_double_pass_equal",
            "otp_eligibility_claimed",
        )
        _claim_keys(claims, required, campaign_type)
        if claims["observed_device_id"] not in ("0x2080", "other"):
            raise PhysicalEvidenceError("claims.observed_device_id is invalid")
        conditions.extend((
            claims["observed_device_id"] == "0x2080",
            _integer(claims["independent_held_reads"], "claims.independent_held_reads", 0, 1000) >= 2,
            set(_string_list(claims["control_classes"], "claims.control_classes", CONTROL_CLASSES)) == set(CONTROL_CLASSES),
        ))
        for key in required[3:8]:
            conditions.append(_boolean(claims[key], "claims.%s" % key))
        if _boolean(claims["otp_eligibility_claimed"], "claims.otp_eligibility_claimed"):
            raise PhysicalEvidenceError("a held-state package must not claim OTP eligibility")
    elif campaign_type == "converted-20b5":
        required = (
            "observed_device_id", "same_die_all_epochs", "cold_power_removed",
            "cold_cycles", "durable_journal_complete", "full_hbm_bytes_tested",
            "hbm_data_passed", "ecc_validation_passed",
        )
        _claim_keys(claims, required, campaign_type)
        if claims["observed_device_id"] not in ("0x20b5", "other"):
            raise PhysicalEvidenceError("claims.observed_device_id is invalid")
        conditions.extend((
            claims["observed_device_id"] == "0x20b5",
            _boolean(claims["same_die_all_epochs"], "claims.same_die_all_epochs"),
            _boolean(claims["cold_power_removed"], "claims.cold_power_removed"),
            _integer(claims["cold_cycles"], "claims.cold_cycles", 0, 1000) >= 1,
            _boolean(claims["durable_journal_complete"], "claims.durable_journal_complete"),
            _integer(claims["full_hbm_bytes_tested"], "claims.full_hbm_bytes_tested", 0, 1 << 50) >= 80 * 1024 ** 3,
            _boolean(claims["hbm_data_passed"], "claims.hbm_data_passed"),
            _boolean(claims["ecc_validation_passed"], "claims.ecc_validation_passed"),
        ))
    elif campaign_type == "electrical-programming":
        required = (
            "instrument_calibration_current", "package_or_vrm_probed",
            "source_voltage_measured", "source_current_measured",
            "reset_measured", "all_relevant_rails_measured",
            "min_typ_max_established", "source_low_independently_detected",
        )
        _claim_keys(claims, required, campaign_type)
        conditions.extend(_boolean(claims[key], "claims.%s" % key) for key in required)
    elif campaign_type == "power-loss":
        required = (
            "expected_boundaries", "tested_boundaries", "command_phases_complete",
            "ambiguous_pulses", "automatic_retries_after_ambiguous",
            "poison_survived_rebind_reboot", "cleanup_writes_while_unknown",
        )
        _claim_keys(claims, required, campaign_type)
        expected = _integer(claims["expected_boundaries"], "claims.expected_boundaries", 1, 100000)
        tested = _integer(claims["tested_boundaries"], "claims.tested_boundaries", 0, 100000)
        conditions.extend((
            tested == expected,
            _boolean(claims["command_phases_complete"], "claims.command_phases_complete"),
            _integer(claims["ambiguous_pulses"], "claims.ambiguous_pulses", 1, 100000) >= 1,
            _integer(claims["automatic_retries_after_ambiguous"], "claims.automatic_retries_after_ambiguous", 0, 100000) == 0,
            _boolean(claims["poison_survived_rebind_reboot"], "claims.poison_survived_rebind_reboot"),
            not _boolean(claims["cleanup_writes_while_unknown"], "claims.cleanup_writes_while_unknown"),
        ))
    elif campaign_type == "plane-cold-recovery":
        required = (
            "plane", "cold_boots", "controls", "pre_post_same_die",
            "state_persisted", "functional_validation_passed",
        )
        _claim_keys(claims, required, campaign_type)
        if claims["plane"] not in PLANES:
            raise PhysicalEvidenceError("claims.plane must be FF, FPF, or IFF")
        conditions.extend((
            _integer(claims["cold_boots"], "claims.cold_boots", 0, 1000) >= 2,
            set(_string_list(claims["controls"], "claims.controls", COLD_CONTROLS)) == set(COLD_CONTROLS),
            _boolean(claims["pre_post_same_die"], "claims.pre_post_same_die"),
            _boolean(claims["state_persisted"], "claims.state_persisted"),
            _boolean(claims["functional_validation_passed"], "claims.functional_validation_passed"),
        ))
    elif campaign_type == "feature-ab":
        required = (
            "feature_id", "coordinate", "same_board_revision",
            "only_intended_coordinate_differs", "workloads", "a_b_difference_observed",
            "cold_persistence_observed",
        )
        _claim_keys(claims, required, campaign_type)
        _identifier(claims["feature_id"], "claims.feature_id")
        _string(claims["coordinate"], "claims.coordinate", maximum=128)
        _string_list(claims["workloads"], "claims.workloads")
        conditions.extend((
            _boolean(claims["same_board_revision"], "claims.same_board_revision"),
            _boolean(claims["only_intended_coordinate_differs"], "claims.only_intended_coordinate_differs"),
            _boolean(claims["a_b_difference_observed"], "claims.a_b_difference_observed"),
            _boolean(claims["cold_persistence_observed"], "claims.cold_persistence_observed"),
        ))
    elif campaign_type == "swiff-volatile-ab":
        required = (
            "hypothesis_id", "feature_id", "target_ids", "transition",
            "same_die_all_epochs", "held_goldilocks_observed",
            "held_main_rir_double_pass_equal", "only_intended_swiff_difference",
            "saved_image_complete", "applied_readback_equal",
            "post_transition_readback_equal", "a_b_workloads_passed",
            "restored_readback_equal", "post_cold_main_rir_equal_to_normal",
            "cold_power_removed", "permanent_burn_count",
            "controller_uncertainty_observed",
        )
        _claim_keys(claims, required, campaign_type)
        _identifier(claims["hypothesis_id"], "claims.hypothesis_id")
        _identifier(claims["feature_id"], "claims.feature_id")
        targets = _string_list(claims["target_ids"], "claims.target_ids")
        if not targets or len(set(targets)) != len(targets):
            raise PhysicalEvidenceError("claims.target_ids must be unique and nonempty")
        if claims["transition"] not in ("none", "flr", "driver-rebind"):
            raise PhysicalEvidenceError("claims.transition is unsupported")
        conditions.extend(
            _boolean(claims[key], "claims.%s" % key)
            for key in required[4:15]
        )
        conditions.extend((
            _integer(claims["permanent_burn_count"], "claims.permanent_burn_count", 0, 100000) == 0,
            not _boolean(claims["controller_uncertainty_observed"], "claims.controller_uncertainty_observed"),
        ))
    elif campaign_type == "nvlink-routing":
        required = (
            "expected_links", "mapped_links", "global_and_per_link_distinguished",
            "board_routing_recorded", "bridge_power_routing_recorded",
            "training_passed", "bidirectional_traffic_passed",
            "post_traffic_counters_clean",
        )
        _claim_keys(claims, required, campaign_type)
        expected = _integer(claims["expected_links"], "claims.expected_links", 1, 64)
        mapped = _integer(claims["mapped_links"], "claims.mapped_links", 0, 64)
        conditions.append(mapped == expected)
        conditions.extend(_boolean(claims[key], "claims.%s" % key) for key in required[2:])
    elif campaign_type == "independent-reproduction":
        required = (
            "origin_team", "reproducer_team", "published_bundle_sha256",
            "private_signing_keys_shared", "mutable_host_state_shared",
            "same_policy_and_firmware", "negative_partial_results_retained",
            "result",
        )
        _claim_keys(claims, required, campaign_type)
        origin = _identifier(claims["origin_team"], "claims.origin_team")
        reproducer = _identifier(claims["reproducer_team"], "claims.reproducer_team")
        _digest(claims["published_bundle_sha256"], "claims.published_bundle_sha256")
        if claims["result"] not in ("PASS", "FAIL", "PARTIAL"):
            raise PhysicalEvidenceError("claims.result must be PASS, FAIL, or PARTIAL")
        conditions.extend((
            origin != reproducer,
            reproducer == actors["operator"]["team"],
            not _boolean(claims["private_signing_keys_shared"], "claims.private_signing_keys_shared"),
            not _boolean(claims["mutable_host_state_shared"], "claims.mutable_host_state_shared"),
            _boolean(claims["same_policy_and_firmware"], "claims.same_policy_and_firmware"),
            _boolean(claims["negative_partial_results_retained"], "claims.negative_partial_results_retained"),
            claims["result"] == "PASS",
        ))
    else:  # pragma: no cover - guarded by the caller
        raise PhysicalEvidenceError("unsupported campaign type")
    return all(conditions), len(conditions), sum(bool(item) for item in conditions)


def validate_manifest(value):
    value = _mapping(value, "manifest")
    required = (
        "schema", "canonicalization", "created_utc", "campaign_id",
        "campaign_type", "interval", "actors", "target", "environment",
        "claims", "artifacts", "execution",
    )
    _exact_keys(value, required, (), "manifest")
    if value["schema"] != MANIFEST_SCHEMA:
        raise PhysicalEvidenceError("unsupported manifest schema")
    if value["canonicalization"] != CANONICALIZATION:
        raise PhysicalEvidenceError("unsupported canonicalization")
    created = _timestamp(value["created_utc"], "created_utc")
    _identifier(value["campaign_id"], "campaign_id")
    campaign_type = value["campaign_type"]
    if campaign_type not in CAMPAIGN_REQUIRED_ROLES:
        raise PhysicalEvidenceError("unsupported campaign_type")
    interval = _mapping(value["interval"], "interval")
    _exact_keys(interval, ("start_utc", "end_utc"), (), "interval")
    start = _timestamp(interval["start_utc"], "interval.start_utc")
    end = _timestamp(interval["end_utc"], "interval.end_utc")
    if end < start:
        raise PhysicalEvidenceError("campaign interval ends before it starts")
    if created < end:
        raise PhysicalEvidenceError("created_utc predates the end of the campaign")
    actors = _validate_actors(value["actors"])
    _validate_target(value["target"])
    _validate_environment(value["environment"])
    paths, roles = _validate_artifacts(value["artifacts"], actors, start, end)
    missing_roles = sorted(set(CAMPAIGN_REQUIRED_ROLES[campaign_type]) - set(roles))
    if missing_roles:
        raise PhysicalEvidenceError("missing required artifact roles: %s" % missing_roles)
    claims_complete, condition_count, passed_conditions = _validate_claims(
        campaign_type, value["claims"], actors
    )
    if campaign_type == "converted-20b5":
        _validate_converted_declared_chronology(roles)
    if campaign_type == "swiff-volatile-ab":
        if value["claims"]["transition"] in ("flr", "driver-rebind"):
            if "swiff-transition-log" not in roles:
                raise PhysicalEvidenceError(
                    "missing required artifact roles: ['swiff-transition-log']"
                )
        _validate_swiff_declared_chronology(roles)
    execution = _mapping(value["execution"], "execution")
    _exact_keys(
        execution,
        ("mode", "hardware_access_performed_by_validator", "execution_authorized"),
        (), "execution",
    )
    if execution["mode"] != "evidence-only":
        raise PhysicalEvidenceError("execution.mode must be evidence-only")
    if _boolean(
        execution["hardware_access_performed_by_validator"],
        "execution.hardware_access_performed_by_validator",
    ):
        raise PhysicalEvidenceError("validator hardware access must remain false")
    if _boolean(execution["execution_authorized"], "execution.execution_authorized"):
        raise PhysicalEvidenceError("evidence manifests cannot authorize execution")
    return {
        "campaign_type": campaign_type,
        "paths": paths,
        "roles": roles,
        "claims_complete": claims_complete,
        "condition_count": condition_count,
        "passed_conditions": passed_conditions,
    }


def _hash_relative_file(root_fd, relative, expected_size):
    parts = PurePosixPath(relative).parts
    directory_fd = os.dup(root_fd)
    file_fd = -1
    directory_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) |
        getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    )
    file_flags = (
        os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) |
        getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    )
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, directory_flags, dir_fd=directory_fd)
            os.close(directory_fd)
            directory_fd = next_fd
        file_fd = os.open(parts[-1], file_flags, dir_fd=directory_fd)
        before = os.fstat(file_fd)
        if not stat.S_ISREG(before.st_mode):
            raise OSError("evidence entry is not a regular file")
        if before.st_size != expected_size:
            raise OSError("evidence entry size differs from the manifest")
        digest = hashlib.sha256()
        size = 0
        while True:
            chunk = os.read(file_fd, 1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > expected_size:
                raise OSError("evidence entry grew while it was being hashed")
            digest.update(chunk)
        after = os.fstat(file_fd)
        if size != expected_size:
            raise OSError("evidence entry ended before its declared size")
        if (
            before.st_dev, before.st_ino, before.st_mode, before.st_size,
            before.st_mtime_ns, before.st_ctime_ns,
        ) != (
            after.st_dev, after.st_ino, after.st_mode, after.st_size,
            after.st_mtime_ns, after.st_ctime_ns,
        ):
            raise OSError("evidence entry changed while it was being hashed")
        return digest.hexdigest(), size
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        os.close(directory_fd)


def _inventory_evidence_root(root):
    actual = set()
    unsafe = []
    traversal_errors = []

    def onerror(error):
        traversal_errors.append(str(error))

    for directory, directory_names, file_names in os.walk(
            root, followlinks=False, onerror=onerror):
        directory_path = Path(directory)
        for name in list(directory_names):
            child = directory_path / name
            if child.is_symlink():
                unsafe.append(child.relative_to(root).as_posix())
                directory_names.remove(name)
        for name in file_names:
            child = directory_path / name
            relative = child.relative_to(root).as_posix()
            if child.is_symlink() or not child.is_file():
                unsafe.append(relative)
            else:
                actual.add(relative)
    return actual, sorted(unsafe), sorted(traversal_errors)


def verify_evidence_root(root, paths):
    root = Path(root)
    errors = []
    if root.is_symlink() or not root.is_dir():
        return {"verified": False, "errors": ["evidence root is not a real directory"],
                "files_checked": 0, "missing": sorted(paths), "unmanifested": []}
    root_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) |
        getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    )
    try:
        root_fd = os.open(root, root_flags)
    except OSError as exc:
        return {"verified": False, "errors": ["cannot seal evidence root: %s" % exc],
                "files_checked": 0, "missing": sorted(paths), "unmanifested": []}
    expected = set(paths)
    missing = []
    unmanifested = []
    checked = 0
    try:
        root_identity = os.fstat(root_fd)
        actual, unsafe, traversal_errors = _inventory_evidence_root(root)
        if traversal_errors:
            errors.append("evidence traversal errors: %s" % traversal_errors)
        if unsafe:
            errors.append("symlink/nonregular evidence entries: %s" % unsafe)
        missing = sorted(expected - actual)
        unmanifested = sorted(actual - expected)
        if missing:
            errors.append("missing evidence files: %s" % missing)
        if unmanifested:
            errors.append("unmanifested evidence files: %s" % unmanifested)
        for relative in sorted(expected & actual):
            try:
                artifact = paths[relative]
                digest, size = _hash_relative_file(
                    root_fd, relative, artifact["size_bytes"]
                )
            except OSError as exc:
                errors.append("cannot safely hash %s: %s" % (relative, exc))
                continue
            checked += 1
            if digest != artifact["sha256"] or size != artifact["size_bytes"]:
                errors.append("artifact bytes differ: %s" % relative)
        final_actual, final_unsafe, final_traversal_errors = (
            _inventory_evidence_root(root)
        )
        try:
            final_identity = os.stat(root, follow_symlinks=False)
        except OSError as exc:
            errors.append("cannot restat evidence root: %s" % exc)
        else:
            if (root_identity.st_dev, root_identity.st_ino) != (
                    final_identity.st_dev, final_identity.st_ino):
                errors.append("evidence root identity changed during verification")
        if (
            final_actual != actual or final_unsafe != unsafe or
            final_traversal_errors != traversal_errors
        ):
            errors.append("evidence tree changed during verification")
    finally:
        os.close(root_fd)
    return {"verified": not errors, "errors": errors, "files_checked": checked,
            "missing": missing, "unmanifested": unmanifested}


def assess_manifest(value, raw_bytes=None, evidence_root=None):
    validated = validate_manifest(value)
    canonical = canonical_json(value)
    input_canonical = raw_bytes is not None and raw_bytes == canonical
    if evidence_root is None:
        evidence = {"verified": False, "errors": ["evidence bytes were not checked"],
                    "files_checked": 0, "missing": [], "unmanifested": []}
    else:
        evidence = verify_evidence_root(evidence_root, validated["paths"])
    package_complete = input_canonical and evidence["verified"]
    if not input_canonical or not evidence["verified"]:
        status = "FAIL"
    elif validated["claims_complete"]:
        status = "REVIEW_READY"
    else:
        status = "INCOMPLETE"
    return {
        "schema": REPORT_SCHEMA,
        "manifest_sha256": sha256_hex(canonical),
        "campaign_id": value["campaign_id"],
        "campaign_type": validated["campaign_type"],
        "input_canonical": input_canonical,
        "artifact_bytes": evidence,
        "required_roles": list(CAMPAIGN_REQUIRED_ROLES[validated["campaign_type"]]),
        "required_roles_present": True,
        "condition_count": validated["condition_count"],
        "passed_condition_count": validated["passed_conditions"],
        "claimed_conditions_complete": validated["claims_complete"],
        "package_complete": package_complete,
        "overall_status": status,
        "evidence_stage": "observed" if package_complete else "unverified",
        "representable": package_complete,
        "plannable": False,
        "execution_eligible": False,
        "physically_validated": False,
        "eligible_for_independent_physical_review": (
            package_complete and validated["claims_complete"]
        ),
        "physical_validation_reason": (
            "canonical closure verifies retained bytes and declared conditions only; "
            "it cannot establish laboratory truth, causality, calibration, or "
            "independent reproduction"
        ),
        "artifact_validation_is_physical_truth": False,
        "actor_identities_authenticated": False,
        "hardware_access_performed": False,
        "execution_authorized": False,
    }


def load_manifest(data):
    value = strict_json_loads(data)
    validate_manifest(value)
    return value


def schema_document():
    campaign_types: dict[str, dict[str, object]] = {
        key: {"required_artifact_roles": list(value)}
        for key, value in sorted(CAMPAIGN_REQUIRED_ROLES.items())
    }
    campaign_types["swiff-volatile-ab"]["conditional_artifact_roles"] = {
        "flr": ["swiff-transition-log"],
        "driver-rebind": ["swiff-transition-log"],
    }
    return {
        "schema": CATALOG_SCHEMA,
        "manifest_schema": MANIFEST_SCHEMA,
        "canonicalization": CANONICALIZATION,
        "campaign_types": campaign_types,
        "planes": list(PLANES),
        "manifest_closure_required": True,
        "actor_identity_and_team_separation_required": True,
        "artifact_validation_is_physical_truth": False,
        "hardware_access": "absent",
        "execution_authorized": False,
    }


def template_document(campaign_type):
    if campaign_type not in CAMPAIGN_REQUIRED_ROLES:
        raise PhysicalEvidenceError("unsupported campaign_type")
    return {
        "schema": TEMPLATE_SCHEMA,
        "manifest_schema": MANIFEST_SCHEMA,
        "campaign_type": campaign_type,
        "required_artifact_roles": list(CAMPAIGN_REQUIRED_ROLES[campaign_type]),
        "conditional_artifact_roles": (
            {"flr": ["swiff-transition-log"],
             "driver-rebind": ["swiff-transition-log"]}
            if campaign_type == "swiff-volatile-ab" else {}
        ),
        "instructions": [
            "replace every placeholder and emit canonical ASCII integer-only JSON",
            "manifest every regular file and no other file under the evidence root",
            "use distinct operator, witness, and reviewer identities and teams",
            "a verified package remains a review candidate, not physical truth",
        ],
        "execution_authorized": False,
    }
