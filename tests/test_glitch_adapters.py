# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adversarial tests for the hardware-inert glitch adapter layer."""

import ast
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import xray_glitch_adapters as ADAPTERS  # noqa: E402
import xray_glitch_bench as BENCH  # noqa: E402

DIGESTS = [str(index) * 64 for index in range(6)]


def strategy(kind):
    if kind == "fixed":
        return {
            "type": kind,
            "parameters": {
                "delay_ns": 1200,
                "width_ns": 80,
                "voltage_mv": 650,
                "reset_offset_ns": -10,
            },
        }
    if kind == "adaptive-3d":
        return {
            "type": kind,
            "parameters": {
                "delay_ns": {"minimum": 1000, "maximum": 1010, "step": 10},
                "width_ns": {"minimum": 60, "maximum": 80, "step": 20},
                "voltage_mv": {"minimum": 640, "maximum": 640, "step": 1},
                "traversal": "center-out",
            },
        }
    return {
        "type": "reset-overlap",
        "parameters": {
            "delay_ns": {"minimum": 1000, "maximum": 1000, "step": 1},
            "width_ns": {"minimum": 60, "maximum": 60, "step": 1},
            "voltage_mv": {"minimum": 650, "maximum": 650, "step": 1},
            "reset_overlap_ns": {"minimum": -20, "maximum": 20, "step": 20},
            "reset_assert_ns": 100,
            "reset_release_ns": 500,
        },
    }


def campaign_document(adapter="pico2", kind="fixed", ordinary_limit=10):
    return {
        "schema": BENCH.CAMPAIGN_SCHEMA,
        "campaign_id": "adapter-fixture-001",
        "created_utc": "2026-12-02T12:00:00+00:00",
        "target": {
            "bdf": "0000:01:00.0",
            "vendor": 0x10DE,
            "device": 0x20C2,
            "subsystem_vendor": 0x10DE,
            "subsystem_device": 0x145F,
            "revision": 0xA1,
            "board_id": "cmp170hx-fixture",
            "board_revision": "rev-a",
            "vrm_model": "fixture-vrm",
            "baseline_capture_sha256": DIGESTS[0],
            "baseline_main_idv2": DIGESTS[1],
        },
        "adapter": {
            "type": adapter,
            "serial": "adapter-001",
            "hardware_revision": "rev-1",
            "firmware_sha256": DIGESTS[2],
            "host_tool_sha256": DIGESTS[3],
            "transport_profile_sha256": DIGESTS[4],
        },
        "bindings": {
            "board_profile_sha256": DIGESTS[0],
            "vrm_profile_sha256": DIGESTS[1],
            "waveform_profile_sha256": DIGESTS[2],
            "classifier_profile_sha256": DIGESTS[3],
            "reset_profile_sha256": DIGESTS[4],
        },
        "strategy": strategy(kind),
        "limits": {
            "maximum_attempts": 20,
            "maximum_consecutive_ordinary": ordinary_limit,
            "stop_outcomes": list(BENCH.STOP_OUTCOMES),
        },
        "telemetry": {
            "schema": BENCH.TELEMETRY_SCHEMA,
            "required_fields": [
                "observed_utc",
                "attempt",
                "parameters",
                "adapter_status",
                "observation",
                "outcome",
            ],
            "hash_chain": "sha256-v1",
        },
        "execution": {"mode": "simulate", "hardware_transport": "absent"},
    }


def profile_document(campaign, family=None, adc=True, reset=True):
    defaults = {
        "pico2": "xray-pico2-canonical-v1",
        "pico": "xray-pico-canonical-v1",
        "esp32": "xray-esp32-canonical-v1",
        "pmbus": "xray-pmbus-canonical-v1",
    }
    family = family or defaults[campaign.adapter_type]
    version, request_limit, response_limit = "1", 4096, 32768
    if family == "rp2040-wire3-observation-v1":
        version = "3"
    elif family == "portz3r0-line-observation-v1":
        version = "lab-psr1"
    elif family == "portz3r0-timing1-observation-v1":
        version = "lab-psr1-timing1"
    elif family == "esp32-ga100vfi-line-observation-v0.5.11":
        version, request_limit = "0.5.11", 255
    return {
        "schema": ADAPTERS.PROFILE_SCHEMA,
        "campaign_sha256": campaign.sha256,
        "adapter": dict(campaign.document["adapter"]),
        "bindings": dict(campaign.document["bindings"]),
        "protocol": {
            "family": family,
            "version": version,
            "request_limit_bytes": request_limit,
            "response_limit_bytes": response_limit,
        },
        "telemetry": {
            "adc_expected": adc,
            "reset_telemetry_required": reset,
            "trace_hash_required": adc,
            "maximum_trace_samples": 64 if adc else 0,
        },
        "nonce_seed_sha256": DIGESTS[5],
        "execution": {"mode": "compile-replay", "hardware_transport": "absent"},
    }


