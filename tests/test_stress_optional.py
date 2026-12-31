# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline gates for the optional Console-inspired stress diagnostic."""

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "diagnostics" / "xray_stress_optional.py"
SPEC = importlib.util.spec_from_file_location("xray_stress_optional_test", SCRIPT)
assert SPEC and SPEC.loader
STRESS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STRESS)

UUID = "GPU-788e5a0c-7005-e34c-ecde-ca1469f29241"
BDF = "0000:c1:00.0"
IDENTITY = f"{UUID}, 00000000:C1:00.0, NVIDIA CMP 170HX, Disabled, 0, 150"
SAMPLE = f"{UUID}, 00000000:C1:00.0, 120, 150, 55, 75, 900, 1200"


class FakeProcess:
    pid = 123

    def __init__(self, summaries):
        events = [{"kind": "identity", "bdf": "00000000:C1:00.0", "sm_count": 110}]
        for summary in summaries:
            mode = summary.get("mode", "memory")
            events += [{"kind": "started", "mode": mode},
                       {"kind": "pass", "mode": mode, "pass": 1}, summary]
        self.stdout = io.BytesIO("".join(json.dumps(item) + "\n" for item in events).encode())
        self.stderr = io.BytesIO(b"")

    @staticmethod
    def poll():
        return 0

    @staticmethod
    def wait(timeout=5):
        del timeout
        return 0


