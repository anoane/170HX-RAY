#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
import importlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT.parent / "research-sources"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CONSOLE = load_module("xray_console_compat_test", ROOT / "xray_console_compat.py")
IR = load_module("xray_format_ir_differential_test", ROOT / "xray_format_ir.py")


def ff_word(chain, block, data):
    return (data << 16) | (block << 6) | chain


def base_rows():
    rows = [0] * 512
    rows[222] = ff_word(1, 7, 0x1234)
    rows[488] = CONSOLE.TRAP13_HEADER
    rows[489] = CONSOLE.TRAP13_DATA
    return rows


def snapshot_document(rows=None):
    rows = base_rows() if rows is None else list(rows)
    return {
        "bdf": "0000:01:00.0",
        "rows": rows,
        "registers": {"iff": (511 << 16) | 488},
        "boot_id": "boot-test",
        "pci_device": 0x20C2,
        "captured_utc": "2026-12-02T12:00:00+00:00",
        "rir_rows": [0] * 8,
        "card_id": "fixture-card",
    }


def typed_plan_document(snapshot, full=True):
    document = {
        "bdf": snapshot.bdf,
        "boot_id": snapshot.boot_id,
        "source_sha256": snapshot.source_sha256,
        "features": ["pcie"] if not full else ["pcie", "ecc", "p2p"],
        "targets": {"test_target": 1},
        "records": [
            {
                "row": 223,
                "chain": 1,
                "block": 7,
                "before": 0x1234,
                "after": 0x5678,
            }
        ],
        "free_before": 265,
        "gen3_bit": 9,
        "iff_records": [],
        "iff_start_after": 488,
        "column_records": [],
        "iff_patches": [],
    }
    if full:
        address = 0x820228
        document["column_records"] = [
            {
                "row": row,
                "bit": 28,
                "before": 0,
                "after": 1 << 28,
                "name": "OPT_ECC_EN",
            }
            for row in (6, 7)
        ]
        document["iff_records"] = [
            {
                "row": 486,
                "word": ((address >> 2) << 6) | 0x3D,
                "address": address,
                "role": "WRITE_DW header",
            },
            {
                "row": 487,
                "word": 1,
                "address": address,
                "role": "data",
            },
        ]
        document["iff_start_after"] = 486
        document["iff_patches"] = [
            {
                "row": 488,
                "before": CONSOLE.TRAP13_HEADER,
                "after": CONSOLE.P2P_HEADER,
                "address": CONSOLE.P2P_PLM,
                "role": "header",
            },
            {
                "row": 489,
                "before": CONSOLE.TRAP13_DATA,
                "after": 0xFFFFFFFF,
                "address": CONSOLE.P2P_PLM,
                "role": "data",
            },
        ]
    return document


def apply_typed_plan(document, rows=None):
    image = base_rows() if rows is None else list(rows)
    for record in document["column_records"]:
        image[record["row"]] = record["after"]
    for record in document["records"]:
        image[record["row"]] = ff_word(
            record["chain"], record["block"], record["after"]
        )
    for record in document["iff_records"]:
        image[record["row"]] = record["word"]
    for record in document["iff_patches"]:
        image[record["row"]] = record["after"]
    return image


