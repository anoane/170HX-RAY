# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Byte and summary checks for retained glitch replies and ADC derivatives."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import xray_glitch_adapters as adapters
import xray_glitch_raw_evidence as raw_evidence
from tests import test_glitch_adapters as glitch_test_helpers

parsed_pair = glitch_test_helpers.parsed_pair

REPLY = (
    b"glitch vd=0 td=0 vr=0 tr=0 tv=0 fast=0 hold=0 pw=0 gap=0 "
    b"delay=0 revert=0\n"
    b"glitch done pwd=1 e1=0x2080 nvvdd=0.650 writes_failed=0\n"
)
TRACE = b"time_ns,millivolts\n0,600\n240,650\n480,650\n720,700\n"


def fixture():
    campaign, profile = parsed_pair(family="portz3r0-line-observation-v1")
    response = copy.deepcopy(
        adapters.loopback_transcript(campaign, profile, ["ordinary"])["transcript"][
            "responses"
        ][0]
    )
    response["native_observation"] = adapters.parse_portz3r0_observation(REPLY)
    response["electrical"]["trace_sha256"] = hashlib.sha256(TRACE).hexdigest()
    reseal(response)
    return campaign, profile, response


def reseal(response):
    body = dict(response)
    body.pop("response_sha256", None)
    response["response_sha256"] = adapters._hash_domain(adapters.RESPONSE_DOMAIN, body)


