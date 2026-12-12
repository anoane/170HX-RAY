#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert consistency tests for the external A100 VBIOS identity."""

import importlib.util
from pathlib import Path
import sys
from types import ModuleType
import unittest


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_epoch_routes as epoch_routes
import xray_vbios_catalog as catalog


def load_tool(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    if spec is None or spec.loader is None:
        raise RuntimeError("VBIOS catalog test module is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class VbiosCatalogTests(unittest.TestCase):
    candidate: ModuleType
    report: ModuleType

    @classmethod
    def setUpClass(cls):
        cls.candidate = load_tool(
            "xray_vbios_candidate_test", "tools/170hx_candidate_plan.py"
        )
        cls.report = load_tool(
            "xray_vbios_report_test", "tools/170hx_full_report.py"
        )

    def test_all_a100_route_surfaces_share_exact_identity(self):
        identity = catalog.a100_80gb_pcie_identity()
        self.assertEqual(self.candidate.A100_80GB_VBIOS_IDENTITY, identity)
        definition = next(
            value for value in self.report.ROUTE_DEFINITIONS
            if value["route_id"] == "convert-a100-20b5"
        )
        self.assertEqual(definition["reviewed_80gb_vbios"], identity)
        self.assertEqual(epoch_routes.A100_VBIOS_FILENAME,
                         identity["canonical_filename"])
        self.assertEqual(epoch_routes.A100_VBIOS_SHA256, identity["sha256"])
        self.assertEqual(epoch_routes.A100_VBIOS_SIZE_BYTES,
                         identity["size_bytes"])

    def test_sidecar_names_and_hashes_canonical_local_file(self):
        identity = catalog.a100_80gb_pcie_identity()
        sidecar = ROOT / "firmware" / (identity["canonical_filename"] + ".sha256")
        self.assertEqual(
            sidecar.read_text(encoding="ascii"),
            "%s  %s\n" % (identity["sha256"], identity["canonical_filename"]),
        )

    def test_capacity_gate_never_selects_80gb_rom_for_64_or_96gb(self):
        self.assertTrue(catalog.capacity_binding(80)["reviewed_reference_selected"])
        for capacity in (64, 96):
            binding = catalog.capacity_binding(capacity)
            self.assertFalse(binding["reviewed_reference_selected"])
            self.assertIn("stopped-capacity-mismatch", binding["route_status"])
        for invalid in (True, 0, 72, 80.0, 128, "80"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                catalog.capacity_binding(invalid)


if __name__ == "__main__":
    unittest.main()