class ConsoleTypedCodecTests(unittest.TestCase):
    def test_never_write_guard_is_typed(self):
        for row in (0, 1):
            for kind in ("ff", "direct", "iff"):
                with self.subTest(row=row, kind=kind):
                    with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "rows 0 and 1"):
                        CONSOLE.require_not_never_write(row, 1, kind)
        with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "FF record bit 5"):
            CONSOLE.require_not_never_write(223, 0x21, "ff")
        self.assertIsNone(CONSOLE.never_write_reason(48, 1 << 5, "direct"))
        for address, name in CONSOLE.NEVER_WRITE_IFF_TARGETS.items():
            header = ((address >> 2) << 6) | 0x3D
            with self.subTest(address=address):
                with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, name):
                    CONSOLE.require_not_never_write(484, header, "iff")

        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        plan = typed_plan_document(snapshot, full=False)
        plan["column_records"] = [
            {"row": row, "bit": 5, "before": 0, "after": 1 << 5,
             "name": "OPT_ROW_REMAPPER_EN"} for row in (48, 49)
        ]
        parsed = CONSOLE.parse_console_plan(plan, snapshot)
        self.assertEqual([op.row for op in parsed.operations[:2]], [48, 49])

    def test_never_write_guard_covers_all_import_boundaries(self):
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        address = 0x823824
        header = ((address >> 2) << 6) | 0x3D
        plan = typed_plan_document(snapshot, full=False)
        plan["iff_start_after"] = 486
        plan["iff_records"] = [
            {"row": 486, "word": header, "address": address,
             "role": "WRITE_DW header"},
            {"row": 487, "word": 1, "address": address, "role": "data"},
        ]
        with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "ROW_REMAP"):
            CONSOLE.parse_console_plan(plan, snapshot)
        with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "ROW_REMAP"):
            CONSOLE.parse_console_queue(
                [{"word": header, "src": "test", "customRow": 484,
                  "kind": "iff"}], "localstorage"
            )
        with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "ROW_REMAP"):
            CONSOLE.parse_console_queue(
                {"bdf": snapshot.bdf, "records": [
                    {"row": 484, "value": header, "kind": "iff"},
                    {"row": 485, "value": 1, "kind": "iff"},
                ]}, "api"
            )

    def test_snapshot_plan_all_planes_and_unknown_members_round_trip(self):
        snapshot_source = snapshot_document()
        snapshot_source["future_snapshot_member"] = {"kept": [1, 2]}
        snapshot_bytes = json.dumps(snapshot_source, indent=3).encode()
        snapshot = CONSOLE.parse_console_snapshot(snapshot_bytes)
        self.assertEqual(snapshot.to_source_bytes(), snapshot_bytes)
        self.assertEqual(snapshot.physical_iff_start, 488)
        self.assertEqual(snapshot.ff_state[(1, 7)], 0x1234)
        self.assertEqual(snapshot.iff_commands[0].row, 488)

        plan_source = typed_plan_document(snapshot)
        plan_source["future_plan_member"] = "kept"
        plan_source["records"][0]["future_record_member"] = 7
        plan_bytes = json.dumps(plan_source, indent=2).encode()
        expected = apply_typed_plan(plan_source)
        plan = CONSOLE.parse_console_plan(plan_bytes, snapshot, expected)
        self.assertEqual(plan.to_source_bytes(), plan_bytes)
        self.assertIn("B4", plan.roundtrip_levels)
        self.assertEqual(
            [operation.plane for operation in plan.operations],
            [
                "direct-column",
                "direct-column",
                "ff-append",
                "iff-append",
                "iff-append",
                "iff-patch",
                "iff-patch",
            ],
        )
        self.assertEqual(
            plan.required_rchk_columns,
            (
                6 * 32 + 28,
                6 * 32 + 29,
                7 * 32 + 28,
                7 * 32 + 29,
            ),
        )
        self.assertFalse(plan.validation["execution_eligible"])

    def test_snapshot_does_not_fill_missing_rows_or_accept_bad_iff_geometry(self):
        incomplete = snapshot_document()
        incomplete["rows"] = incomplete["rows"][:-1]
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_snapshot(incomplete)
        inside_operand = snapshot_document()
        inside_operand["registers"]["iff"] = (511 << 16) | 489
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_snapshot(inside_operand)

    def test_plan_rejects_untyped_column_and_changed_iff_suffix(self):
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        plan = typed_plan_document(snapshot)
        plan["column_records"][0]["bit"] = 29
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_plan(plan, snapshot)

    def test_column_pairs_allow_sequential_distinct_bits_on_same_rows(self):
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        plan = typed_plan_document(snapshot)
        plan["features"].append("sm_speed")
        for row in (6, 7):
            plan["column_records"].append(
                {
                    "row": row,
                    "bit": 27,
                    "before": 1 << 28,
                    "after": (1 << 28) | (1 << 27),
                    "name": "OPT_SM_SPEED_SELECT_DP_CONTROL",
                }
            )
        parsed = CONSOLE.parse_console_plan(plan, snapshot)
        self.assertEqual(
            [(op.row, op.metadata.get("bit")) for op in parsed.operations[:4]],
            [(6, 28), (7, 28), (6, 27), (7, 27)],
        )
        self.assertEqual(parsed.post_rows[6], (1 << 28) | (1 << 27))
        self.assertEqual(parsed.post_rows[7], (1 << 28) | (1 << 27))

        duplicate = typed_plan_document(snapshot)
        duplicate["column_records"].append(
            {
                "row": 6,
                "bit": 28,
                "before": 1 << 28,
                "after": 1 << 28,
                "name": "OPT_ECC_EN",
            }
        )
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_plan(duplicate, snapshot)

    def test_column_plan_requires_both_copies_and_rejects_rir_collision(self):
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        one_copy = typed_plan_document(snapshot)
        one_copy["column_records"] = one_copy["column_records"][:1]
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_plan(one_copy, snapshot)

        colliding = snapshot_document()
        colliding["rir_rows"][0] = ((6 * 32 + 29) << 2) | 1
        collision_snapshot = CONSOLE.parse_console_snapshot(colliding)
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_plan(
                typed_plan_document(collision_snapshot), collision_snapshot
            )

        no_rir = snapshot_document()
        no_rir["rir_rows"] = None
        no_rir_snapshot = CONSOLE.parse_console_snapshot(no_rir)
        parsed = CONSOLE.parse_console_plan(
            typed_plan_document(no_rir_snapshot), no_rir_snapshot
        )
        self.assertFalse(parsed.validation["rir_collision_gate"])
        self.assertIn(
            "RIR rows were not serialized", " ".join(parsed.projection_losses)
        )

    def test_p2p_patch_must_be_the_exact_adjacent_header_data_pair(self):
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        header_only = typed_plan_document(snapshot)
        header_only["iff_patches"] = header_only["iff_patches"][:1]
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_plan(header_only, snapshot)

        nonadjacent = typed_plan_document(snapshot)
        nonadjacent["iff_patches"][1]["row"] = 490
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_plan(nonadjacent, snapshot)

        wrong_order = typed_plan_document(snapshot)
        wrong_order["iff_patches"].reverse()
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_plan(wrong_order, snapshot)

        plan = typed_plan_document(snapshot)
        plan["iff_patches"][1]["after"] = 0xFFFFFFFE
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_plan(plan, snapshot)

    def test_current_console_dataclasses_validate_native_typed_records(self):
        path = (
            SOURCES
            / "portz3r0-pico-ga100vfi-console-current"
            / "host"
            / "ga100vfi"
            / "console"
            / "ga100_ff.py"
        )
        if not path.exists():
            self.skipTest("current pico console source checkout is unavailable")
        producer = load_module("pico_console_current_fixture", path)
        snap = producer.Snapshot(**snapshot_document())
        self.assertEqual(snap.end, 488)
        self.assertEqual(snap.blocks[(1, 7)], 0x1234)
        self.assertEqual(snap.iff_commands[0].row, 488)

        native_columns = [
            producer.ColumnRecord(row, 28, 0, 1 << 28, "OPT_ECC_EN") for row in (6, 7)
        ]
        native_patch = producer.IffPatch(
            488,
            producer.TRAP13_HEADER,
            producer.P2P_HEADER,
            producer.P2P_PLM,
            "header",
        )
        for native_column in native_columns:
            producer.validate_column_record(native_column)
        producer.validate_iff_patch(native_patch)
        plan = typed_plan_document(CONSOLE.parse_console_snapshot(snapshot_document()))
        self.assertEqual(
            [asdict(column) for column in native_columns], plan["column_records"]
        )
        self.assertEqual(asdict(native_patch), plan["iff_patches"][0])


