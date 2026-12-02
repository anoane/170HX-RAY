#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert glitch campaign and fail-stop telemetry tests."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_glitch_bench_test", ROOT / "xray_glitch_bench.py"
)
BENCH = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = BENCH
SPEC.loader.exec_module(BENCH)
ZERO = "0" * 64
ONE = "1" * 64
TWO = "2" * 64
THREE = "3" * 64
FOUR = "4" * 64


def strategy(kind):
    if kind == "fixed":
        parameters = {
            "delay_ns": 1200,
            "width_ns": 80,
            "voltage_mv": 650,
            "reset_offset_ns": -10,
        }
    elif kind == "adaptive-3d":
        parameters = {
            "delay_ns": {"minimum": 1000, "maximum": 1020, "step": 10},
            "width_ns": {"minimum": 60, "maximum": 80, "step": 20},
            "voltage_mv": {"minimum": 640, "maximum": 660, "step": 20},
            "traversal": "center-out",
        }
    else:
        parameters = {
            "delay_ns": {"minimum": 1000, "maximum": 1010, "step": 10},
            "width_ns": {"minimum": 60, "maximum": 60, "step": 1},
            "voltage_mv": {"minimum": 650, "maximum": 650, "step": 1},
            "reset_overlap_ns": {"minimum": -20, "maximum": 20, "step": 20},
            "reset_assert_ns": 100,
            "reset_release_ns": 500,
        }
    return {"type": kind, "parameters": parameters}