class StressOptionalTests(unittest.TestCase):
    def test_domain_normalization_and_exact_identity(self):
        self.assertEqual(STRESS.canonical_bdf("00000000:C1:00.0"), BDF)
        identity = STRESS.parse_identity(IDENTITY)
        self.assertEqual(identity["bdf"], BDF)
        STRESS.validate_preflight(identity, bdf=BDF, uuid=UUID,
                                  requested_limit=150, compute_apps="")
        with self.assertRaisesRegex(STRESS.StressError, "same exact card"):
            STRESS.validate_preflight(identity, bdf="0000:c2:00.0", uuid=UUID,
                                      requested_limit=150, compute_apps="")

    def test_owner_and_limit_refusals(self):
        identity = STRESS.parse_identity(IDENTITY)
        with self.assertRaisesRegex(STRESS.StressError, "compute process"):
            STRESS.validate_preflight(identity, bdf=BDF, uuid=UUID,
                                      requested_limit=150,
                                      compute_apps=f"{UUID}, 456")
        with self.assertRaisesRegex(STRESS.StressError, "limit differs"):
            STRESS.validate_preflight(identity, bdf=BDF, uuid=UUID,
                                      requested_limit=175, compute_apps="")
        with self.assertRaisesRegex(STRESS.StressError, "unrecognized row"):
            STRESS.validate_apps("No running processes found", UUID, 123)
        with self.assertRaisesRegex(STRESS.StressError, "another compute process"):
            STRESS.validate_apps(f"{UUID}, 456", UUID, 123)
        STRESS.validate_apps(f"{UUID}, 123", UUID, 123)

    def test_thermal_and_ecc_unavailable_not_zero(self):
        parsed = STRESS.parse_sample(SAMPLE)
        self.assertEqual(parsed["memory_temperature_c"], 75)
        with self.assertRaisesRegex(STRESS.StressError, "HBM stress is unmonitored"):
            STRESS.parse_sample(SAMPLE.replace(", 75,", ", N/A,"))
        self.assertEqual(STRESS.parse_ecc("N/A, N/A"),
                         {"corrected": None, "uncorrected": None})
        self.assertEqual(STRESS.ecc_delta({"corrected": 3, "uncorrected": 0},
                                          {"corrected": 3, "uncorrected": 0}),
                         {"corrected": 0, "uncorrected": 0})
        with self.assertRaisesRegex(STRESS.StressError, "decreased"):
            STRESS.ecc_delta({"corrected": 3, "uncorrected": 0},
                             {"corrected": 2, "uncorrected": 0})

    def test_result_order_and_power_envelope(self):
        summaries: list[dict[str, object]] = [{"kind": "summary", "mode": mode, "passes": 2,
                      "errors": 0, "tested_bytes": 1024, "seconds": 60.0}
                     for mode in ("memory", "fp64")]
        events: list[dict[str, object]] = [{"kind": "identity"}]
        for summary in summaries:
            events += [{"kind": "started", "mode": summary["mode"]},
                       {"kind": "pass", "mode": summary["mode"], "pass": 1},
                       summary]
        self.assertEqual(set(STRESS.qualify_result(events, ["memory", "fp64"], 60)),
                         {"memory", "fp64"})
        with self.assertRaisesRegex(STRESS.StressError, "ordered started"):
            STRESS.qualify_result(events[:1] + events[4:] + events[1:4],
                                  ["memory", "fp64"], 60)
        with self.assertRaisesRegex(STRESS.StressError, "fewer than two"):
            STRESS.summarize([{"power_draw_watts": 100}])
        entry = {"power_draw_watts": 100, "power_limit_watts": 150,
                 "gpu_temperature_c": 50, "memory_temperature_c": 70,
                 "sm_clock_mhz": 900, "memory_clock_mhz": 1200}
        other = dict(entry, power_draw_watts=120)
        envelope = STRESS.summarize([entry, other])
        self.assertEqual(envelope["power_draw_watts"],
                         {"min": 100, "max": 120, "avg": 110})

    def test_mocked_live_path_gates_pass_on_ecc_and_unqualified_when_absent(self):
        summary = {"kind": "summary", "mode": "memory", "passes": 1,
                   "errors": 0, "tested_bytes": 1 << 30, "seconds": 60.0}
        for ecc_rows, build, status in (
                (["0, 0", "0, 0"], "local-nvcc", "pass"),
                (["N/A, N/A", "N/A, N/A"], "local-nvcc", "completed_unqualified"),
                (["0, 0", "0, 0"], "prebuilt", "completed_unqualified")):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temp:
                args = STRESS.parser().parse_args([
                    "--mode", "memory", "--bdf", BDF, "--uuid", UUID,
                    "--minutes", "1", "--power-limit-watts", "150",
                    "--acknowledge-exclusive", "--output", str(Path(temp) / "out.json")])
                calls = {"apps": 0, "ecc": 0}

                def fake_run(command, calls=calls, ecc_rows=ecc_rows):
                    joined = " ".join(command)
                    if "--query-compute-apps=" in joined:
                        calls["apps"] += 1
                        return "" if calls["apps"] <= 2 else f"{UUID}, 123"
                    if "ecc.errors.corrected" in joined:
                        i = min(calls["ecc"], 1)
                        calls["ecc"] += 1
                        return ecc_rows[i]
                    if "display_active" in joined:
                        return IDENTITY
                    return SAMPLE

                with mock.patch.object(STRESS.shutil, "which", return_value="/usr/bin/nvidia-smi"), \
                     mock.patch.object(STRESS, "LIVE_HOST_LOCK", Path(temp) / "live.lock"), \
                     mock.patch.object(STRESS, "ensure_worker",
                                       return_value=(Path(temp) / "worker", {"build": build})), \
                     mock.patch.object(STRESS.subprocess, "Popen",
                                       return_value=FakeProcess([summary])):
                    report = STRESS.execute(args, run=fake_run)
                self.assertEqual(report["status"], status)
                self.assertEqual(report["telemetry"]["power_draw_watts"]["avg"], 120)
                self.assertGreaterEqual(calls["apps"], 3)

    def test_summary_types_duration_and_event_grammar(self):
        summary = {"kind": "summary", "mode": "memory", "passes": 1,
                   "errors": 0, "tested_bytes": 1024, "seconds": 60.0}
        events = [{"kind": "identity"}, {"kind": "started", "mode": "memory"},
                  {"kind": "pass", "mode": "memory", "pass": 1}, summary]
        self.assertIn("memory", STRESS.qualify_result(events, ["memory"], 60))
        for key, value in (("passes", True), ("tested_bytes", True),
                           ("errors", False), ("seconds", 59.0),
                           ("seconds", True)):
            with self.subTest(key=key, value=value), self.assertRaises(STRESS.StressError):
                altered = dict(summary, **{key: value})
                STRESS.qualify_result(events[:-1] + [altered], ["memory"], 60)
        for altered_sequence in (events[:1] + events[2:],
                                 events[:2] + events[3:], events + [summary]):
            with self.assertRaises(STRESS.StressError):
                STRESS.qualify_result(altered_sequence, ["memory"], 60)

    def test_shared_host_lock_contention(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "live.lock"
            with STRESS.host_lock(path), self.assertRaisesRegex(
                    STRESS.StressError, "owns the host"), STRESS.host_lock(path):
                self.fail("second XRAY transaction acquired the host lock")

    def test_bounded_command_output(self):
        with self.assertRaisesRegex(STRESS.StressError, "output exceeds 1 MiB"):
            STRESS.run_text([sys.executable, "-c",
                             "import sys; sys.stdout.write('x' * (2 << 20))"])

    def test_worker_launch_failure_is_reportable_stress_error(self):
        with tempfile.TemporaryDirectory() as temp:
            args = STRESS.parser().parse_args([
                "--mode", "memory", "--bdf", BDF, "--uuid", UUID,
                "--minutes", "1", "--power-limit-watts", "150",
                "--acknowledge-exclusive", "--output", str(Path(temp) / "out.json")])

            def fake_run(command):
                joined = " ".join(command)
                if "--query-compute-apps=" in joined:
                    return ""
                if "ecc.errors.corrected" in joined:
                    return "0, 0"
                return IDENTITY if "display_active" in joined else SAMPLE

            with mock.patch.object(STRESS.shutil, "which", return_value="/usr/bin/nvidia-smi"), \
                 mock.patch.object(STRESS, "LIVE_HOST_LOCK", Path(temp) / "live.lock"), \
                 mock.patch.object(STRESS, "ensure_worker",
                                   return_value=(Path(temp) / "worker", {"build": "local-nvcc"})), \
                 mock.patch.object(STRESS.subprocess, "Popen", side_effect=OSError("gone")), \
                 self.assertRaisesRegex(STRESS.StressError, "could not start"):
                STRESS.execute(args, run=fake_run)

    def test_ctrl_c_produces_cancelled_json(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "cancelled.json"
            with mock.patch.object(STRESS, "execute", side_effect=KeyboardInterrupt):
                code = STRESS.main([
                    "--mode", "memory", "--bdf", BDF, "--uuid", UUID,
                    "--minutes", "1", "--power-limit-watts", "150",
                    "--acknowledge-exclusive", "--output", str(output)])
            self.assertEqual(code, 130)
            self.assertEqual(json.loads(output.read_text())["status"], "cancelled")

    def test_no_sensor_or_ecc_increase_can_pass(self):
        with self.assertRaisesRegex(STRESS.StressError, "memory temperature"):
            STRESS.parse_sample(SAMPLE.replace(", 75,", ", N/A,"))
        self.assertEqual(STRESS.ecc_delta({"corrected": 0, "uncorrected": 0},
                                          {"corrected": 1, "uncorrected": 0})["corrected"], 1)

    def test_worker_output_line_cap(self):
        with tempfile.TemporaryDirectory() as temp:
            args = STRESS.parser().parse_args([
                "--mode", "memory", "--bdf", BDF, "--uuid", UUID,
                "--minutes", "1", "--power-limit-watts", "150",
                "--acknowledge-exclusive", "--output", str(Path(temp) / "out.json")])
            huge = {"kind": "identity", "payload": "x" * STRESS.MAX_EVENT_LINE_BYTES}

            def fake_run(command):
                joined = " ".join(command)
                if "--query-compute-apps=" in joined or "ecc.errors.corrected" in joined:
                    return "" if "--query-compute-apps=" in joined else "0, 0"
                return IDENTITY if "display_active" in joined else SAMPLE

            with mock.patch.object(STRESS.shutil, "which", return_value="/usr/bin/nvidia-smi"), \
                 mock.patch.object(STRESS, "LIVE_HOST_LOCK", Path(temp) / "live.lock"), \
                 mock.patch.object(STRESS, "ensure_worker",
                                   return_value=(Path(temp) / "worker", {"build": "test"})), \
                 mock.patch.object(STRESS.subprocess, "Popen",
                                   return_value=FakeProcess([huge])), \
                 self.assertRaisesRegex(STRESS.StressError, "line exceeds"):
                STRESS.execute(args, run=fake_run)

    def test_final_power_limit_drift_refuses_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            args = STRESS.parser().parse_args([
                "--mode", "memory", "--bdf", BDF, "--uuid", UUID,
                "--minutes", "1", "--power-limit-watts", "150",
                "--acknowledge-exclusive", "--output", str(Path(temp) / "out.json")])
            samples = [0]
            summaries = [{"kind": "summary", "mode": "memory", "passes": 1,
                          "errors": 0, "tested_bytes": 1 << 30, "seconds": 60.0}]

            def fake_run(command):
                joined = " ".join(command)
                if "--query-compute-apps=" in joined:
                    return ""
                if "ecc.errors.corrected" in joined:
                    return "0, 0"
                if "display_active" in joined:
                    return IDENTITY
                samples[0] += 1
                return SAMPLE if samples[0] < 8 else SAMPLE.replace(", 150,", ", 155,")

            with mock.patch.object(STRESS.shutil, "which", return_value="/usr/bin/nvidia-smi"), \
                 mock.patch.object(STRESS, "LIVE_HOST_LOCK", Path(temp) / "live.lock"), \
                 mock.patch.object(STRESS, "ensure_worker",
                                   return_value=(Path(temp) / "worker", {"build": "test"})), \
                 mock.patch.object(STRESS.subprocess, "Popen",
                                   return_value=FakeProcess(summaries)), \
                 self.assertRaisesRegex(STRESS.StressError, "worker completion"):
                STRESS.execute(args, run=fake_run)


if __name__ == "__main__":
    unittest.main()
