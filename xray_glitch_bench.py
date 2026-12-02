#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert glitch-bench campaign compiler and telemetry verifier.

This module intentionally contains no serial, USB, GPIO, PMBus, I2C, MMIO,
subprocess, socket, or device-file transport.  It validates exact campaign
bindings, compiles deterministic fixed/adaptive/reset-overlap search points,
simulates fail-stop classification over supplied observations, and evaluates
a hardware-inert DSOV/readback/pre-SW-IFF evidence ladder.  A
Goldilocks observation is kept separate from eligibility for irreversible OTP
work.  This module never grants the latter.
"""

from __future__ import annotations

from dataclasses import dataclass
import datetime
import hashlib
import json
import re
from typing import Any, Mapping


class GlitchBenchError(ValueError):
    """Malformed, ambiguous, unbound, or unsafe campaign input."""


CAMPAIGN_SCHEMA = "170hx-xray-glitch-campaign-v1"
SAMPLE_SCHEMA = "170hx-xray-glitch-sample-v1"
TELEMETRY_SCHEMA = "170hx-xray-glitch-telemetry-event-v1"
RESULT_SCHEMA = "170hx-xray-glitch-result-v1"
DSOV_QUALIFICATION_SCHEMA = "170hx-xray-dsov-qualification-v1"
DSOV_QUALIFICATION_RESULT_SCHEMA = "170hx-xray-dsov-qualification-result-v1"
ADAPTER_TYPES = ("pico2", "pico", "esp32", "pmbus")
STRATEGIES = ("fixed", "adaptive-3d", "reset-overlap")
STOP_OUTCOMES = (
    "goldilocks", "partial", "timeout", "link-loss", "controller-uncertain"
)
ALL_OUTCOMES = ("ordinary",) + STOP_OUTCOMES
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CAMPAIGN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
MAX_POINTS = 100000
MAX_JSON_BYTES = 64 * 1024 * 1024
DSOV_SOURCE_TYPES = ("simulation", "retained-observation")
DSOV_SIMULATION_FAULTS = (
    "none",
    "link-loss",
    "controller-uncertain",
    "dsov-reasserted",
    "crc-drift",
    "device-drift",
    "state-drift",
    "readback-split",
    "restore-mismatch",
)


def _no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise GlitchBenchError("JSON object contains duplicate key %r" % key)
        result[key] = value
    return result


def _reject_constant(value):
    raise GlitchBenchError("non-finite JSON value is forbidden: %s" % value)


def _reject_float(value):
    raise GlitchBenchError("floating-point JSON values are forbidden: %s" % value)


def strict_json_loads(data):
    if isinstance(data, bytes):
        if len(data) > MAX_JSON_BYTES:
            raise GlitchBenchError("JSON input exceeds the size limit")
        try:
            data = data.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise GlitchBenchError("input is not UTF-8") from exc
    if not isinstance(data, str):
        raise GlitchBenchError("JSON input must be bytes or text")
    if len(data.encode("utf-8")) > MAX_JSON_BYTES:
        raise GlitchBenchError("JSON input exceeds the size limit")
    try:
        return json.loads(
            data,
            object_pairs_hook=_no_duplicates,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except (RecursionError, json.JSONDecodeError) as exc:
        raise GlitchBenchError("invalid JSON: %s" % exc) from exc


def canonical_json(value):
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    ).encode("ascii")


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _mapping(value, label):
    if not isinstance(value, Mapping):
        raise GlitchBenchError("%s must be an object" % label)
    return value


def _string(value, label, maximum=256):
    if not isinstance(value, str) or not value or len(value) > maximum:
        raise GlitchBenchError("%s must be a non-empty string <= %d bytes" % (label, maximum))
    return value


def _integer(value, label, minimum=0, maximum=0x7FFFFFFFFFFFFFFF):
    if isinstance(value, bool) or not isinstance(value, int):
        raise GlitchBenchError("%s must be an integer" % label)
    if not minimum <= value <= maximum:
        raise GlitchBenchError(
            "%s must be between %d and %d" % (label, minimum, maximum)
        )
    return value


def _boolean(value, label):
    if not isinstance(value, bool):
        raise GlitchBenchError("%s must be boolean" % label)
    return value


def _digest(value, label):
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise GlitchBenchError("%s must be lowercase SHA-256" % label)
    return value


def _nonzero_digest(value, label):
    value = _digest(value, label)
    if value == "0" * 64:
        raise GlitchBenchError("%s must not be the all-zero placeholder" % label)
    return value


def _iso8601(value, label):
    _string(value, label, maximum=64)
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise GlitchBenchError("%s must be ISO-8601" % label) from exc
    if parsed.tzinfo is None:
        raise GlitchBenchError("%s must include a timezone" % label)
    return value


def _timestamp_value(value, label):
    value = _iso8601(value, label)
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    return datetime.datetime.fromisoformat(normalized)


def _exact_keys(value, required, optional, label):
    keys = set(value)
    missing = sorted(set(required) - keys)
    extra = sorted(keys - set(required) - set(optional))
    if missing or extra:
        raise GlitchBenchError(
            "%s key set differs: missing=%s extra=%s" % (label, missing, extra)
        )


@dataclass(frozen=True)
class Axis:
    name: str
    minimum: int
    maximum: int
    step: int

    def values(self):
        return tuple(range(self.minimum, self.maximum + 1, self.step))


@dataclass(frozen=True)
class Campaign:
    document: Mapping[str, Any]
    canonical_bytes: bytes
    sha256: str
    campaign_id: str
    adapter_type: str
    strategy: str
    maximum_attempts: int
    bindings: Mapping[str, str]


def _validate_adapter(value):
    adapter = _mapping(value, "adapter")
    required = (
        "type", "serial", "hardware_revision", "firmware_sha256",
        "host_tool_sha256", "transport_profile_sha256",
    )
    _exact_keys(adapter, required, (), "adapter")
    adapter_type = adapter.get("type")
    if adapter_type not in ADAPTER_TYPES:
        raise GlitchBenchError("adapter.type must be one of %s" % (ADAPTER_TYPES,))
    for key in ("serial", "hardware_revision"):
        _string(adapter.get(key), "adapter.%s" % key, maximum=128)
    for key in ("firmware_sha256", "host_tool_sha256", "transport_profile_sha256"):
        _digest(adapter.get(key), "adapter.%s" % key)
    return adapter_type


def _validate_target(value):
    target = _mapping(value, "target")
    required = (
        "bdf", "vendor", "device", "subsystem_vendor", "subsystem_device",
        "revision", "board_id", "board_revision", "vrm_model",
        "baseline_capture_sha256", "baseline_main_idv2",
    )
    _exact_keys(target, required, (), "target")
    if not isinstance(target.get("bdf"), str) or BDF_RE.fullmatch(target["bdf"]) is None:
        raise GlitchBenchError("target.bdf must be a canonical lowercase full BDF")
    for key in ("vendor", "device", "subsystem_vendor", "subsystem_device"):
        _integer(target.get(key), "target.%s" % key, 0, 0xFFFF)
    _integer(target.get("revision"), "target.revision", 0, 0xFF)
    for key in ("board_id", "board_revision", "vrm_model"):
        _string(target.get(key), "target.%s" % key, maximum=128)
    _digest(target.get("baseline_capture_sha256"), "target.baseline_capture_sha256")
    _digest(target.get("baseline_main_idv2"), "target.baseline_main_idv2")


def _validate_bindings(value):
    bindings = _mapping(value, "bindings")
    required = (
        "board_profile_sha256", "vrm_profile_sha256", "waveform_profile_sha256",
        "classifier_profile_sha256", "reset_profile_sha256",
    )
    _exact_keys(bindings, required, (), "bindings")
    return {key: _digest(bindings.get(key), "bindings.%s" % key) for key in required}


def _validate_axis(value, name, minimum_allowed=0):
    axis = _mapping(value, "strategy.parameters.%s" % name)
    _exact_keys(axis, ("minimum", "maximum", "step"), (), "axis %s" % name)
    minimum = _integer(
        axis.get("minimum"), "%s.minimum" % name, minimum_allowed
    )
    maximum = _integer(axis.get("maximum"), "%s.maximum" % name, minimum)
    step = _integer(axis.get("step"), "%s.step" % name, 1)
    if (maximum - minimum) // step + 1 > MAX_POINTS:
        raise GlitchBenchError("axis %s contains too many values" % name)
    return Axis(name, minimum, maximum, step)


def _validate_strategy(value):
    strategy = _mapping(value, "strategy")
    _exact_keys(strategy, ("type", "parameters"), (), "strategy")
    kind = strategy.get("type")
    if kind not in STRATEGIES:
        raise GlitchBenchError("strategy.type must be one of %s" % (STRATEGIES,))
    parameters = _mapping(strategy.get("parameters"), "strategy.parameters")
    required: tuple[str, ...]
    if kind == "fixed":
        required = ("delay_ns", "width_ns", "voltage_mv", "reset_offset_ns")
        _exact_keys(parameters, required, (), "fixed parameters")
        for key in required:
            minimum = -10**12 if key == "reset_offset_ns" else 0
            _integer(parameters.get(key), "fixed.%s" % key, minimum, 10**12)
    elif kind == "adaptive-3d":
        required = ("delay_ns", "width_ns", "voltage_mv", "traversal")
        _exact_keys(parameters, required, (), "adaptive-3d parameters")
        for name in ("delay_ns", "width_ns", "voltage_mv"):
            _validate_axis(parameters.get(name), name)
        if parameters.get("traversal") not in ("lexicographic", "center-out"):
            raise GlitchBenchError("adaptive-3d traversal is unsupported")
    else:
        required = (
            "delay_ns", "width_ns", "voltage_mv", "reset_overlap_ns",
            "reset_assert_ns", "reset_release_ns",
        )
        _exact_keys(parameters, required, (), "reset-overlap parameters")
        for name in ("delay_ns", "width_ns", "voltage_mv", "reset_overlap_ns"):
            _validate_axis(
                parameters.get(name), name,
                -10**12 if name == "reset_overlap_ns" else 0,
            )
        _integer(parameters.get("reset_assert_ns"), "reset_assert_ns", 0, 10**12)
        _integer(parameters.get("reset_release_ns"), "reset_release_ns", 0, 10**12)
        if parameters["reset_release_ns"] < parameters["reset_assert_ns"]:
            raise GlitchBenchError("reset release precedes reset assertion")
    return kind


def parse_campaign(value):
    if isinstance(value, (bytes, str)):
        document = strict_json_loads(value)
    elif isinstance(value, Mapping):
        document = dict(value)
    else:
        raise GlitchBenchError("campaign must be JSON bytes, text, or object")
    if not isinstance(document, dict):
        raise GlitchBenchError("campaign root must be an object")
    required = (
        "schema", "campaign_id", "created_utc", "target", "adapter", "bindings",
        "strategy", "limits", "telemetry", "execution",
    )
    _exact_keys(document, required, (), "campaign")
    if document.get("schema") != CAMPAIGN_SCHEMA:
        raise GlitchBenchError("unsupported campaign schema")
    campaign_id = document.get("campaign_id")
    if not isinstance(campaign_id, str) or CAMPAIGN_ID_RE.fullmatch(campaign_id) is None:
        raise GlitchBenchError("campaign_id is invalid")
    _iso8601(document.get("created_utc"), "created_utc")
    _validate_target(document.get("target"))
    adapter_type = _validate_adapter(document.get("adapter"))
    bindings = _validate_bindings(document.get("bindings"))
    strategy = _validate_strategy(document.get("strategy"))
    limits = _mapping(document.get("limits"), "limits")
    _exact_keys(
        limits,
        ("maximum_attempts", "maximum_consecutive_ordinary", "stop_outcomes"),
        (), "limits",
    )
    maximum_attempts = _integer(limits.get("maximum_attempts"), "maximum_attempts", 1, MAX_POINTS)
    _integer(
        limits.get("maximum_consecutive_ordinary"),
        "maximum_consecutive_ordinary", 1, maximum_attempts,
    )
    stop_outcomes = limits.get("stop_outcomes")
    if not isinstance(stop_outcomes, list) or tuple(stop_outcomes) != STOP_OUTCOMES:
        raise GlitchBenchError(
            "limits.stop_outcomes must exactly list %s" % (STOP_OUTCOMES,)
        )
    telemetry = _mapping(document.get("telemetry"), "telemetry")
    _exact_keys(
        telemetry,
        ("schema", "required_fields", "hash_chain"), (), "telemetry",
    )
    if telemetry.get("schema") != TELEMETRY_SCHEMA:
        raise GlitchBenchError("telemetry schema mismatch")
    required_fields = telemetry.get("required_fields")
    expected_fields = [
        "observed_utc", "attempt", "parameters", "adapter_status",
        "observation", "outcome",
    ]
    if required_fields != expected_fields or telemetry.get("hash_chain") != "sha256-v1":
        raise GlitchBenchError("telemetry grammar declaration is incomplete")
    execution = _mapping(document.get("execution"), "execution")
    _exact_keys(execution, ("mode", "hardware_transport"), (), "execution")
    if execution.get("mode") not in ("inspect", "simulate"):
        raise GlitchBenchError("only inspect/simulate campaign modes are supported")
    if execution.get("hardware_transport") != "absent":
        raise GlitchBenchError("hardware transport must be absent")
    encoded = canonical_json(document)
    return Campaign(
        document=document,
        canonical_bytes=encoded,
        sha256=sha256_hex(encoded),
        campaign_id=campaign_id,
        adapter_type=adapter_type,
        strategy=strategy,
        maximum_attempts=maximum_attempts,
        bindings=bindings,
    )


def _axis_points(parameters, names):
    axes = [
        _validate_axis(
            parameters[name], name,
            -10**12 if name == "reset_overlap_ns" else 0,
        )
        for name in names
    ]
    points: list[dict[str, int]] = [{}]
    for axis in axes:
        expanded: list[dict[str, int]] = []
        for prefix in points:
            for value in axis.values():
                item = dict(prefix)
                item[axis.name] = value
                expanded.append(item)
                if len(expanded) > MAX_POINTS:
                    raise GlitchBenchError("strategy expands beyond point limit")
        points = expanded
    return points


def _center_out(values):
    values = list(values)
    middle = (len(values) - 1) / 2.0
    return [value for _, value in sorted(
        enumerate(values), key=lambda item: (abs(item[0] - middle), item[0])
    )]


def compile_points(campaign):
    if not isinstance(campaign, Campaign):
        campaign = parse_campaign(campaign)
    strategy = campaign.document["strategy"]
    parameters = strategy["parameters"]
    if campaign.strategy == "fixed":
        points = [dict(parameters)]
    elif campaign.strategy == "adaptive-3d":
        axes = [
            _validate_axis(parameters[name], name)
            for name in ("delay_ns", "width_ns", "voltage_mv")
        ]
        values = [axis.values() for axis in axes]
        if parameters["traversal"] == "center-out":
            values = [_center_out(axis_values) for axis_values in values]
        points = []
        for delay in values[0]:
            for width in values[1]:
                for voltage in values[2]:
                    points.append({
                        "delay_ns": delay,
                        "width_ns": width,
                        "voltage_mv": voltage,
                    })
                    if len(points) >= campaign.maximum_attempts:
                        return points
    else:
        points = _axis_points(
            parameters,
            ("delay_ns", "width_ns", "voltage_mv", "reset_overlap_ns"),
        )
        for point in points:
            point["reset_assert_ns"] = parameters["reset_assert_ns"]
            point["reset_release_ns"] = parameters["reset_release_ns"]
    return points[:campaign.maximum_attempts]


def _validate_parameters(parameters, expected, label):
    parameters = _mapping(parameters, label)
    if set(parameters) != set(expected):
        raise GlitchBenchError("%s does not match its compiled point" % label)
    normalized = {}
    for key, value in parameters.items():
        minimum = -10**12 if key in ("reset_overlap_ns", "reset_offset_ns") else 0
        normalized[key] = _integer(
            value, "%s.%s" % (label, key), minimum, 10**12
        )
    if normalized != expected:
        raise GlitchBenchError("%s values differ from compiled point" % label)
    return normalized


def parse_sample(
    value, campaign, expected_point, expected_attempt, previous_observed_utc=None
):
    sample = _mapping(value, "sample")
    required = (
        "schema", "campaign_sha256", "observed_utc", "attempt", "parameters",
        "adapter_status", "observation", "outcome",
    )
    _exact_keys(sample, required, (), "sample")
    if sample.get("schema") != SAMPLE_SCHEMA:
        raise GlitchBenchError("sample schema mismatch")
    if sample.get("campaign_sha256") != campaign.sha256:
        raise GlitchBenchError("sample belongs to a different campaign")
    observed_time = _timestamp_value(
        sample.get("observed_utc"), "sample.observed_utc"
    )
    created_time = _timestamp_value(
        campaign.document["created_utc"], "campaign.created_utc"
    )
    if observed_time < created_time:
        raise GlitchBenchError("sample timestamp predates the campaign")
    if previous_observed_utc is not None and observed_time <= _timestamp_value(
        previous_observed_utc, "previous sample.observed_utc"
    ):
        raise GlitchBenchError("sample timestamps must strictly increase")
    attempt = _integer(sample.get("attempt"), "sample.attempt", 1, campaign.maximum_attempts)
    if attempt != expected_attempt:
        raise GlitchBenchError("sample attempts must be contiguous and ordered")
    parameters = _validate_parameters(
        sample.get("parameters"), expected_point, "sample.parameters"
    )
    adapter_status = _mapping(sample.get("adapter_status"), "adapter_status")
    _exact_keys(
        adapter_status,
        ("connected", "controller_certain", "sequence", "telemetry_complete"),
        (), "adapter_status",
    )
    for key in ("connected", "controller_certain", "telemetry_complete"):
        if not isinstance(adapter_status.get(key), bool):
            raise GlitchBenchError("adapter_status.%s must be boolean" % key)
    _integer(adapter_status.get("sequence"), "adapter_status.sequence", 0)
    if adapter_status.get("sequence") != expected_attempt:
        raise GlitchBenchError("adapter_status.sequence must match the attempt")
    observation = _mapping(sample.get("observation"), "observation")
    required_observation = (
        "link_present", "controller_idle", "dsov", "crc_status",
        "device_id", "capture_sha256", "notes",
    )
    _exact_keys(observation, required_observation, (), "observation")
    for key in ("link_present", "controller_idle"):
        if not isinstance(observation.get(key), bool):
            raise GlitchBenchError("observation.%s must be boolean" % key)
    for key, maximum in (("dsov", 1), ("crc_status", 0xFF), ("device_id", 0xFFFF)):
        _integer(observation.get(key), "observation.%s" % key, 0, maximum)
    capture = observation.get("capture_sha256")
    if capture is not None:
        _digest(capture, "observation.capture_sha256")
    if not isinstance(observation.get("notes"), list) or any(
        not isinstance(item, str) for item in observation["notes"]
    ):
        raise GlitchBenchError("observation.notes must be a string list")
    outcome = sample.get("outcome")
    if outcome not in ALL_OUTCOMES:
        raise GlitchBenchError("sample outcome is unsupported")
    inferred = classify_outcome(adapter_status, observation)
    if outcome != inferred:
        raise GlitchBenchError(
            "declared outcome %s disagrees with inferred outcome %s"
            % (outcome, inferred)
        )
    return {
        "observed_utc": sample["observed_utc"],
        "attempt": attempt,
        "parameters": parameters,
        "adapter_status": dict(adapter_status),
        "observation": dict(observation),
        "outcome": outcome,
    }


def classify_outcome(adapter_status, observation):
    if adapter_status.get("connected") is not True or observation.get("link_present") is not True:
        return "link-loss"
    if (
        adapter_status.get("controller_certain") is not True
        or adapter_status.get("telemetry_complete") is not True
        or observation.get("controller_idle") is not True
    ):
        return "controller-uncertain"
    notes = observation.get("notes", ())
    if "timeout" in notes:
        return "timeout"
    dsov = observation.get("dsov")
    crc = observation.get("crc_status")
    device = observation.get("device_id")
    capture = observation.get("capture_sha256")
    if dsov == 0 and crc == 0x55 and device == 0x2080 and capture is not None:
        return "goldilocks"
    if dsov == 0 or device == 0x2080 or crc == 0x55 and "state-changed" in notes:
        return "partial"
    return "ordinary"


def _event_hash(event_without_hash):
    return sha256_hex(canonical_json(event_without_hash))


def build_telemetry_event(campaign, sample, previous_hash):
    event = {
        "schema": TELEMETRY_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "observed_utc": sample["observed_utc"],
        "sequence": sample["attempt"],
        "attempt": sample["attempt"],
        "parameters": sample["parameters"],
        "adapter_status": sample["adapter_status"],
        "observation": sample["observation"],
        "outcome": sample["outcome"],
        "previous_event_sha256": previous_hash,
    }
    event["event_sha256"] = _event_hash(event)
    return event


def verify_telemetry(events, campaign):
    if not isinstance(campaign, Campaign):
        campaign = parse_campaign(campaign)
    previous = None
    expected_sequence = 1
    stopped = False
    consecutive_ordinary = 0
    ordinary_limit = campaign.document["limits"]["maximum_consecutive_ordinary"]
    points = compile_points(campaign)
    previous_observed_utc = None
    for event in events:
        if stopped:
            raise GlitchBenchError("telemetry continues after mandatory campaign stop")
        if expected_sequence > len(points):
            raise GlitchBenchError("telemetry exceeds the compiled campaign")
        event = _mapping(event, "telemetry event")
        required = {
            "schema", "campaign_sha256", "sequence", "attempt", "parameters",
            "observed_utc", "adapter_status", "observation", "outcome", "previous_event_sha256",
            "event_sha256",
        }
        if set(event) != required:
            raise GlitchBenchError("telemetry event key set differs")
        if event.get("schema") != TELEMETRY_SCHEMA:
            raise GlitchBenchError("telemetry event schema mismatch")
        if event.get("campaign_sha256") != campaign.sha256:
            raise GlitchBenchError("telemetry event campaign mismatch")
        if event.get("sequence") != expected_sequence or event.get("attempt") != expected_sequence:
            raise GlitchBenchError("telemetry sequence is not contiguous")
        if event.get("previous_event_sha256") != previous:
            raise GlitchBenchError("telemetry hash chain is broken")
        body = dict(event)
        claimed = body.pop("event_sha256")
        if not isinstance(claimed, str) or claimed != _event_hash(body):
            raise GlitchBenchError("telemetry event hash mismatch")
        normalized = parse_sample({
            "schema": SAMPLE_SCHEMA,
            "campaign_sha256": event["campaign_sha256"],
            "observed_utc": event["observed_utc"],
            "attempt": event["attempt"],
            "parameters": event["parameters"],
            "adapter_status": event["adapter_status"],
            "observation": event["observation"],
            "outcome": event["outcome"],
        }, campaign, points[expected_sequence - 1], expected_sequence,
            previous_observed_utc)
        if normalized["outcome"] in STOP_OUTCOMES:
            stopped = True
        elif normalized["outcome"] == "ordinary":
            consecutive_ordinary += 1
            if consecutive_ordinary >= ordinary_limit:
                stopped = True
        else:
            consecutive_ordinary = 0
        previous = claimed
        previous_observed_utc = normalized["observed_utc"]
        expected_sequence += 1
    return {
        "verified": True,
        "event_count": expected_sequence - 1,
        "tail_sha256": previous,
    }


def simulate_campaign(campaign, sample_values):
    if not isinstance(campaign, Campaign):
        campaign = parse_campaign(campaign)
    points = compile_points(campaign)
    samples = list(sample_values)
    if len(samples) > len(points):
        raise GlitchBenchError("more samples than compiled attempts")
    events = []
    previous = None
    stopped = False
    stop_reason = None
    consecutive_ordinary = 0
    limit = campaign.document["limits"]["maximum_consecutive_ordinary"]
    previous_observed_utc = None
    for index, raw_sample in enumerate(samples, 1):
        if stopped:
            raise GlitchBenchError("sample supplied after mandatory campaign stop")
        sample = parse_sample(
            raw_sample, campaign, points[index - 1], index,
            previous_observed_utc,
        )
        event = build_telemetry_event(campaign, sample, previous)
        events.append(event)
        previous = event["event_sha256"]
        previous_observed_utc = sample["observed_utc"]
        if sample["outcome"] in STOP_OUTCOMES:
            stopped = True
            stop_reason = sample["outcome"]
        elif sample["outcome"] == "ordinary":
            consecutive_ordinary += 1
            if consecutive_ordinary >= limit:
                stopped = True
                stop_reason = "ordinary-limit"
        else:
            consecutive_ordinary = 0
    verification = verify_telemetry(events, campaign)
    successful = stop_reason == "goldilocks"
    return {
        "schema": RESULT_SCHEMA,
        "campaign_id": campaign.campaign_id,
        "campaign_sha256": campaign.sha256,
        "adapter_type": campaign.adapter_type,
        "strategy": campaign.strategy,
        "compiled_attempts": len(points),
        "observed_attempts": len(events),
        "stopped": stopped,
        "stop_reason": stop_reason,
        "successful_glitch": successful,
        "eligible_to_burn": False,
        "eligibility_reason": (
            "this hardware-inert framework does not verify electrical qualification, "
            "native two-person approvals, exact-current kernel ownership, or OTP policy"
        ),
        "telemetry": events,
        "telemetry_verification": verification,
        "hardware_transport_present": False,
        "pulses_issued": 0,
        "writes_performed": 0,
    }


def _digest_pair(value, label):
    if not isinstance(value, list) or len(value) != 2:
        raise GlitchBenchError("%s must contain exactly two digests" % label)
    return [
        _nonzero_digest(item, "%s[%d]" % (label, index))
        for index, item in enumerate(value)
    ]


def _parse_dsov_hold_sample(value, expected_sequence, previous_time):
    sample = _mapping(value, "hold sample")
    required = (
        "sequence", "observed_utc", "link_present", "controller_idle",
        "controller_certain", "dsov", "crc_status", "device_id",
        "state_sha256", "capture_sha256",
    )
    _exact_keys(sample, required, (), "hold sample")
    sequence = _integer(sample.get("sequence"), "hold sample.sequence", 1, 16)
    if sequence != expected_sequence:
        raise GlitchBenchError("hold samples must be contiguous and ordered")
    observed = _iso8601(sample.get("observed_utc"), "hold sample.observed_utc")
    normalized_time = observed[:-1] + "+00:00" if observed.endswith("Z") else observed
    parsed_time = datetime.datetime.fromisoformat(normalized_time)
    if previous_time is not None and parsed_time <= previous_time:
        raise GlitchBenchError("hold sample timestamps must strictly increase")
    return ({
        "sequence": sequence,
        "observed_utc": observed,
        "link_present": _boolean(sample.get("link_present"), "hold sample.link_present"),
        "controller_idle": _boolean(sample.get("controller_idle"), "hold sample.controller_idle"),
        "controller_certain": _boolean(
            sample.get("controller_certain"), "hold sample.controller_certain"
        ),
        "dsov": _integer(sample.get("dsov"), "hold sample.dsov", 0, 1),
        "crc_status": _integer(
            sample.get("crc_status"), "hold sample.crc_status", 0, 0xFF
        ),
        "device_id": _integer(
            sample.get("device_id"), "hold sample.device_id", 0, 0xFFFF
        ),
        "state_sha256": _nonzero_digest(
            sample.get("state_sha256"), "hold sample.state_sha256"
        ),
        "capture_sha256": _nonzero_digest(
            sample.get("capture_sha256"), "hold sample.capture_sha256"
        ),
    }, parsed_time)


def parse_dsov_qualification(value, campaign):
    """Parse an offline DSOV qualification artifact.

    The artifact can describe deterministic simulation or a retained observation.
    Parsing establishes grammar and binding only.  It does not authenticate an
    adapter, prove that a pulse occurred, or grant SW-IFF/OTP execution authority.
    """
    if not isinstance(campaign, Campaign):
        campaign = parse_campaign(campaign)
    if isinstance(value, (bytes, str)):
        document = strict_json_loads(value)
    elif isinstance(value, Mapping):
        document = dict(value)
    else:
        raise GlitchBenchError("DSOV qualification must be JSON bytes, text, or object")
    if not isinstance(document, dict):
        raise GlitchBenchError("DSOV qualification root must be an object")
    required = (
        "schema", "campaign_sha256", "target", "source", "hold_samples",
        "readback", "sw_iff", "authority",
    )
    _exact_keys(document, required, (), "DSOV qualification")
    if document.get("schema") != DSOV_QUALIFICATION_SCHEMA:
        raise GlitchBenchError("unsupported DSOV qualification schema")
    if document.get("campaign_sha256") != campaign.sha256:
        raise GlitchBenchError("DSOV qualification belongs to a different campaign")

    target = _mapping(document.get("target"), "DSOV target")
    _exact_keys(target, ("bdf", "baseline_main_idv2"), (), "DSOV target")
    if target.get("bdf") != campaign.document["target"]["bdf"]:
        raise GlitchBenchError("DSOV target BDF differs from the campaign")
    baseline_main_idv2 = _nonzero_digest(
        target.get("baseline_main_idv2"), "DSOV target.baseline_main_idv2"
    )
    if baseline_main_idv2 != campaign.document["target"]["baseline_main_idv2"]:
        raise GlitchBenchError("DSOV target baseline IDV2 differs from the campaign")

    source = _mapping(document.get("source"), "DSOV source")
    _exact_keys(source, ("kind", "transcript_sha256"), (), "DSOV source")
    if source.get("kind") not in DSOV_SOURCE_TYPES:
        raise GlitchBenchError("DSOV source kind is unsupported")
    transcript_sha256 = _nonzero_digest(
        source.get("transcript_sha256"), "DSOV source.transcript_sha256"
    )

    hold_values = document.get("hold_samples")
    if not isinstance(hold_values, list) or not 2 <= len(hold_values) <= 16:
        raise GlitchBenchError("hold_samples must contain between 2 and 16 samples")
    hold_samples = []
    created = campaign.document["created_utc"]
    created_normalized = created[:-1] + "+00:00" if created.endswith("Z") else created
    previous_time = datetime.datetime.fromisoformat(created_normalized)
    for sequence, raw_sample in enumerate(hold_values, 1):
        normalized, previous_time = _parse_dsov_hold_sample(
            raw_sample, sequence, previous_time
        )
        hold_samples.append(normalized)
    hold_capture_sha256 = [sample["capture_sha256"] for sample in hold_samples]
    if len(set(hold_capture_sha256)) != len(hold_capture_sha256):
        raise GlitchBenchError(
            "hold samples must bind distinct capture artifacts"
        )

    readback = _mapping(document.get("readback"), "DSOV readback")
    readback_required = (
        "main_pass_sha256", "rir_pass_sha256", "register_pass_sha256",
        "pass_capture_sha256", "main_row_count", "double_pass_complete",
    )
    _exact_keys(readback, readback_required, (), "DSOV readback")
    pass_capture_sha256 = _digest_pair(
        readback.get("pass_capture_sha256"), "readback.pass_capture_sha256"
    )
    if len(set(pass_capture_sha256)) != 2:
        raise GlitchBenchError(
            "readback passes must bind two distinct capture artifacts"
        )
    if not set(pass_capture_sha256).issubset(set(hold_capture_sha256)):
        raise GlitchBenchError(
            "readback pass captures must be bound hold-sample captures"
        )
    normalized_readback = {
        "main_pass_sha256": _digest_pair(
            readback.get("main_pass_sha256"), "readback.main_pass_sha256"
        ),
        "rir_pass_sha256": _digest_pair(
            readback.get("rir_pass_sha256"), "readback.rir_pass_sha256"
        ),
        "register_pass_sha256": _digest_pair(
            readback.get("register_pass_sha256"), "readback.register_pass_sha256"
        ),
        "pass_capture_sha256": pass_capture_sha256,
        "main_row_count": _integer(
            readback.get("main_row_count"), "readback.main_row_count", 0, 512
        ),
        "double_pass_complete": _boolean(
            readback.get("double_pass_complete"), "readback.double_pass_complete"
        ),
    }

    sw_iff = _mapping(document.get("sw_iff"), "SW-IFF preflight")
    sw_iff_required = (
        "baseline_image_sha256", "candidate_image_sha256",
        "restore_image_sha256", "mode",
    )
    _exact_keys(sw_iff, sw_iff_required, (), "SW-IFF preflight")
    if sw_iff.get("mode") != "offline-review-only":
        raise GlitchBenchError("SW-IFF preflight mode must be offline-review-only")
    normalized_sw_iff = {
        "baseline_image_sha256": _nonzero_digest(
            sw_iff.get("baseline_image_sha256"), "sw_iff.baseline_image_sha256"
        ),
        "candidate_image_sha256": _nonzero_digest(
            sw_iff.get("candidate_image_sha256"), "sw_iff.candidate_image_sha256"
        ),
        "restore_image_sha256": _nonzero_digest(
            sw_iff.get("restore_image_sha256"), "sw_iff.restore_image_sha256"
        ),
        "mode": "offline-review-only",
    }

    authority = _mapping(document.get("authority"), "DSOV authority")
    authority_required = (
        "hardware_transport", "pulses_issued", "writes_performed",
        "execution_authorized",
    )
    _exact_keys(authority, authority_required, (), "DSOV authority")
    normalized_authority = {
        "hardware_transport": authority.get("hardware_transport"),
        "pulses_issued": _integer(authority.get("pulses_issued"), "authority.pulses_issued"),
        "writes_performed": _integer(
            authority.get("writes_performed"), "authority.writes_performed"
        ),
        "execution_authorized": _boolean(
            authority.get("execution_authorized"), "authority.execution_authorized"
        ),
    }
    if normalized_authority != {
        "hardware_transport": "absent",
        "pulses_issued": 0,
        "writes_performed": 0,
        "execution_authorized": False,
    }:
        raise GlitchBenchError("DSOV qualification authority must remain hardware-inert")

    return {
        "schema": DSOV_QUALIFICATION_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "target": {
            "bdf": target["bdf"],
            "baseline_main_idv2": baseline_main_idv2,
        },
        "source": {
            "kind": source["kind"],
            "transcript_sha256": transcript_sha256,
        },
        "hold_samples": hold_samples,
        "readback": normalized_readback,
        "sw_iff": normalized_sw_iff,
        "authority": normalized_authority,
    }


def evaluate_dsov_qualification(value, campaign):
    """Evaluate staged DSOV/SW-IFF readiness without granting execution."""
    document = parse_dsov_qualification(value, campaign)
    samples = document["hold_samples"]
    source_kind = document["source"]["kind"]
    phenotype = all(
        sample["link_present"]
        and sample["controller_idle"]
        and sample["controller_certain"]
        and sample["dsov"] == 0
        and sample["crc_status"] == 0x55
        and sample["device_id"] == 0x2080
        for sample in samples
    )
    stable_state = len({sample["state_sha256"] for sample in samples}) == 1
    dsov_hold_structure = phenotype and stable_state
    readback = document["readback"]
    coherent_pairs = all(
        len(set(readback[key])) == 1
        for key in ("main_pass_sha256", "rir_pass_sha256", "register_pass_sha256")
    )
    read_structure = (
        dsov_hold_structure
        and readback["double_pass_complete"]
        and readback["main_row_count"] == 512
        and coherent_pairs
    )
    sw_iff = document["sw_iff"]
    restore_closed = (
        sw_iff["baseline_image_sha256"] == sw_iff["restore_image_sha256"]
        and sw_iff["candidate_image_sha256"] != sw_iff["baseline_image_sha256"]
    )
    sandbox_eligible = read_structure and restore_closed
    retained = source_kind == "retained-observation"
    if not phenotype:
        blocker = "goldilocks-phenotype-absent"
    elif not stable_state:
        blocker = "dsov-held-state-drift"
    elif not read_structure:
        blocker = "double-pass-readback-not-coherent"
    elif not restore_closed:
        blocker = "sw-iff-restore-contract-not-closed"
    elif not retained:
        blocker = "simulation-is-not-physical-evidence"
    else:
        blocker = "independent-physical-verification-absent"
    return {
        "schema": DSOV_QUALIFICATION_RESULT_SCHEMA,
        "campaign_sha256": document["campaign_sha256"],
        "qualification_sha256": sha256_hex(canonical_json(document)),
        "source_kind": source_kind,
        "stages": {
            "simulated_goldilocks_phenotype": phenotype and not retained,
            "glitch_observed": phenotype and retained,
            "simulated_dsov_hold": dsov_hold_structure and not retained,
            "dsov_held": dsov_hold_structure and retained,
            "read_qualified": read_structure and retained,
            "sw_iff_sandbox_eligible": sandbox_eligible,
            "sw_iff_execution_eligible": False,
            "burn_eligible": False,
        },
        "first_unclosed_execution_boundary": blocker,
        "authority": {
            "structural_validation_only": True,
            "physical_evidence_authenticated": False,
            "hardware_transport_present": False,
            "pulses_issued": 0,
            "writes_performed": 0,
            "execution_authorized": False,
        },
    }


def _derived_digest(campaign_sha256, label):
    return sha256_hex((campaign_sha256 + ":" + label).encode("ascii"))


def build_dsov_simulation(campaign, fault="none"):
    """Build and evaluate deterministic, hardware-inert DSOV evidence."""
    if not isinstance(campaign, Campaign):
        campaign = parse_campaign(campaign)
    if fault not in DSOV_SIMULATION_FAULTS:
        raise GlitchBenchError("unsupported DSOV simulation fault")
    state_digest = _derived_digest(campaign.sha256, "held-state")
    created = campaign.document["created_utc"]
    created_normalized = created[:-1] + "+00:00" if created.endswith("Z") else created
    created_time = datetime.datetime.fromisoformat(created_normalized)
    hold_samples = []
    for sequence in range(1, 4):
        observed_time = created_time + datetime.timedelta(seconds=sequence)
        hold_samples.append({
            "sequence": sequence,
            "observed_utc": observed_time.isoformat(),
            "link_present": True,
            "controller_idle": True,
            "controller_certain": True,
            "dsov": 0,
            "crc_status": 0x55,
            "device_id": 0x2080,
            "state_sha256": state_digest,
            "capture_sha256": _derived_digest(
                campaign.sha256, "hold-capture-%d" % sequence
            ),
        })
    artifact = {
        "schema": DSOV_QUALIFICATION_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "target": {
            "bdf": campaign.document["target"]["bdf"],
            "baseline_main_idv2": campaign.document["target"]["baseline_main_idv2"],
        },
        "source": {
            "kind": "simulation",
            "transcript_sha256": _derived_digest(campaign.sha256, "transcript"),
        },
        "hold_samples": hold_samples,
        "readback": {
            "main_pass_sha256": [
                _derived_digest(campaign.sha256, "main"),
                _derived_digest(campaign.sha256, "main"),
            ],
            "rir_pass_sha256": [
                _derived_digest(campaign.sha256, "rir"),
                _derived_digest(campaign.sha256, "rir"),
            ],
            "register_pass_sha256": [
                _derived_digest(campaign.sha256, "registers"),
                _derived_digest(campaign.sha256, "registers"),
            ],
            "pass_capture_sha256": [
                hold_samples[1]["capture_sha256"],
                hold_samples[2]["capture_sha256"],
            ],
            "main_row_count": 512,
            "double_pass_complete": True,
        },
        "sw_iff": {
            "baseline_image_sha256": _derived_digest(campaign.sha256, "sw-iff-baseline"),
            "candidate_image_sha256": _derived_digest(campaign.sha256, "sw-iff-candidate"),
            "restore_image_sha256": _derived_digest(campaign.sha256, "sw-iff-baseline"),
            "mode": "offline-review-only",
        },
        "authority": {
            "hardware_transport": "absent",
            "pulses_issued": 0,
            "writes_performed": 0,
            "execution_authorized": False,
        },
    }
    if fault == "link-loss":
        artifact["hold_samples"][1]["link_present"] = False
    elif fault == "controller-uncertain":
        artifact["hold_samples"][1]["controller_certain"] = False
    elif fault == "dsov-reasserted":
        artifact["hold_samples"][1]["dsov"] = 1
    elif fault == "crc-drift":
        artifact["hold_samples"][1]["crc_status"] = 0x00
    elif fault == "device-drift":
        artifact["hold_samples"][1]["device_id"] = 0x20C2
    elif fault == "state-drift":
        artifact["hold_samples"][1]["state_sha256"] = _derived_digest(
            campaign.sha256, "changed-state"
        )
    elif fault == "readback-split":
        artifact["readback"]["main_pass_sha256"][1] = _derived_digest(
            campaign.sha256, "changed-main"
        )
    elif fault == "restore-mismatch":
        artifact["sw_iff"]["restore_image_sha256"] = _derived_digest(
            campaign.sha256, "wrong-restore"
        )
    return {
        "artifact": artifact,
        "evaluation": evaluate_dsov_qualification(artifact, campaign),
        "fault": fault,
    }


def parse_jsonl_samples(data):
    if isinstance(data, bytes):
        try:
            data = data.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise GlitchBenchError("sample JSONL is not UTF-8") from exc
    if not isinstance(data, str):
        raise GlitchBenchError("sample JSONL must be bytes or text")
    result = []
    for line_number, line in enumerate(data.splitlines(), 1):
        if not line.strip():
            continue
        try:
            result.append(strict_json_loads(line))
        except GlitchBenchError as exc:
            raise GlitchBenchError("sample JSONL line %d: %s" % (line_number, exc)) from exc
    return result


def schema_document():
    return {
        "campaign_schema": CAMPAIGN_SCHEMA,
        "sample_schema": SAMPLE_SCHEMA,
        "telemetry_schema": TELEMETRY_SCHEMA,
        "result_schema": RESULT_SCHEMA,
        "dsov_qualification_schema": DSOV_QUALIFICATION_SCHEMA,
        "dsov_qualification_result_schema": DSOV_QUALIFICATION_RESULT_SCHEMA,
        "dsov_source_types": list(DSOV_SOURCE_TYPES),
        "dsov_simulation_faults": list(DSOV_SIMULATION_FAULTS),
        "adapter_types": list(ADAPTER_TYPES),
        "strategies": list(STRATEGIES),
        "mandatory_stop_outcomes": list(STOP_OUTCOMES),
        "execution_modes": ["inspect", "simulate"],
        "hardware_transport": "absent",
        "successful_glitch_is_execution_eligibility": False,
        "sw_iff_execution_eligible": False,
        "eligible_to_burn": False,
    }
