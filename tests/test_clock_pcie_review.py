# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline source-sequence and prerequisite tests; no hardware is touched."""

from __future__ import annotations

import copy
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from xray_clock_pcie_review import (
    E1_STEPS,
    VolatileReviewError,
    review_cimp_e1,
    review_cimp_retrain,
    review_memory_pll,
)


def identity() -> dict[str, Any]:
    return {"bdf": "0000:05:00.0", "vendor_id": 0x10DE,
            "device_id": 0x20C2, "subsystem_vendor_id": 0x10DE,
            "subsystem_device_id": 0x1585, "uuid": "GPU-12345678"}


def pcie(*, retrain: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {
        "root_bdf": "0000:00:01.0", "driver_bound": True,
        "compute_process_count": 0, "endpoint_lnksta": 0x103,
        "root_lnksta": 0x103, "endpoint_aer_ue": 0,
        "root_aer_ue": 0, "xid_count": 0,
    }
    if retrain:
        result.update({"endpoint_lnkcap": 4, "endpoint_lnkcap2": 0x10,
                       "root_lnkcap2": 0x10})
    return result


def e1_observation() -> dict[str, Any]:
    regs = {f"0x{offset:06x}": 0 for _, offset, _, _ in E1_STEPS}
    regs["0x82057c"] = 0
    regs["0x820084"] = 1
    return {"schema": "170hx-xray-cimp-e1-observation-v1",
            "identity": identity(), "pcie": pcie(), "registers": regs}


class MemoryPllReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.obs: dict[str, Any] = {
            "schema": "170hx-xray-memory-pll-observation-v1",
            "identity": identity(),
            "memory_pll": {"lock": 0xFFFFFFFF, "configuration": 0x20,
                           "coefficient": 0x12343800,
                           "stock_multiplier": 56, "target_multiplier": 60},
        }

    def test_exact_broadcast_coefficient_and_fence(self) -> None:
        result = review_memory_pll(self.obs)
        candidate = result["candidate"]
        self.assertIsNotNone(candidate)
        self.assertEqual(candidate["write"], {
            "name": "PLL_COEFF_ALL", "offset": 0x98BC98,
            "value": 0x12343C00, "width_bits": 32})
        self.assertEqual(candidate["fence"]["offset"], 0x1211FC)
        self.assertEqual(candidate["poll"]["reads_before_timed_poll"], 500)
        self.assertEqual(candidate["readback"]["offset"], 0x903C98)
        self.assertFalse(result["execution_eligible"])
        self.assertFalse(result["hardware_access"])
        self.assertIn("unmeasured", result["source_cross_check_warning"])

    def test_closed_lock_has_no_write_candidate(self) -> None:
        self.obs["memory_pll"]["lock"] = 0
        result = review_memory_pll(self.obs)
        self.assertIsNone(result["candidate"])
        self.assertFalse(result["source_reports_writable"])

    def test_source_all_ones_lock_still_needs_sane_cfg_coeff(self) -> None:
        self.obs["memory_pll"]["lock"] = 0xFFFFFFFF
        self.obs["memory_pll"]["configuration"] = 0xFFFFFFFF
        with self.assertRaises(VolatileReviewError):
            review_memory_pll(self.obs)

    def test_bad_or_unstable_capture_refused(self) -> None:
        for key, value in (("configuration", 0xFFFFFFFF),
                           ("configuration", 0), ("coefficient", 0),
                           ("coefficient", 0xBADF1020)):
            with self.subTest(key=key, value=value):
                obs = copy.deepcopy(self.obs)
                obs["memory_pll"][key] = value
                with self.assertRaises(VolatileReviewError):
                    review_memory_pll(obs)

    def test_nonstandard_link_width_is_not_a_gen4_candidate(self) -> None:
        obs = e1_observation()
        obs["pcie"]["endpoint_lnksta"] = (31 << 4) | 3
        with self.assertRaisesRegex(VolatileReviewError, "link speed or width"):
            review_cimp_e1(obs)

    def test_stock_and_source_ceiling_enforced(self) -> None:
        for target in (55, 81, -1, True):
            with self.subTest(target=target):
                obs = copy.deepcopy(self.obs)
                obs["memory_pll"]["target_multiplier"] = target
                with self.assertRaises(VolatileReviewError):
                    review_memory_pll(obs)

    def test_v2_selects_live_nonzero_partition(self) -> None:
        parts = [{"index": i, "lock": 0, "configuration": 0,
                  "coefficient": 0xBADF0000} for i in range(24)]
        parts[5] = {"index": 5, "lock": 0xFFFFFFFF,
                    "configuration": 0x20, "coefficient": 0x12343800}
        obs = copy.deepcopy(self.obs)
        obs["schema"] = "170hx-xray-memory-pll-observation-v2"
        obs["memory_pll"] = {"partitions": parts, "stock_multiplier": 56,
                             "target_multiplier": 60}
        result = review_memory_pll(obs)
        self.assertEqual(result["snapshot"]["selected_partition"], 5)
        self.assertEqual(result["snapshot"]["observed_partitions"], 24)
        self.assertFalse(result["snapshot"]["legacy_partition0_only"])
        self.assertEqual(result["candidate"]["poll"]["offset"],
                         0x903C90 + 5 * 0x4000)
        self.assertEqual(result["candidate"]["readback"]["offset"],
                         0x903C98 + 5 * 0x4000)

        conflicting = copy.deepcopy(obs)
        conflicting["memory_pll"]["partitions"][6] = {
            "index": 6, "lock": 0xFFFFFFFF, "configuration": 0x20,
            "coefficient": 0x12343900}
        with self.assertRaisesRegex(VolatileReviewError, "disagree"):
            review_memory_pll(conflicting)

        incomplete = copy.deepcopy(obs)
        incomplete["memory_pll"]["partitions"].pop()
        with self.assertRaisesRegex(VolatileReviewError, "all 24"):
            review_memory_pll(incomplete)


class CimpE1ReviewTest(unittest.TestCase):
    def test_seven_ordered_masked_steps(self) -> None:
        result = review_cimp_e1(e1_observation())
        steps = result["ordered_steps"]
        self.assertEqual([step["offset"] for step in steps],
                         [0x88610, 0x8841C, 0x8C2C0, 0x88CE4,
                          0x88CE0, 0x8C1C0, 0x8C040])
        self.assertEqual([step["after"] for step in steps],
                         [0x1001, 0x2800, 0, 0x14, 6, 0x40000, 0])
        self.assertTrue(all(step["mandatory_stop_if_readback_differs"]
                            for step in steps))
        self.assertFalse(result["execution_eligible"])
        self.assertIn("readback mismatch", result["source_gap"])

    def test_masks_preserve_unrelated_bits(self) -> None:
        obs = e1_observation()
        obs["registers"]["0x08841c"] = 0xF0001111
        obs["registers"]["0x08c040"] = 0x00FABCDE
        result = review_cimp_e1(obs)
        self.assertEqual(result["ordered_steps"][1]["after"],
                         (0xF0001111 | 0x2800) & ~0xC0005000)
        self.assertEqual(result["ordered_steps"][6]["after"],
                         0x00FABCDE & ~0x000C0000)

    def test_all_transforms_match_pinned_cimp_expressions(self) -> None:
        rng = random.Random(0xE1)
        cya_clear = (1 << 0) | (1 << 2) | (1 << 3) | (1 << 13) | (1 << 23)
        formulas = (
            lambda v: v | 0x1001,
            lambda v: (v | (1 << 11) | (1 << 13)) &
            ~((1 << 12) | (1 << 14) | 0xC0000000) & 0xFFFFFFFF,
            lambda v: v & ~cya_clear & 0xFFFFFFFF,
            lambda v: (v & ~0xFF) | 0x14,
            lambda v: (v & ~0x3F) | 0x06,
            lambda v: (v & ~0x000F0000) | (4 << 16),
            lambda v: v & ~0x000C0000 & 0xFFFFFFFF,
        )
        for _ in range(32):
            obs = e1_observation()
            old_values = []
            for _, offset, _, _ in E1_STEPS:
                value = rng.getrandbits(32) & 0x7FFFFFFF
                obs["registers"][f"0x{offset:06x}"] = value
                old_values.append(value)
            steps = review_cimp_e1(obs)["ordered_steps"]
            self.assertEqual([step["after"] for step in steps],
                             [formula(value) for formula, value in
                              zip(formulas, old_values)])

    def test_gen23_gate_and_wrong_identity_refused(self) -> None:
        for change in ("gen23", "device", "dsov"):
            with self.subTest(change=change):
                obs = e1_observation()
                if change == "gen23":
                    obs["registers"]["0x82057c"] = 1
                elif change == "device":
                    obs["identity"]["device_id"] = 0x2082
                else:
                    obs["registers"]["0x820084"] = 0
                with self.assertRaises(VolatileReviewError):
                    review_cimp_e1(obs)

    def test_link_owner_and_poisoned_read_refused(self) -> None:
        variants = (lambda d: d["pcie"].update(endpoint_lnksta=0x102),
                    lambda d: d["pcie"].update(root_lnksta=0x83),
                    lambda d: d["pcie"].update(driver_bound=False),
                    lambda d: d["pcie"].update(compute_process_count=1),
                    lambda d: d["registers"].update({"0x088610": 0xBADF1020}))
        for mutate in variants:
            obs = e1_observation()
            mutate(obs)
            with self.assertRaises(VolatileReviewError):
                review_cimp_e1(obs)

    def test_no_missing_block_to_zero(self) -> None:
        obs = e1_observation()
        del obs["registers"]["0x088610"]
        with self.assertRaisesRegex(VolatileReviewError, "missing"):
            review_cimp_e1(obs)


class CimpRetrainReviewTest(unittest.TestCase):
    def observation(self) -> dict[str, Any]:
        return {"schema": "170hx-xray-cimp-retrain-observation-v1",
                "identity": identity(), "pcie": pcie(retrain=True)}

    def test_order_and_single_attempt(self) -> None:
        result = review_cimp_retrain(self.observation())
        steps = result["ordered_steps"]
        self.assertEqual([(step["target"], step["offset_in_cap"],
                           step["mask"], step["value"]) for step in steps], [
                               ("0000:00:01.0", 0x30, 0xF, 4),
                               ("0000:05:00.0", 0x30, 0xF, 4),
                               ("0000:00:01.0", 0x10, 0x20, 0x20)])
        self.assertEqual(result["settle_seconds"], 60)
        self.assertIn("do not retrain again", result["on_failure"])

    def test_requires_fresh_post_e1_gen4_capability(self) -> None:
        for key, value in (("endpoint_lnkcap", 3),
                           ("endpoint_lnkcap2", 0), ("root_lnkcap2", 0)):
            with self.subTest(key=key):
                obs = self.observation()
                obs["pcie"][key] = value
                with self.assertRaises(VolatileReviewError):
                    review_cimp_retrain(obs)


class CliTest(unittest.TestCase):
    def test_cli_writes_new_review_json_and_never_overwrites(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp) / "input.json"
            out = Path(tmp) / "plan.json"
            inp.write_text(json.dumps(e1_observation()), encoding="utf-8")
            args = [sys.executable, str(project / "xray_clock_pcie_review.py"),
                    "cimp-e1", "--input", str(inp), "--output", str(out)]
            first = subprocess.run(args, capture_output=True, text=True, check=False)
            self.assertEqual(first.returncode, 0, first.stderr)
            result = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse(result["write_authorized"])
            second = subprocess.run(args, capture_output=True, text=True, check=False)
            self.assertEqual(second.returncode, 2)

    def test_maintenance_dispatch_is_review_only(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp) / "input.json"
            inp.write_text(json.dumps(e1_observation()), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, str(project / "xray_live_maintenance.py"),
                 "pcie-e1-review", "--input", str(inp)],
                capture_output=True, text=True, check=False)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertFalse(json.loads(run.stdout)["execution_eligible"])


if __name__ == "__main__":
    unittest.main()
