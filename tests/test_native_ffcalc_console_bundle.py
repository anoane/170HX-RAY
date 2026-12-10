#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned producer FF+FPF bundle against the console's typed representation.

This compares complete synthetic physical images and one common decoded
NVLink value. Neither producer's feature label proves a runtime effect,
electrical column safety, or write authorization.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import xray_console_compat as console
import xray_format_ir as ir


ROOT = Path(__file__).resolve().parents[1]
FFCALC_SOURCE = ROOT.parent / "research-sources" / "cmp170hx-ffcalc-2026-12-10"
FFCALC_PIN = "30f46ff663fe6d631a70b42d0399926aab06b943"
CONSOLE_SOURCE = (
    ROOT.parent / "research-sources" / "portz3r0-pico-ga100vfi-console-2026-12-10"
)
CONSOLE_PIN = "5575e2d93bf345bb3051f6797f1a42cdd97b3e6c"


def _record(chain: int, block: int, data: int) -> int:
    return (data << 16) | (block << 6) | chain


def _images() -> tuple[list[int], list[int]]:
    base = [0] * 512
    base[6] = base[7] = 0x86500003
    base[48] = 0x000FDFD6
    base[49] = 0xA62FDFD6
    base[237] = _record(1, 23, 0x002F)
    base[238:241] = [0x000209C2, 0x00080BC2, 0x00C00C42]
    base[488] = console.TRAP13_HEADER
    base[489] = console.TRAP13_DATA
    post = list(base)
    post[6] = post[7] = 0x9E500003
    post[48] = 0x000FDFF6
    post[49] = 0xA62FDFF6
    post[241] = _record(1, 23, 0x0028)
    return base, post


def _ffcalc_dump(base: list[int]) -> dict:
    return {
        "sku": "8gb",
        "source": "synthetic",
        "uuid": "GPU-native-bundle-format-only",
        "fingerprint": "synthetic",
        "ff_rows": {str(row): f"0x{value:08x}" for row, value in enumerate(base)},
        "option_words": {},
        "info": {},
    }


def _columns() -> list[dict]:
    columns = []
    for group, name, bit, pairs in (
        (
            "col_fp64",
            "OPT_SM_SPEED_SELECT_DP_CONTROL",
            27,
            ((6, 0x86500003, 0x8E500003), (7, 0x86500003, 0x8E500003)),
        ),
        (
            "col_ecc",
            "OPT_ECC_EN",
            28,
            ((6, 0x8E500003, 0x9E500003), (7, 0x8E500003, 0x9E500003)),
        ),
        (
            "col_row_remap",
            "OPT_ROW_REMAPPER_EN",
            5,
            ((48, 0x000FDFD6, 0x000FDFF6), (49, 0xA62FDFD6, 0xA62FDFF6)),
        ),
    ):
        for row, before, after in pairs:
            columns.append(
                {
                    "group": group,
                    "name": name,
                    "row": row,
                    "bit": bit,
                    "delta_mask": 1 << bit,
                    "before": before,
                    "after": after,
                }
            )
    return columns


def _ffcalc_plan() -> dict:
    return {
        "sku": "8gb",
        "source": "synthetic",
        "uuid": "GPU-native-bundle-format-only",
        "fingerprint": "synthetic",
        "burn": [
            {
                "row": 241,
                "chain": 1,
                "block": 23,
                "old": "0x002f",
                "new": "0x0028",
                "record": f"0x{_record(1, 23, 0x0028):08x}",
                "fields": ["nvlink_disable"],
            }
        ],
        "column": _columns(),
        "targets": {
            "nvlink_disable": "0x0",
            "disable_gen3_speed_bit1": "0x0",
            "disable_gen3_speed_bit9": "0x0",
            "pcie_magic_gen4_dis": "0x0",
            "pcie_boot_gen23_dis": "0x0",
            "pcie_boot_gen3_dis": "0x0",
        },
        "analysis": {},
        "warnings": [],
        "incomplete": [],
    }


def _console_snapshot(base: list[int]) -> dict:
    return {
        "bdf": "0000:01:00.0",
        "rows": base,
        "registers": {"iff": (511 << 16) | 488},
        "boot_id": "synthetic-boot",
        "pci_device": 0x20C2,
        "captured_utc": "2026-12-10T12:00:00+00:00",
        "rir_rows": [0] * 8,
        "card_id": "synthetic-card",
    }


def _console_plan(snapshot: console.ConsoleSnapshotIR) -> dict:
    return {
        "bdf": snapshot.bdf,
        "boot_id": snapshot.boot_id,
        "source_sha256": snapshot.source_sha256,
        "features": ["nvlink", "sm_speed", "ecc"],
        "targets": {"nvlink_disable": 0, "dp_control": 1, "ecc_enable": 1},
        "records": [
            {"row": 241, "chain": 1, "block": 23, "before": 0x002F, "after": 0x0028}
        ],
        "free_before": 247,
        "gen3_bit": None,
        "iff_records": [],
        "iff_start_after": 488,
        "column_records": [
            {
                "row": item["row"],
                "bit": item["bit"],
                "before": item["before"],
                "after": item["after"],
                "name": item["name"],
            }
            for item in _columns()
        ],
        "iff_patches": [],
    }


