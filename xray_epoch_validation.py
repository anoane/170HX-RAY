#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Strict, hardware-inert post-epoch functional-evidence validation.

The module validates content-addressed evidence already produced by external
test harnesses.  It never starts a workload, opens a GPU, changes power state,
or turns a declared result into physical proof without verifying every
manifested byte.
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

LEGACY_MANIFEST_SCHEMA = "170hx-xray-epoch-validation-manifest-v1"
MANIFEST_SCHEMA = "170hx-xray-epoch-validation-manifest-v2"
REPORT_SCHEMA = "170hx-xray-epoch-validation-report-v2"
CANONICALIZATION = "xray-ascii-integer-json-v1"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
HEX16_RE = re.compile(r"^0x[0-9a-f]{4}$")
HEX8_RE = re.compile(r"^0x[0-9a-f]{2}$")
TEST_STATUSES = ("PASS", "FAIL", "BLOCKED", "SKIPPED", "NOT_SUPPORTED")
ASSERTION_STATUSES = ("PASS", "FAIL", "UNKNOWN")
MAX_MANIFEST_BYTES = 16 * 1024 * 1024
MAX_POWER_TRACE_LINE_BYTES = 256
POWER_TRACE_SCHEMA = "170hx-xray-power-trace-jsonl-v1"


TEST_ASSERTIONS = {
    "hbm-address": (
        "advertised-range-covered", "newly-exposed-range-covered",
        "address-walk", "anti-alias",
    ),
    "hbm-data": (
        "walking-ones", "walking-zeroes", "fixed-patterns",
        "random-patterns", "retention",
    ),
    "hbm-ecc": (
        "ecc-state-readback", "full-range-scrub", "corrected-count-stable",
        "uncorrected-count-zero",
    ),
    "sm-identity": (
        "enumerated-id-set-exact", "every-sm-exercised", "no-missing-sm",
        "no-unexpected-sm",
    ),
    "sm-operation-classes": (
        "fp64", "fp32", "tf32", "fp16", "bf16", "int64", "int32",
        "int8", "int4", "tensor", "load-store", "atomics", "barrier",
    ),
    "pcie-endpoint-training": (
        "endpoint-capability", "endpoint-negotiated-speed",
        "endpoint-negotiated-width", "endpoint-aer-clean",
    ),
    "pcie-root-training": (
        "root-capability", "root-negotiated-speed", "root-negotiated-width",
        "root-aer-clean",
    ),
    "pcie-p2p-traffic": (
        "peer-pair-selection-recorded", "direct-peer-path-tested",
        "host-staged-path-tested", "chunk-size-sweep", "latency-recorded",
        "bandwidth-recorded", "data-integrity",
    ),
    "gds-storage-io": (
        "gpu-selection-recorded", "nvme-selection-recorded",
        "nvme-link-capability-recorded", "direct-storage-path-verified",
        "file-size-sweep", "latency-recorded", "bandwidth-recorded",
        "data-integrity",
    ),
    "nvlink-training": (
        "expected-links-present", "per-link-state-active",
        "per-link-error-counters-clean",
    ),
    "nvlink-traffic": (
        "bidirectional-traffic", "per-link-bandwidth", "per-link-latency",
        "post-traffic-errors-clean",
    ),
    "mig-lifecycle": (
        "mode-enable", "profile-enumeration", "gi-create-destroy",
        "ci-create-destroy", "profile-isolation", "mode-disable",
    ),
    "nvdec-workload": (
        "engine-enumeration", "known-answer-decode", "output-hash",
    ),
    "nvjpg-workload": (
        "engine-enumeration", "known-answer-jpeg", "output-hash",
    ),
    "ofa-workload": (
        "engine-enumeration", "known-answer-flow", "output-hash",
    ),
    "ecc-injection": (
        "injection-supported", "correctable-injection", "data-corrected",
        "uncorrectable-path-contained",
    ),
    "ecc-counters": (
        "baseline-captured", "corrected-counter-increment",
        "uncorrected-counter-increment", "counter-clear-or-persistence",
    ),
    "power-envelope": (
        "requested-limit-held", "draw-min-recorded", "draw-max-recorded",
        "draw-average-recorded", "no-power-violation",
    ),
    "clock-envelope": (
        "graphics-clock-range", "sm-clock-range", "memory-clock-range",
        "no-unexpected-throttle",
    ),
    "thermal-envelope": (
        "gpu-temperature-range", "hbm-temperature-range",
        "hotspot-temperature-range", "no-thermal-violation",
    ),
    "long-duration-stability": (
        "minimum-duration-met", "workload-continuity", "no-xid",
        "no-aer", "no-ecc-regression", "no-data-mismatch",
    ),
    "repeated-cold-boots": (
        "minimum-cold-boots-met", "identity-stable", "main-rir-stable",
        "feature-state-stable", "functional-smoke-each-boot",
    ),
}

