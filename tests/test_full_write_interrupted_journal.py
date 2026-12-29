# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline CLI failure triage for absent and interrupted OTP journals."""

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError("test target is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


XRAY = load_module("xray_interrupted_journal_cli", ROOT / "170HX-XRAY.py")
BACKEND = load_module("xray_interrupted_journal_backend", ROOT / "otp_vfi_append.py")
DIGEST = "a" * 64


def write_synthetic_journal(path, state="CREATED", terminal=False):
    """Write one correctly chained event, with an intentionally absent terminal."""
    record = {
        "schema": BACKEND.JOURNAL_SCHEMA,
        "session_id": "synthetic-session",
        "sequence": 0,
        "utc": "2026-12-29T00:00:00+00:00",
        "state": state,
        "event": "session-created",
        "details": {},
        "previous_event_sha256": "0" * 64,
        "manifest_content_sha256": DIGEST,
        "manifest_file_sha256": "b" * 64,
        "manifest_path": "/offline/synthetic-manifest.json",
        "bdf": "0000:01:00.0",
        "profile_id": "synthetic-profile",
        "write_strategy": "synthetic-strategy",
        "boot_id": "synthetic-boot",
        "backend_file_sha256": "c" * 64,
    }
    canonical = json.dumps(
        record, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")
    record["event_sha256"] = hashlib.sha256(canonical).hexdigest()
    lines = [json.dumps(record, sort_keys=True)]
    if terminal:
        closing = dict(record)
        closing.pop("event_sha256")
        closing.update({
            "sequence": 1,
            "state": "REFUSED",
            "event": "session-terminal",
            "previous_event_sha256": record["event_sha256"],
            "details": {"reason": "offline synthetic refusal"},
        })
        canonical = json.dumps(
            closing, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("ascii")
        closing["event_sha256"] = hashlib.sha256(canonical).hexdigest()
        lines.append(json.dumps(closing, sort_keys=True))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class InterruptedJournalTriageTests(unittest.TestCase):
    def triage(self, journal_path, execute=True):
        with mock.patch.object(
            BACKEND, "MappedBar0", side_effect=AssertionError("hardware access")
        ), mock.patch.object(
            BACKEND, "run_live", side_effect=AssertionError("hardware access")
        ):
            return XRAY._vfi_append_failure_execution(
                BACKEND, {"content_sha256": DIGEST}, journal_path,
                execute, BACKEND.VfiAppendError("synthetic interrupted transaction"),
            )

    def assert_hold(self, result):
        self.assertTrue(result["automatic_retry_forbidden"])
        self.assertEqual(result["physical_row_state"], "undetermined")
        self.assertEqual(result["triage"]["state"], "AMBIGUOUS_HOLD")
        self.assertEqual(result["triage"]["rule"], BACKEND.AMBIGUOUS_HOLD_RULE)
        self.assertIn("powered state", result["triage"]["rule"])
        self.assertIn("Preserve the original journal", result["triage"]["journal_guidance"])
        self.assertIn("do not repair", result["triage"]["journal_guidance"])

    def test_missing_journal_requires_ambiguous_hold(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.triage(Path(directory) / "missing.jsonl")
        self.assertEqual(result["journal_status"], "missing")
        self.assertIsNone(result["journal"])
        self.assert_hold(result)

    def test_invalid_journal_requires_ambiguous_hold(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.jsonl"
            path.write_text("{not valid JSON}\n", encoding="utf-8")
            result = self.triage(path)
        self.assertEqual(result["journal_status"], "invalid")
        self.assertFalse(result["journal"]["valid"])
        self.assertIn("invalid journal JSON", result["journal"]["reason"])
        self.assert_hold(result)

    def test_nonterminal_journal_requires_ambiguous_hold(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "interrupted.jsonl"
            write_synthetic_journal(path)
            result = self.triage(path)
        self.assertEqual(result["journal_status"], "nonterminal")
        self.assertFalse(result["journal"]["valid"])
        self.assertIn("terminal", result["journal"]["reason"])
        self.assert_hold(result)

    def test_symlink_journal_is_not_followed(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.jsonl"
            write_synthetic_journal(target, state="REFUSED")
            link = Path(directory) / "link.jsonl"
            link.symlink_to(target)
            with mock.patch.object(
                BACKEND, "verify_journal",
                side_effect=AssertionError("symlink journal was followed"),
            ):
                result = self.triage(link)
        self.assertEqual(result["journal_status"], "invalid")
        self.assertIn("symlink", result["journal"]["reason"])
        self.assert_hold(result)

    def test_fake_refusal_on_creation_is_held(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "refused.jsonl"
            write_synthetic_journal(path, state="REFUSED")
            with self.assertRaisesRegex(
                BACKEND.VfiAppendError, "terminal event/state pairing"
            ):
                BACKEND.verify_journal(path, DIGEST)
            result = self.triage(path)
        self.assertEqual(result["journal_status"], "invalid")
        self.assertFalse(result["journal"]["valid"])
        self.assert_hold(result)

    def test_real_terminal_refusal_does_not_allow_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "refused.jsonl"
            write_synthetic_journal(path, state="CREATED", terminal=True)
            result = self.triage(path)
        self.assertEqual(result["journal_status"], "verified_terminal")
        self.assertEqual(result["journal"]["attempted_rows"], [])
        self.assertNotIn("triage", result)
        self.assertTrue(result["automatic_retry_forbidden"])
        self.assertEqual(result["physical_row_state"], "undetermined")

    def test_read_only_preflight_error_does_not_claim_a_burn(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.jsonl"
            with mock.patch.object(
                BACKEND, "verify_journal",
                side_effect=AssertionError("read-only journal verification"),
            ):
                result = self.triage(path, execute=False)
        self.assertEqual(result["journal_status"],
                         "not_applicable_read_only_preflight")
        self.assertFalse(result["otp_program_requested"])
        self.assertNotIn("physical_row_state", result)
        self.assertNotIn("triage", result)
        self.assertTrue(result["automatic_retry_forbidden"])

    def run_cli_with_error(self, error):
        validated = {
            "path": "/offline/synthetic-manifest.json",
            "file_sha256": "b" * 64,
            "content_sha256": DIGEST,
            "bdf": "0000:01:00.0",
            "profile_id": "synthetic-profile",
            "operations": [],
            "compare_range": [0, 511],
            "residual_research_risks": [],
        }
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(
                backend="auto", execute=True, live_preflight=False,
                manifest="/offline/synthetic-manifest.json",
                bdf=validated["bdf"], profile=validated["profile_id"],
                write_strategy=BACKEND.WRITE_STRATEGIES[0],
                journal=str(Path(directory) / "missing.jsonl"),
                receipt="/offline/synthetic-receipt.json",
                held_state_capture="/offline/synthetic-capture.json",
                sysfs_root="/offline/no-sysfs", test_row_only=False,
                output="-",
            )
            with mock.patch.object(XRAY, "_load_vfi_append_backend", return_value=BACKEND), \
                    mock.patch.object(BACKEND, "load_and_validate_manifest",
                                      return_value=validated), \
                    mock.patch.object(BACKEND, "load_and_validate_receipt",
                                      return_value={}), \
                    mock.patch.object(BACKEND, "perform_runtime_confirmations",
                                      return_value=object()), \
                    mock.patch.object(BACKEND, "make_continuation_authorizer",
                                      return_value=None), \
                    mock.patch.object(BACKEND, "transaction_trace",
                                      return_value={}), \
                    mock.patch.object(BACKEND, "run_live",
                                      side_effect=error), \
                    mock.patch.object(XRAY, "emit_json") as emit:
                exit_code = XRAY._command_vfi_append_full_write(args)
        return exit_code, emit.call_args.args[0]

    def test_cli_emits_hold_rule_after_interrupted_execution(self):
        for error in (
            BACKEND.VfiAppendError("synthetic interrupted transaction"),
            OSError("synthetic raw transport failure"),
        ):
            with self.subTest(error_type=type(error).__name__):
                exit_code, report = self.run_cli_with_error(error)
                self.assertEqual(exit_code, 3)
                self.assertEqual(report["status"], "LIVE_REFUSED_OR_QUARANTINED")
                self.assert_hold(report["execution"])
                self.assertEqual(report["execution"]["journal_status"], "missing")


if __name__ == "__main__":
    unittest.main()
