# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Independent checks for runtime HBM CFG1 interpretation."""

import unittest

from xray_hbm_cfg1 import review_cfg1


class HbmCfg1ReviewTests(unittest.TestCase):
    def test_stock_and_software_unlocked_same_fbp_topology(self):
        stock = review_cfg1(0x02449000, enabled_fbps=8, topology_capacity_gib=64)
        unlocked = review_cfg1(0x02779000, enabled_fbps=8, topology_capacity_gib=64)
        self.assertEqual(stock["runtime_configured_capacity_gib"], 8)
        self.assertEqual(unlocked["runtime_configured_capacity_gib"], 64)
        self.assertFalse(stock["matches_topology_capacity"])
        self.assertTrue(unlocked["matches_topology_capacity"])
        self.assertFalse(unlocked["physical_package_density_proven"])

    def test_ten_fbp_configuration(self):
        report = review_cfg1(0x02779000, enabled_fbps=10)
        self.assertEqual(report["runtime_configured_capacity_gib"], 80)
        self.assertFalse(report["addressability_proven"])

    def test_unknown_and_missing_are_not_guessed(self):
        for raw in (None, 0, 0xBADF0000, 0x02999000, 0x02771200):
            self.assertEqual(review_cfg1(raw)["status"], "unknown-or-unavailable")
            self.assertIsNone(review_cfg1(raw)["runtime_configured_capacity_gib"])

    def test_bad_arguments_refuse(self):
        for raw in (-1, 0x100000000, True, "0x02779000"):
            with self.assertRaises(ValueError):
                review_cfg1(raw)  # type: ignore[arg-type]
        for count in (-1, 13, True):
            with self.assertRaises(ValueError):
                review_cfg1(0x02779000, enabled_fbps=count)


if __name__ == "__main__":
    unittest.main()