DOMAIN_TESTS = {
    "hbm": ("hbm-address", "hbm-data", "hbm-ecc"),
    "sm": ("sm-identity", "sm-operation-classes"),
    "pcie": (
        "pcie-endpoint-training", "pcie-root-training", "pcie-p2p-traffic",
    ),
    "storage": ("gds-storage-io",),
    "nvlink": ("nvlink-training", "nvlink-traffic"),
    "mig": ("mig-lifecycle",),
    "media": ("nvdec-workload", "nvjpg-workload", "ofa-workload"),
    "ecc": ("ecc-injection", "ecc-counters"),
    "envelopes": ("power-envelope", "clock-envelope", "thermal-envelope"),
    "stability": ("long-duration-stability", "repeated-cold-boots"),
}


class EpochValidationError(ValueError):
    """Malformed, ambiguous, unbound, or noncanonical validation evidence."""


def _duplicate_free(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EpochValidationError("duplicate JSON key %r" % key)
        result[key] = value
    return result


def _reject_float(value):
    raise EpochValidationError("floating-point JSON is forbidden: %s" % value)


def _reject_constant(value):
    raise EpochValidationError("non-finite JSON is forbidden: %s" % value)


def strict_json_loads(data):
    if isinstance(data, bytes):
        if len(data) > MAX_MANIFEST_BYTES:
            raise EpochValidationError("manifest exceeds the size limit")
        try:
            data = data.decode("ascii", errors="strict")
        except UnicodeError as exc:
            raise EpochValidationError("manifest must be ASCII") from exc
    if not isinstance(data, str):
        raise EpochValidationError("manifest must be bytes or text")
    try:
        encoded = data.encode("ascii", errors="strict")
    except UnicodeError as exc:
        raise EpochValidationError("manifest must be ASCII") from exc
    if len(encoded) > MAX_MANIFEST_BYTES:
        raise EpochValidationError("manifest exceeds the size limit")
    try:
        return json.loads(
            data,
            object_pairs_hook=_duplicate_free,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except EpochValidationError:
        raise
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise EpochValidationError("invalid JSON: %s" % exc) from exc


def canonical_json(value):
    try:
        return json.dumps(
            value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise EpochValidationError("value is not canonical JSON: %s" % exc) from exc


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _mapping(value, label):
    if not isinstance(value, Mapping):
        raise EpochValidationError("%s must be an object" % label)
    return value


def _exact_keys(value, required, optional, label):
    keys = set(value)
    missing = sorted(set(required) - keys)
    extra = sorted(keys - set(required) - set(optional))
    if missing or extra:
        raise EpochValidationError(
            "%s key mismatch; missing=%s extra=%s" % (label, missing, extra)
        )


def _string(value, label, maximum=512):
    if not isinstance(value, str) or not value or len(value) > maximum:
        raise EpochValidationError(
            "%s must be a non-empty string of at most %d characters"
            % (label, maximum)
        )
    return value


def _integer(value, label, minimum=0, maximum=0x7FFFFFFFFFFFFFFF):
    if isinstance(value, bool) or not isinstance(value, int):
        raise EpochValidationError("%s must be an integer" % label)
    if not minimum <= value <= maximum:
        raise EpochValidationError(
            "%s must be between %d and %d" % (label, minimum, maximum)
        )
    return value


def _digest(value, label, nullable=False):
    if nullable and value is None:
        return None
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise EpochValidationError("%s must be lowercase SHA-256" % label)
    return value


def _timestamp(value, label):
    _string(value, label, 64)
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        result = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise EpochValidationError("%s must be ISO-8601" % label) from exc
    if result.tzinfo is None:
        raise EpochValidationError("%s must include a timezone" % label)
    return result.astimezone(datetime.timezone.utc)


def _relative_path(value, label):
    _string(value, label, 1024)
    if "\\" in value:
        raise EpochValidationError("%s must use POSIX separators" % label)
    path = PurePosixPath(value)
    if path.is_absolute() or str(path) != value or any(
        part in ("", ".", "..") for part in path.parts
    ):
        raise EpochValidationError("%s is not a safe canonical relative path" % label)
    return value


def _validate_target(value):
    value = _mapping(value, "target")
    required = (
        "bdf", "vendor", "device", "subsystem_vendor", "subsystem_device",
        "revision", "gpu_uuid", "serial", "board_id", "board_revision",
    )
    _exact_keys(value, required, (), "target")
    if not isinstance(value["bdf"], str) or BDF_RE.fullmatch(value["bdf"]) is None:
        raise EpochValidationError("target.bdf must be a canonical lowercase full BDF")
    for key in ("vendor", "device", "subsystem_vendor", "subsystem_device"):
        if not isinstance(value[key], str) or HEX16_RE.fullmatch(value[key]) is None:
            raise EpochValidationError("target.%s must be 0xXXXX lowercase" % key)
    if not isinstance(value["revision"], str) or HEX8_RE.fullmatch(value["revision"]) is None:
        raise EpochValidationError("target.revision must be 0xXX lowercase")
    for key in ("gpu_uuid", "serial", "board_id", "board_revision"):
        _string(value[key], "target.%s" % key, 256)


def _validate_state(value):
    value = _mapping(value, "state_binding")
    required = (
        "main_idv2", "main_sha256", "rir_sha256", "capture_artifact_sha256",
        "cold_receipt_artifact_sha256", "prior_epoch_validation_sha256",
    )
    _exact_keys(value, required, (), "state_binding")
    for key in required[:-1]:
        _digest(value[key], "state_binding.%s" % key)
    _digest(
        value["prior_epoch_validation_sha256"],
        "state_binding.prior_epoch_validation_sha256", nullable=True,
    )


def _validate_cold_cycle(value):
    value = _mapping(value, "cold_cycle")
    required = (
        "attestation_artifact_sha256", "power_removed", "off_time_ms",
        "boot_id", "cold_boot_ordinal",
    )
    _exact_keys(value, required, (), "cold_cycle")
    _digest(value["attestation_artifact_sha256"], "cold_cycle.attestation_artifact_sha256")
    if value["power_removed"] is not True:
        raise EpochValidationError("cold_cycle.power_removed must be true")
    _integer(value["off_time_ms"], "cold_cycle.off_time_ms", 1)
    _string(value["boot_id"], "cold_cycle.boot_id", 256)
    _integer(value["cold_boot_ordinal"], "cold_cycle.cold_boot_ordinal", 1)


def epoch_binding_document(manifest):
    return {
        "campaign_id": manifest["campaign_id"],
        "route_id": manifest["route_id"],
        "epoch_index": manifest["epoch_index"],
        "epoch_label": manifest["epoch_label"],
        "target": manifest["target"],
        "state_binding": manifest["state_binding"],
        "cold_cycle": manifest["cold_cycle"],
    }


def epoch_binding_sha256(manifest):
    return sha256_hex(canonical_json(epoch_binding_document(manifest)))


def _validate_artifacts(items):
    if not isinstance(items, list) or not items:
        raise EpochValidationError("artifacts must be a non-empty list")
    by_digest = {}
    by_path = {}
    required = ("path", "role", "media_type", "sha256", "size_bytes")
    for index, item in enumerate(items):
        label = "artifacts[%d]" % index
        item = _mapping(item, label)
        _exact_keys(item, required, (), label)
        path = _relative_path(item["path"], label + ".path")
        digest = _digest(item["sha256"], label + ".sha256")
        _string(item["role"], label + ".role", 256)
        _string(item["media_type"], label + ".media_type", 256)
        _integer(item["size_bytes"], label + ".size_bytes", 1, 1 << 50)
        if path in by_path:
            raise EpochValidationError("duplicate artifact path %s" % path)
        if digest in by_digest:
            raise EpochValidationError("duplicate artifact digest %s is ambiguous" % digest)
        by_path[path] = item
        by_digest[digest] = item
    return by_digest, by_path


def _validate_toolchain(items, artifacts):
    if not isinstance(items, list) or not items:
        raise EpochValidationError("toolchain must be a non-empty list")
    roles = {}
    required = ("role", "name", "version", "artifact_sha256", "size_bytes")
    for index, item in enumerate(items):
        label = "toolchain[%d]" % index
        item = _mapping(item, label)
        _exact_keys(item, required, (), label)
        role = _string(item["role"], label + ".role", 128)
        if role in roles:
            raise EpochValidationError("duplicate toolchain role %s" % role)
        _string(item["name"], label + ".name", 256)
        _string(item["version"], label + ".version", 128)
        digest = _digest(item["artifact_sha256"], label + ".artifact_sha256")
        size = _integer(item["size_bytes"], label + ".size_bytes", 1, 1 << 50)
        if digest not in artifacts or artifacts[digest]["size_bytes"] != size:
            raise EpochValidationError("toolchain artifact is absent or size-mismatched")
        roles[role] = item
    return roles


def _validate_power_policy(value):
    value = _mapping(value, "power_policy")
    required = (
        "requested_limit_mw", "allowed_limit_drift_mw",
        "sampling_interval_ms", "minimum_samples",
    )
    _exact_keys(value, required, (), "power_policy")
    _integer(value["requested_limit_mw"], "power_policy.requested_limit_mw", 1)
    _integer(value["allowed_limit_drift_mw"], "power_policy.allowed_limit_drift_mw", 0)
    _integer(value["sampling_interval_ms"], "power_policy.sampling_interval_ms", 1)
    _integer(value["minimum_samples"], "power_policy.minimum_samples", 1)


def _validate_power(value, policy, artifacts, status, duration_ms, label):
    value = _mapping(value, label)
    required = (
        "collection_status", "requested_limit_mw", "limit_min_mw",
        "limit_max_mw", "limit_avg_mw", "draw_min_mw", "draw_max_mw",
        "draw_avg_mw", "sample_count", "sample_interval_ms",
        "trace_artifact_sha256",
    )
    _exact_keys(value, required, (), label)
    if value["collection_status"] not in ("collected", "not-collected"):
        raise EpochValidationError("%s.collection_status is invalid" % label)
    requested = _integer(value["requested_limit_mw"], label + ".requested_limit_mw", 1)
    if requested != policy["requested_limit_mw"]:
        raise EpochValidationError("%s requested limit differs from epoch policy" % label)
    interval = _integer(value["sample_interval_ms"], label + ".sample_interval_ms", 1)
    if interval != policy["sampling_interval_ms"]:
        raise EpochValidationError("%s sampling interval differs from epoch policy" % label)
    metric_keys = (
        "limit_min_mw", "limit_max_mw", "limit_avg_mw",
        "draw_min_mw", "draw_max_mw", "draw_avg_mw",
    )
    if value["collection_status"] == "not-collected":
        if status == "PASS":
            raise EpochValidationError("a PASS result requires collected power evidence")
        if any(value[key] is not None for key in metric_keys):
            raise EpochValidationError("uncollected power metrics must be null")
        if value["trace_artifact_sha256"] is not None:
            raise EpochValidationError("uncollected power trace must be null")
        if _integer(value["sample_count"], label + ".sample_count") != 0:
            raise EpochValidationError("uncollected power sample_count must be zero")
        return None
    values = {}
    for key in metric_keys:
        values[key] = _integer(value[key], label + "." + key, 0)
    count = _integer(value["sample_count"], label + ".sample_count", 1)
    if count < policy["minimum_samples"]:
        raise EpochValidationError("%s has fewer than the required power samples" % label)
    if (count - 1) * interval > duration_ms:
        raise EpochValidationError(
            "%s power sample count and interval exceed test duration" % label
        )
    if not (values["limit_min_mw"] <= values["limit_avg_mw"] <= values["limit_max_mw"]):
        raise EpochValidationError("%s limit min/avg/max ordering is invalid" % label)
    if not (values["draw_min_mw"] <= values["draw_avg_mw"] <= values["draw_max_mw"]):
        raise EpochValidationError("%s draw min/avg/max ordering is invalid" % label)
    drift = policy["allowed_limit_drift_mw"]
    if (abs(values["limit_min_mw"] - requested) > drift or
            abs(values["limit_max_mw"] - requested) > drift or
            abs(values["limit_avg_mw"] - requested) > drift):
        raise EpochValidationError("%s observed power limit exceeds allowed drift" % label)
    trace = _digest(value["trace_artifact_sha256"], label + ".trace_artifact_sha256")
    if trace not in artifacts:
        raise EpochValidationError("%s power trace artifact is absent" % label)
    return trace


def _validate_test_result(value, index, binding, tools, artifacts, policy):
    label = "test_results[%d]" % index
    value = _mapping(value, label)
    required = (
        "test_id", "status", "reason", "started_utc", "ended_utc",
        "duration_ms", "epoch_binding_sha256", "tool_role",
        "command_artifact_sha256", "parameters_artifact_sha256",
        "measurement_artifact_sha256", "log_artifact_sha256", "assertions",
        "power",
    )
    _exact_keys(value, required, (), label)
    test_id = value["test_id"]
    if test_id not in TEST_ASSERTIONS:
        raise EpochValidationError("%s.test_id is unknown" % label)
    status = value["status"]
    if status not in TEST_STATUSES:
        raise EpochValidationError("%s.status is invalid" % label)
    _string(value["reason"], label + ".reason", 2048)
    start = _timestamp(value["started_utc"], label + ".started_utc")
    end = _timestamp(value["ended_utc"], label + ".ended_utc")
    if end < start:
        raise EpochValidationError("%s ends before it starts" % label)
    duration = _integer(value["duration_ms"], label + ".duration_ms")
    elapsed = end - start
    if elapsed.microseconds % 1000:
        raise EpochValidationError("%s duration must be an exact millisecond" % label)
    actual_duration = (
        elapsed.days * 86400000 + elapsed.seconds * 1000 + elapsed.microseconds // 1000
    )
    if duration != actual_duration:
        raise EpochValidationError("%s duration does not match its timestamps" % label)
    if value["epoch_binding_sha256"] != binding:
        raise EpochValidationError("%s epoch binding differs" % label)
    role = _string(value["tool_role"], label + ".tool_role", 128)
    if role not in tools:
        raise EpochValidationError("%s refers to an unknown tool role" % label)
    referenced = set()
    for key in (
        "command_artifact_sha256", "parameters_artifact_sha256",
        "measurement_artifact_sha256", "log_artifact_sha256",
    ):
        digest = _digest(value[key], label + "." + key)
        if digest not in artifacts:
            raise EpochValidationError("%s.%s artifact is absent" % (label, key))
        referenced.add(digest)
    assertions = value["assertions"]
    if not isinstance(assertions, list):
        raise EpochValidationError("%s.assertions must be a list" % label)
    seen = set()
    statuses = []
    for assertion_index, assertion in enumerate(assertions):
        assertion_label = "%s.assertions[%d]" % (label, assertion_index)
        assertion = _mapping(assertion, assertion_label)
        _exact_keys(
            assertion, ("id", "status", "reason", "evidence_artifact_sha256"),
            (), assertion_label,
        )
        assertion_id = _string(assertion["id"], assertion_label + ".id", 128)
        if assertion_id in seen:
            raise EpochValidationError("%s repeats assertion %s" % (label, assertion_id))
        seen.add(assertion_id)
        assertion_status = assertion["status"]
        if assertion_status not in ASSERTION_STATUSES:
            raise EpochValidationError("%s.status is invalid" % assertion_label)
        statuses.append(assertion_status)
        _string(assertion["reason"], assertion_label + ".reason", 1024)
        digest = _digest(
            assertion["evidence_artifact_sha256"],
            assertion_label + ".evidence_artifact_sha256",
        )
        if digest not in artifacts:
            raise EpochValidationError("%s evidence artifact is absent" % assertion_label)
        referenced.add(digest)
    expected = set(TEST_ASSERTIONS[test_id])
    if seen != expected:
        raise EpochValidationError(
            "%s assertion set differs; missing=%s extra=%s"
            % (label, sorted(expected - seen), sorted(seen - expected))
        )
    if status == "PASS" and any(item != "PASS" for item in statuses):
        raise EpochValidationError("%s declares PASS with a non-PASS assertion" % label)
    if status == "FAIL" and "FAIL" not in statuses:
        raise EpochValidationError("%s declares FAIL without a failing assertion" % label)
    power_trace = _validate_power(
        value["power"], policy, artifacts, status, duration, label + ".power"
    )
    if power_trace is not None:
        referenced.add(power_trace)
    return test_id, referenced


def validate_manifest(value):
    value = _mapping(value, "manifest")
    required = (
        "schema", "canonicalization", "created_utc", "campaign_id",
        "route_id", "epoch_index", "epoch_label", "target", "state_binding",
        "cold_cycle", "epoch_binding_sha256", "power_policy", "artifacts",
        "toolchain", "test_results", "execution",
    )
    _exact_keys(value, required, (), "manifest")
    if value["schema"] not in (LEGACY_MANIFEST_SCHEMA, MANIFEST_SCHEMA):
        raise EpochValidationError("manifest schema mismatch")
    if value["canonicalization"] != CANONICALIZATION:
        raise EpochValidationError("manifest canonicalization mismatch")
    _timestamp(value["created_utc"], "created_utc")
    _string(value["campaign_id"], "campaign_id", 128)
    _string(value["route_id"], "route_id", 128)
    _integer(value["epoch_index"], "epoch_index")
    _string(value["epoch_label"], "epoch_label", 128)
    _validate_target(value["target"])
    _validate_state(value["state_binding"])
    _validate_cold_cycle(value["cold_cycle"])
    binding = epoch_binding_sha256(value)
    if value["epoch_binding_sha256"] != binding:
        raise EpochValidationError("epoch_binding_sha256 mismatch")
    _validate_power_policy(value["power_policy"])
    artifacts, paths = _validate_artifacts(value["artifacts"])
    tools = _validate_toolchain(value["toolchain"], artifacts)
    required_references = {
        value["state_binding"]["capture_artifact_sha256"],
        value["state_binding"]["cold_receipt_artifact_sha256"],
        value["cold_cycle"]["attestation_artifact_sha256"],
    }
    for digest in required_references:
        if digest not in artifacts:
            raise EpochValidationError("state/cold binding artifact is absent")
    referenced = set(required_references)
    referenced.update(item["artifact_sha256"] for item in value["toolchain"])
    if not isinstance(value["test_results"], list):
        raise EpochValidationError("test_results must be a list")
    results = {}
    for index, item in enumerate(value["test_results"]):
        test_id, test_references = _validate_test_result(
            item, index, binding, tools, artifacts, value["power_policy"]
        )
        if test_id in results:
            raise EpochValidationError("duplicate test result %s" % test_id)
        results[test_id] = item
        referenced.update(test_references)
    unused = sorted(set(artifacts) - referenced)
    if unused:
        raise EpochValidationError("unreferenced artifacts are forbidden: %s" % unused)
    execution = _mapping(value["execution"], "execution")
    _exact_keys(
        execution,
        ("mode", "hardware_access", "execution_authorized"), (), "execution",
    )
    if execution != {
        "mode": "evidence-only",
        "hardware_access": "absent",
        "execution_authorized": False,
    }:
        raise EpochValidationError("execution boundary must remain hardware-inert")
    return {
        "binding": binding,
        "artifacts": artifacts,
        "paths": paths,
        "results": results,
        "tools": tools,
        "legacy_power_trace": value["schema"] == LEGACY_MANIFEST_SCHEMA,
    }


class _PowerTraceAccumulator:
    """Check canonical sampled power bytes while the artifact is hashed."""

    def __init__(self):
        self.pending = b""
        self.count = 0
        self.first_elapsed_ms = None
        self.last_elapsed_ms = None
        self.min_delta_ms = None
        self.max_delta_ms = None
        self.limit_min_mw = None
        self.limit_max_mw = None
        self.limit_sum_mw = 0
        self.draw_min_mw = None
        self.draw_max_mw = None
        self.draw_sum_mw = 0

    def feed(self, chunk):
        parts = (self.pending + chunk).split(b"\n")
        self.pending = parts.pop()
        for line in parts:
            if not line or len(line) > MAX_POWER_TRACE_LINE_BYTES:
                raise EpochValidationError("power trace has an empty or oversized line")
            value = _mapping(strict_json_loads(line), "power trace sample")
            _exact_keys(
                value, ("elapsed_ms", "limit_mw", "draw_mw"), (),
                "power trace sample",
            )
            if canonical_json(value) != line:
                raise EpochValidationError("power trace line is not canonical JSON")
            elapsed = _integer(value["elapsed_ms"], "power trace elapsed_ms")
            limit = _integer(value["limit_mw"], "power trace limit_mw")
            draw = _integer(value["draw_mw"], "power trace draw_mw")
            if self.last_elapsed_ms is not None and elapsed <= self.last_elapsed_ms:
                raise EpochValidationError("power trace elapsed_ms is not increasing")
            if self.last_elapsed_ms is not None:
                delta = elapsed - self.last_elapsed_ms
                self.min_delta_ms = delta if self.min_delta_ms is None else min(self.min_delta_ms, delta)
                self.max_delta_ms = delta if self.max_delta_ms is None else max(self.max_delta_ms, delta)
            if self.first_elapsed_ms is None:
                self.first_elapsed_ms = elapsed
            self.last_elapsed_ms = elapsed
            self.count += 1
            self.limit_min_mw = limit if self.limit_min_mw is None else min(self.limit_min_mw, limit)
            self.limit_max_mw = limit if self.limit_max_mw is None else max(self.limit_max_mw, limit)
            self.draw_min_mw = draw if self.draw_min_mw is None else min(self.draw_min_mw, draw)
            self.draw_max_mw = draw if self.draw_max_mw is None else max(self.draw_max_mw, draw)
            self.limit_sum_mw += limit
            self.draw_sum_mw += draw
        if len(self.pending) > MAX_POWER_TRACE_LINE_BYTES:
            raise EpochValidationError("power trace line exceeds the size limit")

    def finish(self):
        if self.pending:
            raise EpochValidationError("power trace must end with newline")
        if not self.count:
            raise EpochValidationError("power trace has no samples")
        return {
            "sample_count": self.count,
            "first_elapsed_ms": self.first_elapsed_ms,
            "last_elapsed_ms": self.last_elapsed_ms,
            "min_delta_ms": self.min_delta_ms,
            "max_delta_ms": self.max_delta_ms,
            "limit_min_mw": self.limit_min_mw,
            "limit_max_mw": self.limit_max_mw,
            "limit_avg_mw": self.limit_sum_mw // self.count,
            "draw_min_mw": self.draw_min_mw,
            "draw_max_mw": self.draw_max_mw,
            "draw_avg_mw": self.draw_sum_mw // self.count,
        }


def _check_power_trace(summary, result):
    power = result["power"]
    label = "power trace for %s" % result["test_id"]
    for key in (
        "sample_count", "limit_min_mw", "limit_max_mw", "limit_avg_mw",
        "draw_min_mw", "draw_max_mw", "draw_avg_mw",
    ):
        if summary[key] != power[key]:
            raise EpochValidationError("%s %s differs from samples" % (label, key))
    if summary["last_elapsed_ms"] > result["duration_ms"]:
        raise EpochValidationError("%s extends beyond test duration" % label)
    interval = power["sample_interval_ms"]
    tolerance = max(1, interval // 4)
    edge = interval + tolerance
    if (summary["first_elapsed_ms"] > edge or
            result["duration_ms"] - summary["last_elapsed_ms"] > edge):
        raise EpochValidationError("%s does not cover the test duration" % label)
    if summary["sample_count"] > 1:
        if (summary["min_delta_ms"] < interval - tolerance or
                summary["max_delta_ms"] > interval + tolerance):
            raise EpochValidationError("%s sampling intervals differ from policy" % label)


def _hash_relative_file(root_fd, relative, parse_power=False):
    parts = PurePosixPath(relative).parts
    directory_fd = os.dup(root_fd)
    file_fd = -1
    directory_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) |
        getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    )
    file_flags = (
        os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) |
        getattr(os, "O_NOFOLLOW", 0)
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
        digest = hashlib.sha256()
        size = 0
        power_trace = _PowerTraceAccumulator() if parse_power else None
        while True:
            chunk = os.read(file_fd, 1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            digest.update(chunk)
            if power_trace is not None:
                power_trace.feed(chunk)
        after = os.fstat(file_fd)
        if (
            before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns
        ) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns
        ):
            raise OSError("evidence entry changed while it was being hashed")
        return digest.hexdigest(), size, power_trace.finish() if power_trace is not None else None
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        os.close(directory_fd)


def _inventory_evidence_root(root):
    actual = set()
    unsafe = []
    for directory, directory_names, file_names in os.walk(root, followlinks=False):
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
    return actual, sorted(unsafe)


def verify_evidence_root(root, paths, power_traces=None):
    root = Path(root)
    power_traces = power_traces or {}
    errors = []
    if root.is_symlink() or not root.is_dir():
        return {
            "verified": False, "errors": ["evidence root is not a real directory"],
            "files_checked": 0, "missing": sorted(paths), "unmanifested": [],
        }
    root_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) |
        getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    )
    try:
        root_fd = os.open(root, root_flags)
    except OSError as exc:
        return {
            "verified": False, "errors": ["cannot seal evidence root: %s" % exc],
            "files_checked": 0, "missing": sorted(paths), "unmanifested": [],
        }
    expected = set(paths)
    try:
        root_identity = os.fstat(root_fd)
        actual, symlinks = _inventory_evidence_root(root)
        if symlinks:
            errors.append("symlink/nonregular evidence entries: %s" % sorted(symlinks))
        missing = sorted(expected - actual)
        unmanifested = sorted(actual - expected)
        if missing:
            errors.append("missing evidence files: %s" % missing)
        if unmanifested:
            errors.append("unmanifested evidence files: %s" % unmanifested)
        checked = 0
        for relative in sorted(expected & actual):
            artifact = paths[relative]
            try:
                observed_digest, observed_size, power_summary = _hash_relative_file(
                    root_fd, relative,
                    parse_power=artifact["sha256"] in power_traces,
                )
            except (OSError, EpochValidationError) as exc:
                errors.append("cannot safely hash %s: %s" % (relative, exc))
                continue
            checked += 1
            if (observed_digest != artifact["sha256"] or
                    observed_size != artifact["size_bytes"]):
                errors.append("artifact bytes differ: %s" % relative)
            elif power_summary is not None:
                for result in power_traces[artifact["sha256"]]:
                    try:
                        _check_power_trace(power_summary, result)
                    except EpochValidationError as exc:
                        errors.append(str(exc))
        final_actual, final_unsafe = _inventory_evidence_root(root)
        try:
            final_path_identity = os.stat(root, follow_symlinks=False)
        except OSError as exc:
            errors.append("evidence root disappeared during verification: %s" % exc)
        else:
            if (root_identity.st_dev, root_identity.st_ino) != (
                    final_path_identity.st_dev, final_path_identity.st_ino):
                errors.append("evidence root identity changed during verification")
        if final_actual != actual or final_unsafe != symlinks:
            errors.append("evidence tree changed during verification")
            missing = sorted(expected - final_actual)
            unmanifested = sorted(final_actual - expected)
    finally:
        os.close(root_fd)
    return {
        "verified": not errors,
        "errors": errors,
        "files_checked": checked,
        "missing": missing,
        "unmanifested": unmanifested,
    }