def parsed_pair(adapter="pico2", kind="fixed", family=None, ordinary_limit=10):
    campaign = BENCH.parse_campaign(campaign_document(adapter, kind, ordinary_limit))
    profile = ADAPTERS.parse_profile(profile_document(campaign, family), campaign)
    return campaign, profile


def reseal_response(response):
    body = dict(response)
    body.pop("response_sha256", None)
    response["response_sha256"] = ADAPTERS._hash_domain(ADAPTERS.RESPONSE_DOMAIN, body)


def reseal_transcript(transcript):
    body = dict(transcript)
    body.pop("transcript_sha256", None)
    transcript["transcript_sha256"] = ADAPTERS._hash_domain(
        ADAPTERS.TRANSCRIPT_DOMAIN, body
    )


class ProfileAndFrameTests(unittest.TestCase):
    def test_all_four_adapter_types_compile_inert_frames(self):
        for adapter in BENCH.ADAPTER_TYPES:
            with self.subTest(adapter=adapter):
                campaign, profile = parsed_pair(adapter=adapter)
                result = ADAPTERS.compile_frames(campaign, profile)
                self.assertGreater(result["frame_count"], 0)
                self.assertFalse(result["hardware_transport_present"])
                self.assertFalse(result["eligible_to_burn"])
                frame = result["frames"][0]
                self.assertEqual(frame["sequence"], 1)
                self.assertEqual(
                    frame["transport"],
                    {
                        "present": False,
                        "sent": False,
                        "device_path": None,
                    },
                )

    def test_fixed_adaptive_and_overlap_frames_bind_exact_parameters(self):
        for kind in BENCH.STRATEGIES:
            with self.subTest(kind=kind):
                campaign, profile = parsed_pair(kind=kind)
                result = ADAPTERS.compile_frames(campaign, profile)
                self.assertEqual(
                    [frame["parameters"] for frame in result["frames"]],
                    BENCH.compile_points(campaign),
                )
                self.assertEqual(
                    len({frame["nonce_sha256"] for frame in result["frames"]}),
                    result["frame_count"],
                )

    def test_profile_binding_and_protocol_constraints_fail_closed(self):
        campaign = BENCH.parse_campaign(campaign_document())
        value = profile_document(campaign)
        value["bindings"]["vrm_profile_sha256"] = DIGESTS[5]
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "bindings differ"):
            ADAPTERS.parse_profile(value, campaign)
        value = profile_document(campaign, "rp2040-wire3-observation-v1")
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "allowlisted"):
            ADAPTERS.parse_profile(value, campaign)
        pico = BENCH.parse_campaign(campaign_document(adapter="pico"))
        value = profile_document(pico, "rp2040-wire3-observation-v1")
        value["protocol"]["version"] = "2"
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "Protocol 3"):
            ADAPTERS.parse_profile(value, pico)

    def test_direct_mapping_float_is_rejected_before_hashing(self):
        campaign = BENCH.parse_campaign(campaign_document())
        value = profile_document(campaign)
        value["protocol"]["version"] = 1.0
        with self.assertRaises(ADAPTERS.GlitchAdapterError):
            ADAPTERS.parse_profile(value, campaign)


