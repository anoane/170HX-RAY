# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Console row annotations remain descriptive and preserve uncertainty."""

import importlib.util
import json
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import xray_console_rowinfo as rowinfo
from xray_console_compat import (
    COLUMN_ALLOWLIST,
    P2P_HEADER,
    SS_OVERRIDE_ROWS,
    TRAP13_DATA,
    TRAP13_HEADER,
)


def ff(chain, block, data):
    return data << 16 | block << 6 | chain


def image():
    words = [0] * 512
    words[488:490] = [TRAP13_HEADER, TRAP13_DATA]
    return words


def by_row(review, row):
    return review["rows"][row]


class ConsoleRowInfoTests(unittest.TestCase):
    def test_confirmed_coordinates_track_xray_catalog_and_column_allowlist(self):
        spec = importlib.util.spec_from_file_location("xray_rowinfo_catalog_test",
                                                   ROOT / "170HX-XRAY.py")
        if spec is None or spec.loader is None:
            raise AssertionError("XRAY frontend module spec is unavailable")
        xray = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(xray)
        catalog = {field["name"]: field for field in xray.LOGICAL_FIELD_CATALOG}
        for name, _family, chain, start, width, confidence in rowinfo.FIELD_SPECS:
            if name.endswith("_RECONFIG") or "NVJPG_OFA_CANDIDATE" in name:
                continue  # explicit source candidate or paired attribution alias
            with self.subTest(field=name):
                field = catalog[name]
                observed_start = field.get("bit", field.get("block", 0) * 16
                                           + field.get("bit_in_block", 0))
                self.assertEqual((chain, start, width, confidence),
                                 (field["chain"], observed_start, field["width"],
                                  field["certainty"]))
        for coordinate, (name, _family) in rowinfo.FPF_COORDINATES.items():
            with self.subTest(column=coordinate):
                self.assertEqual(COLUMN_ALLOWLIST[coordinate][0], name)

    def test_last_record_key_ignores_changed_data16(self):
        words = image()
        words[222] = ff(1, 8, 0x0008)
        words[223] = ff(1, 8, 0x0000)
        result = rowinfo.review_rows(words, ff_start=222)
        self.assertEqual(by_row(result, 222)["superseded_by_row"], 223)
        self.assertEqual(by_row(result, 223)["kind"], "record")
        self.assertIn("sm_topology", result["feature_family_rows"])
        self.assertFalse(result["execution_authorized"])

    def test_media_pair_stays_ambiguous(self):
        words = image()
        words[222] = ff(1, 9, 1 << (146 % 16))
        words[223] = ff(1, 23, 1 << (371 % 16))
        result = rowinfo.review_rows(words, ff_start=222)
        self.assertEqual(result["feature_family_rows"]["nvjpg_ofa_pair"], [222, 223])
        self.assertNotIn("nvjpg", result["feature_family_rows"])
        self.assertNotIn("ofa", result["feature_family_rows"])

    def test_devid_split_row_never_prints_a_complete_device_id(self):
        words = image()
        words[222] = ff(2, 37, 0x416A)
        result = rowinfo.review_rows(words, ff_start=222)
        fields = by_row(result, 222)["field_slices"]
        self.assertEqual(fields[0]["field"], "OPT_PCIE_DEVIDA")
        self.assertFalse(fields[0]["full_field_in_this_row"])
        self.assertNotIn("device_id", by_row(result, 222))

    def test_iff_operand_is_not_independent_row_record(self):
        words = image()
        words[488:490] = [P2P_HEADER, 0xFFFFFFFF]
        result = rowinfo.review_rows(words, ff_start=222)
        self.assertEqual(by_row(result, 488)["kind"], "instruction")
        self.assertEqual(by_row(result, 488)["known_target"], "p2p_plm")
        self.assertTrue(by_row(result, 488)["p2p_pattern"])
        self.assertEqual(by_row(result, 489)["kind"], "operand")
        self.assertNotIn("p2p_plm", by_row(result, 489)["feature_families_touched"])

    def test_ss_pattern_uses_observed_dynamic_iff_start(self):
        words = image()
        for row, word in SS_OVERRIDE_ROWS.items():
            words[row] = word
        result = rowinfo.review_rows(words, ff_start=222)
        self.assertEqual(result["iff_start_observed"], 484)
        self.assertEqual(by_row(result, 484)["known_target"], "ss0_override")
        self.assertTrue(by_row(result, 484)["known_value_pattern"])
        self.assertEqual(by_row(result, 485)["kind"], "operand")
        self.assertFalse(result["execution_authorized"])

    def test_fixed_column_deltas_do_not_claim_function(self):
        prior = image()
        words = image()
        words[6] |= 1 << 28
        result = rowinfo.review_rows(words, ff_start=222, baseline=prior)
        column = by_row(result, 6)["named_columns"][0]
        self.assertEqual(column["field"], "OPT_ECC_EN")
        self.assertEqual(column["state"], "newly-set-observed")
        self.assertFalse(column["functionality_proven"])

    def test_partial_tail_and_bad_iff_refuse_replay_claims(self):
        partial = {"rows": {str(row): 0 for row in range(488)}}
        result = rowinfo.review_rows(partial, ff_start=222)
        self.assertFalse(result["complete_main"])
        self.assertIsNone(result["iff_start_observed"])
        self.assertEqual(by_row(result, 222)["kind"], "partial-image-unclassified")
        bad = image()
        bad[488] = 0x23
        result = rowinfo.review_rows(bad, ff_start=222)
        self.assertEqual(result["iff_decode"], "invalid")
        self.assertEqual(by_row(result, 488)["kind"], "unparsed-instruction-region")

    def test_serialized_main_disagreement_is_rejected(self):
        words = image()
        other = words[:]
        other[222] = 1
        capture = {"physical_rows": {
            "available": True, "coherent": True,
            "rows": words, "passes": [words, other],
            "certification": {"available": True,
                              "software_iff_redirection_excluded": True},
        }}
        with self.assertRaisesRegex(rowinfo.RowInfoError, "passes"):
            rowinfo.review_rows(capture, ff_start=222)

    def test_short_or_extra_pass_cannot_claim_physical_certification(self):
        words = image()
        short = words[:488]
        for rows, passes in ((short, [short[:], short[:]]),
                             (words, [words[:], words[:], words[:]])):
            with self.subTest(length=len(rows), passes=len(passes)):
                capture = {"physical_rows": {
                    "available": True, "coherent": True,
                    "rows": rows, "passes": passes,
                    "certification": {"available": True,
                                      "software_iff_redirection_excluded": True},
                }}
                with self.assertRaisesRegex(rowinfo.RowInfoError, "complete agreeing 512-row"):
                    rowinfo.review_rows(capture, ff_start=222)

    def test_burn_history_never_overlays_latest_physical_word(self):
        words = image()
        words[222] = ff(1, 8, 0x0000)
        source = {"rows": words, "burned_rows": {"222": ff(1, 8, 0xFFFF)}}
        report = rowinfo.review_rows(source, ff_start=222)
        self.assertEqual(by_row(report, 222)["word"], f"0x{words[222]:08x}")
        self.assertFalse(report["history_overlay_applied"])

    def test_bad_rows_and_duplicate_json_keys_are_rejected(self):
        for bad in (-1, 0x100000000, True, 1.5):
            words = image()
            words[222] = bad
            with self.subTest(bad=bad), self.assertRaises(rowinfo.RowInfoError):
                rowinfo.review_rows(words, ff_start=222)
        with self.assertRaisesRegex(rowinfo.RowInfoError, "outside MAIN"):
            rowinfo.review_rows({"rows": {"512": 0}}, ff_start=222)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "duplicate.json"
            path.write_text('{"rows":{"222":1,"222":2}}', encoding="utf-8")
            run = subprocess.run(
                [sys.executable, str(ROOT / "xray_console_rowinfo.py"),
                 "--input", str(path), "--ff-start", "222"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 2)
            self.assertIn("duplicate JSON key", run.stderr)

    def test_input_size_and_symlink_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "capture.json"
            source.write_text('{"rows":{}}', encoding="utf-8")
            with mock.patch.object(rowinfo, "MAX_INPUT_BYTES", 4):
                with self.assertRaisesRegex(rowinfo.RowInfoError, "bounded regular"):
                    rowinfo._read_document(source)
            linked = root / "linked.json"
            linked.symlink_to(source)
            with self.assertRaises(OSError):
                rowinfo._read_document(linked)

    def test_console_split_full_and_cli(self):
        words = image()
        split = {"rows": {str(row): words[row] for row in range(488)},
                 "tail_rows": {str(row): words[row] for row in range(488, 512)}}
        report = rowinfo.review_rows(split, ff_start=222)
        self.assertTrue(report["complete_main"])
        self.assertFalse(report["certified_physical_view"])
        self.assertEqual(report["iff_start_observed"], 488)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "split.json"
            path.write_text(json.dumps(split), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, str(ROOT / "xray_console_rowinfo.py"),
                 "--input", str(path), "--ff-start", "222"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout)["rows_present"], 512)

    def test_xray_wrapper_console_rowinfo_cli(self):
        words = image()
        split = {"rows": {str(row): words[row] for row in range(488)},
                 "tail_rows": {str(row): words[row] for row in range(488, 512)}}
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "split.json"
            path.write_text(json.dumps(split), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, str(ROOT / "170HX-XRAY.py"),
                 "console-rowinfo", "--", "--input", str(path),
                 "--ff-start", "222"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            report = json.loads(run.stdout)
            self.assertEqual(report["rows_present"], 512)
            self.assertEqual(report["iff_start_observed"], 488)
            self.assertFalse(report["certified_physical_view"])

    def test_cli_output_is_exclusive_and_never_aliases_evidence(self):
        words = image()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.json"
            baseline = root / "baseline.json"
            source.write_text(json.dumps(words), encoding="utf-8")
            baseline.write_text(json.dumps(words), encoding="utf-8")

            def invoke(output):
                return subprocess.run(
                    [sys.executable, str(ROOT / "xray_console_rowinfo.py"),
                     "--input", str(source), "--baseline", str(baseline),
                     "--ff-start", "222", "--output", str(output)],
                    capture_output=True, text=True, check=False,
                )

            existing = root / "existing.json"
            existing.write_text("sentinel", encoding="utf-8")
            self.assertEqual(invoke(existing).returncode, 2)
            self.assertEqual(existing.read_text(encoding="utf-8"), "sentinel")
            source_original = source.read_bytes()
            baseline_original = baseline.read_bytes()
            self.assertEqual(invoke(source).returncode, 2)
            self.assertEqual(invoke(baseline).returncode, 2)
            alias = root / "alias.json"
            alias.symlink_to(source)
            self.assertEqual(invoke(alias).returncode, 2)
            self.assertEqual(source.read_bytes(), source_original)
            self.assertEqual(baseline.read_bytes(), baseline_original)
            new = root / "new.json"
            self.assertEqual(invoke(new).returncode, 0)
            self.assertEqual(stat.S_IMODE(new.stat().st_mode), 0o600)
            self.assertEqual(invoke(new).returncode, 2)

    def test_multi_card_envelope_requires_exact_card_selector(self):
        first, second = image(), image()
        second[222] = ff(1, 8, 0x0001)

        def card(bdf, rows):
            return {"card": {"domain_bdf": bdf, "device": "0x20c2"},
                    "physical_rows": {
                        "available": True, "coherent": True,
                        "rows": rows, "passes": [rows[:], rows[:]],
                        "certification": {
                            "available": True,
                            "software_iff_redirection_excluded": True,
                        },
                    }}

        envelope = {"cards": [card("0000:01:00.0", first),
                              card("0000:02:00.0", second)]}
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "multi.json"
            path.write_text(json.dumps(envelope), encoding="utf-8")

            def invoke(*extra):
                return subprocess.run(
                    [sys.executable, str(ROOT / "170HX-XRAY.py"),
                     "console-rowinfo", "--", "--input", str(path),
                     "--ff-start", "222", *extra],
                    capture_output=True, text=True, check=False,
                )

            missing = invoke()
            self.assertEqual(missing.returncode, 2)
            self.assertIn("requires explicit card index", missing.stderr)
            self.assertEqual(invoke("--card-index", "2").returncode, 2)
            selected = invoke("--card-index", "1")
            self.assertEqual(selected.returncode, 0, selected.stderr)
            report = json.loads(selected.stdout)
            self.assertEqual(report["evidence_selection"]["card_index"], 1)
            self.assertEqual(report["evidence_selection"]["card_identity_claim"]["domain_bdf"],
                             "0000:02:00.0")
            self.assertEqual(report["rows"][222]["word"], f"0x{second[222]:08x}")
            self.assertTrue(report["certified_physical_view"])
            self.assertFalse(report["evidence_selection"]["identity_authenticated_by_this_review"])


if __name__ == "__main__":
    unittest.main()
