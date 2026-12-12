# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Self-contained multi-target B4 intersection and a fifth strict refusal.

The seven records resemble HBM, SM, PCIe and NVLink option blocks. Their field
names and effects are *not* established here. This proves only that distinct
producer containers encode the same conventional FF row append and final
chain/block values against one complete synthetic image. Danylo's native plan
requires a complete policy-specific change ledger, so arbitrary matching rows
must be refused there. Direct columns, IFF/RIR, SW-IFF and irreversible
execution are outside the common B4 intersection.
"""

import hashlib
import json
import unittest

import xray_console_compat as console
import xray_format_ir as ir


def _record(chain, block, data):
    return (data << 16) | (block << 6) | chain


# These are block-level values, not verified feature-field coordinates.
TARGETS = (
    ("synthetic_hbm", 1, 6, 0xF000, 0xE000),
    ("synthetic_sm", 1, 12, 0x00FF, 0x00FE),
    ("synthetic_pcie_39", 2, 39, 0x0782, 0x0580),
    ("synthetic_pcie_49", 2, 49, 0x00E4, 0x0024),
    ("synthetic_pcie_47", 2, 47, 0x0059, 0x0000),
    ("synthetic_pcie_46", 2, 46, 0xA000, 0x8000),
    ("synthetic_nvlink", 1, 23, 0x002F, 0x0028),
)

# Native ffcalc field attributions for the changed bits in TARGETS. These are
# producer-format declarations only; the synthetic block values do not prove
# any feature effect. Other producers below retain their own target labels.
FFCALC_FIELDS = (
    ("fbpa_disable",),
    ("tpc_gpc0_disable",),
    ("disable_gen3_speed_bit1", "disable_gen3_speed_bit9"),
    ("pcie_boot_gen23_dis", "pcie_boot_gen3_dis"),
    ("pcie_magic_gen4_dis", "magic_d"),
    ("magic_d",),
    ("nvlink_disable",),
)
FFCALC_TARGETS = {
    "fbpa_disable": "0x1c",
    "tpc_gpc0_disable": "0xc0",
    "disable_gen3_speed_bit1": "0x0",
    "disable_gen3_speed_bit9": "0x0",
    "pcie_boot_gen23_dis": "0x0",
    "pcie_boot_gen3_dis": "0x0",
    "pcie_magic_gen4_dis": "0x0",
    "magic_d": "0x200000",
    "nvlink_disable": "0x0",
}


def _images():
    base = [0] * 512
    for ordinal, (_name, chain, block, before, _after) in enumerate(TARGETS):
        base[222 + ordinal] = _record(chain, block, before)
    base[488] = console.TRAP13_HEADER
    base[489] = console.TRAP13_DATA
    post = list(base)
    for ordinal, (_name, chain, block, _before, after) in enumerate(TARGETS):
        post[222 + len(TARGETS) + ordinal] = _record(chain, block, after)
    return base, post


def _ffcalc_dump(base):
    return {
        "sku": "8gb",
        "uuid": "GPU-multitarget-format",
        "fingerprint": "synthetic",
        "ff_rows": {
            str(index): f"0x{value:08x}" for index, value in enumerate(base)
        },
        "option_words": {},
        "info": {},
    }


def _ffcalc_plan():
    return {
        "uuid": "GPU-multitarget-format",
        "fingerprint": "synthetic",
        "burn": [
            {
                "row": 222 + len(TARGETS) + ordinal,
                "chain": chain,
                "block": block,
                "old": f"0x{before:04x}",
                "new": f"0x{after:04x}",
                "record": f"0x{_record(chain, block, after):08x}",
                "fields": list(FFCALC_FIELDS[ordinal]),
            }
            for ordinal, (name, chain, block, before, after) in enumerate(TARGETS)
        ],
        "column": [],
        "targets": FFCALC_TARGETS,
        "incomplete": [],
    }


def _shared_dump(base):
    entries = []
    blanks = []
    for row, value in enumerate(base):
        if value == 0:
            blanks.append(row)
        entries.append(
            {
                "row": row,
                "raw": f"0x{value:08X}",
                "record": (
                    {
                        "chain": value & 31,
                        "iff": (value >> 5) & 1,
                        "block": (value >> 6) & 1023,
                        "data": value >> 16,
                    }
                    if value
                    else None
                ),
            }
        )
    return {"rows": entries, "blank_rows": blanks, "read_errors": []}


def _shared_records():
    return [
        {
            "row": 222 + len(TARGETS) + ordinal,
            "chain": chain,
            "block": block,
            "old_data": f"0x{before:04x}",
            "new_data": f"0x{after:04x}",
            "encoded": f"0x{_record(chain, block, after):08X}",
        }
        for ordinal, (_name, chain, block, before, after) in enumerate(TARGETS)
    ]


def _danylo_backup(base):
    return {
        "schema": 1,
        "policy": "synthetic-compatibility-only",
        "identity": {"pci_id": "10de:20c2", "serial": "synthetic"},
        "main": base,
    }


def _danylo_plan(backup):
    digest = hashlib.sha256(
        json.dumps(backup, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "schema": 1,
        "policy": backup["policy"],
        "backup_hash": digest,
        "identity": backup["identity"],
        "features": ["compute", "memory", "nvlink", "pcie-full"],
        "changes": [],
        "prediction": {},
        "limits": [],
        "records": [
            {
                "row": entry["row"],
                "chain": entry["chain"],
                "block": entry["block"],
                "old": int(entry["old_data"], 16),
                "new": int(entry["new_data"], 16),
                "record": int(entry["encoded"], 16),
            }
            for entry in _shared_records()
        ],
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
        "features": ["vram", "sms", "pcie", "nvlink"],
        "targets": {name: after for name, _chain, _block, _before, after in TARGETS},
        "records": [
            {
                "row": 222 + len(TARGETS) + ordinal,
                "chain": chain,
                "block": block,
                "before": before,
                "after": after,
            }
            for ordinal, (_name, chain, block, before, after) in enumerate(TARGETS)
        ],
        "free_before": 488 - (222 + len(TARGETS)),
        "gen3_bit": 9,
        "iff_records": [],
        "iff_start_after": 488,
        "column_records": [],
        "iff_patches": [],
    }


class MultiTargetCrossProducerTests(unittest.TestCase):
    def _plans(self):
        base, post = _images()
        ffcalc_base = ir.parse_ffcalc_snapshot(_ffcalc_dump(base))
        ffcalc_plan = ir.parse_ffcalc_plan(_ffcalc_plan(), ffcalc_base, post)

        shared = _shared_dump(base)
        cmp_base = ir.parse_cmpglitch_dump(shared)
        cmp_plan = ir.parse_cmpglitch_plan(
            {"mode": "unlock", "records": _shared_records()}, cmp_base, post
        )

        tools_base = ir.parse_cmpglitch_dump(shared, "ga100-ff-tools")
        last, fingerprint = ir._ga100_ff_tools_fingerprint(dict(tools_base.rows))
        # This producer emits three mode-specific plans from one baseline,
        # assigning disjoint ascending rows. It does not emit one compound plan.
        tools_plans = []
        shared_records = _shared_records()
        for mode, order, selected in (
            ("sm_hbm", 1, shared_records[:2]),
            ("pcie_gen3_gen4", 2, shared_records[2:6]),
            ("nvlink", 3, shared_records[6:]),
        ):
            stage_post = list(base)
            for entry in selected:
                stage_post[entry["row"]] = int(entry["encoded"], 16)
            tools_plans.append(
                ir.parse_ga100_ff_tools_plan(
                    {
                        "mode": mode,
                        "card": "synthetic-card",
                        "order": order,
                        "source_dump": "synthetic.json",
                        "source_defects": "synthetic.json",
                        "baseline": {"last_row": last, "fingerprint": fingerprint},
                        "unchanged_fields": {},
                        "records": selected,
                    },
                    tools_base,
                    stage_post,
                )
            )

        console_base = console.parse_console_snapshot(_console_snapshot(base))
        console_plan = console.parse_console_plan(
            _console_plan(console_base), console_base, post
        )
        return (
            base,
            post,
            {
                "ffcalc": ffcalc_plan,
                "CMPGlitch": cmp_plan,
                "ga100-ff-tools": tuple(tools_plans),
                "console": console_plan,
            },
        )

    def test_danylo_matching_rows_without_native_change_ledger_are_refused(self):
        base, post = _images()
        backup = _danylo_backup(base)
        with self.assertRaises(ir.FormatIRError):
            ir.parse_dstoro_plan(_danylo_plan(backup), backup, post)

    def test_seven_block_final_image_matches_with_staged_ga100_tools(self):
        base, expected, plans = self._plans()
        self.assertNotEqual(base, expected)
        expected_state = {
            (chain, block): after for _name, chain, block, _before, after in TARGETS
        }
        for producer, item in plans.items():
            with self.subTest(producer=producer):
                components = item if isinstance(item, tuple) else (item,)
                for plan in components:
                    self.assertIn("B4", plan.roundtrip_levels)
                    if producer == "console":
                        self.assertFalse(plan.validation["execution_eligible"])
                    else:
                        self.assertFalse(plan.authorization["execution_eligible"])
                    losses = " ".join(plan.projection_losses).lower()
                    self.assertTrue(
                        any(
                            marker in losses
                            for marker in (
                                "logical target",
                                "feature effects",
                                "producer claims",
                            )
                        ),
                        losses,
                    )
                if producer == "ga100-ff-tools":
                    # Every native mode has B4 against the *same* original
                    # image. The producer's route composes their disjoint rows;
                    # no single compound B4 plan is claimed for this tool.
                    physical = list(base)
                    planned_rows: set[int] = set()
                    for plan in components:
                        for record in plan.records:
                            self.assertNotIn(record.row, planned_rows)
                            planned_rows.add(record.row)
                            physical[record.row] = record.encoded
                elif producer == "console":
                    physical = list(item.post_rows)
                else:
                    physical = [item.post_rows[row] for row in range(512)]
                self.assertEqual(physical, expected)
                decoded = ir.replay_ff(dict(enumerate(physical)))
                self.assertEqual(decoded, expected_state)

    def test_ffcalc_expected_post_mismatch_is_refused(self):
        _base, expected, _plans = self._plans()
        incorrect = list(expected)
        incorrect[235] ^= 0x10000
        ffcalc_base = ir.parse_ffcalc_snapshot(_ffcalc_dump(_images()[0]))
        with self.assertRaises(ir.FormatIRError):
            ir.parse_ffcalc_plan(_ffcalc_plan(), ffcalc_base, incorrect)


if __name__ == "__main__":
    unittest.main()
