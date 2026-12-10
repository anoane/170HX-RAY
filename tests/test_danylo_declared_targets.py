#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Danylo B4 target consistency against its retained native validator.

The source bundle is external to the public tree. This synthetic negative
case remains runnable without it and prevents a matching physical BASE/POST
pair from certifying an unrelated declared field target.
"""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

import xray_format_ir as ir

ROOT = Path(__file__).resolve().parents[1]
NATIVE = (
    ROOT.parent / "research-sources" / "dstoro-2026-11-21-unlock-tools" / "ga100_ff.py"
)
NATIVE_SHA256 = "04c13b043a7003a13306c55e99b4585a4aa7bde2a97641dc91df5d06cb331a01"


def backup_and_contradictory_plan():
    rows = [0] * 512
    rows[222] = (0x1234 << 16) | (7 << 6) | 1
    backup = {
        "schema": 1,
        "policy": "ga100-20c2-xpatrik-pcie-v2",
        "identity": {"serial": "1", "pci_id": "10de:20c2"},
        "main": rows,
    }
    digest = hashlib.sha256(
        json.dumps(backup, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    plan = {
        "schema": 1,
        "policy": backup["policy"],
        "backup_hash": digest,
        "identity": backup["identity"],
        "features": ["compute", "memory"],
        # A claimed GPC target with no physical record cannot be achieved.
        "changes": [
            {
                "name": "GPC",
                "chain": 1,
                "bit": 131,
                "width": 8,
                "before": 0,
                "after": 255,
            }
        ],
        "records": [],
        "prediction": {},
        "limits": [],
    }
    return backup, plan


class DanyloDeclaredTargetsTests(unittest.TestCase):
    def test_retained_native_source_pin_if_available(self):
        if not NATIVE.is_file():
            self.skipTest("retained Danylo source is unavailable in public checkout")
        self.assertEqual(hashlib.sha256(NATIVE.read_bytes()).hexdigest(), NATIVE_SHA256)

    def test_unmet_declared_target_never_reaches_b4(self):
        backup, plan = backup_and_contradictory_plan()
        try:
            parsed = ir.parse_dstoro_plan(plan, backup, backup["main"])
        except ir.FormatIRError:
            return  # Strict refusal matches the native validator's behavior.
        self.assertNotIn("B4", parsed.roundtrip_levels)
        self.assertTrue(
            any(
                "target" in loss or "change" in loss
                for loss in parsed.projection_losses
            ),
            "B4 suppression must expose the unsupported target relation",
        )


if __name__ == "__main__":
    unittest.main()