class RetainedRawEvidenceTests(unittest.TestCase):
    def test_all_four_public_reply_parsers_bind_exact_raw_bytes(self):
        fixtures = (
            (
                REPLY,
                "portz3r0-line-observation-v1",
                adapters.parse_portz3r0_observation,
            ),
            (
                glitch_test_helpers.PublicObservationParserTests.PORTZ_TIMING1_SAMPLE.encode(
                    "ascii"
                ),
                "portz3r0-timing1-observation-v1",
                adapters.parse_portz3r0_timing_observation,
            ),
            (
                b'{"id":7,"ok":true,"result":{"state":"done"}}\n',
                "rp2040-wire3-observation-v1",
                adapters.parse_rp2040_wire3_reply,
            ),
            (
                b"glitch vd=354 td=-60 vr=750 tr=-20 tv=0 fast=1 hold=0 "
                b"pulses=3 pw=198 gap=150 delay=117 revert=0\n"
                b"glitch done pwd=1 e1=0xc2fa writes_failed=0 slip=1 "
                b"reset_slip=-2 diag_ok=1 stretch_us=3 reanchor=1\n",
                "esp32-ga100vfi-line-observation-v0.5.11",
                adapters.parse_esp32_ga100vfi_observation,
            ),
        )
        for raw, family, parser in fixtures:
            with self.subTest(family=family):
                claim = parser(raw)
                result = raw_evidence.verify_native_reply(claim, raw, family)
                self.assertEqual(result["raw_sha256"], hashlib.sha256(raw).hexdigest())
                self.assertTrue(result["parsed_match"])

    def test_exact_reply_and_trace_match_without_physical_authority(self):
        campaign, profile, response = fixture()
        result = raw_evidence.verify_retained_response(
            response, campaign, profile, REPLY, TRACE
        )
        self.assertEqual(result["decision"], "BYTE_SEMANTIC_MATCH")
        self.assertEqual(
            result["native_reply"]["format"], "portz3r0-glitch-done-vcurrent"
        )
        self.assertEqual(result["normalized_adc_trace"]["average_mv"], 650)
        self.assertFalse(result["raw_scope_capture_checked"])
        self.assertFalse(result["physical_source_authenticated"])
        self.assertTrue(result["isolated_response_contract_checked"])
        self.assertFalse(result["transcript_chain_checked"])
        self.assertFalse(result["source_low_proven"])
        self.assertFalse(result["eligible_to_burn"])
        self.assertFalse(result["execution_authorized"])

    def test_native_bytes_and_parsed_claim_are_both_checked(self):
        campaign, profile, response = fixture()
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "raw reply digest"):
            raw_evidence.verify_retained_response(
                response, campaign, profile, REPLY + b"\n", TRACE
            )
        changed = copy.deepcopy(response)
        changed["native_observation"]["parsed"]["completion"]["pwd"] = False
        reseal(changed)
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "parsed claim"):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, TRACE
            )
        changed = copy.deepcopy(response)
        changed["native_observation"]["parsed"]["completion"]["pwd"] = 1
        reseal(changed)
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "parsed claim"):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, TRACE
            )

    def test_native_format_without_independent_parser_is_review_only(self):
        campaign, profile, response = fixture()
        response["native_observation"]["format"] = "xray-loopback-v1"
        reseal(response)
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "review-only"):
            raw_evidence.verify_retained_response(
                response, campaign, profile, REPLY, TRACE
            )

    def test_trace_hash_count_grid_and_statistics_are_checked(self):
        campaign, profile, response = fixture()
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "trace digest"):
            raw_evidence.verify_retained_response(
                response, campaign, profile, REPLY, TRACE + b"\n"
            )
        changed = copy.deepcopy(response)
        changed["electrical"]["sample_count"] = 5
        reseal(changed)
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "missing samples"):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, TRACE
            )
        changed = copy.deepcopy(response)
        changed["electrical"]["average_mv"] = 649
        reseal(changed)
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "average_mv"):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, TRACE
            )
        uneven = TRACE.replace(b"480,650", b"481,650")
        changed = copy.deepcopy(response)
        changed["electrical"]["trace_sha256"] = hashlib.sha256(uneven).hexdigest()
        reseal(changed)
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "time grid"):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, uneven
            )
        huge_number = b"time_ns,millivolts\n" + b"9" * 5000 + b",600\n"
        changed = copy.deepcopy(response)
        changed["electrical"]["trace_sha256"] = hashlib.sha256(huge_number).hexdigest()
        reseal(changed)
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "too wide"):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, huge_number
            )

    def test_response_profile_binding_and_digest_are_checked(self):
        campaign, profile, response = fixture()
        changed = copy.deepcopy(response)
        changed["campaign_sha256"] = "f" * 64
        reseal(changed)
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "another campaign"):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, TRACE
            )
        changed = copy.deepcopy(response)
        changed["electrical"]["source_low_proven"] = True
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "response digest"):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, TRACE
            )
        reseal(changed)
        result = raw_evidence.verify_retained_response(
            changed, campaign, profile, REPLY, TRACE
        )
        self.assertFalse(result["source_low_proven"])
        changed = copy.deepcopy(response)
        changed.pop("command_frame_sha256")
        reseal(changed)
        with self.assertRaisesRegex(
            raw_evidence.RawEvidenceError, "missing or unknown"
        ):
            raw_evidence.verify_retained_response(
                changed, campaign, profile, REPLY, TRACE
            )

    def test_isolated_response_contract_refuses_rehashed_semantic_mutations(self):
        campaign, profile, response = fixture()
        cases = []
        no_adc = copy.deepcopy(response)
        no_adc["electrical"].update(
            {
                "adc_present": False,
                "sample_period_ns": None,
                "sample_count": 0,
                "minimum_mv": None,
                "maximum_mv": None,
                "average_mv": None,
                "trace_sha256": None,
            }
        )
        cases.append(no_adc)
        changed_waveform = copy.deepcopy(response)
        changed_waveform["electrical"]["waveform_profile_sha256"] = "f" * 64
        cases.append(changed_waveform)
        changed_frame = copy.deepcopy(response)
        changed_frame["command_frame_sha256"] = "f" * 64
        cases.append(changed_frame)
        changed_nonce = copy.deepcopy(response)
        changed_nonce["nonce_sha256"] = "f" * 64
        cases.append(changed_nonce)
        false_outcome = copy.deepcopy(response)
        false_outcome["outcome"] = "goldilocks"
        cases.append(false_outcome)
        for index, changed in enumerate(cases):
            with self.subTest(case=index):
                reseal(changed)
                with self.assertRaisesRegex(
                    raw_evidence.RawEvidenceError, "response contract"
                ):
                    raw_evidence.verify_retained_response(
                        changed,
                        campaign,
                        profile,
                        REPLY,
                        None if index == 0 else TRACE,
                    )

    def test_adc_absence_and_rounding_rule(self):
        _, _, response = fixture()
        claim = copy.deepcopy(response["electrical"])
        claim.update(
            {
                "adc_present": False,
                "sample_period_ns": None,
                "sample_count": 0,
                "minimum_mv": None,
                "maximum_mv": None,
                "average_mv": None,
                "trace_sha256": None,
            }
        )
        result = raw_evidence.verify_normalized_adc_trace(claim, None)
        self.assertFalse(result["trace_present"])
        claim["average_mv"] = 1
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "numeric metadata"):
            raw_evidence.verify_normalized_adc_trace(claim, None)
        claim["average_mv"] = None
        with self.assertRaisesRegex(raw_evidence.RawEvidenceError, "trace bytes"):
            raw_evidence.verify_normalized_adc_trace(claim, TRACE)
        half = b"time_ns,millivolts\n0,1\n1,2\n"
        claim.update(
            {
                "adc_present": True,
                "sample_period_ns": 1,
                "sample_count": 2,
                "minimum_mv": 1,
                "maximum_mv": 2,
                "average_mv": 2,
                "trace_sha256": hashlib.sha256(half).hexdigest(),
            }
        )
        self.assertEqual(
            raw_evidence.verify_normalized_adc_trace(claim, half)["average_mv"], 2
        )

    def test_cli_checks_regular_files_and_refuses_symlink(self):
        campaign, profile, response = fixture()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, value in (
                ("campaign.json", campaign.document),
                ("profile.json", profile.document),
                ("response.json", response),
            ):
                (root / name).write_text(json.dumps(value))
            (root / "reply.txt").write_bytes(REPLY)
            (root / "adc.csv").write_bytes(TRACE)
            command = [
                sys.executable,
                "-B",
                "tools/verify_glitch_raw.py",
                "--campaign",
                str(root / "campaign.json"),
                "--profile",
                str(root / "profile.json"),
                "--response",
                str(root / "response.json"),
                "--raw-reply",
                str(root / "reply.txt"),
                "--adc-csv",
                str(root / "adc.csv"),
            ]
            passed = subprocess.run(
                command,
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(passed.returncode, 0, passed.stderr)
            self.assertEqual(
                json.loads(passed.stdout)["decision"], "BYTE_SEMANTIC_MATCH"
            )
            (root / "link.txt").symlink_to(root / "reply.txt")
            command[command.index(str(root / "reply.txt"))] = str(root / "link.txt")
            refused = subprocess.run(
                command,
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(refused.returncode, 2)
            self.assertEqual(json.loads(refused.stderr)["decision"], "REFUSED")


if __name__ == "__main__":
    unittest.main()
