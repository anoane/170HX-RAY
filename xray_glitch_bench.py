#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert glitch-bench campaign compiler and telemetry verifier.

This module intentionally contains no serial, USB, GPIO, PMBus, I2C, MMIO,
subprocess, socket, or device-file transport.  It validates exact campaign
bindings, compiles deterministic fixed/adaptive/reset-overlap search points,
and simulates fail-stop classification over supplied observations.  A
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
        try:
            data = data.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise GlitchBenchError("input is not UTF-8") from exc
    if not isinstance(data, str):
        raise GlitchBenchError("JSON input must be bytes or text")
    try:
        return json.loads(
            data,
            object_pairs_hook=_no_duplicates,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except json.JSONDecodeError as exc:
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


def _digest(value, label):
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise GlitchBenchError("%s must be lowercase SHA-256" % label)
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


def parse_sample(value, campaign, expected_point, expected_attempt):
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
    _iso8601(sample.get("observed_utc"), "sample.observed_utc")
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
        }, campaign, points[expected_sequence - 1], expected_sequence)
        if normalized["outcome"] in STOP_OUTCOMES:
            stopped = True
        elif normalized["outcome"] == "ordinary":
            consecutive_ordinary += 1
            if consecutive_ordinary >= ordinary_limit:
                stopped = True
        else:
            consecutive_ordinary = 0
        previous = claimed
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
    for index, raw_sample in enumerate(samples, 1):
        if stopped:
            raise GlitchBenchError("sample supplied after mandatory campaign stop")
        sample = parse_sample(raw_sample, campaign, points[index - 1], index)
        event = build_telemetry_event(campaign, sample, previous)
        events.append(event)
        previous = event["event_sha256"]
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
        "adapter_types": list(ADAPTER_TYPES),
        "strategies": list(STRATEGIES),
        "mandatory_stop_outcomes": list(STOP_OUTCOMES),
        "execution_modes": ["inspect", "simulate"],
        "hardware_transport": "absent",
        "successful_glitch_is_execution_eligibility": False,
        "eligible_to_burn": False,
    }
