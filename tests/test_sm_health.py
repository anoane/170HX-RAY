# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline contract tests for the opt-in SM diagnostics."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from diagnostics import sm_health


class SMHealthParserTests(unittest.TestCase):
    def test_sparse_probe_ids_are_valid(self):
        output = "SMs=3 clock=1410MHz exec_timeout=0 blocks=6x512\npresent SM ids (3): [0, 3, 7]\n"
        result = sm_health.parse_probe(output, 0)
        self.assertEqual(result["status"], "observed")
        self.assertEqual(result["observed_ids"], [0, 3, 7])

    def test_probe_rejects_missing_coverage(self):
        output = "SMs=3 clock=1410MHz exec_timeout=0 blocks=6x512\npresent SM ids (2): [0, 7]\n"
        self.assertEqual(sm_health.parse_probe(output, 0)["status"], "incomplete")

    def test_smcheck_pass_requires_positive_work(self):
        output = (
            "suite=fp32 SMs=3 max clock=1410MHz blocks=6x512 smem=0 inject=none\n"
            "present SM ids (3): first [0, 3, 7] last [0, 3, 7]\n"
            "GATE PASS: CPU anchors on all SMs\n"
            "blocks checked per SM: min 2 max 4; never reached: []\n"
            "RESULT PASS suite=fp32: 3 SMs, 0 launches x456 steps + 1 anchor launches, 0 wrong words\n"
        )
        self.assertEqual(
            sm_health.parse_smcheck(output, 0, "fp32", [0, 3, 7])["status"],
            "incomplete",
        )

    def test_smcheck_same_count_with_changed_edge_ids_is_incomplete(self):
        output = (
            "suite=fp32 SMs=5 max clock=1410MHz blocks=10x512 smem=0 inject=none\n"
            "present SM ids (5): first [0, 3, 7, 9] last [3, 7, 9, 12]\n"
            "GATE PASS: CPU anchors on all SMs\n"
            "blocks checked per SM: min 2 max 4; never reached: []\n"
            "RESULT PASS suite=fp32: 5 SMs, 1 launches x456 steps + 1 anchor launches, 0 wrong words\n"
        )
        self.assertEqual(
            sm_health.parse_smcheck(output, 0, "fp32", [0, 3, 7, 9, 13])["status"],
            "incomplete",
        )

    def test_smcheck_pass_requires_anchor_gate_and_every_sm_reached(self):
        output = (
            "suite=fp32 SMs=3 max clock=1410MHz blocks=6x512 smem=0 inject=none\n"
            "present SM ids (3): first [0, 3, 7] last [0, 3, 7]\n"
            "GATE PASS: CPU anchors on all SMs\n"
            "blocks checked per SM: min 2 max 4; never reached: []\n"
            "RESULT PASS suite=fp32: 3 SMs, 1 launches x456 steps + 2 anchor launches, 0 wrong words\n"
        )
        self.assertEqual(
            sm_health.parse_smcheck(output, 0, "fp32", [0, 3, 7])["status"],
            "pass-observed",
        )
        for changed in (
            output.replace("GATE PASS", "GATE FAIL"),
            output.replace("GATE PASS: CPU anchors on all SMs\n", ""),
            output.replace("never reached: []", "never reached: [7]"),
            output.replace("min 2 max 4", "min 0 max 4"),
            output.replace("min 2 max 4", "min 5 max 4"),
            output.replace(
                "blocks checked per SM: min 2 max 4; never reached: []\n", ""
            ),
        ):
            with self.subTest(changed=changed):
                self.assertEqual(
                    sm_health.parse_smcheck(changed, 0, "fp32", [0, 3, 7])["status"],
                    "incomplete",
                )

    def test_smcheck_failure_is_distinct_from_no_majority(self):
        prefix = "suite=fp32 SMs=3 max clock=1410MHz blocks=6x512 smem=0 inject=none\n"
        faulty = (
            prefix
            + "RESULT FAIL suite=fp32; bad blocks per SM: {7: 2}; no-majority launches 0\n"
        )
        unclear = (
            prefix
            + "RESULT FAIL suite=fp32; bad blocks per SM: {}; no-majority launches 4\n"
        )
        self.assertEqual(
            sm_health.parse_smcheck(faulty, 1, "fp32", [0, 3, 7])["status"],
            "arithmetic-failure-candidate",
        )
        self.assertEqual(
            sm_health.parse_smcheck(unclear, 1, "fp32", [0, 3, 7])["status"],
            "incomplete",
        )
        unvalidated = faulty.replace("fp32", "fp64")
        self.assertEqual(
            sm_health.parse_smcheck(unvalidated, 1, "fp64", [0, 3, 7])["status"],
            "unvalidated-suite-disagreement",
        )
        absent = faulty.replace("{7: 2}", "{8: 2}")
        mixed = faulty.replace("no-majority launches 0", "no-majority launches 1")
        self.assertEqual(
            sm_health.parse_smcheck(absent, 1, "fp32", [0, 3, 7])["status"],
            "incomplete",
        )
        self.assertEqual(
            sm_health.parse_smcheck(mixed, 1, "fp32", [0, 3, 7])["status"], "incomplete"
        )

    def test_nonfinite_power_endpoint_is_missing(self):
        self.assertIsNone(sm_health.parse_watts("nan"))
        self.assertIsNone(sm_health.parse_watts("inf"))
        self.assertIsNone(sm_health.parse_watts("-inf"))

    def test_stress_exit_zero_with_missed_id_is_incomplete(self):
        output = (
            "SMs=3 clock=1410MHz exec_timeout=0 blocks=6x512\n"
            "present SM ids (3): [0, 3, 7]\n"
            "STRESS set=all n=3 ids=[0, 3, 7] for 5s\n"
            "WARNING launch 1: no block reached SM ids [7]\n"
            "launch 1 ok, covered 2/3 target SMs\nEND set=all launches=1\n"
        )
        self.assertEqual(
            sm_health.parse_stress(output, 0, [0, 3, 7])["status"], "incomplete"
        )


