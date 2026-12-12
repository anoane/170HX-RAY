# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
# ruff: noqa: UP045
"""Hardware-inert adapter protocol compiler and transcript verifier.

This module binds Pico 2, Pico/RP2040, ESP32, and PMBus adapter profiles to an
existing :mod:`xray_glitch_bench` campaign.  It emits canonical *inert* command
frames, validates typed telemetry, and replays a hash-chained transcript.  It
contains no serial, USB, GPIO, I2C, PMBus, socket, subprocess, device-file, or
firmware-flashing transport and cannot issue a voltage pulse.

The public-protocol parsers at the end of the file are observation-only.  They
parse retained text/reply shapes for comparison; no function emits those wire
commands or opens an adapter.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import struct
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Optional, cast

import xray_glitch_bench as bench

PROFILE_SCHEMA = "170hx-xray-glitch-adapter-profile-v1"
FRAME_SCHEMA = "170hx-xray-glitch-adapter-frame-v1"
RESPONSE_SCHEMA = "170hx-xray-glitch-adapter-response-v1"
TRANSCRIPT_SCHEMA = "170hx-xray-glitch-adapter-transcript-v1"
REPLAY_SCHEMA = "170hx-xray-glitch-adapter-replay-v1"
FRAME_DOMAIN = b"170HX-XRAY\0GLITCH-ADAPTER-FRAME\0V1\0"
NONCE_DOMAIN = b"170HX-XRAY\0GLITCH-ADAPTER-NONCE\0V1\0"
RESPONSE_DOMAIN = b"170HX-XRAY\0GLITCH-ADAPTER-RESPONSE\0V1\0"
TRANSCRIPT_DOMAIN = b"170HX-XRAY\0GLITCH-ADAPTER-TRANSCRIPT\0V1\0"

PROTOCOL_FAMILIES = {
    "pico2": (
        "xray-pico2-canonical-v1",
        "portz3r0-line-observation-v1",
        "portz3r0-timing1-observation-v1",
    ),
    "pico": (
        "xray-pico-canonical-v1",
        "rp2040-wire3-observation-v1",
    ),
    "esp32": (
        "xray-esp32-canonical-v1",
        "esp32-ga100vfi-line-observation-v0.5.11",
    ),
    "pmbus": ("xray-pmbus-canonical-v1",),
}
NATIVE_OBSERVATION_FORMATS = frozenset(
    (
        "xray-loopback-v1",
        "portz3r0-glitch-done-vcurrent",
        "portz3r0-timing1-line-v1",
        "rp2040-wire3-json-v3",
        "esp32-ga100vfi-line-v0.5.11",
        "pmbus-capture-v1",
    )
)
NATIVE_FORMATS_BY_FAMILY = {
    "xray-pico2-canonical-v1": frozenset(
        (
            "xray-loopback-v1",
            "portz3r0-glitch-done-vcurrent",
            "portz3r0-timing1-line-v1",
        )
    ),
    "portz3r0-line-observation-v1": frozenset(
        (
            "xray-loopback-v1",
            "portz3r0-glitch-done-vcurrent",
        )
    ),
    "portz3r0-timing1-observation-v1": frozenset(
        (
            "xray-loopback-v1",
            "portz3r0-timing1-line-v1",
        )
    ),
    "xray-pico-canonical-v1": frozenset(
        (
            "xray-loopback-v1",
            "rp2040-wire3-json-v3",
        )
    ),
    "rp2040-wire3-observation-v1": frozenset(
        (
            "xray-loopback-v1",
            "rp2040-wire3-json-v3",
        )
    ),
    "xray-esp32-canonical-v1": frozenset(
        (
            "xray-loopback-v1",
            "esp32-ga100vfi-line-v0.5.11",
        )
    ),
    "esp32-ga100vfi-line-observation-v0.5.11": frozenset(
        (
            "xray-loopback-v1",
            "esp32-ga100vfi-line-v0.5.11",
        )
    ),
    "xray-pmbus-canonical-v1": frozenset(
        (
            "xray-loopback-v1",
            "pmbus-capture-v1",
        )
    ),
}
ADAPTER_STOP_REASONS = (
    "disconnect",
    "profile-mismatch",
    "firmware-mismatch",
    "sequence-uncertain",
    "telemetry-incomplete",
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PORTZ_ECHO_RE = re.compile(
    r"^glitch vd=(-?\d+) td=(-?\d+) vr=(-?\d+) tr=(-?\d+) tv=(-?\d+) "
    r"fast=(-?\d+) hold=(-?\d+) pw=(-?\d+) gap=(-?\d+) "
    r"delay=(-?\d+) revert=(-?\d+)$"
)
PORTZ_DONE_RE = re.compile(
    r"^glitch done pwd=([01]) e1=0x([0-9a-fA-F]{4})"
    r"(?: nvvdd=(-?[0-9]+(?:\.[0-9]+)?))? writes_failed=([0-9]+)$"
)
PORTZ_TIMING_RE = re.compile(
    r"^timing i=(\d+) scheduled=(-?\d+) act=(\d+) arg=(-?\d+) "
    r"start=(-?\d+) end=(-?\d+) ok=([01])$"
)
ESP32_ECHO_RE = re.compile(
    r"^glitch vd=(-?\d+) td=(-?\d+) vr=(-?\d+) tr=(-?\d+) tv=(-?\d+) "
    r"fast=(-?\d+) hold=(-?\d+) pulses=(-?\d+) pw=(-?\d+) gap=(-?\d+) "
    r"delay=(-?\d+) revert=(-?\d+)$"
)
ESP32_DIAG_RE = re.compile(
    r"^diag sw=0x([0-9a-fA-F]{4}) vout_uv=([01]) "
    r"status_word=0x([0-9a-fA-F]{4}) status_word_ok=([01]) "
    r"status_vout=0x([0-9a-fA-F]{2}) uv079=([01]) "
    r"status_vout_ok=([01]) valid=([01])$"
)
ESP32_SAMPLE_RE = re.compile(r"^vs t=([+-]?\d+)us v=(-?\d+)mV$")
ESP32_STEP_RE = re.compile(r"^st (\d+) act=(\d+) want=(-?\d+) got=(-?\d+) dur=(\d+)us$")
ESP32_DONE_RE = re.compile(
    r"^glitch done pwd=([01]) e1=0x([0-9a-fA-F]{4}) "
    r"writes_failed=(\d+) slip=(-?\d+) reset_slip=(-?\d+) diag_ok=([01]) "
    r"stretch_us=(-?\d+) reanchor=([01])$"
)
MAX_NATIVE_TEXT_BYTES = 32768
MAX_TRACE_SAMPLES = 1_000_000

PUBLIC_PROTOCOL_EVIDENCE = {
    "portz3r0-glitch-done-vcurrent": {
        "project": "portz3r0/pico-ga100vfi-console",
        "commit": "2a07acca721723a2a29f0f014e54d250db41a9ee",
        "paths": ["docs/PROTOCOL.md", "firmware/pwmvid.c"],
        "role": "observation-only parser; no command emitter",
    },
    "portz3r0-timing1-line-v1": {
        "project": "portz3r0/pico-ga100vfi-console",
        "commit": "5575e2d93bf345bb3051f6797f1a42cdd97b3e6c",
        "paths": ["docs/PROTOCOL.md", "docs/TIMING_DIAGNOSTIC.md", "firmware/pwmvid.c"],
        "role": "observation-only software-call timing parser; no electrical proof or command emitter",
    },
    "rp2040-wire3-json-v3": {
        "project": "JosiahWhite/rp2040-glitch-tool",
        "commit": "09f26ef2021dcc65792ff0bc074b07f55e3f378e",
        "paths": ["docs/protocol.md", "protocol.c"],
        "role": "observation-only reply parser; no request emitter",
    },
    "esp32-ga100vfi-line-v0.5.11": {
        "project": "sayhellotojungle/esp32-ga100vfi",
        "commit": "f832f54f0b2babc041956565b376e46ab8345b89",
        "paths": ["main/main.c", "main/protocol.c", "main/glitch_plan.h"],
        "role": "observation-only parser; no command emitter",
    },
}


class GlitchAdapterError(ValueError):
    """Malformed, unbound, replayed, or unsafe adapter artifact."""


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise GlitchAdapterError(f"{label} must be an object")
    return value


def _exact(value: Mapping[str, Any], required: Sequence[str], label: str) -> None:
    missing = sorted(set(required) - set(value))
    extra = sorted(set(value) - set(required))
    if missing or extra:
        raise GlitchAdapterError(
            f"{label} key set differs: missing={missing} extra={extra}"
        )


def _string(value: Any, label: str, maximum: int = 256) -> str:
    if not isinstance(value, str) or not value or len(value) > maximum:
        raise GlitchAdapterError(f"{label} must be a non-empty bounded string")
    return value


def _integer(
    value: Any,
    label: str,
    minimum: int = 0,
    maximum: int = 0x7FFFFFFFFFFFFFFF,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise GlitchAdapterError(f"{label} must be an integer")
    if not minimum <= value <= maximum:
        raise GlitchAdapterError(f"{label} is outside its allowed range")
    return value


def _boolean(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise GlitchAdapterError(f"{label} must be boolean")
    return value


def _digest(value: Any, label: str, nullable: bool = False) -> Optional[str]:
    if nullable and value is None:
        return None
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise GlitchAdapterError(f"{label} must be lowercase SHA-256")
    return value


def _validate_json_tree(value: Any, label: str = "value") -> None:
    """Reject ambiguous/non-portable JSON values before canonical hashing."""
    if value is None or isinstance(value, (str, bool)):
        return
    if isinstance(value, int):
        _integer(value, label, -(1 << 63), (1 << 63) - 1)
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _validate_json_tree(item, f"{label}[{index}]")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise GlitchAdapterError(f"{label} has a non-string object key")
            _validate_json_tree(item, f"{label}.{key}")
        return
    raise GlitchAdapterError(f"{label} contains a non-JSON or floating-point value")


def _canonical(value: Any) -> bytes:
    _validate_json_tree(value)
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("ascii")
    except (TypeError, ValueError) as exc:
        raise GlitchAdapterError(f"value is not canonical JSON: {exc}") from exc


def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _hash_domain(domain: bytes, value: Any) -> str:
    return hashlib.sha256(domain + _canonical(value)).hexdigest()


def _strict_json(data: Any) -> Any:
    try:
        return bench.strict_json_loads(data)
    except bench.GlitchBenchError as exc:
        raise GlitchAdapterError(str(exc)) from exc


@dataclass(frozen=True)
class AdapterProfile:
    document: Mapping[str, Any]
    canonical_bytes: bytes
    sha256: str
    adapter_type: str
    protocol_family: str
    request_limit_bytes: int
    response_limit_bytes: int
    adc_expected: bool
    reset_telemetry_required: bool
    trace_hash_required: bool
    maximum_trace_samples: int


def parse_profile(value: Any, campaign: Any) -> AdapterProfile:
    """Validate one exact adapter profile against one parsed campaign."""
    if not isinstance(campaign, bench.Campaign):
        campaign = bench.parse_campaign(campaign)
    if isinstance(value, (bytes, str)):
        value = _strict_json(value)
    profile = _mapping(value, "adapter profile")
    required = (
        "schema",
        "campaign_sha256",
        "adapter",
        "bindings",
        "protocol",
        "telemetry",
        "nonce_seed_sha256",
        "execution",
    )
    _exact(profile, required, "adapter profile")
    if profile.get("schema") != PROFILE_SCHEMA:
        raise GlitchAdapterError("adapter profile schema mismatch")
    if profile.get("campaign_sha256") != campaign.sha256:
        raise GlitchAdapterError("adapter profile belongs to another campaign")

    adapter = _mapping(profile.get("adapter"), "profile.adapter")
    if dict(adapter) != dict(campaign.document["adapter"]):
        raise GlitchAdapterError("adapter identity/hash binding differs from campaign")
    bindings = _mapping(profile.get("bindings"), "profile.bindings")
    if dict(bindings) != dict(campaign.document["bindings"]):
        raise GlitchAdapterError(
            "board/VRM/waveform/reset bindings differ from campaign"
        )

    protocol = _mapping(profile.get("protocol"), "profile.protocol")
    _exact(
        protocol,
        ("family", "version", "request_limit_bytes", "response_limit_bytes"),
        "profile.protocol",
    )
    family = protocol.get("family")
    if family not in PROTOCOL_FAMILIES[campaign.adapter_type]:
        raise GlitchAdapterError(
            f"protocol family is not allowlisted for adapter type {campaign.adapter_type}"
        )
    _string(protocol.get("version"), "profile.protocol.version", 64)
    request_limit = _integer(
        protocol.get("request_limit_bytes"), "request limit", 128, 1 << 20
    )
    response_limit = _integer(
        protocol.get("response_limit_bytes"), "response limit", 128, 1 << 20
    )
    if family == "rp2040-wire3-observation-v1" and (
        protocol.get("version") != "3"
        or request_limit != 4096
        or response_limit != 32768
    ):
        raise GlitchAdapterError(
            "RP2040 Wire Protocol 3 requires version=3 and limits 4096/32768"
        )
    if family == "portz3r0-timing1-observation-v1" and (
        protocol.get("version") != "lab-psr1-timing1"
        or request_limit != 4096
        or response_limit != 32768
    ):
        raise GlitchAdapterError(
            "portz3r0 timing1 observation requires version=lab-psr1-timing1 "
            "and limits 4096/32768"
        )
    if family == "esp32-ga100vfi-line-observation-v0.5.11" and (
        protocol.get("version") != "0.5.11" or request_limit != 255
    ):
        raise GlitchAdapterError(
            "ESP32 0.5.11 observation profile requires version=0.5.11 "
            "and request_limit_bytes=255"
        )

    telemetry = _mapping(profile.get("telemetry"), "profile.telemetry")
    _exact(
        telemetry,
        (
            "adc_expected",
            "reset_telemetry_required",
            "trace_hash_required",
            "maximum_trace_samples",
        ),
        "profile.telemetry",
    )
    adc_expected = _boolean(telemetry.get("adc_expected"), "adc_expected")
    reset_required = _boolean(
        telemetry.get("reset_telemetry_required"), "reset_telemetry_required"
    )
    trace_required = _boolean(
        telemetry.get("trace_hash_required"), "trace_hash_required"
    )
    maximum_samples = _integer(
        telemetry.get("maximum_trace_samples"),
        "maximum_trace_samples",
        0,
        MAX_TRACE_SAMPLES,
    )
    if trace_required and not adc_expected:
        raise GlitchAdapterError("trace hash cannot be required when ADC is absent")
    if adc_expected and maximum_samples == 0:
        raise GlitchAdapterError("ADC telemetry requires a nonzero sample limit")

    _digest(profile.get("nonce_seed_sha256"), "nonce_seed_sha256")
    execution = _mapping(profile.get("execution"), "profile.execution")
    _exact(execution, ("mode", "hardware_transport"), "profile.execution")
    if execution.get("mode") != "compile-replay":
        raise GlitchAdapterError("adapter profile mode must be compile-replay")
    if execution.get("hardware_transport") != "absent":
        raise GlitchAdapterError("adapter profile hardware transport must be absent")

    document = dict(profile)
    canonical = _canonical(document)
    return AdapterProfile(
        document=document,
        canonical_bytes=canonical,
        sha256=hashlib.sha256(canonical).hexdigest(),
        adapter_type=campaign.adapter_type,
        protocol_family=str(family),
        request_limit_bytes=request_limit,
        response_limit_bytes=response_limit,
        adc_expected=adc_expected,
        reset_telemetry_required=reset_required,
        trace_hash_required=trace_required,
        maximum_trace_samples=maximum_samples,
    )


def profile_summary(
    profile: AdapterProfile, campaign: bench.Campaign
) -> Mapping[str, Any]:
    return {
        "schema": "170hx-xray-glitch-adapter-profile-inspection-v1",
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "adapter_type": profile.adapter_type,
        "protocol_family": profile.protocol_family,
        "protocol_version": profile.document["protocol"]["version"],
        "native_protocol_limits": {
            "request_bytes": profile.request_limit_bytes,
            "response_bytes": profile.response_limit_bytes,
        },
        "adapter": dict(profile.document["adapter"]),
        "bindings": dict(profile.document["bindings"]),
        "hardware_transport_present": False,
        "pulses_issued": 0,
        "writes_performed": 0,
        "successful_glitch": None,
        "eligible_to_burn": False,
        "execution_authorized": False,
    }


def _nonce(
    campaign: bench.Campaign,
    profile: AdapterProfile,
    attempt: int,
    previous_frame_sha256: Optional[str],
) -> str:
    material = {
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "nonce_seed_sha256": profile.document["nonce_seed_sha256"],
        "attempt": attempt,
        "previous_frame_sha256": previous_frame_sha256,
    }
    return _hash_domain(NONCE_DOMAIN, material)


def build_frame(
    campaign: bench.Campaign,
    profile: AdapterProfile,
    attempt: int,
    parameters: Mapping[str, Any],
    previous_frame_sha256: Optional[str],
) -> Mapping[str, Any]:
    """Build one adapter-neutral, non-transmitted command frame."""
    nonce = _nonce(campaign, profile, attempt, previous_frame_sha256)
    frame = {
        "schema": FRAME_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "adapter_type": profile.adapter_type,
        "protocol_family": profile.protocol_family,
        "strategy": campaign.strategy,
        "attempt": attempt,
        "sequence": attempt,
        "nonce_sha256": nonce,
        "previous_frame_sha256": previous_frame_sha256,
        "parameters": dict(parameters),
        "command": {
            "kind": "candidate-attempt",
            "encoding": "xray-canonical-json-inert-v1",
            "target_bdf": campaign.document["target"]["bdf"],
            "waveform_profile_sha256": campaign.bindings["waveform_profile_sha256"],
            "reset_profile_sha256": campaign.bindings["reset_profile_sha256"],
        },
        "transport": {
            "present": False,
            "sent": False,
            "device_path": None,
        },
    }
    frame["frame_sha256"] = _hash_domain(FRAME_DOMAIN, frame)
    return frame


def compile_frames(campaign: Any, profile: Any) -> Mapping[str, Any]:
    if not isinstance(campaign, bench.Campaign):
        campaign = bench.parse_campaign(campaign)
    if not isinstance(profile, AdapterProfile):
        profile = parse_profile(profile, campaign)
    frames = []
    previous = None
    for attempt, parameters in enumerate(bench.compile_points(campaign), 1):
        frame = build_frame(campaign, profile, attempt, parameters, previous)
        frames.append(frame)
        previous = frame["frame_sha256"]
    return {
        "schema": "170hx-xray-glitch-adapter-frame-set-v1",
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "frame_count": len(frames),
        "frames": frames,
        "tail_sha256": previous,
        "hardware_transport_present": False,
        "pulses_issued": 0,
        "writes_performed": 0,
        "eligible_to_burn": False,
        "execution_authorized": False,
    }


def _validate_frame(
    frame: Any,
    campaign: bench.Campaign,
    profile: AdapterProfile,
    expected_attempt: int,
    expected_parameters: Mapping[str, Any],
    previous: Optional[str],
) -> Mapping[str, Any]:
    frame = _mapping(frame, "adapter frame")
    required = (
        "schema",
        "campaign_sha256",
        "profile_sha256",
        "adapter_type",
        "protocol_family",
        "strategy",
        "attempt",
        "sequence",
        "nonce_sha256",
        "previous_frame_sha256",
        "parameters",
        "command",
        "transport",
        "frame_sha256",
    )
    _exact(frame, required, "adapter frame")
    if frame.get("schema") != FRAME_SCHEMA:
        raise GlitchAdapterError("adapter frame schema mismatch")
    _integer(frame.get("attempt"), "frame.attempt", 1, campaign.maximum_attempts)
    _integer(frame.get("sequence"), "frame.sequence", 1, campaign.maximum_attempts)
    _digest(frame.get("nonce_sha256"), "frame.nonce_sha256")
    _digest(
        frame.get("previous_frame_sha256"),
        "frame.previous_frame_sha256",
        nullable=True,
    )
    _digest(frame.get("frame_sha256"), "frame.frame_sha256")
    fixed = {
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "adapter_type": profile.adapter_type,
        "protocol_family": profile.protocol_family,
        "strategy": campaign.strategy,
        "attempt": expected_attempt,
        "sequence": expected_attempt,
        "previous_frame_sha256": previous,
    }
    for key, expected in fixed.items():
        if frame.get(key) != expected:
            raise GlitchAdapterError(f"adapter frame {key} binding differs")
    if dict(_mapping(frame.get("parameters"), "frame.parameters")) != dict(
        expected_parameters
    ):
        raise GlitchAdapterError("adapter frame differs from compiled campaign point")
    if frame.get("nonce_sha256") != _nonce(
        campaign, profile, expected_attempt, previous
    ):
        raise GlitchAdapterError("adapter frame nonce binding differs")
    command = _mapping(frame.get("command"), "frame.command")
    _exact(
        command,
        (
            "kind",
            "encoding",
            "target_bdf",
            "waveform_profile_sha256",
            "reset_profile_sha256",
        ),
        "frame.command",
    )
    if command != {
        "kind": "candidate-attempt",
        "encoding": "xray-canonical-json-inert-v1",
        "target_bdf": campaign.document["target"]["bdf"],
        "waveform_profile_sha256": campaign.bindings["waveform_profile_sha256"],
        "reset_profile_sha256": campaign.bindings["reset_profile_sha256"],
    }:
        raise GlitchAdapterError("adapter frame command binding differs")
    transport = _mapping(frame.get("transport"), "frame.transport")
    _exact(transport, ("present", "sent", "device_path"), "frame.transport")
    if transport != {"present": False, "sent": False, "device_path": None}:
        raise GlitchAdapterError("adapter frame falsely claims a live transport")
    body = dict(frame)
    claimed = body.pop("frame_sha256", None)
    if claimed != _hash_domain(FRAME_DOMAIN, body):
        raise GlitchAdapterError("adapter frame digest mismatch")
    return frame


def _validate_electrical(
    value: Any,
    profile: AdapterProfile,
    campaign: bench.Campaign,
    frame: Mapping[str, Any],
) -> Mapping[str, Any]:
    electrical = _mapping(value, "electrical telemetry")
    required = (
        "adc_present",
        "sample_period_ns",
        "sample_count",
        "minimum_mv",
        "maximum_mv",
        "average_mv",
        "trace_sha256",
        "reset_assert_observed",
        "reset_release_observed",
        "reset_timing_kind",
        "reset_timing_ns",
        "waveform_profile_sha256",
        "source_low_proven",
    )
    _exact(electrical, required, "electrical telemetry")
    adc_present = _boolean(electrical.get("adc_present"), "adc_present")
    if adc_present != profile.adc_expected:
        raise GlitchAdapterError("ADC presence differs from the bound profile")
    count = _integer(
        electrical.get("sample_count"),
        "sample_count",
        0,
        profile.maximum_trace_samples,
    )
    numeric_names = ("sample_period_ns", "minimum_mv", "maximum_mv", "average_mv")
    numeric = {}
    for name in numeric_names:
        item = electrical.get(name)
        numeric[name] = None if item is None else _integer(item, name, 0, 10**9)
    trace = _digest(electrical.get("trace_sha256"), "trace_sha256", nullable=True)
    if adc_present:
        if count == 0 or any(numeric[name] is None for name in numeric_names):
            raise GlitchAdapterError("ADC telemetry is incomplete")
        minimum_mv = cast(int, numeric["minimum_mv"])
        average_mv = cast(int, numeric["average_mv"])
        maximum_mv = cast(int, numeric["maximum_mv"])
        if not minimum_mv <= average_mv <= maximum_mv:
            raise GlitchAdapterError("ADC min/average/max ordering is invalid")
        if profile.trace_hash_required and trace is None:
            raise GlitchAdapterError("bound profile requires a trace digest")
    elif (
        count != 0
        or trace is not None
        or any(numeric[name] is not None for name in numeric_names)
    ):
        raise GlitchAdapterError("ADC-absent telemetry must use null/zero fields")
    reset_asserted = _boolean(
        electrical.get("reset_assert_observed"), "reset_assert_observed"
    )
    reset_released = _boolean(
        electrical.get("reset_release_observed"), "reset_release_observed"
    )
    if profile.reset_telemetry_required and not (reset_asserted and reset_released):
        raise GlitchAdapterError("bound profile requires both reset-edge observations")
    if campaign.strategy == "fixed":
        expected_timing = ("offset", frame["parameters"]["reset_offset_ns"])
    elif campaign.strategy == "reset-overlap":
        expected_timing = ("overlap", frame["parameters"]["reset_overlap_ns"])
    else:
        expected_timing = ("not-declared", None)
    if (
        electrical.get("reset_timing_kind"),
        electrical.get("reset_timing_ns"),
    ) != expected_timing:
        raise GlitchAdapterError(
            "reset telemetry timing differs from the compiled campaign point"
        )
    if (
        electrical.get("waveform_profile_sha256")
        != campaign.bindings["waveform_profile_sha256"]
    ):
        raise GlitchAdapterError("electrical telemetry waveform profile differs")
    _boolean(electrical.get("source_low_proven"), "source_low_proven")
    return electrical


def _validate_native_observation(
    value: Any, profile: AdapterProfile
) -> Mapping[str, Any]:
    native = _mapping(value, "native observation")
    _exact(native, ("format", "raw_sha256", "parsed"), "native observation")
    if native.get("format") not in NATIVE_OBSERVATION_FORMATS:
        raise GlitchAdapterError("native observation format is unsupported")
    if native.get("format") not in NATIVE_FORMATS_BY_FAMILY[profile.protocol_family]:
        raise GlitchAdapterError(
            "native observation format is incompatible with the bound protocol"
        )
    _digest(native.get("raw_sha256"), "native observation raw digest")
    _mapping(native.get("parsed"), "native observation parsed")
    _canonical(native["parsed"])
    return native


def build_response(
    campaign: bench.Campaign,
    profile: AdapterProfile,
    frame: Mapping[str, Any],
    sample: Mapping[str, Any],
    electrical: Mapping[str, Any],
    native_observation: Mapping[str, Any],
    previous_response_sha256: Optional[str],
    safety: Optional[Mapping[str, bool]] = None,
) -> Mapping[str, Any]:
    safety_value = dict(
        safety
        or {
            "profile_match": True,
            "firmware_match": True,
            "sequence_certain": True,
            "telemetry_complete": True,
        }
    )
    response = {
        "schema": RESPONSE_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "command_frame_sha256": frame["frame_sha256"],
        "attempt": sample["attempt"],
        "sequence": sample["attempt"],
        "nonce_sha256": frame["nonce_sha256"],
        "observed_utc": sample["observed_utc"],
        "adapter_identity": dict(profile.document["adapter"]),
        "safety": safety_value,
        "adapter_status": dict(sample["adapter_status"]),
        "observation": dict(sample["observation"]),
        "electrical": dict(electrical),
        "native_observation": dict(native_observation),
        "outcome": sample["outcome"],
        "previous_response_sha256": previous_response_sha256,
    }
    response["response_sha256"] = _hash_domain(RESPONSE_DOMAIN, response)
    return response


def _adapter_stop_reason(safety: Mapping[str, Any]) -> Optional[str]:
    if safety.get("profile_match") is not True:
        return "profile-mismatch"
    if safety.get("firmware_match") is not True:
        return "firmware-mismatch"
    if safety.get("sequence_certain") is not True:
        return "sequence-uncertain"
    if safety.get("telemetry_complete") is not True:
        return "telemetry-incomplete"
    return None


def _validate_response(
    response: Any,
    campaign: bench.Campaign,
    profile: AdapterProfile,
    frame: Mapping[str, Any],
    expected_attempt: int,
    previous: Optional[str],
    previous_observed_utc: Optional[str] = None,
) -> tuple[Mapping[str, Any], Optional[str]]:
    response = _mapping(response, "adapter response")
    required = (
        "schema",
        "campaign_sha256",
        "profile_sha256",
        "command_frame_sha256",
        "attempt",
        "sequence",
        "nonce_sha256",
        "observed_utc",
        "adapter_identity",
        "safety",
        "adapter_status",
        "observation",
        "electrical",
        "native_observation",
        "outcome",
        "previous_response_sha256",
        "response_sha256",
    )
    _exact(response, required, "adapter response")
    fixed = {
        "schema": RESPONSE_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "command_frame_sha256": frame["frame_sha256"],
        "attempt": expected_attempt,
        "sequence": expected_attempt,
        "nonce_sha256": frame["nonce_sha256"],
        "previous_response_sha256": previous,
    }
    for key, expected in fixed.items():
        if response.get(key) != expected:
            raise GlitchAdapterError(f"adapter response {key} binding differs")
    _integer(
        response.get("attempt"),
        "response.attempt",
        1,
        campaign.maximum_attempts,
    )
    _integer(
        response.get("sequence"),
        "response.sequence",
        1,
        campaign.maximum_attempts,
    )
    _digest(response.get("nonce_sha256"), "response.nonce_sha256")
    _digest(
        response.get("previous_response_sha256"),
        "response.previous_response_sha256",
        nullable=True,
    )
    _digest(response.get("response_sha256"), "response.response_sha256")
    if dict(_mapping(response.get("adapter_identity"), "adapter identity")) != dict(
        profile.document["adapter"]
    ):
        raise GlitchAdapterError("adapter response identity differs from profile")
    safety = _mapping(response.get("safety"), "response.safety")
    _exact(
        safety,
        ("profile_match", "firmware_match", "sequence_certain", "telemetry_complete"),
        "response.safety",
    )
    for key in safety:
        _boolean(safety[key], f"response.safety.{key}")
    _validate_electrical(response.get("electrical"), profile, campaign, frame)
    _validate_native_observation(response.get("native_observation"), profile)
    body = dict(response)
    claimed = body.pop("response_sha256", None)
    if claimed != _hash_domain(RESPONSE_DOMAIN, body):
        raise GlitchAdapterError("adapter response digest mismatch")

    stop = _adapter_stop_reason(safety)
    status = _mapping(response.get("adapter_status"), "adapter_status")
    if status.get("connected") is not True:
        stop = "disconnect"
    sample = {
        "schema": bench.SAMPLE_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "observed_utc": response.get("observed_utc"),
        "attempt": expected_attempt,
        "parameters": frame["parameters"],
        "adapter_status": dict(status),
        "observation": dict(_mapping(response.get("observation"), "observation")),
        "outcome": response.get("outcome"),
    }
    try:
        bench.parse_sample(
            sample,
            campaign,
            frame["parameters"],
            expected_attempt,
            previous_observed_utc,
        )
    except bench.GlitchBenchError as exc:
        raise GlitchAdapterError(f"response sample is invalid: {exc}") from exc
    return response, stop


def verify_transcript(value: Any, campaign: Any, profile: Any) -> Mapping[str, Any]:
    """Replay frames/responses and enforce fail-stop semantics."""
    if not isinstance(campaign, bench.Campaign):
        campaign = bench.parse_campaign(campaign)
    if not isinstance(profile, AdapterProfile):
        profile = parse_profile(profile, campaign)
    if isinstance(value, (bytes, str)):
        value = _strict_json(value)
    transcript = _mapping(value, "adapter transcript")
    required = (
        "schema",
        "campaign_sha256",
        "profile_sha256",
        "frames",
        "responses",
        "hardware_transport_present",
        "pulses_issued",
        "writes_performed",
        "transcript_sha256",
    )
    _exact(transcript, required, "adapter transcript")
    if transcript.get("schema") != TRANSCRIPT_SCHEMA:
        raise GlitchAdapterError("adapter transcript schema mismatch")
    if transcript.get("campaign_sha256") != campaign.sha256:
        raise GlitchAdapterError("adapter transcript campaign differs")
    if transcript.get("profile_sha256") != profile.sha256:
        raise GlitchAdapterError("adapter transcript profile differs")
    _digest(transcript.get("transcript_sha256"), "transcript.transcript_sha256")
    transcript_body = dict(transcript)
    claimed_transcript_hash = transcript_body.pop("transcript_sha256")
    if claimed_transcript_hash != _hash_domain(TRANSCRIPT_DOMAIN, transcript_body):
        raise GlitchAdapterError("adapter transcript digest mismatch")
    if transcript.get("hardware_transport_present") is not False:
        raise GlitchAdapterError("adapter transcript falsely claims live transport")
    if transcript.get("pulses_issued") != 0 or transcript.get("writes_performed") != 0:
        raise GlitchAdapterError("hardware-inert transcript must record zero effects")
    frames = transcript.get("frames")
    responses = transcript.get("responses")
    if not isinstance(frames, list) or not frames:
        raise GlitchAdapterError("adapter transcript needs a non-empty frame prefix")
    if not isinstance(responses, list) or len(responses) > len(frames):
        raise GlitchAdapterError("adapter transcript response count is invalid")
    points = bench.compile_points(campaign)
    if len(frames) > len(points):
        raise GlitchAdapterError("adapter transcript exceeds compiled campaign")

    previous_frame = None
    validated_frames = []
    for index, frame in enumerate(frames, 1):
        normalized = _validate_frame(
            frame, campaign, profile, index, points[index - 1], previous_frame
        )
        validated_frames.append(normalized)
        previous_frame = normalized["frame_sha256"]

    previous_response = None
    previous_observed_utc = None
    stopped = False
    stop_reason = None
    ordinary_count = 0
    ordinary_limit = campaign.document["limits"]["maximum_consecutive_ordinary"]
    for index, response in enumerate(responses, 1):
        if stopped:
            raise GlitchAdapterError("adapter response follows mandatory stop")
        normalized, adapter_stop = _validate_response(
            response,
            campaign,
            profile,
            validated_frames[index - 1],
            index,
            previous_response,
            previous_observed_utc,
        )
        previous_response = normalized["response_sha256"]
        previous_observed_utc = normalized["observed_utc"]
        if adapter_stop is not None:
            stopped = True
            stop_reason = adapter_stop
        elif normalized["outcome"] in bench.STOP_OUTCOMES:
            stopped = True
            stop_reason = normalized["outcome"]
        elif normalized["outcome"] == "ordinary":
            ordinary_count += 1
            if ordinary_count >= ordinary_limit:
                stopped = True
                stop_reason = "ordinary-limit"
        else:
            ordinary_count = 0
    return {
        "schema": REPLAY_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "transcript_sha256": transcript["transcript_sha256"],
        "frame_count": len(frames),
        "response_count": len(responses),
        "frame_tail_sha256": previous_frame,
        "response_tail_sha256": previous_response,
        "stopped": stopped,
        "stop_reason": stop_reason,
        "successful_glitch": stop_reason == "goldilocks",
        "eligible_to_burn": False,
        "execution_authorized": False,
        "hardware_transport_present": False,
        "pulses_issued": 0,
        "writes_performed": 0,
        "eligibility_reason": (
            "adapter transcript replay does not prove electrical qualification, "
            "exact-current kernel ownership, two-person approval, or OTP policy"
        ),
    }


def _loopback_sample(
    campaign: bench.Campaign, frame: Mapping[str, Any], outcome: str
) -> Mapping[str, Any]:
    if outcome not in bench.ALL_OUTCOMES:
        raise GlitchAdapterError("loopback outcome is unsupported")
    status = {
        "connected": True,
        "controller_certain": True,
        "sequence": frame["attempt"],
        "telemetry_complete": True,
    }
    observation = {
        "link_present": True,
        "controller_idle": True,
        "dsov": 1,
        "crc_status": 0x55,
        "device_id": campaign.document["target"]["device"],
        "capture_sha256": campaign.document["target"]["baseline_capture_sha256"],
        "notes": [],
    }
    if outcome == "goldilocks":
        observation.update({"dsov": 0, "device_id": 0x2080})
    elif outcome == "partial":
        observation["dsov"] = 0
    elif outcome == "timeout":
        observation["notes"] = ["timeout"]
    elif outcome == "link-loss":
        status["connected"] = False
        observation["link_present"] = False
    elif outcome == "controller-uncertain":
        status["controller_certain"] = False
    created = campaign.document["created_utc"]
    normalized = created[:-1] + "+00:00" if created.endswith("Z") else created
    observed = (
        datetime.datetime.fromisoformat(normalized)
        + datetime.timedelta(seconds=frame["attempt"])
    ).isoformat()
    return {
        "observed_utc": observed,
        "attempt": frame["attempt"],
        "adapter_status": status,
        "observation": observation,
        "outcome": outcome,
    }


def _loopback_electrical(
    campaign: bench.Campaign, profile: AdapterProfile, frame: Mapping[str, Any]
) -> Mapping[str, Any]:
    trace = hashlib.sha256(
        b"XRAY-INERT-LOOPBACK\0" + frame["frame_sha256"].encode("ascii")
    ).hexdigest()
    period: Optional[int]
    count: int
    minimum: Optional[int]
    average: Optional[int]
    maximum: Optional[int]
    trace_value: Optional[str]
    if profile.adc_expected:
        period = 240
        count = min(4, profile.maximum_trace_samples)
        minimum, average, maximum = 600, 650, 700
        trace_value = trace
    else:
        period = None
        count = 0
        minimum = None
        average = None
        maximum = None
        trace_value = None
    return {
        "adc_present": profile.adc_expected,
        "sample_period_ns": period,
        "sample_count": count,
        "minimum_mv": minimum,
        "maximum_mv": maximum,
        "average_mv": average,
        "trace_sha256": trace_value,
        "reset_assert_observed": profile.reset_telemetry_required,
        "reset_release_observed": profile.reset_telemetry_required,
        "reset_timing_kind": (
            "offset"
            if campaign.strategy == "fixed"
            else "overlap"
            if campaign.strategy == "reset-overlap"
            else "not-declared"
        ),
        "reset_timing_ns": (
            frame["parameters"]["reset_offset_ns"]
            if campaign.strategy == "fixed"
            else frame["parameters"].get("reset_overlap_ns")
        ),
        "waveform_profile_sha256": campaign.bindings["waveform_profile_sha256"],
        "source_low_proven": False,
    }


def loopback_transcript(
    campaign: Any, profile: Any, outcomes: Sequence[str]
) -> Mapping[str, Any]:
    """Create a deterministic fake transcript with no hardware side effect."""
    if not isinstance(campaign, bench.Campaign):
        campaign = bench.parse_campaign(campaign)
    if not isinstance(profile, AdapterProfile):
        profile = parse_profile(profile, campaign)
    frame_set = compile_frames(campaign, profile)
    if not isinstance(outcomes, Sequence) or isinstance(outcomes, (str, bytes)):
        raise GlitchAdapterError("loopback outcomes must be a sequence")
    if not outcomes:
        raise GlitchAdapterError("loopback needs at least one outcome")
    if len(outcomes) > len(frame_set["frames"]):
        raise GlitchAdapterError("loopback outcomes exceed compiled attempts")
    frames = []
    responses = []
    previous_response = None
    stopped = False
    ordinary_count = 0
    ordinary_limit = campaign.document["limits"]["maximum_consecutive_ordinary"]
    for index, outcome in enumerate(outcomes):
        if stopped:
            raise GlitchAdapterError("loopback outcome follows mandatory stop")
        frame = frame_set["frames"][index]
        frames.append(frame)
        sample = _loopback_sample(campaign, frame, outcome)
        electrical = _loopback_electrical(campaign, profile, frame)
        native = {
            "format": "xray-loopback-v1",
            "raw_sha256": hashlib.sha256(
                b"XRAY-INERT-LOOPBACK-RESPONSE\0"
                + frame["frame_sha256"].encode("ascii")
            ).hexdigest(),
            "parsed": {
                "adapter_type": profile.adapter_type,
                "simulated": True,
                "hardware_effect": False,
            },
        }
        response = build_response(
            campaign,
            profile,
            frame,
            sample,
            electrical,
            native,
            previous_response,
        )
        responses.append(response)
        previous_response = response["response_sha256"]
        if outcome in bench.STOP_OUTCOMES:
            stopped = True
        elif outcome == "ordinary":
            ordinary_count += 1
            stopped = ordinary_count >= ordinary_limit
    transcript = {
        "schema": TRANSCRIPT_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "frames": frames,
        "responses": responses,
        "hardware_transport_present": False,
        "pulses_issued": 0,
        "writes_performed": 0,
    }
    transcript["transcript_sha256"] = _hash_domain(TRANSCRIPT_DOMAIN, transcript)
    verification = verify_transcript(transcript, campaign, profile)
    return {"transcript": transcript, "verification": verification}


def _text_bytes(data: Any, label: str) -> bytes:
    if isinstance(data, str):
        try:
            data = data.encode("ascii", errors="strict")
        except UnicodeError as exc:
            raise GlitchAdapterError(f"{label} must be ASCII") from exc
    if not isinstance(data, bytes) or not data or len(data) > MAX_NATIVE_TEXT_BYTES:
        raise GlitchAdapterError(f"{label} has invalid size/type")
    return data


def _decimal_volts_to_mv(value: str) -> int:
    try:
        decimal = Decimal(value) * 1000
    except InvalidOperation as exc:
        raise GlitchAdapterError("invalid NVVDD decimal") from exc
    integral = decimal.to_integral_value()
    if decimal != integral:
        raise GlitchAdapterError("NVVDD value has sub-millivolt precision")
    return _integer(int(integral), "NVVDD millivolts", 0, 10**7)


def parse_portz3r0_observation(data: Any) -> Mapping[str, Any]:
    """Parse either retained RP2350 reply version without emitting a command."""
    raw = _text_bytes(data, "portz3r0 observation")
    if b"timing " in raw:
        return parse_portz3r0_timing_observation(raw)
    return _parse_portz3r0_legacy(raw)


def _parse_portz3r0_legacy(raw: bytes) -> Mapping[str, Any]:
    """Keep the original two-line grammar and format identifier unchanged."""
    try:
        lines = raw.decode("ascii").splitlines()
    except UnicodeError as exc:
        raise GlitchAdapterError("portz3r0 observation is not ASCII") from exc
    echo = None
    done = None
    nonempty = [line.strip() for line in lines if line.strip()]
    if len(nonempty) != 2:
        raise GlitchAdapterError(
            "portz3r0 observation must contain exactly echo and completion"
        )
    for line in nonempty:
        match = PORTZ_ECHO_RE.fullmatch(line)
        if match:
            if echo is not None:
                raise GlitchAdapterError("duplicate portz3r0 echo")
            names = (
                "vd",
                "td",
                "vr",
                "tr",
                "tv",
                "fast",
                "hold",
                "pw",
                "gap",
                "delay",
                "revert",
            )
            values = [
                _integer(int(item), "portz3r0 echo field", -(1 << 31), (1 << 31) - 1)
                for item in match.groups()
            ]
            echo = dict(zip(names, values))
            continue
        match = PORTZ_DONE_RE.fullmatch(line)
        if match:
            if done is not None:
                raise GlitchAdapterError("duplicate portz3r0 completion")
            done = {
                "pwd": bool(int(match.group(1))),
                "e1": int(match.group(2), 16),
                "nvvdd_mv": (
                    _decimal_volts_to_mv(match.group(3))
                    if match.group(3) is not None
                    else None
                ),
                "writes_failed": _integer(
                    int(match.group(4)), "writes_failed", 0, 0xFFFFFFFF
                ),
            }
            continue
        raise GlitchAdapterError("unrecognized portz3r0 observation line")
    if echo is None or done is None:
        raise GlitchAdapterError("portz3r0 observation lacks exact echo/done lines")
    return {
        "format": "portz3r0-glitch-done-vcurrent",
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "parsed": {"echo": echo, "completion": done},
    }


def parse_portz3r0_timing_observation(data: Any) -> Mapping[str, Any]:
    """Parse the Dec 6 timing1 reply; timestamps are software calls only."""
    raw = _text_bytes(data, "portz3r0 timing1 observation")
    if not raw.endswith(b"\n") or b"\r" in raw.replace(b"\r\n", b""):
        raise GlitchAdapterError("timing1 observation needs complete LF/CRLF lines")
    try:
        lines = [
            line.removesuffix("\r") for line in raw.decode("ascii").split("\n")[:-1]
        ]
    except UnicodeError as exc:
        raise GlitchAdapterError("portz3r0 timing1 observation must be ASCII") from exc
    if not 11 <= len(lines) <= 44 or any(not line for line in lines):
        raise GlitchAdapterError(
            "timing1 observation needs echo, 9-42 steps, and completion"
        )
    if not PORTZ_ECHO_RE.fullmatch(lines[0]) or not PORTZ_DONE_RE.fullmatch(lines[-1]):
        raise GlitchAdapterError("timing1 echo or completion is malformed")
    try:
        legacy = _parse_portz3r0_legacy(
            (lines[0] + "\n" + lines[-1] + "\n").encode("ascii")
        )
    except ValueError as exc:
        raise GlitchAdapterError(
            "timing1 echo or completion number is invalid"
        ) from exc
    timing = []
    previous_scheduled = -(1 << 31)
    previous_end = -(1 << 63)
    reset_low = reset_release = 0
    for index, line in enumerate(lines[1:-1]):
        match = PORTZ_TIMING_RE.fullmatch(line)
        if match is None:
            raise GlitchAdapterError("unrecognized portz3r0 timing1 step")
        try:
            step_index, scheduled, action, argument, start, end, ok = (
                int(item) for item in match.groups()
            )
        except ValueError as exc:
            raise GlitchAdapterError("timing1 step number is invalid") from exc
        if step_index != index:
            raise GlitchAdapterError("timing1 indexes are not contiguous")
        _integer(scheduled, "timing1 scheduled microseconds", -(1 << 31), (1 << 31) - 1)
        _integer(argument, "timing1 action argument", -(1 << 31), (1 << 31) - 1)
        _integer(start, "timing1 start microseconds", -(1 << 63), (1 << 63) - 1)
        _integer(end, "timing1 end microseconds", -(1 << 63), (1 << 63) - 1)
        if not 1 <= action <= 8:
            raise GlitchAdapterError("timing1 action is unknown")
        if (
            scheduled < previous_scheduled
            or start < scheduled
            or start < previous_end
            or end < start
        ):
            raise GlitchAdapterError("timing1 software-call order is invalid")
        previous_scheduled = scheduled
        previous_end = end
        if action == 3:
            if scheduled != -1000:
                raise GlitchAdapterError("timing1 reset assertion schedule differs")
            reset_low += 1
        elif action == 4:
            if scheduled != 0:
                raise GlitchAdapterError("timing1 reset release schedule differs")
            reset_release += 1
        timing.append(
            {
                "index": step_index,
                "scheduled_us": scheduled,
                "action": action,
                "argument": argument,
                "start_us": start,
                "end_us": end,
                "ok": bool(ok),
            }
        )
    if reset_low != 1 or reset_release != 1:
        raise GlitchAdapterError("timing1 needs one reset assertion and release")
    return {
        "format": "portz3r0-timing1-line-v1",
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "parsed": {
            "echo": legacy["parsed"]["echo"],
            "timing_basis": "software-call-microseconds",
            "timing": timing,
            "completion": legacy["parsed"]["completion"],
        },
    }


def parse_rp2040_wire3_reply(data: Any) -> Mapping[str, Any]:
    """Parse one retained Wire Protocol 3 reply; never sends a request."""
    raw = _text_bytes(data, "RP2040 wire3 reply")
    payload = raw
    if payload.endswith(b"\r\n"):
        payload = payload[:-2]
    elif payload.endswith(b"\n"):
        payload = payload[:-1]
    if b"\n" in payload or b"\r" in payload or not payload:
        raise GlitchAdapterError("RP2040 reply must contain exactly one JSON line")
    value = _strict_json(payload)
    reply = _mapping(value, "RP2040 reply")
    if set(reply) not in ({"id", "ok", "result"}, {"id", "ok", "error"}):
        raise GlitchAdapterError("RP2040 reply shape is invalid")
    request_id = _integer(reply.get("id"), "RP2040 reply id", 1, 0xFFFFFFFF)
    ok = _boolean(reply.get("ok"), "RP2040 reply ok")
    if ok != ("result" in reply):
        raise GlitchAdapterError("RP2040 reply success/error shape disagrees")
    body_key = "result" if ok else "error"
    body = _mapping(reply.get(body_key), "RP2040 reply body")
    if not ok:
        _exact(body, ("code", "step", "detail"), "RP2040 error reply")
        _string(body.get("code"), "RP2040 error code", 64)
        if body.get("step") is not None:
            _integer(body.get("step"), "RP2040 error step", 0, 63)
        _integer(body.get("detail"), "RP2040 error detail", 0, 0xFFFFFFFF)
    return {
        "format": "rp2040-wire3-json-v3",
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "parsed": {"id": request_id, "ok": ok, body_key: dict(body)},
    }


def parse_esp32_ga100vfi_observation(data: Any) -> Mapping[str, Any]:
    """Parse a retained ESP32 v0.5.11 shot transcript without sending a command."""
    raw = _text_bytes(data, "ESP32 observation")
    try:
        lines = [
            line.strip() for line in raw.decode("ascii").splitlines() if line.strip()
        ]
    except UnicodeError as exc:
        raise GlitchAdapterError("ESP32 observation is not ASCII") from exc
    if len(lines) < 2:
        raise GlitchAdapterError("ESP32 observation lacks echo/completion")
    echo_match = ESP32_ECHO_RE.fullmatch(lines[0])
    done_match = ESP32_DONE_RE.fullmatch(lines[-1])
    if echo_match is None or done_match is None:
        raise GlitchAdapterError(
            "ESP32 observation must start with echo and end with completion"
        )

    echo_names = (
        "vd",
        "td",
        "vr",
        "tr",
        "tv",
        "fast",
        "hold",
        "pulses",
        "pw",
        "gap",
        "delay",
        "revert",
    )
    echo_values = [
        _integer(int(item), "ESP32 echo field", -(1 << 31), (1 << 31) - 1)
        for item in echo_match.groups()
    ]
    diag = None
    voltage_samples: list[dict[str, int]] = []
    timing_steps: list[dict[str, int]] = []
    for line in lines[1:-1]:
        match = ESP32_DIAG_RE.fullmatch(line)
        if match is not None:
            if diag is not None:
                raise GlitchAdapterError("duplicate ESP32 diagnostic line")
            diag = {
                "status_word_78": int(match.group(1), 16),
                "vout_uv": bool(int(match.group(2))),
                "status_word_0b": int(match.group(3), 16),
                "status_word_0b_ok": bool(int(match.group(4))),
                "status_vout_79": int(match.group(5), 16),
                "uv079": bool(int(match.group(6))),
                "status_vout_ok": bool(int(match.group(7))),
                "valid": bool(int(match.group(8))),
            }
            continue
        match = ESP32_SAMPLE_RE.fullmatch(line)
        if match is not None:
            voltage_samples.append(
                {
                    "time_us": _integer(
                        int(match.group(1)),
                        "ESP32 sample time",
                        -(1 << 31),
                        (1 << 31) - 1,
                    ),
                    "millivolts": _integer(
                        int(match.group(2)),
                        "ESP32 sample voltage",
                        -(1 << 31),
                        (1 << 31) - 1,
                    ),
                }
            )
            continue
        match = ESP32_STEP_RE.fullmatch(line)
        if match is not None:
            index = _integer(int(match.group(1)), "ESP32 step index", 0, 95)
            if index != len(timing_steps):
                raise GlitchAdapterError("ESP32 timing steps are not contiguous")
            timing_steps.append(
                {
                    "index": index,
                    "action": _integer(int(match.group(2)), "ESP32 action", 0, 255),
                    "wanted_us": _integer(
                        int(match.group(3)),
                        "ESP32 wanted time",
                        -(1 << 31),
                        (1 << 31) - 1,
                    ),
                    "observed_us": _integer(
                        int(match.group(4)),
                        "ESP32 observed time",
                        -(1 << 31),
                        (1 << 31) - 1,
                    ),
                    "duration_us": _integer(
                        int(match.group(5)), "ESP32 duration", 0, 0xFFFFFFFF
                    ),
                }
            )
            continue
        raise GlitchAdapterError("unrecognized ESP32 observation line")

    done = {
        "pwd": bool(int(done_match.group(1))),
        "e1": int(done_match.group(2), 16),
        "writes_failed": _integer(
            int(done_match.group(3)), "ESP32 writes_failed", 0, 0xFFFFFFFF
        ),
        "slip_us": _integer(
            int(done_match.group(4)), "ESP32 slip", -(1 << 31), (1 << 31) - 1
        ),
        "reset_slip_us": _integer(
            int(done_match.group(5)), "ESP32 reset slip", -(1 << 31), (1 << 31) - 1
        ),
        "diag_ok": bool(int(done_match.group(6))),
        "stretch_us": _integer(
            int(done_match.group(7)), "ESP32 stretch", -(1 << 31), (1 << 31) - 1
        ),
        "reanchor": bool(int(done_match.group(8))),
    }
    if diag is not None and diag["valid"] != done["diag_ok"]:
        raise GlitchAdapterError("ESP32 diagnostic validity disagrees with completion")
    return {
        "format": "esp32-ga100vfi-line-v0.5.11",
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "parsed": {
            "echo": dict(zip(echo_names, echo_values)),
            "diagnostic": diag,
            "voltage_samples": voltage_samples,
            "timing_steps": timing_steps,
            "completion": done,
        },
    }


def schema_document() -> Mapping[str, Any]:
    return {
        "profile_schema": PROFILE_SCHEMA,
        "frame_schema": FRAME_SCHEMA,
        "response_schema": RESPONSE_SCHEMA,
        "transcript_schema": TRANSCRIPT_SCHEMA,
        "replay_schema": REPLAY_SCHEMA,
        "protocol_families": {
            key: list(value) for key, value in sorted(PROTOCOL_FAMILIES.items())
        },
        "native_observation_formats": sorted(NATIVE_OBSERVATION_FORMATS),
        "public_protocol_evidence": PUBLIC_PROTOCOL_EVIDENCE,
        "adapter_stop_reasons": list(ADAPTER_STOP_REASONS),
        "campaign_stop_outcomes": list(bench.STOP_OUTCOMES),
        "hardware_transport": "absent",
        "successful_glitch_is_execution_eligibility": False,
        "eligible_to_burn": False,
        "execution_authorized": False,
        "limitations": [
            "no serial/USB/I2C/PMBus/GPIO/socket/subprocess/device transport",
            "hash chains provide deterministic integrity/binding, not authentication",
            "offline replay cannot establish physical or electrical qualification",
        ],
    }


def binary_u32le_sha256(values: Sequence[int]) -> str:
    """Content hash helper for externally retained integer ADC traces."""
    normalized = [_integer(value, "trace sample", 0, 0xFFFFFFFF) for value in values]
    return hashlib.sha256(struct.pack(f"<{len(normalized)}I", *normalized)).hexdigest()
