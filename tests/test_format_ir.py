#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_format_ir", ROOT / "xray_format_ir.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load xray_format_ir.py")
IR = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = IR
SPEC.loader.exec_module(IR)


def word(chain, block, data):
    return (data << 16) | (block << 6) | chain


def main_rows():
    rows = {index: 0 for index in range(512)}
    rows[222] = word(1, 7, 0x1234)
    return rows


def ffcalc_dump(full=True) -> dict[str, Any]:
    rows = main_rows()
    selected = range(512) if full else range(222, 488)
    return {
        "sku": "8gb",
        "uuid": "GPU-test",
        "fingerprint": "fixture",
        "ff_rows": {str(index): "0x%08x" % rows[index] for index in selected},
        "option_words": {"fbp_disable": "0x852"},
        "info": {"secured_burn_feature_enable": "0x1"},
        "unknown_extension": {"preserve": [1, 2, 3]},
    }


def cmp_dump(timeout=None) -> dict[str, Any]:
    rows = main_rows()
    entries: list[dict[str, Any]] = []
    blanks = []
    errors = []
    for index in range(222, 488):
        if index == timeout:
            entries.append({"row": index, "raw": None, "error": "timeout"})
            errors.append(index)
            continue
        value = rows[index]
        decoded = None if value == 0 else {
            "chain": value & 31,
            "iff": (value >> 5) & 1,
            "block": (value >> 6) & 0x3FF,
            "data": value >> 16,
        }
        entries.append({"row": index, "raw": "0x%08X" % value, "record": decoded})
        if value == 0:
            blanks.append(index)
    return {
        "bdf": "0000:01:00.0",
        "read_only": True,
        "shadow_only": False,
        "fusectrl": "0xE0040000",
        "crc_status": "0x55",
        "controller_idle": True,
        "shadow": {"OPT_GPC_DISABLE": "0x1"},
        "rows": entries,
        "blank_rows": blanks,
        "read_errors": errors,
        "chains": {"1": {"7": "0x1234"}},
        "inferred_ff_options": {"OPT_GPC_DISABLE": "0x0"},
        "unknown_extension": "kept",
    }