def campaign(adapter="pico2", kind="fixed"):
    return {
        "schema": BENCH.CAMPAIGN_SCHEMA,
        "campaign_id": "fixture-001",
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
            "baseline_capture_sha256": ZERO,
            "baseline_main_idv2": ONE,
        },
        "adapter": {
            "type": adapter,
            "serial": "adapter-001",
            "hardware_revision": "rev-1",
            "firmware_sha256": TWO,
            "host_tool_sha256": THREE,
            "transport_profile_sha256": FOUR,
        },
        "bindings": {
            "board_profile_sha256": ZERO,
            "vrm_profile_sha256": ONE,
            "waveform_profile_sha256": TWO,
            "classifier_profile_sha256": THREE,
            "reset_profile_sha256": FOUR,
        },
        "strategy": strategy(kind),
        "limits": {
            "maximum_attempts": 20,
            "maximum_consecutive_ordinary": 10,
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


def sample(parsed, attempt, outcome="ordinary", parameters=None):
    if parameters is None:
        parameters = BENCH.compile_points(parsed)[attempt - 1]
    status = {
        "connected": True,
        "controller_certain": True,
        "sequence": attempt,
        "telemetry_complete": True,
    }
    observation = {
        "link_present": True,
        "controller_idle": True,
        "dsov": 1,
        "crc_status": 0x55,
        "device_id": 0x20C2,
        "capture_sha256": ZERO,
        "notes": [],
    }
    if outcome == "goldilocks":
        observation.update(dsov=0, device_id=0x2080)
    elif outcome == "partial":
        observation.update(dsov=0, device_id=0x20C2)
    elif outcome == "timeout":
        observation["notes"] = ["timeout"]
    elif outcome == "link-loss":
        status["connected"] = False
        observation["link_present"] = False
    elif outcome == "controller-uncertain":
        status["controller_certain"] = False
    return {
        "schema": BENCH.SAMPLE_SCHEMA,
        "campaign_sha256": parsed.sha256,
        "observed_utc": "2026-12-02T12:00:%02d+00:00" % attempt,
        "attempt": attempt,
        "parameters": parameters,
        "adapter_status": status,
        "observation": observation,
        "outcome": outcome,
    }


class CampaignTests(unittest.TestCase):
    def test_all_typed_adapters_are_bound(self):
        for adapter in BENCH.ADAPTER_TYPES:
            with self.subTest(adapter=adapter):
                parsed = BENCH.parse_campaign(campaign(adapter=adapter))
                self.assertEqual(parsed.adapter_type, adapter)
                self.assertEqual(len(parsed.bindings), 5)
        value = campaign()
        value["adapter"]["type"] = "generic-serial"
        with self.assertRaises(BENCH.GlitchBenchError):
            BENCH.parse_campaign(value)

    def test_digest_and_execution_bindings_fail_closed(self):
        value = campaign()
        value["bindings"]["vrm_profile_sha256"] = "not-a-digest"
        with self.assertRaises(BENCH.GlitchBenchError):
            BENCH.parse_campaign(value)
        value = campaign()
        value["execution"]["hardware_transport"] = "serial"
        with self.assertRaisesRegex(BENCH.GlitchBenchError, "must be absent"):
            BENCH.parse_campaign(value)

    def test_fixed_adaptive_and_reset_overlap_points(self):
        fixed = BENCH.parse_campaign(campaign(kind="fixed"))
        self.assertEqual(BENCH.compile_points(fixed), [strategy("fixed")["parameters"]])
        adaptive = BENCH.parse_campaign(campaign(kind="adaptive-3d"))
        adaptive_points = BENCH.compile_points(adaptive)
        self.assertEqual(len(adaptive_points), 12)
        self.assertEqual(
            set(adaptive_points[0]), {"delay_ns", "width_ns", "voltage_mv"}
        )
        overlap = BENCH.parse_campaign(campaign(kind="reset-overlap"))
        overlap_points = BENCH.compile_points(overlap)
        self.assertEqual(len(overlap_points), 6)
        self.assertEqual(
            {point["reset_overlap_ns"] for point in overlap_points}, {-20, 0, 20}
        )

    def test_duplicate_and_nonfinite_json_are_refused(self):
        with self.assertRaises(BENCH.GlitchBenchError):
            BENCH.strict_json_loads('{"a":1,"a":2}')
        with self.assertRaises(BENCH.GlitchBenchError):
            BENCH.strict_json_loads('{"a":NaN}')
        with self.assertRaises(BENCH.GlitchBenchError):
            BENCH.strict_json_loads('{"a":1.5}')


class OutcomeTests(unittest.TestCase):
    def test_goldilocks_is_success_but_never_burn_eligibility(self):
        parsed = BENCH.parse_campaign(campaign())
        result = BENCH.simulate_campaign(parsed, [sample(parsed, 1, "goldilocks")])
        self.assertTrue(result["successful_glitch"])
        self.assertFalse(result["eligible_to_burn"])
        self.assertEqual(result["stop_reason"], "goldilocks")
        self.assertEqual(result["pulses_issued"], 0)
        self.assertEqual(result["writes_performed"], 0)

    def test_every_safety_outcome_stops_immediately(self):
        for outcome in BENCH.STOP_OUTCOMES:
            with self.subTest(outcome=outcome):
                parsed = BENCH.parse_campaign(campaign())
                result = BENCH.simulate_campaign(parsed, [sample(parsed, 1, outcome)])
                self.assertTrue(result["stopped"])
                self.assertEqual(result["stop_reason"], outcome)
                self.assertFalse(result["eligible_to_burn"])

    def test_sample_after_stop_is_refused(self):
        parsed = BENCH.parse_campaign(campaign(kind="adaptive-3d"))
        values = [sample(parsed, 1, "partial"), sample(parsed, 2, "ordinary")]
        with self.assertRaisesRegex(BENCH.GlitchBenchError, "after mandatory"):
            BENCH.simulate_campaign(parsed, values)

    def test_declared_outcome_must_match_observation(self):
        parsed = BENCH.parse_campaign(campaign())
        value = sample(parsed, 1, "ordinary")
        value["outcome"] = "goldilocks"
        with self.assertRaisesRegex(BENCH.GlitchBenchError, "disagrees"):
            BENCH.simulate_campaign(parsed, [value])

    def test_telemetry_chain_detects_tampering(self):
        parsed = BENCH.parse_campaign(campaign(kind="adaptive-3d"))
        result = BENCH.simulate_campaign(parsed, [sample(parsed, 1), sample(parsed, 2)])
        self.assertTrue(BENCH.verify_telemetry(result["telemetry"], parsed)["verified"])
        result["telemetry"][1]["parameters"]["width_ns"] += 1
        with self.assertRaises(BENCH.GlitchBenchError):
            BENCH.verify_telemetry(result["telemetry"], parsed)

    def test_rehashed_invalid_telemetry_is_rejected_semantically(self):
        parsed = BENCH.parse_campaign(campaign(kind="adaptive-3d"))
        result = BENCH.simulate_campaign(parsed, [sample(parsed, 1), sample(parsed, 2)])
        events = result["telemetry"]
        events[1]["adapter_status"]["sequence"] = 99
        body = dict(events[1])
        body.pop("event_sha256")
        events[1]["event_sha256"] = BENCH._event_hash(body)
        with self.assertRaisesRegex(BENCH.GlitchBenchError, "must match"):
            BENCH.verify_telemetry(events, parsed)

    def test_rehashed_event_after_stop_is_rejected(self):
        parsed = BENCH.parse_campaign(campaign(kind="adaptive-3d"))
        first = sample(parsed, 1, "goldilocks")
        second = sample(parsed, 2, "ordinary")
        first_normalized = BENCH.parse_sample(
            first, parsed, BENCH.compile_points(parsed)[0], 1
        )
        second_normalized = BENCH.parse_sample(
            second, parsed, BENCH.compile_points(parsed)[1], 2
        )
        event1 = BENCH.build_telemetry_event(parsed, first_normalized, None)
        event2 = BENCH.build_telemetry_event(
            parsed, second_normalized, event1["event_sha256"]
        )
        with self.assertRaisesRegex(BENCH.GlitchBenchError, "after mandatory"):
            BENCH.verify_telemetry([event1, event2], parsed)

    def test_telemetry_cannot_continue_past_ordinary_limit(self):
        value = campaign(kind="adaptive-3d")
        value["limits"]["maximum_consecutive_ordinary"] = 1
        parsed = BENCH.parse_campaign(value)
        first = BENCH.parse_sample(
            sample(parsed, 1), parsed, BENCH.compile_points(parsed)[0], 1
        )
        second = BENCH.parse_sample(
            sample(parsed, 2), parsed, BENCH.compile_points(parsed)[1], 2
        )
        event1 = BENCH.build_telemetry_event(parsed, first, None)
        event2 = BENCH.build_telemetry_event(parsed, second, event1["event_sha256"])
        with self.assertRaisesRegex(BENCH.GlitchBenchError, "after mandatory"):
            BENCH.verify_telemetry([event1, event2], parsed)


class CliTests(unittest.TestCase):
    def test_cli_exposes_offline_commands_but_no_live_execute_subcommand(self):
        script = ROOT / "tools" / "170hx_glitch_campaign.py"
        completed = subprocess.run(
            ["python3", str(script), "--help"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        for command in (
            "inspect",
            "simulate",
            "adapter-inspect",
            "adapter-compile",
            "adapter-replay",
            "adapter-loopback",
            "parse-native",
        ):
            self.assertIn(command, completed.stdout)
        self.assertNotRegex(completed.stdout, r"(?m)^\s+execute(?:\s|$)")

    def test_cli_simulation_writes_hash_chained_telemetry(self):
        parsed = BENCH.parse_campaign(campaign())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            campaign_path = root / "campaign.json"
            samples_path = root / "samples.jsonl"
            output_path = root / "result.json"
            telemetry_path = root / "telemetry.jsonl"
            campaign_path.write_text(json.dumps(campaign()), encoding="utf-8")
            samples_path.write_text(
                json.dumps(sample(parsed, 1, "goldilocks")) + "\n",
                encoding="utf-8",
            )
            completed = subprocess.run(
                [
                    "python3",
                    str(ROOT / "tools" / "170hx_glitch_campaign.py"),
                    "simulate",
                    str(campaign_path),
                    "--samples",
                    str(samples_path),
                    "--telemetry",
                    str(telemetry_path),
                    "--output",
                    str(output_path),
                ],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["successful_glitch"])
            self.assertFalse(result["eligible_to_burn"])
            events = [
                json.loads(line)
                for line in telemetry_path.read_text(encoding="utf-8").splitlines()
            ]
            self.assertTrue(BENCH.verify_telemetry(events, parsed)["verified"])


if __name__ == "__main__":
    unittest.main()
