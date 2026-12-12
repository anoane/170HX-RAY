#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Differential checks against the December 10 console source revision.

The upstream checkout is intentionally outside the public source tree. Its
absence is an explicit skip; the built-in XRAY fixture still checks the
representable plan intersection in an isolated public clone.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import sys
import unittest
from dataclasses import asdict
from pathlib import Path

import xray_console_compat as xray
from diagnostics import temperature_probe as temp

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT.parent
    / "research-sources"
    / "portz3r0-pico-ga100vfi-console-2026-12-10"
    / "host"
)
OLD_SOURCE = (
    ROOT.parent / "research-sources" / "portz3r0-pico-ga100vfi-console-current" / "host"
)
GA100_FF = Path("ga100vfi/console/ga100_ff.py")
DEC10_SOURCE_SHA256 = "53b09fce926836bfcf6937434a3134b1da802580df2d3d32c8a7d78a88c13817"


def load_ga100_ff(path: Path):
    spec = importlib.util.spec_from_file_location("console_dec10_ga100_ff", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load console module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def fixture_rows():
    rows = [0] * 512
    rows[222] = (0x1234 << 16) | (7 << 6) | 1
    rows[488] = xray.TRAP13_HEADER
    rows[489] = xray.TRAP13_DATA
    return rows


def fixture_snapshot():
    return xray.parse_console_snapshot(
        {
            "bdf": "0000:01:00.0",
            "rows": fixture_rows(),
            "registers": {"iff": (511 << 16) | 488},
            "boot_id": "dec10-fixture",
            "pci_device": 0x20C2,
            "captured_utc": "2026-12-10T00:00:00+00:00",
            "rir_rows": [0] * 8,
            "card_id": "synthetic-card",
        }
    )


class ConsoleDec10FormatTests(unittest.TestCase):
    def test_self_contained_native_plan_intersection_remains_b4(self):
        snapshot = fixture_snapshot()
        native_shape = {
            "bdf": snapshot.bdf,
            "boot_id": snapshot.boot_id,
            "source_sha256": snapshot.source_sha256,
            "features": ["pcie"],
            "targets": {"gen3": 0},
            "records": [
                {"row": 223, "chain": 1, "block": 7, "before": 0x1234, "after": 0x5678}
            ],
            "free_before": 265,
            "gen3_bit": 9,
            "iff_records": [],
            "iff_start_after": 488,
            "column_records": [],
            "iff_patches": [],
        }
        expected = fixture_rows()
        expected[223] = (0x5678 << 16) | (7 << 6) | 1
        parsed = xray.parse_console_plan(native_shape, snapshot, expected)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(list(parsed.post_rows), expected)
        self.assertFalse(parsed.validation["execution_eligible"])

    def test_dec10_native_plan_dataclass_matches_xray_shape(self):
        path = SOURCE / GA100_FF
        if not path.is_file():
            self.skipTest("December 10 console checkout is unavailable")
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(), DEC10_SOURCE_SHA256
        )
        old_path = OLD_SOURCE / GA100_FF
        if old_path.is_file():
            self.assertEqual(path.read_bytes(), old_path.read_bytes())
        producer = load_ga100_ff(path)
        snapshot = fixture_snapshot()
        native_snapshot = producer.Snapshot(
            snapshot.bdf,
            list(snapshot.rows),
            dict(snapshot.registers),
            snapshot.boot_id,
            snapshot.pci_device,
            "2026-12-10T00:00:00+00:00",
            list(snapshot.rir_rows),
            "synthetic-card",
        )
        self.assertEqual(native_snapshot.end, snapshot.physical_iff_start)
        self.assertEqual(native_snapshot.blocks[(1, 7)], snapshot.ff_state[(1, 7)])
        native_plan = producer.Plan(
            snapshot.bdf,
            snapshot.boot_id,
            snapshot.source_sha256,
            ["pcie"],
            {"gen3": 0},
            [producer.Record(223, 1, 7, 0x1234, 0x5678)],
            265,
            9,
            [],
            488,
            [],
            [],
        )
        expected = fixture_rows()
        expected[223] = native_plan.records[0].word
        parsed = xray.parse_console_plan(asdict(native_plan), snapshot, expected)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(list(parsed.post_rows), expected)

    def test_new_hbm_api_is_telemetry_not_a_fuse_snapshot(self):
        if not (SOURCE / "ga100vfi/console/hbm_probe.py").is_file():
            self.skipTest("December 10 console HBM probe is unavailable")
        sys.path.insert(0, str(SOURCE))
        try:
            probe = importlib.import_module("ga100vfi.console.hbm_probe")
        finally:
            sys.path.remove(str(SOURCE))

        live = set(range(24)) - {2, 3, 12, 13, 22, 23}
        registers = {
            probe.OFF_CHIPID: 0x17000001,
            probe.OFF_FBP_DIS: (1 << 1) | (1 << 6) | (1 << 11),
            probe.OFF_FBP_DEF: (1 << 6) | (1 << 11),
            probe.OFF_TPC_STATUS: 0xFC,
        }
        for fbpa in range(24):
            base = probe.FBPA_UC_BASE + fbpa * probe.FBPA_UC_STRIDE
            registers[base + probe.FBPA_UC_CFG1] = 1 if fbpa in live else 0xBADF0000
            registers[base + probe.FBPA_UC_DATA] = 42 << 24
        read_offsets = []

        def read32(offset):
            read_offsets.append(offset)
            return registers.get(offset, 0)

        payload = probe.collect(read32, "0000:01:00.0", {"mem_total_mib": 65536})
        self.assertTrue(payload["ga100"])
        self.assertEqual(payload["tpc_live"][0], 2)
        self.assertEqual(payload["tpc_live"][1], 8)
        self.assertEqual(payload["stacks"][4]["state"], "degraded")
        self.assertEqual(payload["stacks"][5]["state"], "defective")
        xray_members = {
            tuple(pair): temp.PUBLIC_HBMMAP_LABELS_BY_FIRMWARE_ORDINAL[index]
            for index, (_, pair) in enumerate(temp.STACKS)
        }
        self.assertEqual(
            {tuple(stack["fbp"]): stack["letter"] for stack in payload["stacks"]},
            xray_members,
        )
        self.assertIn(probe.FBPA_UC_BASE + probe.FBPA_UC_DATA, read_offsets)
        with self.assertRaises(xray.ConsoleCompatError):
            xray.parse_console_snapshot(payload)


if __name__ == "__main__":
    unittest.main()