class NativeFfcalcConsoleBundleTests(unittest.TestCase):
    def test_complete_native_shaped_bundle_has_same_physical_post(self):
        base, post = _images()
        ffcalc = ir.parse_ffcalc_plan(
            _ffcalc_plan(), ir.parse_ffcalc_snapshot(_ffcalc_dump(base)), post
        )
        snapshot = console.parse_console_snapshot(_console_snapshot(base))
        other = console.parse_console_plan(_console_plan(snapshot), snapshot, post)

        self.assertIn("B4", ffcalc.roundtrip_levels)
        self.assertIn("B4", other.roundtrip_levels)
        self.assertEqual([ffcalc.post_rows[row] for row in range(512)], post)
        self.assertEqual(list(other.post_rows), post)
        self.assertEqual(
            [
                (write.row, write.bit, write.before, write.after)
                for write in ffcalc.column_writes
            ],
            [
                (op.row, op.metadata["bit"], op.before, op.after)
                for op in other.operations[:6]
            ],
        )
        self.assertEqual(other.operations[6].plane, "ff-append")
        self.assertEqual(other.operations[6].row, 241)
        self.assertEqual(
            other.required_rchk_columns,
            tuple(
                sorted(
                    [row * 32 + bit for row in (6, 7) for bit in (26, 27, 28, 29)]
                    + [row * 32 + 5 for row in (48, 49)]
                )
            ),
        )
        report = ffcalc.validation["declared_target_values"]
        self.assertEqual(report["nvlink_disable"]["status"], "MATCH")
        self.assertEqual(other.original["targets"]["nvlink_disable"], 0)
        self.assertEqual(
            set(ffcalc.validation["pending_declared_targets"]),
            {
                "disable_gen3_speed_bit1",
                "pcie_magic_gen4_dis",
                "pcie_boot_gen23_dis",
                "pcie_boot_gen3_dis",
            },
        )
        self.assertFalse(ffcalc.validation["declared_target_values_verified"])
        self.assertFalse(ffcalc.validation["emitter_field_list_complete_verified"])
        self.assertTrue(other.validation["rir_collision_gate"])
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(other.validation["execution_eligible"])

        missing_rir = _console_snapshot(base)
        missing_rir["rir_rows"] = None
        unresolved = console.parse_console_snapshot(missing_rir)
        unverified = console.parse_console_plan(
            _console_plan(unresolved), unresolved, post
        )
        self.assertIn("B4", unverified.roundtrip_levels)
        self.assertFalse(unverified.validation["rir_collision_gate"])
        self.assertTrue(
            any(
                "RIR rows were not serialized" in loss
                for loss in unverified.projection_losses
            )
        )
        self.assertFalse(unverified.validation["execution_eligible"])

    def test_optional_pinned_native_generator_exact_bundle(self):
        if not FFCALC_SOURCE.is_dir():
            self.skipTest("pinned external ffcalc source is absent")
        revision = subprocess.run(
            ["git", "-C", str(FFCALC_SOURCE), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
        if revision.returncode or revision.stdout.strip() != FFCALC_PIN:
            self.skipTest("external ffcalc source is not at pinned revision")
        base, _post = _images()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "base.json"
            path.write_text(json.dumps(_ffcalc_dump(base)), encoding="utf-8")
            script = (
                "import json,sys\n"
                "from ffcalc.dump import load_dump\n"
                "from ffcalc.generate import plan\n"
                "from ffcalc.simulate import simulate\n"
                "card=load_dump(sys.argv[1])\n"
                "native=plan(card,only=['nvlink_disable'],"
                "overrides={'nvlink_disable':0},column='all')\n"
                "result=simulate(card,native)\n"
                "print(json.dumps({'plan':native,'errors':result['errors'],"
                "'pending':result['pending']},sort_keys=True))\n"
            )
            completed = subprocess.run(
                [sys.executable, "-B", "-c", script, str(path)],
                cwd=FFCALC_SOURCE,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        native = json.loads(completed.stdout)
        self.assertEqual(native["errors"], [])
        for field in ("burn", "column", "targets", "incomplete"):
            self.assertEqual(native["plan"][field], _ffcalc_plan()[field])
        self.assertEqual(
            set(native["pending"]),
            {
                "disable_gen3_speed_bit1",
                "pcie_magic_gen4_dis",
                "pcie_boot_gen23_dis",
                "pcie_boot_gen3_dis",
            },
        )

    def test_optional_current_console_column_allowlist_matches(self):
        if not CONSOLE_SOURCE.is_dir():
            self.skipTest("current external console source is absent")
        revision = subprocess.run(
            ["git", "-C", str(CONSOLE_SOURCE), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
        if revision.returncode or revision.stdout.strip() != CONSOLE_PIN:
            self.skipTest("external console source is not at pinned revision")
        script = (
            "import json\n"
            "from ga100vfi.console import ga100_ff as native\n"
            "fields=(native.DP_COLUMN,native.COLUMN_FIELDS[0],native.COLUMN_FIELDS[1])\n"
            "print(json.dumps([{'name':f.name,'row':f.row,'burn_bit':f.burn_bit,"
            "'data_bit':f.data_bit,'undo_bit':f.undo_bit} for f in fields]))\n"
        )
        completed = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=CONSOLE_SOURCE / "host",
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        fields = json.loads(completed.stdout)
        self.assertEqual(
            fields,
            [
                {
                    "name": "OPT_SM_SPEED_SELECT_DP_CONTROL",
                    "row": 6,
                    "burn_bit": 27,
                    "data_bit": 26,
                    "undo_bit": 27,
                },
                {
                    "name": "OPT_ECC_EN",
                    "row": 6,
                    "burn_bit": 28,
                    "data_bit": 28,
                    "undo_bit": 29,
                },
                {
                    "name": "OPT_ROW_REMAPPER_EN",
                    "row": 48,
                    "burn_bit": 5,
                    "data_bit": 5,
                    "undo_bit": None,
                },
            ],
        )


if __name__ == "__main__":
    unittest.main()