class ConsoleSSOverrideTests(unittest.TestCase):
    UPSTREAM = (
        SOURCES
        / "portz3r0-pico-ga100vfi-console-2026-12-30"
        / "host"
        / "ga100vfi"
        / "console"
        / "ga100_ff.py"
    )
    UPSTREAM_SHA256 = "44e86babb9d4f9f173268d5446e995b88e58fcd53ec36079ed44c3858a2da417"

    @staticmethod
    def plan(snapshot, *, appended=True):
        occupied = [
            row
            for row in range(CONSOLE.FF_START, snapshot.physical_iff_start)
            if snapshot.rows[row]
        ]
        free_before = snapshot.physical_iff_start - (
            max(occupied, default=CONSOLE.FF_START - 1) + 1
        )
        records = (
            [
                {
                    "row": row,
                    "word": word,
                    "address": CONSOLE.SS0_ADDRESS if row < 486 else CONSOLE.SS1_ADDRESS,
                    "role": "WRITE_DW header" if row % 2 == 0 else "data",
                }
                for row, word in CONSOLE.SS_OVERRIDE_ROWS.items()
            ]
            if appended
            else []
        )
        return {
            "bdf": snapshot.bdf,
            "boot_id": snapshot.boot_id,
            "source_sha256": snapshot.source_sha256,
            "features": ["ss_override"],
            "targets": {},
            "records": [],
            "free_before": free_before,
            "gen3_bit": None,
            "iff_records": records,
            "iff_start_after": 484 if appended else snapshot.physical_iff_start,
            "column_records": [],
            "iff_patches": [],
        }

    def test_exact_conditional_tuple_round_trips_with_complete_post(self):
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        source = self.plan(snapshot)
        expected = apply_typed_plan(source)
        source_bytes = json.dumps(source, indent=2).encode()
        parsed = CONSOLE.parse_console_plan(source_bytes, snapshot, expected)
        self.assertEqual(parsed.to_source_bytes(), source_bytes)
        self.assertEqual(parsed.post_rows, tuple(expected))
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertTrue(parsed.validation["exact_ss_override_tuple"])
        self.assertFalse(parsed.validation["execution_eligible"])
        self.assertEqual(
            [(op.row, op.after) for op in parsed.operations],
            list(CONSOLE.SS_OVERRIDE_ROWS.items()),
        )

    def test_already_recorded_tuple_is_not_appended_again(self):
        rows = base_rows()
        for row, word in CONSOLE.SS_OVERRIDE_ROWS.items():
            rows[row] = word
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document(rows))
        source = self.plan(snapshot, appended=False)
        parsed = CONSOLE.parse_console_plan(source, snapshot, rows)
        self.assertEqual(parsed.operations, ())
        self.assertEqual(parsed.post_rows, tuple(rows))
        duplicate = self.plan(snapshot)
        for record in duplicate["iff_records"]:
            record["row"] -= 4
        duplicate["iff_start_after"] = 480
        with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "duplicate append"):
            CONSOLE.parse_console_plan(duplicate, snapshot)

    def test_partial_foreign_and_wrong_target_are_refused(self):
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        bad = self.plan(snapshot)
        bad["iff_records"][-1]["word"] = 9
        with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "exact blank"):
            CONSOLE.parse_console_plan(bad, snapshot)

        half = base_rows()
        half[484] = CONSOLE.SS_OVERRIDE_ROWS[484]
        half[485] = CONSOLE.SS_OVERRIDE_ROWS[485]
        half_snapshot = CONSOLE.parse_console_snapshot(snapshot_document(half))
        with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "partially present"):
            CONSOLE.parse_console_plan(self.plan(half_snapshot, appended=False), half_snapshot)

        foreign = base_rows()
        foreign[484] = 0x10
        foreign_snapshot = CONSOLE.parse_console_snapshot(snapshot_document(foreign))
        with self.assertRaisesRegex(CONSOLE.ConsoleCompatError, "foreign word"):
            CONSOLE.parse_console_plan(self.plan(foreign_snapshot, appended=False), foreign_snapshot)

    def test_native_console_2_planner_emits_identical_tuple(self):
        if not self.UPSTREAM.is_file():
            self.skipTest("pinned console 2.0 source checkout is unavailable")
        self.assertEqual(
            hashlib.sha256(self.UPSTREAM.read_bytes()).hexdigest(),
            self.UPSTREAM_SHA256,
        )
        producer = load_module("pico_console_2_ss_override_fixture", self.UPSTREAM)
        native_snapshot = producer.Snapshot(**snapshot_document())
        native_feature = producer.ss_override_feature(native_snapshot)
        self.assertFalse(native_feature.blocked)
        self.assertEqual(
            native_feature.iff_targets,
            dict(CONSOLE.SS_OVERRIDE_TARGETS),
        )
        with patch.object(
            producer,
            "inventory",
            return_value=({"ss_override": native_feature}, {}),
        ):
            native_plan = producer.make_plan(native_snapshot, ["ss_override"])
        self.assertEqual(
            [(record.row, record.word) for record in native_plan.iff_records],
            list(CONSOLE.SS_OVERRIDE_ROWS.items()),
        )
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        native_bytes = json.dumps(asdict(native_plan), indent=2).encode()
        expected = list(native_snapshot.rows)
        for record in native_plan.iff_records:
            expected[record.row] = record.word
        parsed = CONSOLE.parse_console_plan(native_bytes, snapshot, expected)
        self.assertEqual(parsed.to_source_bytes(), native_bytes)
        self.assertEqual(parsed.post_rows, tuple(expected))


