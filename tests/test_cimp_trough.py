# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline source replay, terminal refusal and VRM mapping boundary checks."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import xray_cimp_trough as cimp


def document(mode="trough", count=0):
    return {
        "schema": cimp.SCHEMA, "mode": mode, "min_v_mv": 338, "max_v_mv": 450,
        "allow_overlap": True, "has_trace": False, "seed": 42,
        "bindings": {"board_profile_sha256": "1" * 64,
                     "vrm_profile_sha256": "2" * 64, "firmware_sha256": "3" * 64},
        "observations": [observation() for _ in range(count)],
    }


def observation(outcome="under"):
    return {"outcome": outcome, "crc": 0x55, "gfw": 0xFF, "is_first": False,
            "sent0": False, "latched": False, "trace_summary": None}


class CimpTroughTests(unittest.TestCase):
    def test_exact_pinned_source_hashes(self):
        self.assertEqual(len(cimp.verify_vendor()), 2)

    def test_replay_deterministic_for_both_algorithms(self):
        for mode in ("trough", "turbo", "slow", "overlap"):
            with self.subTest(mode=mode):
                result = cimp.replay(document(mode, 64))
                self.assertEqual(result, cimp.replay(document(mode, 64)))
                self.assertFalse(result["authority"]["eligible_to_burn"])
                self.assertEqual(result["authority"]["writes_performed"], 0)
                self.assertEqual(len(result["events"]), 64)

    def test_native_fast3d_out_of_bound_delay_is_refused(self):
        # Native fast3d explores up to 420 us although native bench BOUNDS caps
        # delay at 400. Preserve the source algorithm, refuse the invalid output.
        with self.assertRaisesRegex(cimp.CimpStrategyError, "delay_us 420"):
            cimp.replay(document("fast3d", 64))

    def test_terminal_state_has_no_next_candidate(self):
        for outcome in ("goldilocks", "partial", "poisoned", "lost", "over"):
            doc = document(count=1)
            doc["observations"][0]["outcome"] = outcome
            result = cimp.replay(doc)
            self.assertIsNone(result["next_offline_candidate"])
            doc["observations"].append(observation())
            with self.assertRaises(cimp.CimpStrategyError):
                cimp.replay(doc)

    def test_budget_and_strict_types(self):
        for field, bad in (("seed", True), ("min_v_mv", float("nan")),
                           ("max_v_mv", 451), ("allow_overlap", 1)):
            doc = document()
            doc[field] = bad
            with self.assertRaises(cimp.CimpStrategyError):
                cimp.replay(doc)
        with self.assertRaises(cimp.CimpStrategyError):
            cimp.replay(document(count=513))
        doc = document()
        doc["state"] = {}
        with self.assertRaises(cimp.CimpStrategyError):
            cimp.replay(doc)

    def test_trace_first_shot_excluded(self):
        doc = document(count=1)
        doc["has_trace"] = True
        doc["observations"][0].update(
            trace_summary={"n": 100, "base_mv": 788, "trough_mv": 320}, is_first=True
        )
        self.assertIsNone(cimp.replay(doc)["state"]["d_card_mv"])

    def test_upstream_dec23_overlap_lost_not_hot_and_pass_budget(self):
        planner = cimp.trough.TroughPlanner(allow_overlap=True)
        planner._build_overlap_queue()
        for _ in range(24):
            if planner.phase != "overlap_sweep":
                break
            shot = planner.next_shot()
            planner.record(shot, "lost")
        self.assertEqual(planner.phase, "fast_fallback")
        self.assertEqual(planner.overlap_pass_hot, 0)
        self.assertEqual(sum(v["hot"] for v in planner.overlap_v_stats.values()), 0)

    def test_upstream_dec23_no_cliff_avoids_overlap(self):
        planner = cimp.trough.TroughPlanner(allow_overlap=True)
        planner.slow_queue = []
        planner.phase = "slow_cliff"
        planner.next_shot()
        self.assertEqual(planner.phase, "fast_fallback")

    def test_short_mid_bands_and_timing_order(self):
        planner = cimp.trough.TroughPlanner(allow_overlap=True)
        planner.cliff_v = 381
        planner._enter_fallback("test")
        bands = [x[0] for x in planner.fallback_queue]
        self.assertIn("slow_short", bands)
        self.assertIn("slow_mid", bands)
        self.assertNotIn(394, cimp.strategy_catalog()["slow_untraced_vids_mv"])
        self.assertEqual(cimp.strategy_catalog()["slow_edge_tds_us"], [60, 58, 56, 59, 61, 57, 53])

    def test_hold_label_does_not_replace_raw_values(self):
        self.assertEqual(cimp.classify_hold_line(">>> STALL DSOV0 HELD [crc55_full_mask]"), "partial_hold")
        self.assertEqual(cimp.classify_hold_line(">>> STALL DSOV0 HELD CRC=0x55 PLM=0xffffffff"), "partial_hold")
        self.assertEqual(cimp.classify_hold_line(">>> GOLDILOCKS HELD CRC=0x55 PLM=0xffffffff"), "goldilocks_candidate")
        self.assertEqual(cimp.classify_hold_line(">>> PARTIAL HELD CRC=0x55 PLM=0x00000000"), "partial_hold")
        self.assertEqual(cimp.classify_hold_line(">>> STALL DSOV0 HELD MISTIMED CRC=0x55 PLM=0xffffffff"), "unqualified")

    def test_mapping_does_not_invent_new_profile_bits(self):
        report = cimp.vrm_mapping_catalog()
        self.assertEqual(len(report["profile_words"]), 6)
        self.assertEqual(report["new_profile_bitfields_since_dec20"], [])
        self.assertTrue(all(x["bitfield_semantics_confidence_percent"] == 0
                            for x in report["profile_words"]))

    def test_cli_catalog_is_available_outside_repository(self):
        root = Path(__file__).resolve().parents[1]
        process = subprocess.run(
            [sys.executable, "-B", str(root / "tools/170hx_glitch_campaign.py"), "cimp-catalog"],
            cwd="/tmp", capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(process.stdout)["strategies"]["source_commit"], cimp.SOURCE_COMMIT)

    def test_cli_replay_and_output_no_overwrite(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            source, output = path / "replay.json", path / "result.json"
            source.write_text(json.dumps(document(count=5)), encoding="utf-8")
            command = [sys.executable, "-B", str(root / "tools/170hx_glitch_campaign.py"),
                       "cimp-trough-replay", str(source), "--output", str(output)]
            subprocess.run(command, cwd=temporary, check=True, capture_output=True)
            result = json.loads(output.read_text())
            self.assertEqual(len(result["events"]), 5)
            self.assertEqual(result["authority"]["writes_performed"], 0)
            original = output.read_bytes()
            second = subprocess.run(command, cwd=temporary, check=False, capture_output=True)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(output.read_bytes(), original)

    def test_source_boundary_no_transport_import(self):
        # Source-only package loading must not resolve a bench's vfi_common.
        root = Path(cimp.__file__).parent / "third_party/cimp_hunter_5ae5a44"
        raw = (root / "adaptive_sampler.py").read_text()
        self.assertNotIn("from vfi_common import", raw)
        self.assertNotIn("sys.path.insert", raw)
        with mock.patch("builtins.open", side_effect=AssertionError("unexpected open")):
            result = cimp.strategy_catalog()
        self.assertFalse(result["live_transport_present"])


if __name__ == "__main__":
    unittest.main()