class SMHealthCommandTests(unittest.TestCase):
    def test_inventory_failure_after_first_card_preserves_partial_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            uuids = (
                "GPU-01234567-89ab-cdef-0123-456789abcdef",
                "GPU-fedcba98-7654-3210-fedc-ba9876543210",
            )
            for bdf in ("0000:03:00.0", "0000:04:00.0"):
                pci = root / "sysfs" / bdf
                pci.mkdir(parents=True)
                (pci / "vendor").write_text("0x10de\n")
                (pci / "device").write_text("0x20c2\n")
            counter = root / "queries"
            smi = root / "nvidia-smi"
            smi.write_text(
                "#!/usr/bin/env python3\n"
                "from pathlib import Path\n"
                f"p = Path({str(counter)!r})\n"
                "n = int(p.read_text()) + 1 if p.exists() else 1\n"
                "p.write_text(str(n))\n"
                "if n == 4: raise SystemExit(1)\n"
                f"print('00000000:03:00.0, {uuids[0]}, CMP 170HX, 150.00, 50.00')\n"
                f"print('00000000:04:00.0, {uuids[1]}, CMP 170HX, 150.00, 50.00')\n"
            )
            smi.chmod(0o755)
            stress = root / "smstress.py"
            stress.write_text(
                "print('SMs=1 clock=1410MHz exec_timeout=0 blocks=2x512')\n"
                "print('present SM ids (1): [3]')\n"
            )
            check = root / "smcheck.py"
            check.write_text(
                "import sys\n"
                "print('suite=fp32 SMs=1 max clock=1410MHz blocks=2x512 smem=0 inject=none')\n"
                "print('present SM ids (1): first [3] last [3]')\n"
                "print('GATE PASS: CPU anchors on all SMs')\n"
                "print('blocks checked per SM: min 2 max 4; never reached: []')\n"
                "print('RESULT PASS suite=fp32: 1 SMs, 1 launches x100 steps + 1 anchor launches, 0 wrong words')\n"
            )
            report_path = root / "partial.json"
            command = [
                sys.executable,
                str(REPO / "170HX-XRAY.py"),
                "sm-health",
                "--smcheck",
                str(check),
                "--smstress",
                str(stress),
                "--smcheck-sha256",
                hashlib.sha256(check.read_bytes()).hexdigest(),
                "--smstress-sha256",
                hashlib.sha256(stress.read_bytes()).hexdigest(),
                "--all-targets",
                "--suite",
                "fp32",
                "--seconds",
                "1",
                "--nvidia-smi",
                str(smi),
                "--sysfs-root",
                str(root / "sysfs"),
                "--output",
                str(report_path),
            ]
            proc = subprocess.run(
                command, capture_output=True, text=True, timeout=30, check=False
            )
            self.assertEqual(proc.returncode, 1, proc.stderr)
            report = json.loads(report_path.read_text())
            self.assertEqual(report["inventory_status"], "partial-query-failure")
            self.assertEqual(len(report["cards"]), 2)
            self.assertEqual(report["cards"][0]["status"], "error")
            self.assertEqual(
                report["cards"][1]["status"], "incomplete-unreviewed-source"
            )
            self.assertEqual(
                report["cards"][0]["observations"][-1]["parsed"]["status"], "error"
            )

    def test_nonfinite_durations_fail_before_any_script_runs(self):
        for flag, value in (
            ("--seconds", "nan"),
            ("--stress-seconds", "inf"),
            ("--query-timeout", "-inf"),
        ):
            with self.subTest(flag=flag):
                command = [
                    sys.executable,
                    str(REPO / "170HX-XRAY.py"),
                    "sm-health",
                    "--smcheck",
                    "/missing/smcheck.py",
                    "--smstress",
                    "/missing/smstress.py",
                    "--bdf",
                    "0000:03:00.0",
                    flag,
                    value,
                ]
                proc = subprocess.run(
                    command, capture_output=True, text=True, timeout=10, check=False
                )
                self.assertEqual(proc.returncode, 2)
                self.assertIn("error:", proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)

    def test_missing_and_mismatched_hashes_fail_before_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "stub.py"
            script.write_text("raise RuntimeError('must never execute')\n")
            common = [
                sys.executable,
                str(REPO / "170HX-XRAY.py"),
                "sm-health",
                "--smcheck",
                str(script),
                "--smstress",
                str(script),
                "--bdf",
                "0000:03:00.0",
                "--nvidia-smi",
                "/missing/nvidia-smi",
            ]
            mismatched = subprocess.run(
                common, capture_output=True, text=True, timeout=10, check=False
            )
            self.assertEqual(mismatched.returncode, 2)
            self.assertIn("SHA-256 mismatch", mismatched.stderr)
            self.assertNotIn("must never execute", mismatched.stderr)
            absent = subprocess.run(
                common[:4] + ["/missing/smcheck.py"] + common[5:],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            self.assertEqual(absent.returncode, 2)
            self.assertIn("error:", absent.stderr)
            self.assertNotIn("Traceback", absent.stderr)

    def test_exact_card_command_and_output_are_bound(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bdf = "0000:03:00.0"
            pci = root / "sysfs" / bdf
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x10de\n")
            (pci / "device").write_text("0x20c2\n")
            uuid = "GPU-01234567-89ab-cdef-0123-456789abcdef"
            smi = root / "nvidia-smi"
            smi.write_text(
                "#!/usr/bin/env python3\nprint('00000000:03:00.0, "
                + uuid
                + ", CMP 170HX, 150.00, 50.00')\n"
            )
            smi.chmod(0o755)
            stress = root / "smstress.py"
            stress.write_text(
                "import os, sys\n"
                "assert os.environ['CUDA_VISIBLE_DEVICES'] == '" + uuid + "'\n"
                "print('SMs=3 clock=1410MHz exec_timeout=0 blocks=6x512')\n"
                "print('present SM ids (3): [0, 3, 7]')\n"
                "if sys.argv[1] == 'run':\n"
                "    print('STRESS set=all n=3 ids=[0, 3, 7] for 1s')\n"
                "    print('launch 1 ok, covered 3/3 target SMs')\n"
                "    print('END set=all launches=1')\n"
            )
            check = root / "smcheck.py"
            check.write_text(
                "import os, sys\n"
                "assert os.environ['CUDA_VISIBLE_DEVICES'] == '" + uuid + "'\n"
                "print('suite=fp32 SMs=3 max clock=1410MHz blocks=6x512 smem=0 inject=none')\n"
                "print('present SM ids (3): first [0, 3, 7] last [0, 3, 7]')\n"
                "print('GATE PASS: CPU anchors on all SMs')\n"
                "print('blocks checked per SM: min 2 max 4; never reached: []')\n"
                "print('RESULT PASS suite=fp32: 3 SMs, 1 launches x456 steps + 1 anchor launches, 0 wrong words')\n"
            )
            report_path = root / "report.json"
            command = [
                sys.executable,
                str(REPO / "170HX-XRAY.py"),
                "sm-health",
                "--smcheck",
                str(check),
                "--smstress",
                str(stress),
                "--smcheck-sha256",
                hashlib.sha256(check.read_bytes()).hexdigest(),
                "--smstress-sha256",
                hashlib.sha256(stress.read_bytes()).hexdigest(),
                "--bdf",
                bdf,
                "--suite",
                "fp32",
                "--seconds",
                "1",
                "--stress-seconds",
                "1",
                "--nvidia-smi",
                str(smi),
                "--sysfs-root",
                str(root / "sysfs"),
                "--output",
                str(report_path),
            ]
            proc = subprocess.run(
                command, capture_output=True, text=True, timeout=30, check=False
            )
            self.assertEqual(proc.returncode, 1, proc.stderr)
            report = json.loads(report_path.read_text())
            card = report["cards"][0]
            self.assertEqual(card["status"], "incomplete-unreviewed-source")
            self.assertEqual(report["script_provenance"], "user-supplied-unreviewed")
            self.assertEqual(
                card["observations"][0]["parsed"]["observed_ids"], [0, 3, 7]
            )
            self.assertEqual(
                card["observations"][1]["parsed"]["status"], "pass-observed"
            )
            self.assertEqual(
                card["observations"][2]["parsed"]["status"], "completed-observed"
            )
            self.assertEqual(
                card["observations"][1]["power_before_endpoint"]["limit_w"], 150.0
            )
            self.assertEqual(
                report["scripts"]["smcheck"]["sha256"],
                hashlib.sha256(check.read_bytes()).hexdigest(),
            )
            self.assertEqual(
                report["scripts"]["smcheck"]["executed_copy_sha256"],
                report["scripts"]["smcheck"]["sha256"],
            )
            self.assertNotEqual(card["observations"][1]["argv"][3], str(check))
            self.assertFalse(Path(card["observations"][1]["argv"][3]).exists())


if __name__ == "__main__":
    unittest.main()