class DumpIRTests(unittest.TestCase):
    def test_ffcalc_bytes_are_b0_and_unknown_members_survive(self):
        source = json.dumps(ffcalc_dump(), indent=3).encode("utf-8")
        parsed = IR.parse_ffcalc_snapshot(source)
        self.assertIn("B0", parsed.roundtrip_levels)
        self.assertIn("B2", parsed.roundtrip_levels)
        self.assertTrue(parsed.complete_main)
        self.assertEqual(parsed.to_source_bytes(), source)
        self.assertEqual(
            parsed.to_source_document()["unknown_extension"], {"preserve": [1, 2, 3]}
        )
        self.assertFalse(parsed.authorization["execution_eligible"])

    def test_ffcalc_rejects_null_info_and_duplicate_logical_row(self):
        malformed = ffcalc_dump(False)
        malformed["info"]["x"] = None
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_snapshot(malformed)
        malformed = ffcalc_dump(False)
        malformed["ff_rows"][222] = 0
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_snapshot(malformed)

    def test_ffcalc_padded_decimal_rows_accept_equal_aliases_only(self):
        padded = ffcalc_dump()
        padded["ff_rows"] = {
            "%03d" % int(index): value
            for index, value in padded["ff_rows"].items()
        }
        parsed = IR.parse_ffcalc_snapshot(padded)
        self.assertTrue(parsed.complete_main)
        self.assertEqual(parsed.rows[26], main_rows()[26])
        padded["ff_rows"]["26"] = padded["ff_rows"]["026"]
        self.assertTrue(IR.parse_ffcalc_snapshot(padded).complete_main)
        padded["ff_rows"]["26"] = "0x00000001"
        with self.assertRaisesRegex(IR.FormatIRError, "repeats logical row 26"):
            IR.parse_ffcalc_snapshot(padded)

    def test_ffcalc_snapshot_without_physical_rows_keeps_all_rows_unknown(self):
        source = {"sku": "8gb", "option_words": {}, "info": {}}
        parsed = IR.parse_ffcalc_snapshot(source)
        self.assertEqual(len(parsed.unknown_rows), 512)
        self.assertEqual(parsed.rows, {})
        self.assertFalse(parsed.complete_main)
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_plan({"burn": [], "targets": {}}, parsed)

    def test_cmpglitch_timeout_remains_unknown_and_container_is_lossless(self):
        source = cmp_dump(timeout=300)
        parsed = IR.parse_cmpglitch_dump(source)
        self.assertNotIn(300, parsed.rows)
        self.assertIn(300, parsed.unknown_rows)
        self.assertEqual(parsed.to_source_document(), source)
        self.assertEqual(parsed.metadata["read_error_rows"], [300])
        self.assertFalse(parsed.metadata["producer_decoded_state_verified"])

    def test_cmpglitch_refuses_error_list_or_decoded_record_mismatch(self):
        source = cmp_dump(timeout=300)
        source["read_errors"] = []
        with self.assertRaises(IR.FormatIRError):
            IR.parse_cmpglitch_dump(source)
        source = cmp_dump()
        source["rows"][0]["record"]["data"] = 7
        with self.assertRaises(IR.FormatIRError):
            IR.parse_cmpglitch_dump(source)

    def test_public_ff_chain_claim_ignores_factory_row_bit_five(self):
        source = cmp_dump()
        source["rows"].append({
            "row": 6,
            "raw": "0x00000020",
            "record": {"chain": 0, "iff": 1, "block": 0, "data": 0},
        })
        parsed = IR.parse_cmpglitch_dump(source)
        self.assertIn("B3", parsed.roundtrip_levels)
        self.assertEqual(IR.replay_ff(parsed.rows)[(1, 7)], 0x1234)

    def test_ga100_ff_tools_raw_only_loader_subset_is_b2_until_decoded(self):
        raw_only = cmp_dump()
        raw_only.pop("chains")
        for entry in raw_only["rows"]:
            entry.pop("record")
        parsed = IR.parse_cmpglitch_dump(raw_only, "ga100-ff-tools")
        self.assertIn("B2", parsed.roundtrip_levels)
        self.assertNotIn("B3", parsed.roundtrip_levels)
        self.assertEqual(parsed.metadata["missing_decoded_record_rows"], [222])
        self.assertFalse(parsed.metadata["producer_decoded_state_verified"])
        self.assertIn("lack producer decoded", " ".join(parsed.projection_losses))
        self.assertEqual(parsed.to_source_document(), raw_only)

        with self.assertRaisesRegex(IR.FormatIRError, "lacks a decoded record"):
            IR.parse_cmpglitch_dump(raw_only, "CMPGlitch")
        claimed = deepcopy(raw_only)
        claimed["rows"][0]["record"] = None
        with self.assertRaisesRegex(IR.FormatIRError, "record is null"):
            IR.parse_cmpglitch_dump(claimed, "ga100-ff-tools")

        with_chains = deepcopy(raw_only)
        with_chains["chains"] = {"1": {"7": "0x1234"}}
        verified = IR.parse_cmpglitch_dump(with_chains, "ga100-ff-tools")
        self.assertIn("B3", verified.roundtrip_levels)
        self.assertTrue(verified.metadata["producer_decoded_state_verified"])

    def test_ga100_ff_tools_iff_bit_pool_withholds_native_b3(self):
        for value in (0x00000020, 0xFFFFFFFF):
            with self.subTest(value=f"0x{value:08x}"):
                source = cmp_dump()
                source["rows"][0]["raw"] = f"0x{value:08X}"
                source["rows"][0].pop("record")
                source["chains"] = {}
                parsed = IR.parse_cmpglitch_dump(source, "ga100-ff-tools")
                self.assertIn("B2", parsed.roundtrip_levels)
                self.assertNotIn("B3", parsed.roundtrip_levels)
                self.assertFalse(parsed.metadata["native_occupancy_verified"])
                self.assertFalse(parsed.metadata["producer_decoded_state_verified"])
                self.assertIn("native occupancy refuses", " ".join(parsed.projection_losses))
                self.assertEqual(parsed.to_source_document(), source)

    def test_optional_native_ga100_ff_tools_occupancy_rejects_iff_bit_pool(self):
        external = ROOT.parent / "research-sources" / "kprinssu-ga100-ff-tools"
        if not external.is_dir():
            self.skipTest("pinned ga100-ff-tools source is absent")
        revision = subprocess.run(
            ["git", "-C", str(external), "rev-parse", "HEAD"],
            check=False, capture_output=True, text=True,
        )
        if revision.returncode or revision.stdout.strip() != (
            "594e83ddd336469aea303d466d0c1d2a1edb2d05"
        ):
            self.skipTest("external ga100-ff-tools source is not at pinned revision")
        script = (
            "import sys\n"
            "from planner.ffcard import occupancy\n"
            "rows={i:0 for i in range(222,488)}\n"
            "rows[222]=int(sys.argv[1],0)\n"
            "occupancy(rows)\n"
        )
        for value in (0x00000020, 0xFFFFFFFF):
            native = subprocess.run(
                [sys.executable, "-B", "-c", script, f"0x{value:08x}"],
                cwd=external, check=False, capture_output=True, text=True,
            )
            self.assertNotEqual(native.returncode, 0)
            self.assertIn("rows with the IFF bit", native.stderr)

    def test_optional_native_ga100_ff_tools_accepts_raw_only_rows(self):
        external = ROOT.parent / "research-sources" / "kprinssu-ga100-ff-tools"
        if not external.is_dir():
            self.skipTest("pinned ga100-ff-tools source is absent")
        revision = subprocess.run(
            ["git", "-C", str(external), "rev-parse", "HEAD"],
            check=False, capture_output=True, text=True,
        )
        if revision.returncode or revision.stdout.strip() != (
            "594e83ddd336469aea303d466d0c1d2a1edb2d05"
        ):
            self.skipTest("external ga100-ff-tools source is not at pinned revision")
        raw_only = cmp_dump()
        raw_only.pop("chains")
        for entry in raw_only["rows"]:
            entry.pop("record")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "raw-only.json"
            path.write_text(json.dumps(raw_only), encoding="utf-8")
            script = (
                "import json,sys\n"
                "from planner.ffcard import load_rows\n"
                "print(len(load_rows(json.load(open(sys.argv[1])))))\n"
            )
            native = subprocess.run(
                [sys.executable, "-B", "-c", script, str(path)],
                cwd=external, check=False, capture_output=True, text=True,
            )
        self.assertEqual(native.returncode, 0, native.stderr)
        self.assertEqual(native.stdout.strip(), "266")

    def test_blank_list_never_invents_an_uncaptured_physical_row(self):
        source = cmp_dump()
        source["rows"] = [entry for entry in source["rows"] if entry["row"] != 300]
        self.assertIn(300, source["blank_rows"])
        with self.assertRaisesRegex(
            IR.FormatIRError, "without a captured raw word"
        ):
            IR.parse_cmpglitch_dump(source)

    def test_ga100_ff_tools_sparse_blank_list_stays_outside_physical_b2(self):
        source = cmp_dump()
        source["rows"] = source["rows"][:1]
        with self.assertRaisesRegex(
            IR.FormatIRError, "without a captured raw word"
        ):
            IR.parse_cmpglitch_dump(source, "ga100-ff-tools")

        external = ROOT.parent / "research-sources" / "kprinssu-ga100-ff-tools"
        revision = subprocess.run(
            ["git", "-C", str(external), "rev-parse", "HEAD"],
            check=False, capture_output=True, text=True,
        ) if external.is_dir() else None
        if revision is None or revision.returncode or revision.stdout.strip() != (
            "594e83ddd336469aea303d466d0c1d2a1edb2d05"
        ):
            return
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "sparse.json"
            path.write_text(json.dumps(source), encoding="utf-8")
            native = subprocess.run(
                [sys.executable, "-B", "-c",
                 "import json,sys; from planner.ffcard import load_rows; "
                 "print(len(load_rows(json.load(open(sys.argv[1])))))",
                 str(path)],
                cwd=external, check=False, capture_output=True, text=True,
            )
        self.assertEqual(native.returncode, 0, native.stderr)
        self.assertEqual(native.stdout.strip(), "266")

    def test_console_partial_and_bound_variants_never_fill_absent_rows(self):
        unbound = {
            "bdf": "0000:01:00.0",
            "rows": {str(index): ("TIMEOUT" if index == 100 else index)
                     for index in range(488)},
            "row_count": 488,
            "arbitrary": {"kept": True},
        }
        parsed = IR.parse_pico_console_dump(unbound, bound=False)
        self.assertNotIn(100, parsed.rows)
        self.assertIn(100, parsed.unknown_rows)
        self.assertTrue(set(range(488, 512)).issubset(parsed.unknown_rows))
        self.assertEqual(parsed.to_source_document(), unbound)

        bound = dict(unbound)
        bound.update(driver_bound=True, passes_agree=True)
        parsed_bound = IR.parse_pico_console_dump(bound, bound=True)
        self.assertEqual(parsed_bound.variant, "pico-console-bound-dump-vcurrent")
        self.assertIn("only one row vector", " ".join(parsed_bound.projection_losses))
        self.assertIn(222, parsed_bound.unknown_rows)
        self.assertFalse(parsed_bound.metadata["exact_current_planning_eligible"])

    def test_console_2_guarded_read_stable_is_not_exact_current_certification(self):
        source = {
            "bdf": "0000:01:00.0",
            "rows": {str(row): value for row, value in main_rows().items()},
            "row_count": 512,
            "driver_bound": True,
            "passes_agree": True,
            "read_stable": True,
            "read_passes": 2,
            "verified": False,
            "unknown_extension": {"kept": [1, 2, 3]},
        }
        raw = json.dumps(source, indent=2).encode()
        parsed = IR.parse_pico_console_dump(raw)
        self.assertEqual(len(parsed.rows), 512)
        self.assertEqual(parsed.to_source_bytes(), raw)
        self.assertEqual(parsed.to_source_document(), source)
        self.assertTrue(set(range(222, 512)).issubset(parsed.unknown_rows))
        self.assertFalse(parsed.complete_main)
        self.assertFalse(parsed.metadata["exact_current_planning_eligible"])
        self.assertEqual(
            parsed.metadata["missing_guarded_context"],
            ["dsov", "rows_note", "untrusted_rows"],
        )
        self.assertIn("B2", parsed.roundtrip_levels)
        self.assertNotIn("B3", parsed.roundtrip_levels)
        with self.assertRaisesRegex(IR.FormatIRError, "lacks exact rows"):
            IR._require_baseline(parsed)

        complete_context = dict(source)
        complete_context.update(dsov=0, untrusted_rows=[], rows_note="")
        still_single = IR.parse_pico_console_dump(complete_context)
        self.assertEqual(still_single.metadata["missing_guarded_context"], [])
        self.assertFalse(still_single.complete_main)
        with self.assertRaisesRegex(IR.FormatIRError, "lacks exact rows"):
            IR._require_baseline(still_single)

    def test_console_2_untrusted_tail_and_malformed_context(self):
        source = {
            "rows": {str(row): value for row, value in main_rows().items()},
            "row_count": 512,
            "driver_bound": True,
            "passes_agree": True,
            "read_stable": True,
            "read_passes": 2,
            "dsov": 1,
            "untrusted_rows": list(range(488, 512)),
            "rows_note": "tail unreadable without the held window",
        }
        parsed = IR.parse_pico_console_dump(source)
        self.assertEqual(parsed.metadata["declared_untrusted_rows"], list(range(488, 512)))
        self.assertTrue(set(range(222, 512)).issubset(parsed.unknown_rows))
        for field, value in (
            ("untrusted_rows", [488, 488]),
            ("untrusted_rows", "488"),
            ("read_stable", 1),
            ("read_passes", True),
            ("rows_note", 1),
        ):
            bad = dict(source)
            bad[field] = value
            with self.subTest(field=field, value=value):
                with self.assertRaises(IR.FormatIRError):
                    IR.parse_pico_console_dump(bad)

        # A cropped artifact with only read_stable=true must not sneak into
        # the unbound profile as an exact-current plan baseline either.
        cropped = dict(source)
        for key in ("driver_bound", "passes_agree", "dsov", "untrusted_rows", "rows_note"):
            cropped.pop(key)
        cropped_ir = IR.parse_pico_console_dump(cropped, bound=False)
        self.assertFalse(cropped_ir.complete_main)
        with self.assertRaisesRegex(IR.FormatIRError, "lacks exact rows"):
            IR._require_baseline(cropped_ir)