class TranscriptTests(unittest.TestCase):
    def test_loopback_is_deterministic_goldilocks_but_never_burn_eligible(self):
        campaign, profile = parsed_pair()
        first = ADAPTERS.loopback_transcript(campaign, profile, ["goldilocks"])
        second = ADAPTERS.loopback_transcript(campaign, profile, ["goldilocks"])
        self.assertEqual(first, second)
        self.assertTrue(first["verification"]["successful_glitch"])
        self.assertFalse(first["verification"]["eligible_to_burn"])
        self.assertFalse(first["verification"]["execution_authorized"])
        self.assertEqual(first["verification"]["pulses_issued"], 0)

    def test_bad_console_receipt_cannot_replay_as_goldilocks(self):
        campaign, profile = parsed_pair(family="portz3r0-timing1-observation-v1")
        transcript = ADAPTERS.loopback_transcript(campaign, profile, ["goldilocks"])[
            "transcript"
        ]
        bad = PublicObservationParserTests.PORTZ_TIMING1_SAMPLE.replace(
            "e1=0xc2fa", "e1=0xc2ea"
        )
        response = transcript["responses"][0]
        response["native_observation"] = ADAPTERS.parse_portz3r0_observation(bad)
        reseal_response(response)
        reseal_transcript(transcript)
        reviewed = ADAPTERS.verify_transcript(transcript, campaign, profile)
        self.assertEqual(reviewed["stop_reason"], "controller-uncertain")
        self.assertFalse(reviewed["successful_glitch"])
        self.assertFalse(reviewed["eligible_to_burn"])

    def test_console_echo_voltage_cannot_be_repaired_by_rehashing(self):
        campaign, profile = parsed_pair(family="portz3r0-timing1-observation-v1")
        transcript = ADAPTERS.loopback_transcript(campaign, profile, ["goldilocks"])[
            "transcript"
        ]
        response = transcript["responses"][0]
        response["native_observation"] = ADAPTERS.parse_portz3r0_observation(
            PublicObservationParserTests.PORTZ_TIMING1_SAMPLE
        )
        reseal_response(response)
        reseal_transcript(transcript)
        reviewed = ADAPTERS.verify_transcript(transcript, campaign, profile)
        self.assertEqual(reviewed["stop_reason"], "controller-uncertain")
        self.assertFalse(reviewed["successful_glitch"])

        aligned = campaign_document()
        aligned["strategy"]["parameters"]["voltage_mv"] = 354
        matching_campaign = BENCH.parse_campaign(aligned)
        matching_profile = ADAPTERS.parse_profile(
            profile_document(matching_campaign, "portz3r0-timing1-observation-v1"),
            matching_campaign,
        )
        transcript = ADAPTERS.loopback_transcript(
            matching_campaign, matching_profile, ["goldilocks"]
        )["transcript"]
        response = transcript["responses"][0]
        response["native_observation"] = ADAPTERS.parse_portz3r0_observation(
            PublicObservationParserTests.PORTZ_TIMING1_SAMPLE
        )
        reseal_response(response)
        reseal_transcript(transcript)
        reviewed = ADAPTERS.verify_transcript(
            transcript, matching_campaign, matching_profile
        )
        self.assertEqual(reviewed["stop_reason"], "goldilocks")
        self.assertFalse(reviewed["eligible_to_burn"])

    def test_rehashed_console_timing_tamper_is_rejected(self):
        campaign, profile = parsed_pair(family="portz3r0-timing1-observation-v1")
        transcript = ADAPTERS.loopback_transcript(campaign, profile, ["ordinary"])[
            "transcript"
        ]
        response = transcript["responses"][0]
        response["native_observation"] = ADAPTERS.parse_portz3r0_observation(
            PublicObservationParserTests.PORTZ_TIMING1_SAMPLE
        )
        response["native_observation"]["parsed"]["timing"][5]["start_us"] = -1
        reseal_response(response)
        reseal_transcript(transcript)
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "timing step order"):
            ADAPTERS.verify_transcript(transcript, campaign, profile)

    def test_adapter_safety_states_stop_immediately(self):
        for field, reason in (
            ("profile_match", "profile-mismatch"),
            ("firmware_match", "firmware-mismatch"),
            ("sequence_certain", "sequence-uncertain"),
            ("telemetry_complete", "telemetry-incomplete"),
        ):
            with self.subTest(field=field):
                campaign, profile = parsed_pair()
                item = ADAPTERS.loopback_transcript(campaign, profile, ["ordinary"])
                transcript = item["transcript"]
                transcript["responses"][0]["safety"][field] = False
                reseal_response(transcript["responses"][0])
                reseal_transcript(transcript)
                result = ADAPTERS.verify_transcript(transcript, campaign, profile)
                self.assertTrue(result["stopped"])
                self.assertEqual(result["stop_reason"], reason)
                self.assertFalse(result["eligible_to_burn"])

    def test_disconnect_and_link_loss_are_distinct_fail_stops(self):
        for disconnected, reason in ((True, "disconnect"), (False, "link-loss")):
            with self.subTest(disconnected=disconnected):
                campaign, profile = parsed_pair()
                transcript = ADAPTERS.loopback_transcript(
                    campaign, profile, ["ordinary"]
                )["transcript"]
                response = transcript["responses"][0]
                response["adapter_status"]["connected"] = not disconnected
                response["observation"]["link_present"] = False
                response["outcome"] = "link-loss"
                reseal_response(response)
                reseal_transcript(transcript)
                result = ADAPTERS.verify_transcript(transcript, campaign, profile)
                self.assertEqual(result["stop_reason"], reason)

    def test_timeout_partial_goldilocks_and_controller_uncertain_stop(self):
        for outcome in ("timeout", "partial", "goldilocks", "controller-uncertain"):
            with self.subTest(outcome=outcome):
                campaign, profile = parsed_pair()
                result = ADAPTERS.loopback_transcript(campaign, profile, [outcome])[
                    "verification"
                ]
                self.assertTrue(result["stopped"])
                self.assertEqual(result["stop_reason"], outcome)

    def test_replay_rejects_non_increasing_observation_times(self):
        campaign, profile = parsed_pair(kind="adaptive-3d")
        original = ADAPTERS.loopback_transcript(
            campaign, profile, ["ordinary", "goldilocks"]
        )["transcript"]
        self.assertTrue(
            ADAPTERS.verify_transcript(original, campaign, profile)["successful_glitch"]
        )
        for observed_utc in (
            original["responses"][0]["observed_utc"],
            campaign.document["created_utc"],
        ):
            with self.subTest(observed_utc=observed_utc):
                transcript = copy.deepcopy(original)
                transcript["responses"][1]["observed_utc"] = observed_utc
                reseal_response(transcript["responses"][1])
                reseal_transcript(transcript)
                with self.assertRaisesRegex(
                    ADAPTERS.GlitchAdapterError,
                    "timestamps must strictly increase",
                ):
                    ADAPTERS.verify_transcript(transcript, campaign, profile)

    def test_ordinary_limit_is_enforced_by_loopback_and_replay(self):
        campaign, profile = parsed_pair(kind="adaptive-3d", ordinary_limit=1)
        result = ADAPTERS.loopback_transcript(campaign, profile, ["ordinary"])[
            "verification"
        ]
        self.assertEqual(result["stop_reason"], "ordinary-limit")
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "mandatory"):
            ADAPTERS.loopback_transcript(campaign, profile, ["ordinary", "ordinary"])

    def test_tamper_reorder_bool_alias_and_malformed_response_are_rejected(self):
        campaign, profile = parsed_pair()
        original = ADAPTERS.loopback_transcript(campaign, profile, ["ordinary"])[
            "transcript"
        ]
        tampered = copy.deepcopy(original)
        tampered["responses"][0]["observation"]["device_id"] ^= 1
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "digest"):
            ADAPTERS.verify_transcript(tampered, campaign, profile)
        bool_alias = copy.deepcopy(original)
        bool_alias["frames"][0]["attempt"] = True
        body = dict(bool_alias["frames"][0])
        body.pop("frame_sha256")
        bool_alias["frames"][0]["frame_sha256"] = ADAPTERS._hash_domain(
            ADAPTERS.FRAME_DOMAIN, body
        )
        reseal_transcript(bool_alias)
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "integer"):
            ADAPTERS.verify_transcript(bool_alias, campaign, profile)
        malformed = copy.deepcopy(original)
        del malformed["responses"][0]["electrical"]["sample_count"]
        reseal_response(malformed["responses"][0])
        reseal_transcript(malformed)
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "key set"):
            ADAPTERS.verify_transcript(malformed, campaign, profile)

    def test_reset_timing_and_native_protocol_formats_are_exact(self):
        campaign, profile = parsed_pair()
        transcript = ADAPTERS.loopback_transcript(campaign, profile, ["ordinary"])[
            "transcript"
        ]
        transcript["responses"][0]["electrical"]["reset_timing_ns"] += 1
        reseal_response(transcript["responses"][0])
        reseal_transcript(transcript)
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "reset telemetry"):
            ADAPTERS.verify_transcript(transcript, campaign, profile)
        transcript = ADAPTERS.loopback_transcript(campaign, profile, ["ordinary"])[
            "transcript"
        ]
        transcript["responses"][0]["native_observation"]["format"] = (
            "rp2040-wire3-json-v3"
        )
        reseal_response(transcript["responses"][0])
        reseal_transcript(transcript)
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "incompatible"):
            ADAPTERS.verify_transcript(transcript, campaign, profile)


