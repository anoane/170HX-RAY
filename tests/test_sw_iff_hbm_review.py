# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline HBM SW-IFF review boundaries and mask arithmetic."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto
import xray_storage_planes as storage
import xray_sw_iff_hbm_review as review


def _hex(value: int) -> str:
    return f"0x{value:08x}"


def _fixture() -> dict:
    main = [0xFFFFFFFF] * storage.MAIN_ROWS
    rir = [0] * storage.RIR_ROWS
    stock = []
    for index in range(10):
        address = 0x00820080 + 4 * index
        stock.extend([((address >> 2) << 6) | 0x3D, index])
    main[488:508] = stock
    companion = 0x00C0330C
    options = {
        "OPT_FBP_DISABLE": 0x852,
        "OPT_FBPA_DISABLE": companion,
        "OPT_FBIO_DISABLE": companion,
        "OPT_ROP_L2_DISABLE": companion,
        "OPT_FBP_DEFECTIVE": 0x852,
        "OPT_FBPA_DEFECTIVE": companion,
        "OPT_FBIO_DEFECTIVE": companion,
        "OPT_ROP_L2_DEFECTIVE": companion,
    }
    return {
        "schema": review.REQUEST_SCHEMA,
        "card": {"card_identity_sha256": "1" * 64, "board_identity_sha256": "2" * 64},
        "baseline": {
            "main_words": list(map(_hex, main)),
            "rir_words": list(map(_hex, rir)),
            "iff": {
                "fuseless_start": 222,
                "fuseless_end": 511,
                "active_start": 488,
                "active_last": 507,
                "live_start": 488,
                "live_last": 507,
                "image_sha256": storage.words_sha256(main),
                "suffix_sha256": storage.words_sha256(main[488:512]),
                "source": "synthetic-complete-capture",
                "sw_override_active": False,
                "sw_fusing_active": False,
            },
            "stock_iff_words": list(map(_hex, stock)),
            "option_registers": {name: _hex(value) for name, value in options.items()},
            "capture_id": "baseline-1",
            "gfw_boot": "0x000003ff",
            "status_opt_fbp": "0x00000852",
        },
        "selection": {
            "pair_id": "1-4",
            "fbp_mask": _hex(0x12),
            "companion_mask": _hex(0x30C),
        },
        "post_flr": None,
        "post_cold": None,
    }


def _flr_observation(request: dict, result: dict, gfw: str = "0x000003ff") -> dict:
    main = request["baseline"]["main_words"].copy()
    preview = result["swiff_preview"]
    main[preview["start"] : preview["last"] + 1] = preview["words"]
    return {
        "visible_swiff_image_words": main,
        "physical_main_words": request["baseline"]["main_words"],
        "rir_words": request["baseline"]["rir_words"],
        "iff_start": preview["start"],
        "iff_last": preview["last"],
        "option_registers": result["target_option_registers"],
        "gfw_boot": gfw,
        "status_opt_fbp": "0x00000840",
        "active_ltcs": 20,
        "mmu_lmr": "0x00000288",
        "capture_id": "flr-1",
        "card_identity_sha256": "1" * 64,
        "board_identity_sha256": "2" * 64,
    }


def _cold_observation(request: dict) -> dict:
    return {
        "main_words": request["baseline"]["main_words"],
        "rir_words": request["baseline"]["rir_words"],
        "option_registers": request["baseline"]["option_registers"],
        "capture_id": "cold-1",
        "card_identity_sha256": "1" * 64,
        "board_identity_sha256": "2" * 64,
        "iff_start": 488,
        "iff_last": 507,
        "en_sw_override": False,
        "iff_sw_fusing": False,
        "gfw_boot": "0x000003ff",
        "status_opt_fbp": "0x00000852",
    }


