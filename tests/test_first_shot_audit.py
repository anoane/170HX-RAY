# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline first-shot tally tests; no glitch transport is exercised."""

# pylint: disable=missing-function-docstring

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "xray_first_shot_audit.py"
SPEC = importlib.util.spec_from_file_location("xray_first_shot_audit_test", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("first-shot audit module is unavailable")
AUDIT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = AUDIT
SPEC.loader.exec_module(AUDIT)


def record(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    boot: str,
    index: int,
    role: str,
    outcome: str,
    settings: str = "s1",
    card: str = "card1",
) -> dict[str, Any]:
    return {
        "schema": AUDIT.RECORD_SCHEMA,
        "card_id": card,
        "boot_id": boot,
        "shot_index": index,
        "role": role,
        "settings_id": settings,
        "outcome": outcome,
    }


class FirstShotAuditTests(unittest.TestCase):
    """Exercise strict source parsing and descriptive, offline tallying."""

    def test_stratifies_first_shot_conditioning_and_later_probes(self) -> None:
        rows = [
            record("b1", 1, "conditioning", "ordinary"),
            record("b1", 2, "probe", "goldilocks"),
            record("b2", 1, "probe", "partial"),
            record("b2", 2, "probe", "ordinary", settings="s2"),
        ]
        result = AUDIT.audit_records(rows, capture_scope="complete-attempts")
        self.assertEqual(result["records_observed"], 4)
        self.assertEqual(result["boots_observed"], 2)
        self.assertEqual(
            result["first_shot_outcome_counts"], {"ordinary": 1, "partial": 1}
        )
        self.assertEqual(
            result["later_shot_outcome_counts"], {"goldilocks": 1, "ordinary": 1}
        )
        self.assertEqual(
            result["outcome_counts_by_role"]["conditioning"], {"ordinary": 1}
        )
        self.assertEqual(
            result["first_shot_conditioning_boots"],
            [{"card_id": "card1", "boot_id": "b1"}],
        )
        self.assertEqual(
            result["conditioning_before_first_probe_boots"],
            [{"card_id": "card1", "boot_id": "b1"}],
        )
        self.assertIsNone(result["hit_rate"])
        self.assertFalse(result["hardware_transport_present"])
        self.assertEqual(result["writes_performed"], 0)

    def test_missing_first_and_gap_are_flags_not_invented_outcomes(self) -> None:
        rows = [
            record("b1", 2, "probe", "ordinary"),
            record("b1", 4, "probe", "partial"),
        ]
        result = AUDIT.audit_records(rows)
        self.assertIn("missing-first-shot", result["flags"])
        self.assertIn("missing-intermediate-shot", result["flags"])
        self.assertEqual(result["first_shot_outcome_counts"], {})
        self.assertEqual(result["outcome_counts"], {"ordinary": 1, "partial": 1})
        self.assertEqual(result["missing_intermediate_shots"][0]["missing_after"], 2)
        self.assertIsNone(result["hit_rate"])

    def test_success_selected_settings_have_no_hit_rate(self) -> None:
        rows = [record("b1", 1, "probe", "goldilocks")]
        result = AUDIT.audit_records(rows, capture_scope="successful-settings-only")
        self.assertEqual(result["outcome_counts"], {"goldilocks": 1})
        self.assertIn("success-selected-corpus", result["flags"])
        self.assertIn("incomplete-or-unattested-attempt-denominator", result["flags"])
        self.assertIsNone(result["hit_rate"])

    def test_same_boot_label_on_two_cards_remains_separate(self) -> None:
        rows = [
            record("b1", 1, "probe", "ordinary", card="card1"),
            record("b1", 1, "probe", "partial", card="card2"),
        ]
        result = AUDIT.audit_records(rows)
        self.assertEqual(result["boots_observed"], 2)
        self.assertEqual(result["cards_observed"], 2)
        self.assertEqual(result["missing_first_shot_boots"], [])

    def test_rejects_nonmonotone_repeated_and_boolean_indexes(self) -> None:
        for rows in (
            [
                record("b1", 2, "probe", "ordinary"),
                record("b1", 1, "probe", "ordinary"),
            ],
            [record("b1", 1, "probe", "ordinary"), record("b1", 1, "probe", "partial")],
            [record("b1", True, "probe", "ordinary")],
        ):
            with self.subTest(rows=rows), self.assertRaises(AUDIT.FirstShotAuditError):
                AUDIT.audit_records(rows)

    def test_strict_jsonl_rejects_duplicate_keys_nonfinite_and_bad_fields(self) -> None:
        for raw in (
            b'{"schema":"x","schema":"y"}\n',
            b'{"a":NaN}\n',
            json.dumps({**record("b1", 1, "probe", "ordinary"), "extra": 1}).encode(),
            json.dumps(record("b1", 1, "unknown", "ordinary")).encode(),
            b"\xff",
        ):
            with self.subTest(raw=raw), self.assertRaises(AUDIT.FirstShotAuditError):
                AUDIT.parse_jsonl(raw)

    def test_cli_is_read_only_and_binds_report_to_source_hash(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "attempts.jsonl"
            source.write_text(json.dumps(record("b1", 1, "probe", "ordinary")) + "\n")
            before = source.read_bytes()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = AUDIT.main(
                    ["--input", str(source), "--capture-scope", "complete-attempts"]
                )
            self.assertEqual(result, 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report["records_observed"], 1)
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(len(report["input_sha256"]), 64)

    def test_cli_rejects_directory_and_symlink_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "attempts.jsonl"
            source.write_text(json.dumps(record("b1", 1, "probe", "ordinary")))
            link = root / "link.jsonl"
            link.symlink_to(source)
            for candidate in (root, link):
                output = io.StringIO()
                error = io.StringIO()
                with (
                    contextlib.redirect_stdout(output),
                    contextlib.redirect_stderr(error),
                    self.assertRaises(SystemExit) as caught,
                ):
                    AUDIT.main(["--input", str(candidate)])
                self.assertEqual(caught.exception.code, 2)
                self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