class PublicObservationParserTests(unittest.TestCase):
    PORTZ_TIMING1_SAMPLE = (
        "glitch vd=354 td=-100 vr=750 tr=-20 tv=0 fast=1 hold=0 "
        "pw=198 gap=150 delay=75 revert=0\n"
        "timing i=0 scheduled=-1300 act=8 arg=32 start=-1300 end=-1264 ok=1\n"
        "timing i=1 scheduled=-1200 act=7 arg=0 start=-1200 end=-1164 ok=1\n"
        "timing i=2 scheduled=-1000 act=3 arg=0 start=-1000 end=-999 ok=1\n"
        "timing i=3 scheduled=-1000 act=1 arg=96 start=-999 end=-952 ok=1\n"
        "timing i=4 scheduled=-175 act=1 arg=57 start=-175 end=-128 ok=1\n"
        "timing i=5 scheduled=0 act=4 arg=0 start=0 end=1 ok=1\n"
        "timing i=6 scheduled=23 act=1 arg=120 start=23 end=70 ok=1\n"
        "timing i=7 scheduled=183 act=1 arg=126 start=183 end=230 ok=1\n"
        "timing i=8 scheduled=233 act=8 arg=48 start=233 end=269 ok=1\n"
        "glitch done pwd=1 e1=0xc2fa nvvdd=0.3540 writes_failed=0\n"
    )

    def test_portz3r0_current_echo_and_completion(self):
        raw = (
            "glitch vd=354 td=-60 vr=750 tr=-20 tv=0 fast=1 hold=0 "
            "pw=198 gap=150 delay=117 revert=0\n"
            "glitch done pwd=1 e1=0xc2fa nvvdd=0.3540 writes_failed=0\n"
        )
        result = ADAPTERS.parse_portz3r0_observation(raw)
        self.assertEqual(result["parsed"]["echo"]["vd"], 354)
        self.assertEqual(result["parsed"]["completion"]["nvvdd_mv"], 354)
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "exactly"):
            ADAPTERS.parse_portz3r0_observation("noise\n" + raw)

    def test_portz3r0_timing1_reply_is_versioned_and_software_only(self):
        raw = self.PORTZ_TIMING1_SAMPLE
        result = ADAPTERS.parse_portz3r0_observation(raw)
        direct = ADAPTERS.parse_portz3r0_timing_observation(raw.encode("ascii"))
        self.assertEqual(result, direct)
        self.assertEqual(result["format"], "portz3r0-timing1-line-v1")
        self.assertEqual(result["parsed"]["echo"]["td"], -100)
        self.assertEqual(result["parsed"]["completion"]["nvvdd_mv"], 354)
        self.assertEqual(result["parsed"]["timing_basis"], "software-call-microseconds")
        self.assertEqual(len(result["parsed"]["timing"]), 9)
        self.assertEqual(result["parsed"]["timing"][5]["action"], 4)
        self.assertEqual(result["parsed"]["timing"][5]["scheduled_us"], 0)
        self.assertTrue(result["parsed"]["timing"][5]["ok"])
        crlf = ADAPTERS.parse_portz3r0_observation(raw.replace("\n", "\r\n"))
        self.assertEqual(crlf["parsed"], result["parsed"])
        self.assertNotEqual(crlf["raw_sha256"], result["raw_sha256"])

    def test_console_shot_receipt_is_ack_only_and_bad_reports_fail_closed(self):
        raw = self.PORTZ_TIMING1_SAMPLE
        native = ADAPTERS.parse_portz3r0_observation(raw)
        review = ADAPTERS.review_portz3r0_shot(native)
        self.assertTrue(review["reported_controller_ack"])
        self.assertIsNone(review["stop_reason"])
        self.assertFalse(review["physical_dip_proven"])
        self.assertFalse(review["physical_reset_edge_proven"])
        self.assertFalse(review["eligible_to_burn"])
        for label, bad in {
            "mode mismatch": raw.replace("e1=0xc2fa", "e1=0xc2ea"),
            "password absent": raw.replace("pwd=1", "pwd=0"),
            "failed write": raw.replace("writes_failed=0", "writes_failed=1"),
            "failed timing step": raw.replace("end=70 ok=1", "end=70 ok=0"),
            "near-zero rail average": raw.replace("nvvdd=0.3540", "nvvdd=0.0410"),
        }.items():
            with self.subTest(label=label):
                result = ADAPTERS.review_portz3r0_shot(
                    ADAPTERS.parse_portz3r0_observation(bad)
                )
                self.assertEqual(result["stop_reason"], "controller-uncertain")
                self.assertFalse(result["reported_controller_ack"])
        handback = raw.replace("revert=0", "revert=1").replace("e1=0xc2fa", "e1=0xc2ea")
        self.assertTrue(
            ADAPTERS.review_portz3r0_shot(
                ADAPTERS.parse_portz3r0_observation(handback)
            )["reported_controller_ack"]
        )

    def test_console_sentinel_and_reported_boot_ledger_are_review_only(self):
        sentinel = ADAPTERS.review_portz3r0_fuse_status(0, 0x55, 0xFFFFFEFE)
        self.assertTrue(sentinel["sentinel"])
        self.assertEqual(sentinel["classification"], "partial")
        self.assertFalse(sentinel["eligible_to_burn"])
        self.assertFalse(
            ADAPTERS.review_portz3r0_fuse_status(0, 0x55, 0xFFFFFFFF)["sentinel"]
        )
        under = ADAPTERS.review_portz3r0_boot_ledger(
            {"boot_id": "boot-a", "shots": 449, "lost": 149}
        )
        self.assertFalse(under["reported_limit_reached"])
        self.assertFalse(under["physical_pulse_total_known"])
        self.assertFalse(under["safe_to_continue_inferred"])
        custom = ADAPTERS.review_portz3r0_boot_ledger(
            {"boot_id": "boot-a", "shots": 449, "lost": 149},
            maximum_scored_shots=400,
            maximum_lost_shots=200,
        )
        self.assertTrue(custom["reported_limit_reached"])
        over = ADAPTERS.review_portz3r0_boot_ledger(
            {"boot_id": "boot-a", "shots": 450, "lost": 150}
        )
        self.assertTrue(over["reported_limit_reached"])
        with self.assertRaises(ADAPTERS.GlitchAdapterError):
            ADAPTERS.review_portz3r0_boot_ledger(
                {"boot_id": "boot-a", "shots": True, "lost": 1}
            )

    def test_console_known_winners_are_serial_clues_not_bound_profiles(self):
        def line(time, serial, voltage):
            return (
                json.dumps(
                    {
                        "time": time,
                        "serial": serial,
                        "bdf": "0000:01:00.0",
                        "adaptive": True,
                        "attempts": 5,
                        "profile": {
                            "v_dip_mv": voltage,
                            "v_restore_mv": 780,
                            "t_dip_us": -58,
                            "delay": 0,
                            "pw": 82,
                            "gap": 150,
                            "pulses": 1,
                        },
                    }
                )
                + "\n"
            )

        history = (
            line("2026-12-20T10:00:00+00:00", "other", 344)
            + line("2026-12-21T10:00:00+00:00", "card-a", 325)
            + line("2026-12-22T10:00:00+00:00", "card-a", 344)
        )
        reviewed = ADAPTERS.review_portz3r0_goldilocks_history(history, "card-a")
        self.assertEqual(reviewed["matching_records"], 2)
        self.assertEqual(reviewed["newest_serial_match"]["profile"]["v_dip_mv"], 344)
        self.assertFalse(reviewed["board_vrm_firmware_waveform_bound"])
        self.assertFalse(reviewed["execution_authorized"])
        self.assertFalse(reviewed["eligible_to_burn"])
        self.assertEqual(ADAPTERS.PORTZ_SHORT_PULSE_HYPOTHESIS["pulse_count"], 1)
        self.assertFalse(ADAPTERS.PORTZ_SHORT_PULSE_HYPOTHESIS["execution_authorized"])
        with self.assertRaises(ADAPTERS.GlitchAdapterError):
            ADAPTERS.review_portz3r0_goldilocks_history(history.rstrip(), "card-a")
        numeric_serial = line("2026-12-20T10:00:00+00:00", "card-a", 344)
        numeric_serial = numeric_serial.replace('"serial": "card-a"', '"serial": 123')
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "winner serial"):
            ADAPTERS.review_portz3r0_goldilocks_history(numeric_serial, "123")

    def test_portz3r0_timing1_rejects_malformed_and_truncated_replies(self):
        raw = self.PORTZ_TIMING1_SAMPLE
        variants = {
            "truncated completion": raw.rstrip("\n"),
            "blank line": raw.replace("timing i=1", "\ntiming i=1", 1),
            "unknown line": raw.replace("timing i=1", "unknown i=1", 1),
            "duplicate index": raw.replace("timing i=1", "timing i=0", 1),
            "index gap": raw.replace("timing i=1", "timing i=2", 1),
            "unknown action": raw.replace("act=7 arg=0", "act=9 arg=0", 1),
            "bad success flag": raw.replace("end=-1164 ok=1", "end=-1164 ok=2", 1),
            "time inversion": raw.replace(
                "start=-175 end=-128", "start=-175 end=-176", 1
            ),
            "early action": raw.replace(
                "start=-175 end=-128", "start=-176 end=-128", 1
            ),
            "overlapping software calls": raw.replace(
                "start=-999 end=-952", "start=-999 end=-100", 1
            ),
            "wrong release schedule": raw.replace(
                "scheduled=0 act=4", "scheduled=1 act=4", 1
            ),
            "duplicate completion": raw + raw.splitlines()[-1] + "\n",
            "bare carriage return": raw.replace("timing i=1", "\rtiming i=1", 1),
            "leading echo whitespace": " " + raw,
            "trailing completion whitespace": raw[:-1] + " \n",
        }
        for label, bad in variants.items():
            with (
                self.subTest(label=label),
                self.assertRaises(ADAPTERS.GlitchAdapterError),
            ):
                ADAPTERS.parse_portz3r0_observation(bad)

    def test_portz3r0_timing1_profile_binding_and_cli(self):
        campaign, profile = parsed_pair(family="portz3r0-timing1-observation-v1")
        native = ADAPTERS.parse_portz3r0_observation(self.PORTZ_TIMING1_SAMPLE)
        self.assertEqual(ADAPTERS._validate_native_observation(native, profile), native)
        _, legacy_profile = parsed_pair(family="portz3r0-line-observation-v1")
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "incompatible"):
            ADAPTERS._validate_native_observation(native, legacy_profile)
        wrong_version = profile_document(campaign, "portz3r0-timing1-observation-v1")
        wrong_version["protocol"]["version"] = "lab-psr1"
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "timing1"):
            ADAPTERS.parse_profile(wrong_version, campaign)
        pico_campaign = BENCH.parse_campaign(campaign_document(adapter="pico"))
        with self.assertRaisesRegex(ADAPTERS.GlitchAdapterError, "allowlisted"):
            ADAPTERS.parse_profile(
                profile_document(pico_campaign, "portz3r0-timing1-observation-v1"),
                pico_campaign,
            )
        script = ROOT / "tools" / "170hx_glitch_campaign.py"
        with tempfile.TemporaryDirectory() as directory:
            inp = Path(directory) / "timing.txt"
            inp.write_text(self.PORTZ_TIMING1_SAMPLE, encoding="ascii")
            done = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "parse-native",
                    "--format",
                    "portz3r0",
                    str(inp),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["format"], "portz3r0-timing1-line-v1")

    def test_rp2040_wire3_success_error_and_duplicate_keys(self):
        success = ADAPTERS.parse_rp2040_wire3_reply(
            b'{"id":7,"ok":true,"result":{"state":"done"}}\n'
        )
        self.assertTrue(success["parsed"]["ok"])
        error = ADAPTERS.parse_rp2040_wire3_reply(
            b'{"id":8,"ok":false,"error":{"code":"NACK","step":null,"detail":1}}\r\n'
        )
        self.assertEqual(error["parsed"]["error"]["code"], "NACK")
        with self.assertRaises(ADAPTERS.GlitchAdapterError):
            ADAPTERS.parse_rp2040_wire3_reply(
                b'{"id":1,"id":2,"ok":true,"result":{}}\n'
            )

    def test_esp32_v0511_extended_observation(self):
        raw = (
            "glitch vd=354 td=-60 vr=750 tr=-20 tv=0 fast=1 hold=0 "
            "pulses=3 pw=198 gap=150 delay=117 revert=0\n"
            "diag sw=0x0000 vout_uv=0 status_word=0x0000 status_word_ok=1 "
            "status_vout=0x00 uv079=0 status_vout_ok=1 valid=1\n"
            "vs t=+10us v=354mV\n"
            "st 0 act=1 want=10 got=11 dur=1us\n"
            "glitch done pwd=1 e1=0xc2fa writes_failed=0 slip=1 "
            "reset_slip=-2 diag_ok=1 stretch_us=3 reanchor=1\n"
        )
        result = ADAPTERS.parse_esp32_ga100vfi_observation(raw)
        self.assertEqual(result["parsed"]["echo"]["pulses"], 3)
        self.assertEqual(result["parsed"]["voltage_samples"][0]["millivolts"], 354)
        self.assertTrue(result["parsed"]["completion"]["diag_ok"])


