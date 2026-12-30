# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bind retained adapter replies and normalized ADC samples to one claim.

This module reads caller-supplied bytes only. Matching bytes prove neither
their physical origin nor electrical qualification or burn eligibility.
"""

from __future__ import annotations

import hashlib
import io
import re
from collections.abc import Mapping
from typing import Any, Optional

import xray_glitch_adapters as adapters
import xray_glitch_bench as bench

SCHEMA = "170hx-xray-glitch-raw-evidence-check-v1"
TRACE_FORMAT = "xray-normalized-adc-csv-v1"
MAX_REPLY_BYTES = adapters.MAX_NATIVE_TEXT_BYTES
MAX_TRACE_BYTES = 48 * 1024 * 1024
MAX_TRACE_SAMPLES = adapters.MAX_TRACE_SAMPLES
TRACE_HEADER = b"time_ns,millivolts\n"
TRACE_ROW = re.compile(rb"(0|[1-9][0-9]*),(0|[1-9][0-9]*)\n")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")

NATIVE_PARSERS = {
    "portz3r0-glitch-done-vcurrent": adapters.parse_portz3r0_observation,
    "portz3r0-timing1-line-v1": adapters.parse_portz3r0_timing_observation,
    "rp2040-wire3-json-v3": adapters.parse_rp2040_wire3_reply,
    "esp32-ga100vfi-line-v0.5.11": adapters.parse_esp32_ga100vfi_observation,
}


class RawEvidenceError(ValueError):
    """Retained bytes are missing, malformed, or disagree with the claim."""


def _digest(value: Any, label: str) -> str:
    if not isinstance(value, str) or SHA256.fullmatch(value) is None:
        raise RawEvidenceError(f"{label} must be a lowercase SHA-256 digest")
    return value


def _uint(value: Any, label: str, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise RawEvidenceError(f"{label} is outside its integer range")
    return value


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or not all(isinstance(key, str) for key in value):
        raise RawEvidenceError(f"{label} is not a string-keyed object")
    return value


def _exact(value: Mapping[str, Any], names: tuple[str, ...], label: str) -> None:
    if set(value) != set(names):
        raise RawEvidenceError(f"{label} has missing or unknown fields")


def verify_native_reply(
    claim: Any, raw_reply: bytes, protocol_family: str
) -> dict[str, Any]:
    """Reparse exact retained bytes and compare every claimed parsed field."""
    value = _mapping(claim, "native observation")
    _exact(value, ("format", "raw_sha256", "parsed"), "native observation")
    native_format = value["format"]
    if type(native_format) is not str:
        raise RawEvidenceError("native observation format is invalid")
    allowed = adapters.NATIVE_FORMATS_BY_FAMILY.get(protocol_family)
    if allowed is None or native_format not in allowed:
        raise RawEvidenceError("native format differs from the protocol family")
    parser = NATIVE_PARSERS.get(native_format)
    if parser is None:
        raise RawEvidenceError(
            "native format has no independent raw-byte parser; review-only"
        )
    if not isinstance(raw_reply, bytes) or not 1 <= len(raw_reply) <= MAX_REPLY_BYTES:
        raise RawEvidenceError("raw reply has invalid type or size")
    claimed_digest = _digest(value["raw_sha256"], "raw reply digest")
    actual_digest = hashlib.sha256(raw_reply).hexdigest()
    if claimed_digest != actual_digest:
        raise RawEvidenceError("raw reply digest differs from retained bytes")
    try:
        parsed = parser(raw_reply)
        actual = adapters._canonical(parsed)
        claimed = adapters._canonical(value)
    except (adapters.GlitchAdapterError, TypeError, ValueError) as exc:
        raise RawEvidenceError(f"native reply parsing failed: {exc}") from exc
    if actual != claimed:
        raise RawEvidenceError("native parsed claim differs from retained bytes")
    return {
        "format": native_format,
        "raw_sha256": actual_digest,
        "raw_bytes": len(raw_reply),
        "parsed_match": True,
    }


def verify_normalized_adc_trace(
    electrical_claim: Any, raw_trace: Optional[bytes]
) -> dict[str, Any]:
    """Check a canonical sampled trace against claimed count and statistics.

    The CSV is a normalized derivative, not a native scope capture. Every
    row is `time_ns,millivolts`; times begin at zero and use one exact period.
    Average millivolts use nearest-integer, half-up rounding.
    """
    electrical = _mapping(electrical_claim, "electrical telemetry")
    _exact(
        electrical,
        (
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
        ),
        "electrical telemetry",
    )
    if type(electrical["adc_present"]) is not bool:
        raise RawEvidenceError("ADC presence is not boolean")
    if not electrical["adc_present"]:
        if raw_trace is not None:
            raise RawEvidenceError("ADC-absent observation has trace bytes")
        if electrical["trace_sha256"] is not None or electrical["sample_count"] != 0:
            raise RawEvidenceError("ADC-absent trace metadata is not empty")
        if any(
            electrical[name] is not None
            for name in ("sample_period_ns", "minimum_mv", "maximum_mv", "average_mv")
        ):
            raise RawEvidenceError("ADC-absent numeric metadata is not empty")
        return {"format": None, "trace_present": False, "sample_count": 0}
    if (
        not isinstance(raw_trace, bytes)
        or not len(TRACE_HEADER) < len(raw_trace) <= MAX_TRACE_BYTES
    ):
        raise RawEvidenceError("normalized ADC trace has invalid type or size")
    expected_hash = _digest(electrical["trace_sha256"], "trace digest")
    actual_hash = hashlib.sha256(raw_trace).hexdigest()
    if actual_hash != expected_hash:
        raise RawEvidenceError("trace digest differs from retained bytes")
    count = _uint(electrical["sample_count"], "sample count", 1, MAX_TRACE_SAMPLES)
    period = _uint(electrical["sample_period_ns"], "sample period", 1, 10**9)
    stream = io.BytesIO(raw_trace)
    if stream.readline() != TRACE_HEADER:
        raise RawEvidenceError("normalized ADC trace header differs")
    samples = 0
    total = 0
    minimum = 10**9 + 1
    maximum = -1
    for line in stream:
        match = TRACE_ROW.fullmatch(line)
        if match is None:
            raise RawEvidenceError("normalized ADC trace row is malformed")
        if samples >= count:
            raise RawEvidenceError("normalized ADC trace has extra samples")
        if len(match.group(1)) > 19 or len(match.group(2)) > 10:
            raise RawEvidenceError("normalized ADC trace number is too wide")
        sample_time = _uint(int(match.group(1)), "sample time", 0, (1 << 63) - 1)
        millivolts = _uint(int(match.group(2)), "sample millivolts", 0, 10**9)
        if sample_time != samples * period:
            raise RawEvidenceError("normalized ADC trace time grid differs")
        minimum = min(minimum, millivolts)
        maximum = max(maximum, millivolts)
        total += millivolts
        samples += 1
    if samples != count:
        raise RawEvidenceError("normalized ADC trace has missing samples")
    average = (2 * total + count) // (2 * count)
    for key, actual in (
        ("minimum_mv", minimum),
        ("maximum_mv", maximum),
        ("average_mv", average),
    ):
        if electrical[key] != actual or type(electrical[key]) is not int:
            raise RawEvidenceError(f"electrical {key} differs from trace")
    return {
        "format": TRACE_FORMAT,
        "trace_present": True,
        "trace_sha256": actual_hash,
        "sample_count": samples,
        "sample_period_ns": period,
        "minimum_mv": minimum,
        "maximum_mv": maximum,
        "average_mv": average,
    }


def verify_retained_response(
    response: Any,
    campaign: Any,
    profile: Any,
    raw_reply: bytes,
    normalized_adc_trace: Optional[bytes],
) -> dict[str, Any]:
    """Bind one self-consistent response to its reply and ADC derivative.

    The response can be rehashed by anyone. This check is deliberately
    independent of physical source, waveform calibration, and authorization.
    """
    if not isinstance(campaign, bench.Campaign):
        campaign = bench.parse_campaign(campaign)
    if not isinstance(profile, adapters.AdapterProfile):
        profile = adapters.parse_profile(profile, campaign)
    item = _mapping(response, "adapter response")
    _exact(
        item,
        (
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
        ),
        "adapter response",
    )
    if item["schema"] != adapters.RESPONSE_SCHEMA:
        raise RawEvidenceError("adapter response schema differs")
    attempt = _uint(item["attempt"], "attempt", 1, 0xFFFFFFFF)
    if item["sequence"] != attempt or type(item["sequence"]) is not int:
        raise RawEvidenceError("adapter response sequence differs")
    if item["adapter_identity"] != profile.document["adapter"]:
        raise RawEvidenceError("adapter response identity differs from profile")
    _digest(item["command_frame_sha256"], "command frame digest")
    _digest(item["nonce_sha256"], "nonce digest")
    if item["previous_response_sha256"] is not None:
        _digest(item["previous_response_sha256"], "prior response digest")
    claimed_response = _digest(item.get("response_sha256"), "response digest")
    body = dict(item)
    body.pop("response_sha256")
    try:
        actual_response = adapters._hash_domain(adapters.RESPONSE_DOMAIN, body)
    except adapters.GlitchAdapterError as exc:
        raise RawEvidenceError(f"adapter response is not canonical: {exc}") from exc
    if actual_response != claimed_response:
        raise RawEvidenceError("adapter response digest differs")
    if item.get("campaign_sha256") != campaign.sha256:
        raise RawEvidenceError("adapter response belongs to another campaign")
    if item.get("profile_sha256") != profile.sha256:
        raise RawEvidenceError("adapter response belongs to another profile")
    frames = adapters.compile_frames(campaign, profile)["frames"]
    if attempt > len(frames):
        raise RawEvidenceError("response attempt exceeds compiled campaign")
    if attempt == 1 and item["previous_response_sha256"] is not None:
        raise RawEvidenceError("first response claims a previous response")
    # Compare retained native bytes before applying the adapter's typed
    # contract. A forged parsed field should be identified as a byte/claim
    # mismatch even when it also violates the newer receipt grammar.
    native = verify_native_reply(
        item.get("native_observation"), raw_reply, profile.protocol_family
    )
    try:
        adapters._validate_response(
            item,
            campaign,
            profile,
            frames[attempt - 1],
            attempt,
            item["previous_response_sha256"],
        )
    except adapters.GlitchAdapterError as exc:
        raise RawEvidenceError(f"adapter response contract differs: {exc}") from exc
    trace = verify_normalized_adc_trace(item.get("electrical"), normalized_adc_trace)
    return {
        "schema": SCHEMA,
        "response_sha256": claimed_response,
        "campaign_sha256": campaign.sha256,
        "profile_sha256": profile.sha256,
        "native_reply": native,
        "normalized_adc_trace": trace,
        "decision": "BYTE_SEMANTIC_MATCH",
        "raw_scope_capture_checked": False,
        "physical_source_authenticated": False,
        "isolated_response_contract_checked": True,
        "transcript_chain_checked": False,
        "electrical_qualification": False,
        "source_low_proven": False,
        "successful_glitch_proven": False,
        "eligible_to_burn": False,
        "execution_authorized": False,
    }
