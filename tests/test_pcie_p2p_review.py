# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic BAR1/P2P evidence tests; no device access is performed."""

import unittest

from xray_pcie_p2p_review import review_pcie_p2p_observation


def observation(**fields):
    return {"schema": "170hx-xray-pcie-p2p-observation-v1", **fields}


class PcieP2PReviewTests(unittest.TestCase):
    def test_sizes_agree_for_32_64_and_128_gib(self):
        for size, cya, config, code in (
            (32, 0x2F, 0x80000009, 15),
            (64, 0x30, 0x8000000A, 16),
            (128, 0x31, 0x8000000B, 17),
        ):
            with self.subTest(gib=size):
                result = review_pcie_p2p_observation(observation(registers={
                    "cya_resize_bar1": cya, "bar1_config": config,
                    "rebar_ctrl_bar1": code << 8,
                    "rebar_cap_bar1": 1 << (code + 4),
                }))
                self.assertTrue(result["register_size_readouts_consistent"])
                for key in ("cya_resize_bar1", "bar1_config", "rebar_ctrl_bar1"):
                    self.assertEqual(result["decoded"][key]["bytes"], size * 2**30)
                self.assertEqual(result["decoded"]["rebar_cap_bar1"]["supported_size_codes"], [code])
                self.assertFalse(result["write_authorized"])

    def test_static_window_undercoverage_is_observed(self):
        result = review_pcie_p2p_observation(observation(
            bar1_bytes=32 * 2**30, vram_bytes=80 * 2**30,
            wpr_end_bytes=0x13F7700000, static_bar1=True,
        ))
        self.assertFalse(result["bar1_covers_supplied_vram"])
        self.assertFalse(result["bar1_covers_supplied_wpr_endpoint"])
        self.assertTrue(any("does not cover" in warning for warning in result["warnings"]))

    def test_missing_values_never_become_zero(self):
        result = review_pcie_p2p_observation(observation())
        self.assertIsNone(result["bar1_covers_supplied_vram"])
        self.assertIsNone(result["register_size_readouts_consistent"])
        self.assertIsNone(result["can_access_peer"])
        self.assertEqual(result["evidence_stage"], "unknown")

    def test_error_sentinels_are_not_decoded_as_capability(self):
        result = review_pcie_p2p_observation(observation(registers={
            "rebar_cap_bar1": 0xFFFFFFFF, "cya_resize_bar1": 0xBADF1100,
        }))
        self.assertEqual(result["decoded"], {})
        self.assertEqual(len(result["unavailable_registers"]), 2)

    def test_mismatched_vendor_and_standard_size_is_visible(self):
        result = review_pcie_p2p_observation(observation(registers={
            "cya_resize_bar1": 0x31, "rebar_ctrl_bar1": 15 << 8,
        }))
        self.assertFalse(result["register_size_readouts_consistent"])

    def test_capability_is_not_data_proof(self):
        result = review_pcie_p2p_observation(observation(
            can_access_peer=True, caps_forced=True, static_bar1=False,
        ))
        self.assertFalse(result["supplied_full_byte_copy_pass"])
        self.assertEqual(len(result["warnings"]), 2)

    def test_partial_sampling_never_becomes_full_byte_copy_proof(self):
        for field in ("bytes_checked", "iterations", "all_bytes_verified", "match"):
            test = {"kind": "data-copy", "bytes_checked": 2**28,
                    "iterations": 30, "all_bytes_verified": True, "match": True}
            test[field] = False if field in ("all_bytes_verified", "match") else 0
            result = review_pcie_p2p_observation(observation(peer_test=test))
            self.assertFalse(result["supplied_full_byte_copy_pass"])

    def test_supplied_copy_pass_stays_non_authoritative(self):
        result = review_pcie_p2p_observation(observation(peer_test={
            "kind": "data-copy", "bytes_checked": 2**28,
            "iterations": 30, "all_bytes_verified": True, "match": True,
        }))
        self.assertTrue(result["supplied_full_byte_copy_pass"])
        self.assertFalse(result["transport_independently_verified"])
        self.assertFalse(result["execution_eligible"])

    def test_power_and_mapping_state_are_supplied_only(self):
        result = review_pcie_p2p_observation(observation(
            pci_power_state="D3cold", active_mapped_windows=1,
        ))
        self.assertEqual(result["pci_power_state"], "D3cold")
        self.assertEqual(len(result["warnings"]), 2)
        self.assertFalse(result["input_identity_independently_verified"])

    def test_unknown_fields_and_coercions_are_rejected(self):
        for extra in ({"bar1_bytes": True}, {"static_bar1": "true"},
                      {"mmio": 4}, {"registers": {"rebar_cap_bar1": -1}},
                      {"registers": {"unknown": 0}}, {"pci_device_id": 65536},
                      {"pci_power_state": "active"}, {"bdf": "0000:01:20.0"},
                      {"peer_test": {"kind": "data-copy"}}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                review_pcie_p2p_observation(observation(**extra))


if __name__ == "__main__":
    unittest.main()