class CliAndBoundaryTests(unittest.TestCase):
    def test_cli_compile_loopback_replay(self):
        campaign = BENCH.parse_campaign(campaign_document())
        profile = profile_document(campaign)
        script = ROOT / "tools" / "170hx_glitch_campaign.py"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            campaign_path = root / "campaign.json"
            profile_path = root / "profile.json"
            frames_path = root / "frames.json"
            loopback_path = root / "loopback.json"
            transcript_path = root / "transcript.json"
            replay_path = root / "replay.json"
            campaign_path.write_text(json.dumps(campaign.document), encoding="utf-8")
            profile_path.write_text(json.dumps(profile), encoding="utf-8")
            for command, output in (
                ("adapter-compile", frames_path),
                ("adapter-loopback", loopback_path),
            ):
                argv = [
                    "python3",
                    str(script),
                    command,
                    str(campaign_path),
                    str(profile_path),
                    "--output",
                    str(output),
                ]
                if command == "adapter-loopback":
                    argv[5:5] = ["--outcome", "goldilocks"]
                completed = subprocess.run(
                    argv,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)
            loopback = json.loads(loopback_path.read_text(encoding="utf-8"))
            transcript_path.write_text(
                json.dumps(loopback["transcript"]), encoding="utf-8"
            )
            completed = subprocess.run(
                [
                    "python3",
                    str(script),
                    "adapter-replay",
                    str(campaign_path),
                    str(profile_path),
                    str(transcript_path),
                    "--output",
                    str(replay_path),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            replay = json.loads(replay_path.read_text(encoding="utf-8"))
            self.assertTrue(replay["successful_glitch"])
            self.assertFalse(replay["eligible_to_burn"])

    def test_adapter_module_imports_no_live_transport_modules(self):
        source = (ROOT / "xray_glitch_adapters.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(
            imported.isdisjoint(
                {
                    "serial",
                    "usb",
                    "socket",
                    "subprocess",
                    "smbus",
                    "periphery",
                    "gpiod",
                    "RPi",
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
