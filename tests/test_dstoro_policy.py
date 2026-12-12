#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only Danylo policy replay: synthetic negatives and retained specimen."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import struct
import sys
import unittest
from copy import deepcopy
from pathlib import Path

import xray_dstoro_plan_policy as policy
import xray_format_ir as ir

ROOT = Path(__file__).resolve().parents[1]
RETAINED = ROOT.parent / "research-sources" / "dstoro-2026-11-17-fuse-dumps"
NATIVE = (
    ROOT.parent / "research-sources" / "dstoro-2026-11-21-unlock-tools" / "ga100_ff.py"
)


def _hash_json(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _hash_words(words):
    return hashlib.sha256(struct.pack(f"<{len(words)}I", *words)).hexdigest()


def _set_field(blocks, chain, first, width, value):
    for bit in range(width):
        key = chain, (first + bit) // 16
        mask = 1 << ((first + bit) % 16)
        blocks[key] = (blocks.get(key, 0) & ~mask) | (((value >> bit) & 1) * mask)


def synthetic_noop():
    blocks: dict[tuple[int, int], int] = {}
    _set_field(blocks, 2, 593, 16, 0x20C2)
    _set_field(blocks, 2, 609, 16, 0x20C2)
    _set_field(blocks, 2, 730, 32, 0x00200000)
    rows = [0] * 512
    rows[0] = 1
    for row, ((chain, block), data) in enumerate(sorted(blocks.items()), 222):
        rows[row] = (data << 16) | (block << 6) | chain
    rir = [0] * 8
    options = {}
    status = {}
    for stem, _group, _chain, _first, _width in policy.FIELDS:
        options[f"NV_FUSE_OPT_{stem}_DISABLE"] = 0
        options[f"NV_FUSE_OPT_{stem}_DEFECTIVE"] = 0
        if stem.startswith("TPC_GPC"):
            status[f"STATUS_OPT_TPC_GPC[{stem[-1]}]"] = 0
        elif stem in policy.STATUS_STEMS:
            status[f"STATUS_OPT_{stem}"] = 0
    for i in range(8):
        options[f"NV_FUSE_OPT_TPC_GPC{i}_RECONFIG"] = 0
    options.update(
        {
            "NV_FUSE_OPT_PCIE_DEVIDA": 0x20C2,
            "NV_FUSE_OPT_PCIE_DEVIDB": 0x20C2,
            "NV_FUSE_OPT_PCIE_MAGIC_BITS_D": 0x00200000,
            "NV_FUSE_OPT_PCIE_BOOT_GEN23_DISABLE": 0,
            "NV_FUSE_OPT_PCIE_BOOT_GEN3_DISABLE": 0,
            "NV_FUSE_OPT_DISABLE_GEN3_SPEED": 0,
        }
    )
    backup = {
        "schema": 1,
        "policy": policy.POLICY,
        "complete": True,
        "shadow_matches_main": True,
        "map_hash": policy.MAP_SHA256,
        "main": rows,
        "main_hash": _hash_words(rows),
        "rir": rir,
        "rir_hash": _hash_words(rir),
        "identity": {"serial": "123", "pci_id": "10de:20c2", "die": "synthetic"},
        "named": {"options": options, "status": status},
    }
    plan = {
        "schema": 1,
        "policy": policy.POLICY,
        "backup_hash": _hash_json(backup),
        "identity": deepcopy(backup["identity"]),
        "features": ["pcie-known"],
        "changes": [
            {"name": stem, "chain": 2, "bit": bit, "width": 1, "before": 0, "after": 0}
            for stem, bit in (
                ("PCIE_BOOT_GEN23_DISABLE", 790),
                ("PCIE_BOOT_GEN3_DISABLE", 791),
                ("PCIE_MAGIC_BITS_D[25]", 755),
            )
        ],
        "records": [],
        "prediction": {
            "hbm_geometry_ceiling_gib": 96,
            "sm_with_reconfig_retained": 128,
        },
        "limits": ["synthetic no-op plan; no physical authority"],
    }
    return backup, plan


class DanyloPolicyTests(unittest.TestCase):
    def test_row_487_operand_is_outside_pinned_ff_replay(self):
        backup, plan = synthetic_noop()
        # The pinned producer's FF pool ends at 486. An operand at 487 may
        # resemble a conventional record and must not overwrite chain 2/47.
        backup["main"][487] = (0xFFFF << 16) | (47 << 6) | 2
        backup["main_hash"] = _hash_words(backup["main"])
        plan["backup_hash"] = _hash_json(backup)
        self.assertEqual(policy.validate_danylo_plan(backup, plan)["record_count"], 0)
        parsed = ir.parse_dstoro_plan(plan, backup, backup["main"])
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(parsed.post_rows[487], backup["main"][487])

    def test_row_487_operand_cannot_override_a_planned_old_block(self):
        backup, plan = synthetic_noop()
        rows = backup["main"]
        block_row = next(
            i
            for i in range(policy.FF_FIRST, policy.FF_LAST + 1)
            if rows[i] and (rows[i] & 31, (rows[i] >> 6) & 1023) == (2, 47)
        )
        old_block = rows[block_row] >> 16
        rows[block_row] = ((old_block | 8) << 16) | (47 << 6) | 2
        backup["named"]["options"]["NV_FUSE_OPT_PCIE_MAGIC_BITS_D"] = 0x02200000
        rows[487] = (0xFFFF << 16) | (47 << 6) | 2
        new_row = (
            max(i for i in range(policy.FF_FIRST, policy.FF_LAST + 1) if rows[i]) + 1
        )
        plan["changes"][2]["before"] = 1
        plan["records"] = [
            {
                "row": new_row,
                "chain": 2,
                "block": 47,
                "old": old_block | 8,
                "new": old_block,
                "record": (old_block << 16) | (47 << 6) | 2,
            }
        ]
        backup["main_hash"] = _hash_words(rows)
        plan["backup_hash"] = _hash_json(backup)
        native_result = policy.validate_danylo_plan(backup, plan)
        parsed = ir.parse_dstoro_plan(plan, backup, native_result["post_rows"])
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(parsed.post_rows[487], rows[487])
        self.assertEqual(parsed.post_rows[new_row], plan["records"][0]["record"])

    def test_synthetic_noop_policy_is_consistent_and_read_only(self):
        backup, plan = synthetic_noop()
        result = policy.validate_danylo_plan(backup, plan)
        self.assertEqual(result["post_rows"], backup["main"])
        self.assertTrue(result["declared_targets_verified"])
        self.assertFalse(result["execution_authorized"])
        self.assertFalse(result["physically_validated"])

    def test_declared_target_without_record_refused(self):
        backup, plan = synthetic_noop()
        plan["changes"][2]["after"] = 1
        with self.assertRaises(policy.DanyloPolicyError):
            policy.validate_danylo_plan(backup, plan)

    def test_backup_hash_map_hash_and_shadow_gate_refused(self):
        backup, plan = synthetic_noop()
        for mutation in (
            lambda b: b.update(main_hash="0" * 64),
            lambda b: b.update(map_hash="0" * 64),
            lambda b: b.update(shadow_matches_main=False),
            lambda b: b.update(rir_hash="0" * 64),
        ):
            candidate = deepcopy(backup)
            mutation(candidate)
            with self.subTest(candidate=sorted(candidate)):
                with self.assertRaises(policy.DanyloPolicyError):
                    policy.validate_danylo_plan(candidate, plan)

    def test_wrong_prediction_or_feature_group_refused(self):
        backup, plan = synthetic_noop()
        bad = deepcopy(plan)
        bad["prediction"]["sm_with_reconfig_retained"] = 127
        with self.assertRaises(policy.DanyloPolicyError):
            policy.validate_danylo_plan(backup, bad)

        bad = deepcopy(plan)
        bad["changes"][0]["width"] = True  # bool must not impersonate 1
        with self.assertRaises(policy.DanyloPolicyError):
            policy.validate_danylo_plan(backup, bad)

        bad = deepcopy(plan)
        bad["prediction"]["hbm_geometry_ceiling_gib"] = True
        with self.assertRaises(policy.DanyloPolicyError):
            policy.validate_danylo_plan(backup, bad)
        bad = deepcopy(plan)
        bad["features"] = ["compute"]
        with self.assertRaises(policy.DanyloPolicyError):
            policy.validate_danylo_plan(backup, bad)

    def test_retained_real_before_and_plan_if_available(self):
        before = RETAINED / "before" / "backup.json"
        plan_file = RETAINED / "plan.json"
        if not (before.is_file() and plan_file.is_file()):
            self.skipTest("retained Danylo specimen is outside public clone")
        backup = json.loads(before.read_text())
        plan = json.loads(plan_file.read_text())
        result = policy.validate_danylo_plan(backup, plan)
        self.assertEqual(result["record_count"], 16)
        self.assertEqual(result["prediction"]["hbm_geometry_ceiling_gib"], 80)
        self.assertEqual(result["prediction"]["sm_with_reconfig_retained"], 108)
        # This plan covers FF rows 222..486. The later retained cold image also
        # contains an unrelated IFF suffix change; do not relabel it as FF POST.
        cold = RETAINED / "after-cold-boot" / "backup.json"
        if cold.is_file():
            actual = json.loads(cold.read_text())["main"]
            differences = [
                i for i, (a, b) in enumerate(zip(result["post_rows"], actual)) if a != b
            ]
            self.assertEqual(differences, list(range(488, 508)))

    def test_native_validator_differential_if_available(self):
        if not NATIVE.is_file():
            self.skipTest("retained Danylo offline validator is outside public clone")
        self.assertEqual(
            hashlib.sha256(NATIVE.read_bytes()).hexdigest(), policy.SOURCE_SHA256
        )
        spec = importlib.util.spec_from_file_location(
            "danylo_native_offline_policy", NATIVE
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("native offline policy test module is unavailable")
        native = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = native
        spec.loader.exec_module(native)
        backup, plan = synthetic_noop()
        self.assertEqual(
            policy.validate_danylo_plan(backup, plan)["post_rows"],
            native.validate_plan(backup, plan),
        )
        invalid = deepcopy(plan)
        invalid["changes"][2]["after"] = 1
        with self.assertRaises(policy.DanyloPolicyError):
            policy.validate_danylo_plan(backup, invalid)
        with self.assertRaises(native.Refused):
            native.validate_plan(backup, invalid)
        before = RETAINED / "before" / "backup.json"
        plan_file = RETAINED / "plan.json"
        if before.is_file() and plan_file.is_file():
            real_backup = json.loads(before.read_text())
            real_plan = json.loads(plan_file.read_text())
            self.assertEqual(
                policy.validate_danylo_plan(real_backup, real_plan)["post_rows"],
                native.validate_plan(real_backup, real_plan),
            )
            for label, mutate in (
                ("changed target", lambda p: p["changes"][0].update(after=0)),
                ("changed old block", lambda p: p["records"][0].update(old=0)),
                ("changed encoded word", lambda p: p["records"][0].update(record=0)),
                ("occupied row", lambda p: p["records"][0].update(row=222)),
                (
                    "false prediction",
                    lambda p: p["prediction"].update(hbm_geometry_ceiling_gib=96),
                ),
            ):
                candidate = deepcopy(real_plan)
                mutate(candidate)
                with self.subTest(label=label):
                    with self.assertRaises(policy.DanyloPolicyError):
                        policy.validate_danylo_plan(real_backup, candidate)
                    # The native plan validator does not itself inspect the
                    # presentation-only prediction. Its run command compares
                    # the whole plan against a fresh calculate() result.
                    if label != "false prediction":
                        with self.assertRaises(native.Refused):
                            native.validate_plan(real_backup, candidate)


if __name__ == "__main__":
    unittest.main()