class TestHBMSWIFFReview(unittest.TestCase):
    def test_exact_eight_field_preview_and_theoretical_capacity(self) -> None:
        result = review.review(_fixture())
        self.assertEqual(
            result["target_option_registers"]["OPT_FBP_DISABLE"], "0x00000840"
        )
        self.assertEqual(
            result["target_option_registers"]["OPT_FBPA_DEFECTIVE"], "0x00c03000"
        )
        self.assertEqual(result["theoretical_hbm_gib"], 80)
        self.assertEqual(result["swiff_preview"]["word_count"], 38)
        self.assertEqual(result["swiff_preview"]["start"], 470)
        self.assertFalse(result["checks"]["post_flr_capture_submitted"])
        self.assertFalse(result["physical_validation_proven"])
        self.assertFalse(result["execution_authorized"])

    def test_consistent_observation_is_still_only_a_claim(self) -> None:
        request = _fixture()
        result = review.review(request)
        request["post_flr"] = _flr_observation(request, result)
        request["post_cold"] = _cold_observation(request)
        result = review.review(request)
        self.assertTrue(result["checks"]["post_flr_claim_consistent"])
        self.assertTrue(result["checks"]["post_flr_physical_main_submitted"])
        self.assertTrue(
            result["checks"]["post_flr_physical_main_unchanged_claim_consistent"]
        )
        self.assertTrue(result["checks"]["post_cold_restoration_claim_consistent"])
        self.assertFalse(result["physical_validation_proven"])

    def test_swapped_pair_masks_are_rejected(self) -> None:
        request = _fixture()
        request["selection"] = {
            "pair_id": "7-8",
            "fbp_mask": _hex(0x180),
            "companion_mask": _hex(0x003C0000),
        }
        with self.assertRaisesRegex(review.HBMReviewError, "companion_mask"):
            review.review(request)

    def test_partial_eight_register_set_is_rejected(self) -> None:
        request = _fixture()
        del request["baseline"]["option_registers"]["OPT_ROP_L2_DEFECTIVE"]
        with self.assertRaisesRegex(review.HBMReviewError, "exactly"):
            review.review(request)

    def test_companion_mismatch_and_stock_mismatch_are_rejected(self) -> None:
        request = _fixture()
        request["baseline"]["option_registers"]["OPT_FBIO_DISABLE"] = "0x00c03000"
        with self.assertRaisesRegex(review.HBMReviewError, "two-bit expansion"):
            review.review(request)
        request = _fixture()
        request["baseline"]["stock_iff_words"][0] = "0x00000000"
        with self.assertRaisesRegex(review.HBMReviewError, "stock IFF"):
            review.review(request)

    def test_incomplete_images_and_stale_live_bounds_are_rejected(self) -> None:
        request = _fixture()
        request["baseline"]["main_words"].pop()
        with self.assertRaisesRegex(review.HBMReviewError, "exactly 512"):
            review.review(request)
        request = _fixture()
        request["baseline"]["iff"]["live_start"] = 490
        with self.assertRaisesRegex(review.HBMReviewError, "different epochs"):
            review.review(request)

    def test_post_cold_difference_is_not_called_restoration(self) -> None:
        request = _fixture()
        cold_main = request["baseline"]["main_words"].copy()
        cold_main[100] = "0x00000000"
        cold = _cold_observation(request)
        cold["main_words"] = cold_main
        request["post_cold"] = cold
        result = review.review(request)
        self.assertFalse(result["checks"]["post_cold_restoration_claim_consistent"])
        self.assertTrue(any("did not restore" in issue for issue in result["issues"]))

    def test_post_cold_stale_iff_and_override_are_not_restoration(self) -> None:
        request = _fixture()
        cold = _cold_observation(request)
        cold["iff_start"] = 470
        request["post_cold"] = cold
        self.assertFalse(
            review.review(request)["checks"]["post_cold_restoration_claim_consistent"]
        )
        cold = _cold_observation(request)
        cold["en_sw_override"] = True
        request["post_cold"] = cold
        self.assertFalse(
            review.review(request)["checks"]["post_cold_restoration_claim_consistent"]
        )
        cold = _cold_observation(request)
        cold["iff_sw_fusing"] = True
        request["post_cold"] = cold
        self.assertFalse(
            review.review(request)["checks"]["post_cold_restoration_claim_consistent"]
        )

    def test_post_flr_mismatch_is_reported_not_promoted(self) -> None:
        request = _fixture()
        result = review.review(request)
        request["post_flr"] = _flr_observation(request, result, "0x00000001")
        result = review.review(request)
        self.assertFalse(result["checks"]["post_flr_claim_consistent"])
        self.assertTrue(any("GFW_BOOT" in issue for issue in result["issues"]))

    def test_physical_main_and_volatile_view_are_distinct_claims(self) -> None:
        request = _fixture()
        preview = review.review(request)
        flr = _flr_observation(request, preview)
        flr["physical_main_words"] = None
        request["post_flr"] = flr
        result = review.review(request)
        self.assertTrue(result["checks"]["post_flr_claim_consistent"])
        self.assertFalse(result["checks"]["post_flr_physical_main_submitted"])
        flr["physical_main_words"] = flr["visible_swiff_image_words"]
        result = review.review(request)
        self.assertFalse(result["checks"]["post_flr_claim_consistent"])
        self.assertFalse(
            result["checks"]["post_flr_physical_main_unchanged_claim_consistent"]
        )

    def test_permanent_iff_policy_is_unchanged(self) -> None:
        self.assertEqual(
            set(storage.IFF_TARGET_POLICIES), {"FEAT_OVR_SM_SPD", "FEAT_OVR_SM_SPD_1"}
        )
        self.assertTrue(
            set(review.FIELD_ADDRESSES).isdisjoint(storage.IFF_TARGET_POLICIES)
        )

    def test_cli_canonical_round_trip_and_refusal(self) -> None:
        request = _fixture()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            input_path = path / "request.json"
            output_path = path / "report.json"
            input_path.write_bytes(crypto.canonical_json_bytes(request))
            cmd = [
                sys.executable,
                str(ROOT / "tools" / "170hx_sw_iff_hbm_review.py"),
                "--request",
                str(input_path),
                "--output",
                str(output_path),
            ]
            completed = subprocess.run(cmd, check=False, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            report = json.loads(output_path.read_bytes())
            self.assertEqual(report["schema"], review.REPORT_SCHEMA)
            self.assertFalse(report["hardware_access_performed"])
            again = subprocess.run(cmd, check=False, capture_output=True, text=True)
            self.assertEqual(again.returncode, 2)
            self.assertIn("File exists", again.stderr)


if __name__ == "__main__":
    unittest.main()
