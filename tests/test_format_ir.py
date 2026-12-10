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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_format_ir", ROOT / "xray_format_ir.py"
)
IR = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = IR
SPEC.loader.exec_module(IR)


def word(chain, block, data):
    return (data << 16) | (block << 6) | chain


def main_rows():
    rows = {index: 0 for index in range(512)}
    rows[222] = word(1, 7, 0x1234)
    return rows


def ffcalc_dump(full=True):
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


def cmp_dump(timeout=None):
    rows = main_rows()
    entries = []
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
        "inferred_ff_options": {"OPT_GPC_DISABLE": "0x1"},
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

    def test_blank_list_never_invents_an_uncaptured_physical_row(self):
        source = cmp_dump()
        source["rows"] = [entry for entry in source["rows"] if entry["row"] != 300]
        self.assertIn(300, source["blank_rows"])
        with self.assertRaisesRegex(
            IR.FormatIRError, "without a captured raw word"
        ):
            IR.parse_cmpglitch_dump(source)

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


class PlanIRTests(unittest.TestCase):
    def setUp(self):
        self.baseline = IR.parse_ffcalc_snapshot(ffcalc_dump(full=True))

    def test_ffcalc_record_replay_and_complete_post_b4(self):
        encoded = word(1, 7, 0x5678)
        plan = {
            "sku": "8gb",
            "source": "fixture.json",
            "uuid": "GPU-test",
            "fingerprint": "fixture",
            "burn": [{
                "row": 223, "chain": 1, "block": 7,
                "old": "0x1234", "new": "0x5678",
                "record": "0x%08x" % encoded, "fields": ["test"],
            }],
            "targets": {"test": "0x1"},
            "analysis": {}, "warnings": [],
        }
        expected = main_rows()
        expected[223] = encoded
        parsed = IR.parse_ffcalc_plan(plan, self.baseline, expected)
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
        plan = {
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
        plan = {"mode": "noop", "records": [{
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
        plan = {
            "mode": "sm_hbm", "card": "gpu0", "order": 1,
            "source_dump": "dump.json", "source_defects": "defects.json",
            "baseline": {"last_row": last, "fingerprint": fingerprint},
            "unchanged_fields": {"OPT_PCIE_DEVIDA": "0x20c2"},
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
