# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline observation must never promote missing or stateful evidence."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import xray_console_observation as obs
from xray_console_compat import (
    P2P_HEADER,
    TRAP13_DATA,
    TRAP13_HEADER,
)


def sample_capture(header: int = TRAP13_HEADER,
                   data: int = TRAP13_DATA) -> dict[str, Any]:
    rows = [0] * 512
    rows[488:490] = [header, data]
    return {
        "card": {"domain_bdf": "0000:01:00.0"},
        "physical_rows": {
            "available": True, "coherent": True,
            "rows": rows, "passes": [rows[:], rows[:]],
            "certification": {
                "available": True,
                "two_passes_in_one_helper_serialized_ioctl_transaction": True,
                "software_iff_redirection_excluded": True,
            },
        },
        "registers": {
            "STATUS_OPT_GPC": {"status": "ok", "raw": "0x01"},
            **{f"STATUS_OPT_TPC_GPC{n}": {"status": "ok", "raw": "0x00"}
               for n in range(8)},
            "FBPA00_CFG1": {"status": "ok", "raw": "0x02449000"},
        },
    }


class ConsoleObservationTests(unittest.TestCase):
    def test_exact_factory_and_burned_pattern_are_observations_only(self) -> None:
        factory = obs.review_card(sample_capture())
        self.assertEqual(factory["startup_p2p"]["p2p_state"], "factory-pattern-observed")
        self.assertEqual(factory["startup_p2p"]["startup_rows_present"], 24)
        self.assertTrue(factory["startup_p2p"]["certified_two_pass_physical_view"])
        burned = obs.review_card(sample_capture(P2P_HEADER, 0xFFFFFFFF))
        self.assertEqual(burned["startup_p2p"]["p2p_state"], "burned-pattern-observed")
        self.assertEqual(burned["startup_p2p"]["p2p_rows"], [488, 489])
        self.assertFalse(burned["execution_authorized"])

    def test_missing_tail_or_incoherent_passes_are_not_certified(self) -> None:
        capture = sample_capture()
        capture["physical_rows"]["rows"] = capture["physical_rows"]["rows"][:488]
        incomplete = obs.review_startup_p2p(capture)
        self.assertEqual(incomplete["p2p_state"], "undetermined")
        self.assertEqual(incomplete["startup_rows_present"], 0)
        self.assertFalse(incomplete["certified_two_pass_physical_view"])
        partial = sample_capture()
        partial["physical_rows"]["rows"] = partial["physical_rows"]["rows"][:488]
        partial["physical_rows"]["passes"] = [
            partial["physical_rows"]["rows"][:] for _ in range(2)
        ]
        partial_result = obs.review_startup_p2p(partial)
        self.assertFalse(partial_result["certified_two_pass_physical_view"])
        self.assertFalse(partial_result["complete_main"])
        extra = sample_capture()
        extra["physical_rows"]["rows"] = {
            **{str(i): word for i, word in enumerate(extra["physical_rows"]["rows"])},
            "unparsed-extra": "0",
        }
        extra_result = obs.review_startup_p2p(extra)
        self.assertFalse(extra_result["certified_two_pass_physical_view"])
        extra_pass = sample_capture()
        extra_pass["physical_rows"]["passes"].append(
            extra_pass["physical_rows"]["rows"][:]
        )
        self.assertFalse(
            obs.review_startup_p2p(extra_pass)["certified_two_pass_physical_view"]
        )
        capture = sample_capture()
        capture["physical_rows"]["passes"][1][488] ^= 1
        incoherent = obs.review_startup_p2p(capture)
        self.assertFalse(incoherent["certified_two_pass_physical_view"])
        self.assertEqual(incoherent["p2p_state"], "undetermined")

    def test_console_split_tail_counts_but_has_no_xray_certification(self) -> None:
        capture = sample_capture()
        rows = capture["physical_rows"]["rows"]
        split = {"rows": {str(i): rows[i] for i in range(488)},
                 "tail_rows": {str(i): rows[i] for i in range(488, 512)}}
        result = obs.review_startup_p2p(split)
        self.assertTrue(result["complete_main"])
        self.assertEqual(result["rows_present"], 512)
        self.assertFalse(result["certified_two_pass_physical_view"])

    def test_sm_count_excludes_disabled_gpc_and_labels_pes_uncertainty(self) -> None:
        capture = sample_capture()
        result = obs.review_sm_count(capture)
        self.assertEqual(result["raw_tpc_only_sm_count"], 128)
        self.assertEqual(result["effective_sm_count"], 112)
        self.assertEqual(result["status"], "tpc-gpc-estimate")
        capture["ga100_topology_analysis"] = {
            "invariant_violations": [],
            "compute": {"layers": {"effective": {"assessable": True, "sms": 112}}},
        }
        self.assertEqual(obs.review_sm_count(capture)["status"], "cross-checked-effective-count")
        capture["ga100_topology_analysis"]["compute"]["layers"]["effective"]["sms"] = 110
        self.assertEqual(obs.review_sm_count(capture)["status"], "disagreement")
        capture["registers"]["STATUS_OPT_TPC_GPC3"]["raw"] = "0xbadf0000"
        self.assertEqual(obs.review_sm_count(capture)["status"], "unavailable")

    def test_temperature_requires_explicit_stateful_samples(self) -> None:
        capture = sample_capture()
        self.assertEqual(obs.review_stack_temperatures(capture)["status"], "not-sampled")
        raw: dict[str, Any] = {"registers": {"FBPA00_I1500_DATA": "0x2d000000"}}
        self.assertEqual(obs.review_stack_temperatures(capture, raw)["status"], "not-sampled")
        raw["access_level"] = "stateful-maintenance"
        raw["domain_bdf"] = "0000:02:00.0"
        self.assertEqual(obs.review_stack_temperatures(capture, raw)["status"], "identity-mismatch")
        raw["domain_bdf"] = "0000:01:00.0"
        checked = obs.review_stack_temperatures(capture, raw)
        self.assertEqual(checked["stacks"][0]["sample"]["temperature_c_candidate"], 45)
        self.assertIsNone(checked["stacks"][1]["sample"])

    def test_cli_multi_card_offline_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "capture.json"
            source.write_text(json.dumps({"cards": [sample_capture(), sample_capture()]}),
                              encoding="utf-8")
            run = subprocess.run(
                [sys.executable, str(ROOT / "xray_console_observation.py"),
                 "--input", str(source)],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            parsed = json.loads(run.stdout)
            self.assertEqual(len(parsed["cards"]), 2)
            self.assertFalse(parsed["execution_authorized"])

    def test_serialized_helper_capture_attaches_offline_view(self) -> None:
        spec = importlib.util.spec_from_file_location("xray_console_observation_attach_test",
                                                   ROOT / "170HX-XRAY.py")
        assert spec is not None and spec.loader is not None
        xray = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(xray)
        capture = sample_capture()
        rows = [f"0x{value:08x}" for value in capture["physical_rows"]["rows"]]
        main = {"passes": [rows, rows[:]], "pass_hashes": ["a", "a"],
                "coherent": True, "driver_bound_at_entry": False,
                "counts_complete": True, "operational_writes_issued": 0,
                "cmd_read_commands_issued": 1024,
                "completed_data_reads_lower_bound": 1024}
        rir = {"passes": [["0x00000000"] * 8] * 2,
               "pass_hashes": ["b", "b"], "coherent": True,
               "driver_bound_at_entry": False, "debug_restored": True,
               "counts_complete": True, "operational_writes_issued": 0,
               "cmd_read_commands_issued": 16,
               "completed_data_reads_lower_bound": 16}

        class FakeHelper:
            def dump(self, _bdf: str, kind: int,
                     allow_bound: bool = False) -> dict[str, Any]:
                self.last_allow_bound = allow_bound
                return main if kind == xray.XRAY_DUMP_MAIN else rir

        provenance = {"software_iff_redirection_excluded": True,
                      "physical_iff_interval_observation": None,
                      "controller_iff_interval_observation": None}
        captured = {"registers": capture["registers"]}
        with patch.object(xray, "_helper_dump_available", return_value=True), \
             patch.object(xray, "_helper_software_iff_provenance", return_value=provenance):
            xray.attach_serialized_helper_dumps(
                captured, FakeHelper(), {"domain_bdf": "0000:01:00.0"},
                SimpleNamespace(allow_bound_controller=False, fuseless_start=None),
            )
        view = captured["console_observation"]
        self.assertEqual(view["startup_p2p"]["p2p_state"], "factory-pattern-observed")
        self.assertEqual(view["sm_count"]["effective_sm_count"], 112)
        self.assertTrue(view["startup_p2p"]["certified_two_pass_physical_view"])


if __name__ == "__main__":
    unittest.main()