class ConsoleQueueAndJournalTests(unittest.TestCase):
    def test_local_queue_keeps_omitted_undefined_members_at_b1_only(self):
        queue = [{"word": ff_word(1, 7, 0x5678), "src": "master", "mirror": False}]
        source = json.dumps(queue, indent=4).encode()
        parsed = CONSOLE.parse_console_queue(source, "localstorage")
        self.assertEqual(parsed.to_source_bytes(), source)
        self.assertEqual(parsed.records[0]["kind"], "ff")
        self.assertEqual(parsed.records[0]["customRow"], None)
        self.assertEqual(parsed.roundtrip_levels, ("B0", "B1"))

    def test_api_queue_replays_planes_and_uses_typed_adjacent_columns(self):
        snapshot = CONSOLE.parse_console_snapshot(snapshot_document())
        records = [
            {"row": 6, "value": 1 << 28, "old": 0, "kind": "direct", "mirror": False},
            {"row": 7, "value": 1 << 28, "old": 0, "kind": "direct", "mirror": False},
            {
                "row": 223,
                "value": ff_word(1, 7, 0x5678),
                "old": 0,
                "kind": "ff",
                "mirror": False,
            },
            {"row": 484, "value": 0x082381FD, "old": 0, "kind": "iff", "mirror": False},
            {"row": 485, "value": 0x88888888, "old": 0, "kind": "iff", "mirror": False},
            {"row": 486, "value": 0x0823823D, "old": 0, "kind": "iff", "mirror": False},
            {"row": 487, "value": 0x00000008, "old": 0, "kind": "iff", "mirror": False},
        ]
        expected = list(snapshot.rows)
        for record in records:
            expected[record["row"]] = record["value"]
        source = json.dumps(
            {
                "bdf": snapshot.bdf,
                "records": records,
                "future_queue_member": True,
            },
            indent=2,
        ).encode()
        parsed = CONSOLE.parse_console_queue(
            source, "api", snapshot=snapshot, expected_post=expected
        )
        self.assertEqual(parsed.to_source_bytes(), source)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(
            parsed.required_rchk_columns,
            (6 * 32 + 28, 6 * 32 + 29, 7 * 32 + 28, 7 * 32 + 29),
        )
        canonical = json.dumps(
            [[r["row"], r["value"], r["old"], r["kind"], 0] for r in records],
            separators=(",", ":"),
        )
        wanted = hashlib.sha256((snapshot.bdf + "|" + canonical).encode()).hexdigest()
        self.assertEqual(parsed.fingerprint, wanted)
        self.assertTrue(parsed.validation["fixed_macro_rows_are_console_specific"])

    def test_api_queue_refuses_partial_iff_and_never_invents_a_baseline(self):
        valid = {
            "bdf": "0000:01:00.0",
            "records": [
                {
                    "row": 223,
                    "value": ff_word(1, 7, 0x5678),
                    "kind": "ff",
                }
            ],
        }
        parsed = CONSOLE.parse_console_queue(valid, "api")
        self.assertEqual(parsed.roundtrip_levels, ("B1",))
        partial = {
            "bdf": "0000:01:00.0",
            "records": [{"row": 484, "value": 0x082381FD, "kind": "iff"}],
        }
        with self.assertRaises(CONSOLE.ConsoleCompatError):
            CONSOLE.parse_console_queue(partial, "api")

    def _journal(self):
        snapshot_doc = snapshot_document()
        snapshot = CONSOLE.parse_console_snapshot(snapshot_doc)
        plan_doc = typed_plan_document(snapshot)
        plan = CONSOLE.parse_console_plan(plan_doc, snapshot)
        utc = "2026-12-02T12:00:00+00:00"
        events = [
            {
                "event": "authorized",
                "utc": utc,
                "snapshot": snapshot_doc,
                "plan": plan_doc,
                "rir_rows": [0] * 8,
            }
        ]
        for operation in plan.operations:
            if operation.plane == "ff-append":
                phases = [
                    ("stage", operation.after & ~0x1F, operation.after & ~0x1F),
                    ("activate", operation.after & 0x1F, operation.after),
                ]
            elif operation.plane == "direct-column":
                phases = [("column", operation.delta, operation.after)]
            elif operation.plane == "iff-patch":
                phases = [("iff_retarget", operation.delta, operation.after)]
            else:
                phases = [("iff", operation.after, operation.after)]
            for phase, delta, expected in phases:
                events.extend(
                    (
                        {
                            "event": "program_intent",
                            "utc": utc,
                            "row": operation.row,
                            "phase": phase,
                            "delta": delta,
                            "expected": expected,
                        },
                        {
                            "event": "command_may_be_issued",
                            "utc": utc,
                            "row": operation.row,
                            "phase": phase,
                        },
                        {
                            "event": "verified",
                            "utc": utc,
                            "row": operation.row,
                            "phase": phase,
                            "word": expected,
                        },
                    )
                )
        events.append(
            {
                "event": "complete",
                "utc": utc,
                "rows_sha256": CONSOLE.digest_rows(plan.post_rows),
                "rows": list(plan.post_rows),
            }
        )
        events.append({"event": "session_finished", "utc": utc})
        return events

    def test_journal_replays_durable_phases_and_preserves_jsonl(self):
        events = self._journal()
        source = "\n".join(json.dumps(event) for event in events) + "\n"
        parsed = CONSOLE.parse_console_journal(source)
        self.assertEqual(parsed.status, "complete")
        self.assertEqual(parsed.to_source_bytes(), source.encode())
        self.assertEqual(parsed.completed_rows, parsed.plan.post_rows)

        ambiguous = events[:3]
        self.assertEqual(ambiguous[-1]["event"], "command_may_be_issued")
        parsed_ambiguous = CONSOLE.parse_console_journal(
            "\n".join(json.dumps(event) for event in ambiguous) + "\n"
        )
        self.assertEqual(parsed_ambiguous.status, "ambiguous-command")