def aggregate_manifest(value, raw_bytes=None, evidence_root=None):
    validated = validate_manifest(value)
    canonical = canonical_json(value)
    input_canonical = raw_bytes is not None and raw_bytes == canonical
    power_traces: dict[str, list[dict]] = {}
    if not validated["legacy_power_trace"]:
        for result in validated["results"].values():
            power = result["power"]
            if power["collection_status"] == "collected":
                power_traces.setdefault(power["trace_artifact_sha256"], []).append(result)
    if evidence_root is None:
        evidence = {
            "verified": False,
            "errors": ["evidence bytes were not checked"],
            "files_checked": 0,
            "missing": [],
            "unmanifested": [],
        }
    else:
        evidence = verify_evidence_root(
            evidence_root, validated["paths"], power_traces=power_traces,
        )
    result_status = {
        test_id: validated["results"][test_id]["status"]
        for test_id in validated["results"]
    }
    missing = sorted(set(TEST_ASSERTIONS) - set(result_status))
    domains = {}
    for domain, tests in DOMAIN_TESTS.items():
        test_states = {test_id: result_status.get(test_id, "MISSING") for test_id in tests}
        domains[domain] = {
            "status": "PASS" if all(state == "PASS" for state in test_states.values()) else (
                "FAIL" if any(state == "FAIL" for state in test_states.values()) else "INCOMPLETE"
            ),
            "tests": test_states,
        }
    if not input_canonical or not evidence["verified"] or any(
        state == "FAIL" for state in result_status.values()
    ):
        overall = "FAIL"
    elif (validated["legacy_power_trace"] or missing or
            any(state != "PASS" for state in result_status.values())):
        overall = "INCOMPLETE"
    else:
        overall = "PASS"
    return {
        "schema": REPORT_SCHEMA,
        "manifest_sha256": sha256_hex(canonical),
        "epoch_binding_sha256": validated["binding"],
        "campaign_id": value["campaign_id"],
        "route_id": value["route_id"],
        "epoch_index": value["epoch_index"],
        "epoch_label": value["epoch_label"],
        "target_bdf": value["target"]["bdf"],
        "input_canonical": input_canonical,
        "artifact_bytes": evidence,
        "required_test_count": len(TEST_ASSERTIONS),
        "reported_test_count": len(result_status),
        "missing_tests": missing,
        "test_statuses": result_status,
        "domains": domains,
        "overall_status": overall,
        "functional_validation_complete": overall == "PASS",
        "power_trace_validation": (
            "legacy-v1-unparsed" if validated["legacy_power_trace"] else
            "v2-no-collected-trace" if not power_traces else
            "v2-trace-checked" if evidence_root is not None and evidence["verified"] else
            "v2-trace-unverified"
        ),
        "physically_validated": False,
        "physical_validation_reason": (
            "artifact closure cannot itself prove laboratory calibration, "
            "electrical behavior, or independent reproduction"
        ),
        "hardware_access_performed": False,
        "execution_authorized": False,
    }


def load_manifest(data):
    value = strict_json_loads(data)
    validate_manifest(value)
    return value


def schema_document():
    return {
        "schema": MANIFEST_SCHEMA,
        "legacy_manifest_schema": LEGACY_MANIFEST_SCHEMA,
        "canonicalization": CANONICALIZATION,
        "required_tests": {
            key: list(value) for key, value in sorted(TEST_ASSERTIONS.items())
        },
        "domains": {key: list(value) for key, value in sorted(DOMAIN_TESTS.items())},
        "test_statuses": list(TEST_STATUSES),
        "assertion_statuses": list(ASSERTION_STATUSES),
        "power_units": "integer milliwatts",
        "power_trace": {
            "schema": POWER_TRACE_SCHEMA,
            "format": "canonical-ascii-jsonl",
            "sample_keys": ["draw_mw", "elapsed_ms", "limit_mw"],
            "time_base": "milliseconds-from-declared-test-start",
            "integer_average_rounding": "floor",
            "interval_tolerance_ms": "max(1, sampling_interval_ms // 4)",
        },
        "manifest_closure_required": True,
        "functional_result_is_physical_validation": False,
        "hardware_access": "absent",
        "execution_authorized": False,
    }