class PlanIRTests(unittest.TestCase):
    def setUp(self):
        self.baseline = IR.parse_ffcalc_snapshot(ffcalc_dump(full=True))

    def test_ffcalc_record_replay_and_complete_post_b4(self):
        source = ffcalc_dump(full=True)
        source["ff_rows"]["222"] = "0x%08x" % word(1, 23, 0x002F)
        baseline = IR.parse_ffcalc_snapshot(source)
        encoded = word(1, 23, 0x0028)
        plan = {
            "sku": "8gb",
            "source": "fixture.json",
            "uuid": "GPU-test",
            "fingerprint": "fixture",
            "burn": [{
                "row": 223, "chain": 1, "block": 23,
                "old": "0x002f", "new": "0x0028",
                "record": "0x%08x" % encoded, "fields": ["nvlink_disable"],
            }],
            "targets": {"nvlink_disable": "0x0"},
            "analysis": {}, "warnings": [],
        }
        expected = main_rows()
        expected[222] = word(1, 23, 0x002F)
        expected[223] = encoded
        parsed = IR.parse_ffcalc_plan(plan, baseline, expected)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertEqual(parsed.post_rows[223], encoded)
        self.assertTrue(parsed.validation["complete_expected_post_match"])
        self.assertTrue(parsed.validation["identity_binding"])
        self.assertFalse(parsed.authorization["authorized"])

    def test_ffcalc_missing_uuid_or_fingerprint_is_reported_unbound(self):
        parsed = IR.parse_ffcalc_plan({"burn": [], "targets": {}}, self.baseline)
        self.assertFalse(parsed.validation["identity_binding"])
        self.assertIn("not both bound", " ".join(parsed.projection_losses))

    def test_plan_bad_encoding_old_or_occupied_row_is_refused(self):
        plan: dict[str, Any] = {
            "burn": [{
                "row": 223, "chain": 1, "block": 7,
                "old": "0x9999", "new": "0x5678",
                "record": "0x%08x" % word(1, 7, 0x5678), "fields": [],
            }],
            "targets": {},
        }
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_plan(plan, self.baseline)
        plan["burn"][0]["old"] = "0x1234"
        plan["burn"][0]["record"] = "0x1"
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_plan(plan, self.baseline)
        plan["burn"][0]["record"] = "0x%08x" % word(1, 7, 0x5678)
        plan["burn"][0]["row"] = 222
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_plan(plan, self.baseline)

    def test_ff_replay_allows_ordered_same_block_supersession_only(self):
        first = word(1, 7, 0x5678)
        second = word(1, 7, 0x9ABC)
        records = [
            IR.PlanRecord(223, 1, 7, 0x1234, 0x5678, first),
            IR.PlanRecord(224, 1, 7, 0x5678, 0x9ABC, second),
        ]
        post = IR._replay_plan_records(self.baseline.rows, records)
        self.assertEqual(IR.replay_ff(post)[(1, 7)], 0x9ABC)
        self.assertEqual(post[223], first)
        self.assertEqual(post[224], second)
        records[1] = IR.PlanRecord(224, 1, 7, 0x1234, 0x9ABC, second)
        with self.assertRaises(IR.FormatIRError):
            IR._replay_plan_records(self.baseline.rows, records)
        records = [
            IR.PlanRecord(224, 1, 7, 0x1234, 0x9ABC, second),
            IR.PlanRecord(223, 1, 7, 0x9ABC, 0x5678, first),
        ]
        with self.assertRaisesRegex(IR.FormatIRError, "ascending physical replay"):
            IR._replay_plan_records(self.baseline.rows, records)

        native_plan = {
            "burn": [
                {"row": 223, "chain": 1, "block": 7, "old": "0x1234",
                 "new": "0x5678", "record": "0x%08x" % first, "fields": []},
                {"row": 224, "chain": 1, "block": 7, "old": "0x5678",
                 "new": "0x9abc", "record": "0x%08x" % second, "fields": []},
            ],
            "targets": {},
        }
        with self.assertRaisesRegex(IR.FormatIRError, "native simulation"):
            IR.parse_ffcalc_plan(native_plan, self.baseline)

    def test_cmpglitch_noop_requires_unchanged_decoded_state(self):
        baseline = IR.parse_cmpglitch_dump(cmp_dump())
        plan: dict[str, Any] = {"mode": "noop", "records": [{
            "row": 223, "chain": 1, "block": 7,
            "new_data": "0x1234", "encoded": "0x%08X" % word(1, 7, 0x1234),
        }]}
        parsed = IR.parse_cmpglitch_plan(plan, baseline)
        self.assertIn("B3", parsed.roundtrip_levels)
        plan["records"][0]["new_data"] = "0x1111"
        plan["records"][0]["encoded"] = "0x%08X" % word(1, 7, 0x1111)
        with self.assertRaises(IR.FormatIRError):
            IR.parse_cmpglitch_plan(plan, baseline)

    def test_ga100_ff_tools_baseline_fingerprint_is_independent(self):
        baseline = IR.parse_cmpglitch_dump(cmp_dump(), "ga100-ff-tools")
        rows = dict(baseline.rows)
        last, fingerprint = IR._ga100_ff_tools_fingerprint(rows)
        plan: dict[str, Any] = {
            "mode": "sm_hbm", "card": "gpu0", "order": 1,
            "source_dump": "dump.json", "source_defects": "defects.json",
            "baseline": {"last_row": last, "fingerprint": fingerprint},
            "unchanged_fields": {"OPT_PCIE_DEVIDA": "0x0"},
            "records": [{
                "row": 223, "chain": 1, "block": 7,
                "old_data": "0x1234", "new_data": "0x5678",
                "encoded": "0x%08X" % word(1, 7, 0x5678),
            }],
        }
        parsed = IR.parse_ga100_ff_tools_plan(plan, baseline)
        self.assertTrue(parsed.validation["baseline_fingerprint"])
        plan["baseline"]["fingerprint"] = "bad"
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ga100_ff_tools_plan(plan, baseline)

    def test_ga100_ff_tools_rejects_non_native_mode_order_and_row_shape(self):
        source = cmp_dump()
        source["rows"].extend(
            {"row": row, "raw": "0x00000000", "record": None}
            for row in list(range(222)) + list(range(488, 512))
        )
        baseline = IR.parse_cmpglitch_dump(source, "ga100-ff-tools")
        last, fingerprint = IR._ga100_ff_tools_fingerprint(dict(baseline.rows))
        plan: dict[str, Any] = {
            "mode": "sm_hbm", "order": 1,
            "baseline": {"last_row": last, "fingerprint": fingerprint},
            "records": [
                {"row": 223, "chain": 1, "block": 7, "old_data": "0x1234",
                 "new_data": "0x5678", "encoded": "0x%08X" % word(1, 7, 0x5678)},
                {"row": 224, "chain": 1, "block": 8, "old_data": "0x0000",
                 "new_data": "0x03BC", "encoded": "0x%08X" % word(1, 8, 0x03BC)},
            ],
        }
        expected = dict(baseline.rows)
        expected[223] = word(1, 7, 0x5678)
        expected[224] = word(1, 8, 0x03BC)
        self.assertIn(
            "B4", IR.parse_ga100_ff_tools_plan(plan, baseline, expected).roundtrip_levels
        )
        for change, message in (
            ({"mode": "invented"}, "mode/order"),
            ({"mode": "nvlink"}, "mode/order"),
            ({"mode": []}, "mode/order"),
            ({"order": 777}, "mode/order"),
            ({"records": []}, "empty mode"),
        ):
            with self.subTest(change=change):
                candidate = deepcopy(plan)
                candidate.update(change)
                with self.assertRaisesRegex(IR.FormatIRError, message):
                    IR.parse_ga100_ff_tools_plan(candidate, baseline, expected)
        gapped = deepcopy(plan)
        gapped["records"][1]["row"] = 225
        with self.assertRaisesRegex(IR.FormatIRError, "contiguous rows"):
            IR.parse_ga100_ff_tools_plan(gapped, baseline)
        false_noop = deepcopy(plan)
        false_noop["mode"] = "noop"
        false_noop["order"] = 0
        false_noop["records"] = false_noop["records"][:1]
        with self.assertRaisesRegex(IR.FormatIRError, "noop must repeat"):
            IR.parse_ga100_ff_tools_plan(false_noop, baseline)

    def test_ga100_ff_tools_noop_requires_existing_block_seven(self):
        source = cmp_dump()
        source["rows"][0]["raw"] = f"0x{word(1, 5, 0x1234):08X}"
        source["rows"][0]["record"]["block"] = 5
        source["chains"] = {"1": {"5": "0x1234"}}
        source["rows"].extend(
            {"row": row, "raw": "0x00000000", "record": None}
            for row in list(range(222)) + list(range(488, 512))
        )
        baseline = IR.parse_cmpglitch_dump(source, "ga100-ff-tools")
        last, fingerprint = IR._ga100_ff_tools_fingerprint(dict(baseline.rows))
        plan = {
            "mode": "noop", "order": 0,
            "baseline": {"last_row": last, "fingerprint": fingerprint},
            "records": [{
                "row": 223, "chain": 1, "block": 7,
                "old_data": "0x0000", "new_data": "0x0000",
                "encoded": f"0x{word(1, 7, 0):08X}",
            }],
        }
        expected = dict(baseline.rows)
        expected[223] = word(1, 7, 0)
        with self.assertRaisesRegex(IR.FormatIRError, "existing chain 1 block 7"):
            IR.parse_ga100_ff_tools_plan(plan, baseline, expected)

        external = ROOT.parent / "research-sources" / "kprinssu-ga100-ff-tools"
        revision = subprocess.run(
            ["git", "-C", str(external), "rev-parse", "HEAD"],
            check=False, capture_output=True, text=True,
        ) if external.is_dir() else None
        if revision is None or revision.returncode or revision.stdout.strip() != (
            "594e83ddd336469aea303d466d0c1d2a1edb2d05"
        ):
            return
        with tempfile.TemporaryDirectory() as temporary:
            dump_path = Path(temporary) / "dump.json"
            defects_path = Path(temporary) / "defects.json"
            dump_path.write_text(json.dumps(source), encoding="utf-8")
            script = (
                "import json,sys,types\n"
                "from planner.ffcard import derive,SM_HBM,NVLINK\n"
                "json.dump({'registers':[{'name':f[4],'value':'0x0'} "
                "for f in SM_HBM+NVLINK]},open(sys.argv[2],'w'))\n"
                "derive(types.SimpleNamespace(dump=sys.argv[1],defects=sys.argv[2],"
                "card='test',plans=['noop'],skip_rows=0,out_dir=sys.argv[3],force=False))\n"
            )
            native = subprocess.run(
                [sys.executable, "-B", "-c", script, str(dump_path),
                 str(defects_path), temporary],
                cwd=external, check=False, capture_output=True, text=True,
            )
        self.assertNotEqual(native.returncode, 0)
        self.assertIn("KeyError: 7", native.stderr)

    def test_ga100_ff_tools_rejects_forbidden_and_non_native_mode_coordinates(self):
        baseline = IR.parse_cmpglitch_dump(cmp_dump(), "ga100-ff-tools")
        last, fingerprint = IR._ga100_ff_tools_fingerprint(dict(baseline.rows))
        plan: dict[str, Any] = {
            "mode": "sm_hbm", "order": 1,
            "baseline": {"last_row": last, "fingerprint": fingerprint},
            "records": [{
                "row": 223, "chain": 1, "block": 7,
                "old_data": "0x1234", "new_data": "0x5678",
                "encoded": "0x%08X" % word(1, 7, 0x5678),
            }],
        }
        self.assertTrue(
            IR.parse_ga100_ff_tools_plan(plan, baseline)
            .validation["native_mode_shape_verified"]
        )
        for chain, block, new, message in (
            (2, 37, 1, "forbids device-ID"),
            (2, 38, 1, "forbids device-ID"),
            (1, 23, 1, "non-native chain/block"),
            (1, 8, 0x8000, "outside its field"),
        ):
            with self.subTest(chain=chain, block=block):
                changed = deepcopy(plan)
                record = changed["records"][0]
                record.update(chain=chain, block=block,
                              old_data="0x0000", new_data=f"0x{new:04X}",
                              encoded=f"0x{word(chain, block, new):08X}")
                with self.assertRaisesRegex(IR.FormatIRError, message):
                    IR.parse_ga100_ff_tools_plan(changed, baseline)
        unchanged = deepcopy(plan)
        unchanged["records"][0].update(new_data="0x1234", encoded=f"0x{word(1, 7, 0x1234):08X}")
        with self.assertRaisesRegex(IR.FormatIRError, "changes no field"):
            IR.parse_ga100_ff_tools_plan(unchanged, baseline)

        nvlink = deepcopy(plan)
        nvlink.update(mode="nvlink", order=3)
        nvlink["records"][0].update(block=23, old_data="0x0000", new_data="0x0001",
                                     encoded=f"0x{word(1, 23, 1):08X}")
        self.assertTrue(IR.parse_ga100_ff_tools_plan(nvlink, baseline)
                        .validation["native_mode_shape_verified"])
        outside = deepcopy(nvlink)
        outside["records"][0].update(new_data="0x0008", encoded=f"0x{word(1, 23, 8):08X}")
        with self.assertRaisesRegex(IR.FormatIRError, "outside its field"):
            IR.parse_ga100_ff_tools_plan(outside, baseline)

    def test_ga100_ff_tools_pcie_requires_exact_native_sequence(self):
        source = cmp_dump()
        source["rows"] = [entry for entry in source["rows"] if entry["row"] >= 226]
        source["rows"] = [
            {"row": 222 + index, "raw": f"0x{word(chain, block, old):08X}",
             "record": {"chain": chain, "iff": 0, "block": block, "data": old}}
            for index, (chain, block, old, _new) in enumerate(IR.GA100_FF_TOOLS_PCIE)
        ] + source["rows"]
        source["rows"].extend(
            {"row": row, "raw": "0x00000000", "record": None}
            for row in list(range(222)) + list(range(488, 512))
        )
        source["blank_rows"] = [row for row in source["blank_rows"] if row >= 226]
        source["chains"] = {"2": {str(block): f"0x{old:04X}"
                                  for chain, block, old, _new in IR.GA100_FF_TOOLS_PCIE}}
        source["inferred_ff_options"] = {}
        baseline = IR.parse_cmpglitch_dump(source, "ga100-ff-tools")
        last, fingerprint = IR._ga100_ff_tools_fingerprint(dict(baseline.rows))
        records = [
            {"row": 226 + index, "chain": chain, "block": block,
             "old_data": f"0x{old:04X}", "new_data": f"0x{new:04X}",
             "encoded": f"0x{word(chain, block, new):08X}"}
            for index, (chain, block, old, new) in enumerate(IR.GA100_FF_TOOLS_PCIE)
        ]
        plan: dict[str, Any] = {"mode": "pcie_gen3_gen4", "order": 2,
                "baseline": {"last_row": last, "fingerprint": fingerprint},
                "expect_registers": dict(IR.GA100_FF_TOOLS_PCIE_EXPECT_REGISTERS),
                "records": records}
        expected = dict(baseline.rows)
        expected.update({record["row"]: int(record["encoded"], 16) for record in records})
        parsed = IR.parse_ga100_ff_tools_plan(plan, baseline, expected)
        self.assertIn("B4", parsed.roundtrip_levels)
        self.assertFalse(parsed.validation["native_derivation_targets_verified"])
        self.assertTrue(parsed.validation["native_expected_pcie_literals_verified"])
        changed_registers = deepcopy(plan)
        changed_registers["expect_registers"]["PCIE_MAGIC_BITS_D 0x820520"] = "0x0"
        with self.assertRaisesRegex(IR.FormatIRError, "expected-register declaration"):
            IR.parse_ga100_ff_tools_plan(changed_registers, baseline)
        for variant in ("short", "reordered", "changed_value"):
            with self.subTest(variant=variant):
                candidate = deepcopy(plan)
                if variant == "short":
                    candidate["records"].pop()
                elif variant == "reordered":
                    candidate["records"][0], candidate["records"][1] = (
                        candidate["records"][1], candidate["records"][0]
                    )
                    for index, record in enumerate(candidate["records"]):
                        record["row"] = 226 + index
                else:
                    candidate["records"][0]["new_data"] = "0x0582"
                    candidate["records"][0]["encoded"] = f"0x{word(2, 39, 0x0582):08X}"
                with self.assertRaisesRegex(IR.FormatIRError, "four-record sequence"):
                    IR.parse_ga100_ff_tools_plan(candidate, baseline)

    def test_optional_native_ga100_ff_tools_forbids_device_id_records(self):
        external = ROOT.parent / "research-sources" / "kprinssu-ga100-ff-tools"
        if not external.is_dir():
            self.skipTest("pinned ga100-ff-tools source is absent")
        revision = subprocess.run(["git", "-C", str(external), "rev-parse", "HEAD"],
                                  check=False, capture_output=True, text=True)
        if revision.returncode or revision.stdout.strip() != (
            "594e83ddd336469aea303d466d0c1d2a1edb2d05"
        ):
            self.skipTest("external ga100-ff-tools source is not at pinned revision")
        script = (
            "import sys\n"
            "from planner.ffcard import FORBIDDEN, record\n"
            "assert (2,int(sys.argv[1])) in FORBIDDEN\n"
            "record(2,int(sys.argv[1]),0,1)\n"
        )
        for block in (37, 38):
            native = subprocess.run([sys.executable, "-B", "-c", script, str(block)],
                                    cwd=external, check=False, capture_output=True,
                                    text=True)
            self.assertNotEqual(native.returncode, 0)
            self.assertIn("device-ID block", native.stderr)

    def test_optional_native_ga100_ff_tools_mode_constants_match(self):
        external = ROOT.parent / "research-sources" / "kprinssu-ga100-ff-tools"
        if not external.is_dir():
            self.skipTest("pinned ga100-ff-tools source is absent")
        revision = subprocess.run(["git", "-C", str(external), "rev-parse", "HEAD"],
                                  check=False, capture_output=True, text=True)
        if revision.returncode or revision.stdout.strip() != (
            "594e83ddd336469aea303d466d0c1d2a1edb2d05"
        ):
            self.skipTest("external ga100-ff-tools source is not at pinned revision")
        script = (
            "import json\n"
            "from planner.ffcard import FORBIDDEN,SM_HBM,NVLINK,PCIE,PLAN_ORDER,UNCHANGED,PCIE_REGISTERS\n"
            "print(json.dumps({'forbidden':sorted(FORBIDDEN),"
            "'sm_hbm':[(f[2],f[3]) for f in SM_HBM],"
            "'sm_hbm_fields':[(f[0],f[1],f[2],f[3]) for f in SM_HBM],"
            "'nvlink':[(f[2],f[3]) for f in NVLINK],"
            "'nvlink_fields':[(f[0],f[1],f[2],f[3]) for f in NVLINK],"
            "'unchanged':[list(f) for f in UNCHANGED],"
            "'pcie_registers':PCIE_REGISTERS,"
            "'pcie':[list(p[:4]) for p in PCIE],"
            "'order':PLAN_ORDER}))\n"
        )
        native = subprocess.run([sys.executable, "-B", "-c", script],
                                cwd=external, check=False, capture_output=True,
                                text=True)
        self.assertEqual(native.returncode, 0, native.stderr)
        values = json.loads(native.stdout)
        self.assertEqual(values["forbidden"], [list(item) for item in sorted(IR.GA100_FF_TOOLS_FORBIDDEN)])
        self.assertEqual(values["sm_hbm"], [list(item) for item in IR.GA100_FF_TOOLS_SM_HBM_RANGES])
        self.assertEqual(values["sm_hbm_fields"], [list(item) for item in IR.GA100_FF_TOOLS_SM_HBM_FIELDS])
        self.assertEqual(values["nvlink"], [list(item) for item in IR.GA100_FF_TOOLS_NVLINK_RANGES])
        self.assertEqual(values["nvlink_fields"], [list(item) for item in IR.GA100_FF_TOOLS_NVLINK_FIELDS])
        self.assertEqual(values["unchanged"], [list(item) for item in IR.GA100_FF_TOOLS_UNCHANGED_FIELDS])
        self.assertEqual(values["pcie"], [list(item) for item in IR.GA100_FF_TOOLS_PCIE])
        self.assertEqual(values["pcie_registers"], IR.GA100_FF_TOOLS_PCIE_EXPECT_REGISTERS)
        self.assertEqual(values["order"], ["0_noop", "sm_hbm", "pcie", "nvlink"])

    def test_dstoro_plan_rejects_undeclared_change_and_stale_backup(self):
        rows = [main_rows()[index] for index in range(512)]
        backup = {
            "schema": 1, "policy": "ga100-20c2-xpatrik-pcie-v2",
            "identity": {"serial": "1", "pci_id": "10de:20c2"},
            "main": rows,
        }
        backup_hash = hashlib.sha256(
            json.dumps(backup, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        plan = {
            "schema": 1, "policy": backup["policy"],
            "backup_hash": backup_hash, "identity": backup["identity"],
            "features": ["compute", "memory"], "changes": [],
            "records": [{
                "row": 223, "chain": 1, "block": 7,
                "old": 0x1234, "new": 0x5678,
                "record": word(1, 7, 0x5678),
            }],
            "prediction": {}, "limits": [],
        }
        with self.assertRaisesRegex(IR.FormatIRError, "no declared target"):
            IR.parse_dstoro_plan(plan, backup)
        plan["backup_hash"] = "0" * 64
        with self.assertRaisesRegex(IR.FormatIRError, "backup_hash"):
            IR.parse_dstoro_plan(plan, backup)

    def test_incomplete_baseline_never_defaults_missing_rows_to_zero(self):
        partial = ffcalc_dump(full=False)
        del partial["ff_rows"]["300"]
        baseline = IR.parse_ffcalc_snapshot(partial)
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_plan({"burn": [], "targets": {}}, baseline)


class SchemaTests(unittest.TestCase):
    def test_schema_states_authority_boundary(self):
        schema = IR.compatibility_schema()
        self.assertEqual(set(schema["levels"]), set(IR.COMPATIBILITY_LEVELS))
        self.assertIn("never grant", schema["authority"])

    def test_nonfinite_json_is_refused(self):
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_snapshot(
                b'{"sku":"8gb","ff_rows":{},"option_words":{"x":NaN}}'
            )
        with self.assertRaises(IR.FormatIRError):
            IR.parse_ffcalc_snapshot(
                b'{"sku":"8gb","ff_rows":{},"option_words":{"x":1.5}}'
            )

    def test_frontend_inspects_and_b0_reemits_exact_bytes(self):
        source_bytes = json.dumps(ffcalc_dump(), indent=3).encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "dump.json"
            report = Path(directory) / "report.json"
            copied = Path(directory) / "copied.json"
            source.write_bytes(source_bytes)
            completed = subprocess.run(
                [
                    "python3", str(ROOT / "170HX-XRAY.py"),
                    "inspect-public-format", str(source),
                    "--kind", "dump",
                    "--variant", "ffcalc-snapshot-vcurrent",
                    "--reemit", str(copied),
                    "--output", str(report),
                ],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(copied.read_bytes(), source_bytes)
            result = json.loads(report.read_text(encoding="utf-8"))
            self.assertIn("B0", result["inspection"]["roundtrip_levels"])
            self.assertFalse(result["authority_boundary"]["authorization"])


if __name__ == "__main__":
    unittest.main()
