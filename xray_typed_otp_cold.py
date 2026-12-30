#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only cold closure for a source-typed OTP transaction.

This verifies the exact signed-intent image, the fsynced one-shot trace, a
helper-certified post-cold MAIN/RIR pair, and an independently recorded power
cycle. It proves persistence of the specified physical rows only. It never
claims that HBM, SM, ECC, media, PCIe, or identity features work.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import otp_vfi_append as otp
from xray_console_compat import strict_json_loads
from xray_live_otp_import import (
    SCHEMA as INTENT_SCHEMA,
)
from xray_live_otp_import import (
    _canonical,
    _expiry,
    _main_from_digest_bound_intent,
    _sha,
    _validate_typed_live_intent,
    verify_two_person_approval,
)

SCHEMA = "170hx-xray-typed-otp-cold-receipt-v1"
HEX32 = re.compile(r"[0-9a-f]{32}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
BOOT_ID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\Z")


class TypedColdError(ValueError):
    """The typed cold evidence cannot establish the exact physical result."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise TypedColdError(message)


def _regular_absolute(path: Path, label: str) -> Path:
    _require(path.is_absolute() and path.is_file() and not path.is_symlink(),
             f"{label} must be an absolute regular file")
    return path.resolve()


def _utc(value: Any, label: str) -> datetime.datetime:
    _require(isinstance(value, str), f"{label} UTC time is missing")
    try:
        parsed = datetime.datetime.fromisoformat(
            value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError as exc:
        raise TypedColdError(f"{label} UTC time is malformed") from exc
    _require(parsed.utcoffset() == datetime.timedelta(0),
             f"{label} time is not UTC")
    return parsed


def _require_post_power_capture(native: dict[str, Any],
                                attestation: dict[str, Any]) -> None:
    """A held DSOV=0 image cannot stand in for the post-power capture."""
    powered_on = _utc(attestation.get("powered_on_utc"), "power on")
    card_started = _utc(native.get("card_started_utc"), "native card capture")
    generated = _utc(native.get("capture_generated_utc"), "native capture generation")
    _require(powered_on <= generated <= card_started,
             "native MAIN/RIR capture predates attested power-on")
    _require(native.get("main_dsov") == 1 and native.get("rir_dsov") == 1,
             "post-cold MAIN/RIR capture is still in held DSOV=0 state")


def _load_intent(path: Path) -> dict[str, Any]:
    _regular_absolute(path, "typed intent")
    value = strict_json_loads(path.read_bytes())
    _require(isinstance(value, dict) and value.get("schema") == INTENT_SCHEMA,
             "typed intent schema differs")
    _validate_typed_live_intent(value)
    binding = value.get("live_binding")
    _require(isinstance(binding, dict) and isinstance(binding.get("identity"), dict),
             "typed intent lacks exact PCI identity")
    identity = binding["identity"]
    _require(identity.get("domain_bdf") == value.get("bdf") and
             set(identity) == {"domain_bdf", "vendor", "device",
                               "subsystem_vendor", "subsystem_device", "revision"},
             "typed intent exact identity differs")
    rir = binding.get("rir")
    _require(isinstance(rir, list) and len(rir) == 8 and
             all(type(word) is int and 0 <= word <= 0xFFFFFFFF for word in rir) and
             otp._packed_sha256(rir) == binding.get("rir_u32le_sha256"),
             "typed intent RIR bytes/digest differ")
    _main_from_digest_bound_intent(value)
    return value


def _expected_pulses(intent: dict[str, Any],
                     baseline: list[int] | None = None) -> tuple[list[dict[str, Any]], list[int]]:
    """Expand a console inert-then-arm FF into its two physical pulses."""
    cold_baseline = intent["baseline_main_rows"]
    if baseline is None:
        state = list(cold_baseline)
    else:
        _require(len(baseline) == 512 and
                 baseline[:488] == cold_baseline[:488],
                 "held MAIN prefix differs from signed cold image")
        state = list(baseline)
    pulses: list[dict[str, Any]] = []
    for operation in intent["operations"]:
        row = operation["row"]
        before, target = operation["before"], operation["after"]
        _require(state[row] == before and target != before and
                 (target & before) == before, "typed intent is stale")
        stages = [("single", target)]
        if operation["plane"] == "ff" and intent["source_variant"] == "console":
            inert = target & ~0x1F
            _require(before == 0 and inert != 0 and inert != target and
                     (inert & before) == before,
                     "console FF cannot form two nonempty monotone pulses")
            stages = [("A", inert), ("B", target)]
        for stage, after in stages:
            old = state[row]
            delta = after & ~old & 0xFFFFFFFF
            _require(delta != 0 and (after & old) == old,
                     "typed physical pulse is zero or nonmonotone")
            pulses.append({"plane": operation["plane"], "row": row,
                           "stage": stage, "old": old, "target": after,
                           "delta": delta,
                           "before_image_sha256": otp._packed_sha256(state)})
            state[row] = after
    if baseline is None:
        _require(otp._packed_sha256(state) == intent["proposed_main_sha256"],
                 "typed intent final cold image digest differs")
    return pulses, state


def _journal_records(path: Path, intent_path: Path,
                     intent: dict[str, Any]) -> list[dict[str, Any]]:
    _regular_absolute(path, "typed journal")
    records: list[dict[str, Any]] = []
    previous = "0" * 64
    immutables: tuple[Any, ...] | None = None
    immutable_keys = (
        "session_id", "manifest_content_sha256", "manifest_file_sha256",
        "manifest_path", "bdf", "profile_id", "write_strategy", "boot_id",
        "backend_file_sha256",
    )
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        record = strict_json_loads(line.encode("utf-8"))
        _require(isinstance(record, dict) and record.get("schema") ==
                 otp.JOURNAL_SCHEMA and record.get("sequence") == index,
                 "typed journal schema or sequence differs")
        _require(record.get("previous_event_sha256") == previous,
                 "typed journal hash chain differs")
        digest = record.get("event_sha256")
        _require(isinstance(digest, str) and HEX64.fullmatch(digest) is not None,
                 "typed journal event digest is malformed")
        unsigned = {key: value for key, value in record.items()
                    if key != "event_sha256"}
        _require(digest == _sha(_canonical(unsigned)),
                 "typed journal event digest differs")
        current = tuple(record.get(key) for key in immutable_keys)
        _require(all(current) and isinstance(current[0], str) and
                 HEX32.fullmatch(current[0]) is not None,
                 "typed journal immutable binding is incomplete")
        if immutables is None:
            immutables = current
        else:
            _require(current == immutables,
                     "typed journal immutable binding changed")
        _require(record.get("manifest_content_sha256") == intent["intent_sha256"] and
                 record.get("manifest_file_sha256") == _sha(intent_path.read_bytes()) and
                 record.get("manifest_path") == str(intent_path.resolve()) and
                 record.get("bdf") == intent["bdf"] and
                 record.get("backend_file_sha256") ==
                 intent["live_binding"]["tool_sha256"],
                 "typed journal signed-intent binding differs")
        strategy = (otp.STRATEGY_PUBLIC_DIRECT if intent["source_variant"] ==
                    "console" else otp.STRATEGY_EVIDENCE_GUARDED)
        _require(record.get("write_strategy") == strategy and
                 record.get("profile_id") ==
                 f"{intent['source_variant']}-typed-otp-experimental",
                 "typed journal source strategy/profile differs")
        _require(isinstance(record.get("boot_id"), str) and
                 BOOT_ID.fullmatch(record["boot_id"]) is not None,
                 "typed journal pre-boot ID is malformed")
        event_utc = _utc(record.get("utc"), "typed journal event")
        if records:
            _require(event_utc >= _utc(records[-1]["utc"], "prior journal event"),
                     "typed journal event time moved backwards")
        previous = digest
        records.append(record)
    _require(len(records) >= 3 and records[0].get("state") == "CREATED" and
             records[0].get("event") == "session-created" and
             records[-1].get("event") == "session-terminal" and
             records[-1].get("state") == "PENDING_COLD_VERIFY",
             "typed journal is not a complete pending-cold session")
    _require(all(record.get("event") != "session-terminal" for record in
                 records[:-1]), "typed journal has an early terminal event")
    _require(records[0].get("details", {}).get("otp_backend_sha256") ==
             intent["live_binding"]["otp_backend_sha256"],
             "typed journal OTP backend digest differs from signed intent")
    return records


def _historical_approval(intent: dict[str, Any],
                         records: list[dict[str, Any]]) -> None:
    runtime = [record for record in records if record.get("event") ==
               "runtime-authorized"]
    _require(len(runtime) == 1, "typed journal lacks one runtime authorization")
    details = runtime[0].get("details", {})
    _require(isinstance(details, dict), "typed runtime authorization is malformed")
    approvals_path = _regular_absolute(
        Path(details.get("approvals_path", "")), "historical approvals")
    trust_path = _regular_absolute(
        Path(details.get("trust_store_path", "")), "historical trust policy")
    intent_runtime_path = _regular_absolute(
        Path(details.get("intent_path", "")), "authorized intent")
    _require(str(intent_runtime_path) == records[0]["manifest_path"] and
             details.get("intent_file_sha256") == records[0][
                 "manifest_file_sha256"] and
             details.get("approvals_file_sha256") ==
             _sha(approvals_path.read_bytes()) and
             details.get("trust_store_file_sha256") ==
             _sha(trust_path.read_bytes()) == intent["live_binding"].get(
                 "trust_store_sha256"),
             "typed historical approval/trust bytes differ")
    approvals = strict_json_loads(approvals_path.read_bytes())
    trust = strict_json_loads(trust_path.read_bytes())
    _require(isinstance(approvals, dict) and isinstance(trust, dict),
             "typed historical approval/trust format differs")
    certified = verify_two_person_approval(
        intent, approvals, trust, allow_historical_expiry=True)
    _require(details.get("signed_approval") == certified and
             records[0].get("details", {}).get("signed_approval") == certified,
             "typed journal signed approval summary differs")
    created = _utc(records[0]["utc"], "typed session creation")
    expiry = _expiry(intent["live_binding"]["expires_utc"])
    _require(created < expiry <= created + datetime.timedelta(days=30) and
             all(_utc(record["utc"], "typed pulse") < expiry for record in
                 records if record.get("event") == "attempt-committed"),
             "typed historical approval was expired during a pulse")


def verify_typed_journal(intent_path: Path, journal_path: Path,
                         held_capture_path: Path) -> dict[str, Any]:
    """Verify one exact completed typed transaction without touching hardware."""
    intent = _load_intent(intent_path)
    records = _journal_records(journal_path, intent_path, intent)
    _historical_approval(intent, records)
    _regular_absolute(held_capture_path, "typed held-state native capture")
    held_binding = {
        "bdf": intent["bdf"], "identity": intent["live_binding"]["identity"],
        "baseline": intent["baseline_main_rows"],
        "rir": intent["live_binding"]["rir"],
        "iff_boundary": intent["iff_start"],
    }
    held = otp.validate_held_state_capture(held_capture_path, held_binding)
    _require(records[0].get("details", {}).get("held_state_capture_sha256") ==
             held["file_sha256"],
             "typed journal held-state native capture digest differs")
    runtime_baseline = held["runtime_baseline"]
    pulses, runtime_expected = _expected_pulses(intent, runtime_baseline)
    _cold_pulses, cold_expected = _expected_pulses(intent)
    events = [record["event"] for record in records]
    cimp_prefix = [
        "session-created", "identity-bound", "runtime-authorized",
        "typed-live-preflight", "typed-operator-confirmed",
        "goldilocks-passive", "live-image-bound", "setup-intent",
        "en-latched", "sense-command-boundary", "sense-verified",
        "armed", "armed-image-bound",
    ]
    console_prefix = [
        "session-created", "identity-bound", "runtime-authorized",
        "typed-live-preflight", "typed-operator-confirmed",
        "goldilocks-passive", "live-image-bound", "setup-intent",
        "sense-command-boundary", "sense-verified", "armed",
        "armed-image-bound",
    ]
    prefix = console_prefix if intent["source_variant"] == "console" else cimp_prefix
    _require(events[:len(prefix)] == prefix,
             "typed setup authorization/sense/arm order differs")
    first_pulse = len(prefix)
    _require(first_pulse < len(events) and events[first_pulse] ==
             "attempt-committed" and events.count("typed-final-image-verified") == 1,
             "typed journal has no exact physical pulse/final verification")
    baseline_digest = otp._packed_sha256(runtime_baseline)
    for preflight in ("typed-live-preflight", "live-image-bound",
                      "armed-image-bound"):
        _require(records[events.index(preflight)].get("details", {}).get(
            "complete_main_u32le_sha256") == baseline_digest,
            "typed preflight/armed complete image digest differs")
    final_pos = events.index("typed-final-image-verified")
    _require(final_pos > first_pulse and final_pos == len(events) - 2,
             "typed final verification is not immediately before terminal")
    _require(records[final_pos].get("details", {}).get(
        "complete_main_u32le_sha256") == otp._packed_sha256(runtime_expected),
        "typed final image digest differs")
    _require(records[-1].get("details", {}).get("cold_verify_required") is True and
             records[-1].get("details", {}).get("execution_qualified") is False,
             "typed terminal overclaims or omits cold gate")
    _require(records[-1].get("details", {}).get("rows_verified") ==
             [operation["row"] for operation in intent["operations"]],
             "typed terminal operation rows differ")

    commits = [(index, record) for index, record in enumerate(records)
               if record.get("event") == "attempt-committed"]
    _require(len(commits) == len(pulses),
             "typed journal physical pulse count differs from signed plan")
    used_tokens: set[str] = set()
    expected_end = first_pulse
    for pulse, (start, commit) in zip(pulses, commits):
        _require(start == expected_end and start < final_pos,
                 "typed physical pulse lifecycle has an interleaved event")
        token = commit.get("details", {}).get("attempt_token")
        _require(isinstance(token, str) and HEX32.fullmatch(token) is not None and
                 token not in used_tokens, "typed pulse token is missing/reused")
        used_tokens.add(token)
        end = next((index for index in range(start + 1, final_pos)
                    if events[index] == "attempt-committed"), final_pos)
        segment = records[start:end]
        names = [entry["event"] for entry in segment]
        if intent["source_variant"] == "cimp":
            wanted = ["attempt-committed", "program-command-boundary",
                      "program-command-issued", "program-command-idle",
                      "prefix-image-verified"]
        else:
            wanted = ["attempt-committed", "gpio-high-boundary",
                      "program-command-boundary", "program-command-issued",
                      "program-command-idle", "gpio-low",
                      "row-verified"]
        _require(names == wanted,
                 "typed pulse event order differs from its source variant")
        details = commit.get("details", {})
        _require(details.get("plane") == pulse["plane"] and
                 details.get("row") == pulse["row"] and
                 details.get("expected_old") == f"0x{pulse['old']:08x}" and
                 details.get("target") == f"0x{pulse['target']:08x}" and
                 details.get("delta") == f"0x{pulse['delta']:08x}" and
                 details.get("before_image_sha256") ==
                 pulse["before_image_sha256"],
                 "typed pulse differs from signed image replay")
        if intent["source_variant"] == "console":
            _require(details.get("step") == pulse["stage"],
                     "console FF A/B or single step differs")
        for entry in segment[1:]:
            item = entry.get("details", {})
            _require(item.get("attempt_token") == token and
                     item.get("row") == pulse["row"],
                     "typed pulse identity changed inside lifecycle")
        final_detail = segment[-1].get("details", {})
        if intent["source_variant"] == "cimp":
            prefix = list(runtime_baseline)
            for prior in pulses[:len(used_tokens)]:
                prefix[prior["row"]] = prior["target"]
            _require(final_detail.get("complete_main_u32le_sha256") ==
                     otp._packed_sha256(prefix),
                     "typed complete prefix readback digest differs")
        else:
            _require(final_detail.get("target") ==
                     f"0x{pulse['target']:08x}" and
                     final_detail.get("word") ==
                     f"0x{pulse['target']:08x}" and
                     final_detail.get("step") == pulse["stage"],
                     "typed row readback differs")
        expected_end = end
    _require(expected_end == final_pos,
             "typed journal has unrecognized event between pulse and final")
    return {
        "status": "PENDING_COLD_VERIFY", "bdf": intent["bdf"],
        "source_variant": intent["source_variant"],
        "intent_sha256": intent["intent_sha256"],
        "journal_file_sha256": _sha(journal_path.read_bytes()),
        "journal_last_event_sha256": records[-1]["event_sha256"],
        "pre_boot_id": records[0]["boot_id"],
        "verified_rows": [operation["row"] for operation in intent["operations"]],
        "physical_pulses": len(pulses), "expected_main": cold_expected,
        "journal_terminal_utc": records[-1]["utc"],
        "held_capture_path": str(held_capture_path.resolve()),
        "held_capture_file_sha256": held["file_sha256"],
        "intent": intent,
    }


def verify_cold(intent_path: Path, journal_path: Path,
                held_capture_path: Path, capture_path: Path,
                attestation_path: Path,
                *, post_boot_id_path: str = otp.CANONICAL_BOOT_ID_PATH) -> dict[str, Any]:
    """Verify exact cold persistence; this does not validate any feature."""
    summary = verify_typed_journal(intent_path, journal_path,
                                   held_capture_path)
    intent = summary["intent"]
    validated = {
        "bdf": intent["bdf"], "baseline": intent["baseline_main_rows"],
        "rir": intent["live_binding"]["rir"],
        "iff_boundary": (484 if any(op["plane"] == "iff" for op in
                                 intent["operations"]) else intent["iff_start"]),
        "content_sha256": intent["intent_sha256"],
    }
    native = otp._validate_native_cold_capture(
        capture_path, validated, summary["expected_main"],
        expected_identity=intent["live_binding"]["post_cold_identity"])
    attestation, raw_attestation = otp._validate_power_attestation(
        attestation_path, validated,
        {"last_event_sha256": summary["journal_last_event_sha256"]},
        native["identity"])
    _require(_utc(summary["journal_terminal_utc"], "journal terminal") <=
             _utc(attestation.get("powered_off_utc"), "power off") <
             _utc(attestation.get("powered_on_utc"), "power on"),
             "typed power-cycle chronology differs from terminal journal")
    _require_post_power_capture(native, attestation)
    post_boot_id = otp._read_boot_id(post_boot_id_path)
    _require(post_boot_id != summary["pre_boot_id"] or
             attestation["host_remained_powered"] is True,
             "host boot ID did not change and measured slot-only power loss is absent")
    receipt = {
        "schema": SCHEMA,
        "generated_utc": datetime.datetime.now(
            datetime.timezone.utc).replace(microsecond=0).isoformat(),  # noqa: UP017  # Python 3.9
        "status": "COLD_PERSISTENCE_VERIFIED",
        "bdf": intent["bdf"], "source_variant": intent["source_variant"],
        "intent_path": str(intent_path.resolve()),
        "intent_file_sha256": _sha(intent_path.read_bytes()),
        "intent_sha256": intent["intent_sha256"],
        "journal_path": str(journal_path.resolve()),
        "journal_file_sha256": summary["journal_file_sha256"],
        "journal_last_event_sha256": summary["journal_last_event_sha256"],
        "verified_rows": summary["verified_rows"],
        "physical_pulses": summary["physical_pulses"],
        "held_capture_path": summary["held_capture_path"],
        "held_capture_file_sha256": summary["held_capture_file_sha256"],
        "post_cold_capture_path": native["path"],
        "post_cold_capture_file_sha256": native["file_sha256"],
        "main_u32le_sha256": otp._packed_sha256(native["main"]),
        "rir_u32le_sha256": otp._packed_sha256(native["rir"]),
        "power_attestation_path": str(attestation_path.resolve()),
        "power_attestation_file_sha256": _sha(raw_attestation),
        "pre_boot_id": summary["pre_boot_id"], "post_boot_id": post_boot_id,
        "post_cold_identity": native["identity"],
        "native_capture_certified": True,
        "feature_validation_complete": False,
        "execution_qualified": False,
        "evidence_boundary": "physical row persistence only; no feature validation",
    }
    receipt["content_sha256_excluding_self"] = _sha(_canonical(receipt))
    return receipt


def validate_cold_receipt(path: Path) -> dict[str, Any]:
    """Recompute every bound evidence input before releasing a later epoch."""
    _regular_absolute(path, "typed cold receipt")
    receipt = strict_json_loads(path.read_bytes())
    _require(isinstance(receipt, dict) and receipt.get("schema") == SCHEMA and
             receipt.get("status") == "COLD_PERSISTENCE_VERIFIED" and
             receipt.get("feature_validation_complete") is False and
             receipt.get("execution_qualified") is False,
             "typed cold receipt schema/status overclaims")
    expected_keys = {
        "schema", "generated_utc", "status", "bdf", "source_variant",
        "intent_path", "intent_file_sha256", "intent_sha256",
        "journal_path", "journal_file_sha256",
        "journal_last_event_sha256", "verified_rows", "physical_pulses",
        "held_capture_path", "held_capture_file_sha256",
        "post_cold_capture_path", "post_cold_capture_file_sha256",
        "main_u32le_sha256", "rir_u32le_sha256",
        "power_attestation_path", "power_attestation_file_sha256",
        "pre_boot_id", "post_boot_id", "post_cold_identity",
        "native_capture_certified", "feature_validation_complete",
        "execution_qualified", "evidence_boundary",
        "content_sha256_excluding_self",
    }
    _require(set(receipt) == expected_keys and
             receipt["native_capture_certified"] is True and
             receipt["evidence_boundary"] ==
             "physical row persistence only; no feature validation",
             "typed cold receipt fields/certification differ")
    digest = receipt.get("content_sha256_excluding_self")
    unsigned = {key: value for key, value in receipt.items()
                if key != "content_sha256_excluding_self"}
    _require(isinstance(digest, str) and digest == _sha(_canonical(unsigned)),
             "typed cold receipt digest differs")
    intent_path = _regular_absolute(Path(receipt["intent_path"]), "receipt intent")
    journal_path = _regular_absolute(Path(receipt["journal_path"]), "receipt journal")
    _require(receipt["intent_file_sha256"] == _sha(intent_path.read_bytes()) and
             receipt["journal_file_sha256"] == _sha(journal_path.read_bytes()),
             "typed cold receipt input bytes changed")
    held_path = _regular_absolute(Path(receipt["held_capture_path"]),
                                  "receipt held-state capture")
    _require(_sha(held_path.read_bytes()) == receipt["held_capture_file_sha256"],
             "typed cold receipt held-state bytes changed")
    summary = verify_typed_journal(intent_path, journal_path, held_path)
    _require(summary["journal_last_event_sha256"] ==
             receipt["journal_last_event_sha256"] and
             summary["intent_sha256"] == receipt["intent_sha256"] and
             summary["bdf"] == receipt["bdf"] and
             summary["source_variant"] == receipt["source_variant"] and
             summary["pre_boot_id"] == receipt["pre_boot_id"] and
             summary["held_capture_file_sha256"] ==
             receipt["held_capture_file_sha256"] and
             summary["verified_rows"] == receipt["verified_rows"] and
             summary["physical_pulses"] == receipt["physical_pulses"],
             "typed cold receipt journal binding differs")
    capture = _regular_absolute(Path(receipt["post_cold_capture_path"]),
                                "receipt native capture")
    attestation = _regular_absolute(Path(receipt["power_attestation_path"]),
                                    "receipt power attestation")
    _require(_sha(capture.read_bytes()) == receipt["post_cold_capture_file_sha256"] and
             _sha(attestation.read_bytes()) == receipt["power_attestation_file_sha256"],
             "typed cold receipt physical evidence bytes changed")
    intent = summary["intent"]
    validated = {
        "bdf": intent["bdf"], "baseline": intent["baseline_main_rows"],
        "rir": intent["live_binding"]["rir"],
        "iff_boundary": (484 if any(op["plane"] == "iff" for op in
                                 intent["operations"]) else intent["iff_start"]),
        "content_sha256": intent["intent_sha256"],
    }
    native = otp._validate_native_cold_capture(
        capture, validated, summary["expected_main"],
        expected_identity=intent["live_binding"]["post_cold_identity"])
    power, raw_power = otp._validate_power_attestation(
        attestation, validated,
        {"last_event_sha256": summary["journal_last_event_sha256"]},
        native["identity"])
    _require(_utc(summary["journal_terminal_utc"], "journal terminal") <=
             _utc(power.get("powered_off_utc"), "power off") <
             _utc(power.get("powered_on_utc"), "power on"),
             "typed receipt power-cycle chronology differs")
    _require_post_power_capture(native, power)
    _require(native["file_sha256"] == receipt["post_cold_capture_file_sha256"] and
             native["identity"] == receipt["post_cold_identity"] and
             otp._packed_sha256(native["main"]) == receipt["main_u32le_sha256"] and
             otp._packed_sha256(native["rir"]) == receipt["rir_u32le_sha256"] and
             _sha(raw_power) == receipt["power_attestation_file_sha256"],
             "typed cold receipt native image or power evidence differs")
    _require(isinstance(receipt["post_boot_id"], str) and
             BOOT_ID.fullmatch(receipt["post_boot_id"]) is not None and
             (receipt["post_boot_id"] != summary["pre_boot_id"] or
              power["host_remained_powered"] is True),
             "typed cold receipt boot identity/power cycle differs")
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify-cold", "verify-receipt"))
    parser.add_argument("--intent", type=Path)
    parser.add_argument("--journal", type=Path)
    parser.add_argument("--held-state-capture", type=Path)
    parser.add_argument("--post-cold-capture", type=Path)
    parser.add_argument("--power-attestation", type=Path)
    parser.add_argument("--post-boot-id", default=otp.CANONICAL_BOOT_ID_PATH)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "verify-receipt":
            _require(args.receipt is not None, "--receipt is required")
            result = validate_cold_receipt(args.receipt)
            print(json.dumps({"status": result["status"],
                              "verified_rows": result["verified_rows"]},
                             sort_keys=True))
            return 0
        _require(all((args.intent, args.journal, args.held_state_capture,
                      args.post_cold_capture,
                      args.power_attestation, args.receipt)),
                 "verify-cold needs intent, journal, held capture, post-cold capture, "
                 "attestation and receipt")
        result = verify_cold(
            args.intent, args.journal, args.held_state_capture,
            args.post_cold_capture,
            args.power_attestation, post_boot_id_path=args.post_boot_id)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(args.receipt, flags, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        parent_fd = os.open(args.receipt.parent, os.O_RDONLY |
                            getattr(os, "O_DIRECTORY", 0) |
                            getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
        print(json.dumps({"status": result["status"],
                          "verified_rows": result["verified_rows"],
                          "receipt": str(args.receipt.resolve())}, sort_keys=True))
        return 0
    except (OSError, otp.VfiAppendError, TypedColdError, ValueError,
            KeyError, TypeError) as exc:
        print(f"typed cold verification refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