class CrossProducerDifferentialTests(unittest.TestCase):
    def _dump_documents(self):
        rows = base_rows()
        ffcalc = {
            "sku": "8gb",
            "uuid": "GPU-fixture",
            "fingerprint": "fixture",
            "ff_rows": {str(i): "0x%08x" % value for i, value in enumerate(rows)},
            "option_words": {},
            "info": {},
        }
        entries = []
        for row, value in enumerate(rows):
            decoded = (
                None
                if value == 0
                else {
                    "chain": value & 31,
                    "iff": value >> 5 & 1,
                    "block": value >> 6 & 0x3FF,
                    "data": value >> 16,
                }
            )
            entries.append(
                {
                    "row": row,
                    "raw": "0x%08X" % value,
                    "record": decoded,
                }
            )
        shared = {"rows": entries, "blank_rows": [], "read_errors": []}
        return rows, ffcalc, shared

    def test_same_complete_base_and_target_reach_b4_in_common_ff_formats(self):
        rows, ffcalc_dump, shared_dump = self._dump_documents()
        expected = list(rows)
        encoded = ff_word(1, 7, 0x5678)
        expected[223] = encoded

        ff_base = IR.parse_ffcalc_snapshot(ffcalc_dump)
        ff_plan = IR.parse_ffcalc_plan(
            {
                "uuid": "GPU-fixture",
                "fingerprint": "fixture",
                "burn": [
                    {
                        "row": 223,
                        "chain": 1,
                        "block": 7,
                        "old": "0x1234",
                        "new": "0x5678",
                        "record": "0x%08x" % encoded,
                        # Chain-1 block 7 is wholly inside the pinned
                        # producer's 24-bit FBPA-disable field. This fixture
                        # is producer-valid without claiming an HBM effect.
                        "fields": ["fbpa_disable"],
                    }
                ],
                "targets": {"fbpa_disable": "0xacf00"},
            },
            ff_base,
            expected,
        )

        shared_base = IR.parse_cmpglitch_dump(shared_dump)
        cmp_document = {
            "mode": "unlock",
            "records": [
                {
                    "row": 223,
                    "chain": 1,
                    "block": 7,
                    "old_data": "0x1234",
                    "new_data": "0x5678",
                    "encoded": "0x%08X" % encoded,
                }
            ],
        }
        cmp_source = json.dumps(cmp_document, indent=3).encode()
        cmp_plan = IR.parse_cmpglitch_plan(cmp_source, shared_base, expected)

        tools_base = IR.parse_cmpglitch_dump(shared_dump, "ga100-ff-tools")
        last, fingerprint = IR._ga100_ff_tools_fingerprint(dict(tools_base.rows))
        tools_document = {
            "mode": "sm_hbm",
            "card": "fixture",
            "order": 1,
            "source_dump": "fixture.json",
            "source_defects": "fixture.json",
            "baseline": {"last_row": last, "fingerprint": fingerprint},
            "unchanged_fields": {},
            "records": [
                {
                    "row": 223,
                    "chain": 1,
                    "block": 7,
                    "old_data": "0x1234",
                    "new_data": "0x5678",
                    "encoded": "0x%08X" % encoded,
                }
            ],
        }
        tools_source = json.dumps(tools_document, indent=4).encode()
        tools_plan = IR.parse_ga100_ff_tools_plan(tools_source, tools_base, expected)

        backup = {
            "schema": 1,
            "policy": "fixture-policy",
            "identity": {"pci_id": "10de:20c2"},
            "main": rows,
        }
        backup_hash = hashlib.sha256(
            json.dumps(backup, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        with self.assertRaisesRegex(IR.FormatIRError, "no declared target"):
            IR.parse_dstoro_plan(
                {
                    "schema": 1,
                    "policy": "fixture-policy",
                    "backup_hash": backup_hash,
                    "identity": backup["identity"],
                    "features": ["compute"],
                    "changes": [],
                    "prediction": {},
                    "limits": [],
                    "records": [
                        {
                            "row": 223,
                            "chain": 1,
                            "block": 7,
                            "old": 0x1234,
                            "new": 0x5678,
                            "record": encoded,
                        }
                    ],
                },
                backup,
                expected,
            )

        console_snapshot = CONSOLE.parse_console_snapshot(snapshot_document(rows))
        console_document = typed_plan_document(console_snapshot, full=False)
        console_plan = CONSOLE.parse_console_plan(
            console_document, console_snapshot, expected
        )
        plans = [ff_plan, cmp_plan, tools_plan]
        for plan in plans:
            self.assertIn("B4", plan.roundtrip_levels)
            self.assertEqual(
                tuple(plan.post_rows[index] for index in range(512)),
                tuple(expected),
            )
            self.assertEqual(IR.replay_ff(plan.post_rows)[(1, 7)], 0x5678)
        self.assertEqual(cmp_plan.to_source_bytes(), cmp_source)
        self.assertEqual(tools_plan.to_source_bytes(), tools_source)
        self.assertIn("B4", console_plan.roundtrip_levels)
        self.assertEqual(console_plan.post_rows, tuple(expected))
        self.assertEqual(console_plan.snapshot.ff_state[(1, 7)], 0x1234)

        losses = (
            " ".join(loss for plan in plans for loss in plan.projection_losses)
            + " "
            + " ".join(console_plan.projection_losses)
        )
        self.assertIn("logical target", losses)
        self.assertIn("producer claims", losses)

    def test_generic_ff_replay_stops_before_iff_operands(self):
        rows = {index: value for index, value in enumerate(base_rows())}
        replay = IR.replay_ff(rows, 222, 511)
        self.assertEqual(replay, {(1, 7): 0x1234})

        baseline = IR.parse_ffcalc_snapshot(
            {
                "sku": "8gb",
                "ff_rows": {str(index): value for index, value in rows.items()},
                "option_words": {},
                "info": {},
            }
        )
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_plan(
                {
                    "burn": [
                        {
                            "row": 490,
                            "chain": 1,
                            "block": 7,
                            "old": 0x1234,
                            "new": 0x5678,
                            "record": ff_word(1, 7, 0x5678),
                            "fields": [],
                        }
                    ],
                    "targets": {},
                },
                baseline,
            )


class ProducerNativeFixtureTests(unittest.TestCase):
    def test_ffcalc_loader_and_simulator_accept_the_same_fixture(self):
        package = SOURCES / "cmp170hx-ffcalc"
        if not package.exists():
            self.skipTest("ffcalc checkout is unavailable")
        sys.path.insert(0, str(package))
        try:
            dump_module = importlib.import_module("ffcalc.dump")
            simulate_module = importlib.import_module("ffcalc.simulate")
            load_dump = dump_module.load_dump
            load_plan = dump_module.load_plan
            simulate = simulate_module.simulate

            rows = base_rows()
            dump = {
                "sku": "8gb",
                "uuid": "GPU-fixture",
                "fingerprint": "fixture",
                "ff_rows": {str(i): "0x%08x" % rows[i] for i in range(512)},
                "option_words": {},
                "info": {},
            }
            encoded = ff_word(1, 7, 0x5678)
            plan = {
                "uuid": "GPU-fixture",
                "fingerprint": "fixture",
                "burn": [
                    {
                        "row": 223,
                        "chain": 1,
                        "block": 7,
                        "old": "0x1234",
                        "new": "0x5678",
                        "record": "0x%08x" % encoded,
                        "fields": ["fbpa_disable"],
                    }
                ],
                "targets": {"fbpa_disable": "0xacf00"},
            }
            with tempfile.TemporaryDirectory() as directory:
                dump_path = Path(directory) / "dump.json"
                plan_path = Path(directory) / "plan.json"
                dump_path.write_text(json.dumps(dump))
                plan_path.write_text(json.dumps(plan))
                native_dump = load_dump(str(dump_path))
                native_plan = load_plan(str(plan_path))
                self.assertFalse(simulate(native_dump, native_plan)["errors"])
                parsed = IR.parse_ffcalc_plan(
                    plan_path.read_bytes(),
                    IR.parse_ffcalc_snapshot(dump_path.read_bytes()),
                )
                self.assertEqual(parsed.to_source_bytes(), plan_path.read_bytes())
        finally:
            sys.path.remove(str(package))

    def test_ga100_ff_tools_native_loader_and_fingerprint_match(self):
        path = SOURCES / "kprinssu-ga100-ff-tools" / "planner" / "ffcard.py"
        if not path.exists():
            self.skipTest("ga100-ff-tools checkout is unavailable")
        producer = load_module("ga100_ff_tools_fixture", path)
        _, _, dump = CrossProducerDifferentialTests()._dump_documents()
        native_rows = producer.load_rows(dump)
        last = producer.occupancy(native_rows)
        _, ours = IR._ga100_ff_tools_fingerprint(native_rows)
        self.assertEqual(producer.fingerprint(native_rows, last), ours)

    def test_xpatrik_cmpglitch_native_replay_accepts_noop_record(self):
        path = SOURCES / "cmpglitch-archive" / "CMPGlitch" / "tools" / "ff_derive.py"
        if not path.exists():
            self.skipTest("CMPGlitch/xPatrik checkout is unavailable")
        producer = load_module("xpatrik_ff_derive_fixture", path)
        chains = {1: {7: 0x1234}}
        defects = {
            target[4]: producer.extract(chains, target[1], target[2], target[3])
            for target in producer.TARGETS
        }
        record = {
            "row": 223,
            "chain": 1,
            "block": 7,
            "old_data": "0x1234",
            "new_data": "0x1234",
            "encoded": "0x%08X" % ff_word(1, 7, 0x1234),
        }
        self.assertTrue(producer.verify(chains, [record], defects))

    def test_retained_danylo_plan_passes_native_validator_and_xray_replay(self):
        tool_path = SOURCES / "dstoro-2026-11-21-unlock-tools" / "ga100_ff.py"
        bundle = SOURCES / "dstoro-2026-11-17-fuse-dumps"
        if not tool_path.exists() or not bundle.exists():
            self.skipTest("Danylo tool/bundle is unavailable")
        producer = load_module("dstoro_native_fixture", tool_path)
        backup = json.loads((bundle / "before" / "backup.json").read_text())
        plan = json.loads((bundle / "plan.json").read_text())
        native_post = producer.validate_plan(backup, plan)
        parsed = IR.parse_dstoro_plan(
            (bundle / "plan.json").read_bytes(), backup, native_post
        )
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(parsed.to_source_bytes(), (bundle / "plan.json").read_bytes())


class StandaloneConsoleCompatibilityCLITests(unittest.TestCase):
    SCRIPT = ROOT / "tools" / "170hx_console_compat.py"

    def run_cli(self, *arguments):
        return subprocess.run(
            [sys.executable, str(self.SCRIPT), *map(str, arguments)],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def test_every_command_help_and_read_only_inspection_path(self):
        for arguments in (
            ("--help",),
            ("schema", "--help"),
            ("snapshot", "--help"),
            ("plan", "--help"),
            ("queue", "--help"),
            ("journal", "--help"),
        ):
            completed = self.run_cli(*arguments)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn("usage:", completed.stdout)

        schema = self.run_cli("schema")
        self.assertEqual(schema.returncode, 0, schema.stderr)
        self.assertFalse(json.loads(schema.stdout)["authority"]["execution_eligible"])

        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            snapshot_doc = snapshot_document()
            snapshot_path = directory / "snapshot.json"
            snapshot_path.write_text(json.dumps(snapshot_doc, indent=2))
            snapshot_ir = CONSOLE.parse_console_snapshot(snapshot_doc)

            plan_doc = typed_plan_document(snapshot_ir)
            plan_path = directory / "plan.json"
            plan_path.write_text(json.dumps(plan_doc, indent=2))
            expected = apply_typed_plan(plan_doc)
            expected_path = directory / "expected.json"
            expected_path.write_text(json.dumps(expected))

            local_queue = [
                {
                    "word": ff_word(1, 7, 0x5678),
                    "src": "fixture",
                    "mirror": False,
                }
            ]
            local_queue_path = directory / "local-queue.json"
            local_queue_path.write_text(json.dumps(local_queue, indent=2))

            api_queue = {
                "bdf": snapshot_ir.bdf,
                "records": [
                    {
                        "row": 223,
                        "value": ff_word(1, 7, 0x5678),
                        "old": 0,
                        "kind": "ff",
                        "mirror": False,
                    }
                ],
            }
            api_queue_path = directory / "api-queue.json"
            api_queue_path.write_text(json.dumps(api_queue, indent=2))
            api_expected = list(snapshot_ir.rows)
            api_expected[223] = ff_word(1, 7, 0x5678)
            api_expected_path = directory / "api-expected.json"
            api_expected_path.write_text(json.dumps(api_expected))

            journal_events = ConsoleQueueAndJournalTests()._journal()
            journal_path = directory / "journal.jsonl"
            journal_path.write_text(
                "\n".join(json.dumps(event) for event in journal_events) + "\n"
            )

            invocations = [
                ("snapshot", snapshot_path),
                (
                    "plan",
                    plan_path,
                    "--snapshot",
                    snapshot_path,
                    "--expected-post",
                    expected_path,
                ),
                ("queue", local_queue_path, "--variant", "localstorage"),
                (
                    "queue",
                    api_queue_path,
                    "--variant",
                    "api",
                    "--snapshot",
                    snapshot_path,
                    "--expected-post",
                    api_expected_path,
                ),
                ("journal", journal_path),
            ]
            for index, invocation in enumerate(invocations):
                report = directory / ("report-%d.json" % index)
                reemit = directory / ("reemit-%d.artifact" % index)
                completed = self.run_cli(
                    *invocation, "--output", report, "--reemit", reemit
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)
                result = json.loads(report.read_text())
                self.assertFalse(result["authority"]["execution_eligible"])
                self.assertTrue(reemit.exists())

            self.assertEqual(
                (directory / "reemit-0.artifact").read_bytes(),
                snapshot_path.read_bytes(),
            )
            self.assertIn(
                "B4",
                json.loads((directory / "report-1.json").read_text())[
                    "roundtrip_levels"
                ],
            )


if __name__ == "__main__":
    unittest.main()
