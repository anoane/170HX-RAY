#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare ffcalc and console direct-column replay on one complete image.

The hard-row values mirror the current ffcalc format fixture. This is an
offline, synthetic intersection of two producer formats: it checks physical
row deltas and typed adjacent RCHK coordinates, not feature behavior, column
programming safety, or authorization.
"""

import unittest

import xray_console_compat as console
import xray_format_ir as ir

BASE_WORD = 0x86500003
DP_WORD = 0x8E500003
POST_WORD = 0x9E500003


def _record(chain, block, data):
    return (data << 16) | (block << 6) | chain


def _images():
    base = [0] * 512
    base[6] = base[7] = BASE_WORD
    base[222] = _record(1, 23, 0x002F)
    base[488] = console.TRAP13_HEADER
    base[489] = console.TRAP13_DATA
    post = list(base)
    post[6] = post[7] = POST_WORD
    return base, post


def _columns():
    return [
        {
            "group": group,
            "name": name,
            "row": row,
            "bit": bit,
            "delta_mask": 1 << bit,
            "before": before,
            "after": after,
        }
        for group, name, bit, before, after in (
            (
                "col_fp64",
                "OPT_SM_SPEED_SELECT_DP_CONTROL",
                27,
                BASE_WORD,
                DP_WORD,
            ),
            ("col_ecc", "OPT_ECC_EN", 28, DP_WORD, POST_WORD),
        )
        for row in (6, 7)
    ]


def _ffcalc_plan():
    return {
        "uuid": "GPU-direct-column-format",
        "fingerprint": "synthetic",
        "burn": [],
        "column": _columns(),
        "targets": {"dp_control": "0x1", "ecc_enable": "0x1"},
        "incomplete": [],
    }


def _console_snapshot(base):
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


def _console_plan(snapshot):
    return {
        "bdf": snapshot.bdf,
        "boot_id": snapshot.boot_id,
        "source_sha256": snapshot.source_sha256,
        "features": ["sm_speed", "ecc"],
        "targets": {"dp_control": 1, "ecc_enable": 1},
        "records": [],
        "free_before": 265,
        "gen3_bit": None,
        "iff_records": [],
        "iff_start_after": 488,
        "column_records": [
            {
                "row": entry["row"],
                "bit": entry["bit"],
                "before": entry["before"],
                "after": entry["after"],
                "name": entry["name"],
            }
            for entry in _columns()
        ],
        "iff_patches": [],
    }


class DirectColumnCrossProducerTests(unittest.TestCase):
    def setUp(self):
        base, post = _images()
        self.base = base
        self.post = post
        self.ffcalc_dump = {
            "sku": "8gb",
            "uuid": "GPU-direct-column-format",
            "fingerprint": "synthetic",
            "ff_rows": {
                f"{row:03d}": f"0x{value:08x}" for row, value in enumerate(base)
            },
            "option_words": {},
            "info": {},
        }

    def test_paired_dp_and_ecc_columns_have_identical_physical_post(self):
        ffcalc_base = ir.parse_ffcalc_snapshot(self.ffcalc_dump)
        ffcalc_plan = ir.parse_ffcalc_plan(_ffcalc_plan(), ffcalc_base, self.post)
        console_base = console.parse_console_snapshot(_console_snapshot(self.base))
        console_plan = console.parse_console_plan(
            _console_plan(console_base), console_base, self.post
        )

        self.assertIn("B4", ffcalc_plan.roundtrip_levels)
        self.assertIn("B4", console_plan.roundtrip_levels)
        self.assertEqual([ffcalc_plan.post_rows[row] for row in range(512)], self.post)
        self.assertEqual(list(console_plan.post_rows), self.post)
        self.assertEqual(
            [
                (write.row, write.bit, write.before, write.after)
                for write in ffcalc_plan.column_writes
            ],
            [
                (op.row, op.metadata["bit"], op.before, op.after)
                for op in console_plan.operations
            ],
        )
        self.assertEqual(
            console_plan.required_rchk_columns,
            tuple(sorted(row * 32 + bit for row in (6, 7) for bit in (26, 27, 28, 29))),
        )
        self.assertTrue(console_plan.validation["rir_collision_gate"])
        self.assertFalse(ffcalc_plan.authorization["execution_eligible"])
        self.assertFalse(console_plan.validation["execution_eligible"])

    def test_incomplete_pair_is_refused_by_both_formats(self):
        ffcalc_base = ir.parse_ffcalc_snapshot(self.ffcalc_dump)
        ffcalc_bad = _ffcalc_plan()
        ffcalc_bad["column"] = ffcalc_bad["column"][:-1]
        with self.assertRaises(ir.FormatIRError):
            ir.parse_ffcalc_plan(ffcalc_bad, ffcalc_base, self.post)

        console_base = console.parse_console_snapshot(_console_snapshot(self.base))
        console_bad = _console_plan(console_base)
        console_bad["column_records"] = console_bad["column_records"][:-1]
        with self.assertRaises(console.ConsoleCompatError):
            console.parse_console_plan(console_bad, console_base, self.post)


if __name__ == "__main__":
    unittest.main()
