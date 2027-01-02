#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline regressions for the current 45-ref and dated 57-checkout watch."""

from __future__ import annotations

import copy
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_all_upstream_watch_test", ROOT / "tools" / "check_all_upstream_tips.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load broad upstream-watch module")
broad = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = broad
SPEC.loader.exec_module(broad)


def fake_probe(pin, timeout=30):
    del timeout
    return {
        "name": pin["name"],
        "url": pin["url"],
        "ref": pin["ref"],
        "pinned_commit": pin["commit"],
        "observed_commit": pin["commit"],
        "status": "current",
    }


class AllUpstreamTipWatchTests(unittest.TestCase):
    def setUp(self):
        self.manifest = broad.load_manifest()

    def write(self, value):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "pins.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_exact_ledger_coverage_and_no_local_only_probe(self):
        self.assertEqual(len(self.manifest["checkouts"]), 57)
        self.assertEqual(len(self.manifest["remotes"]), 45)
        self.assertEqual(self.manifest["schema"], broad.MANIFEST_SCHEMA)
        self.assertEqual(self.manifest["constructed_utc"], "2027-01-02T10:35:54Z")
        self.assertEqual(self.manifest["source"], broad.SOURCE)
        self.assertEqual(self.manifest["baseline_source"], broad.BASELINE_SOURCE)
        console = next(pin for pin in self.manifest["remotes"]
                       if pin["id"] == "git-034")
        self.assertEqual(console["commit"],
                         "6afdf81594f35ce2d0d6761694eb0aa8ee5c449b")
        self.assertTrue(any(
            pin["commit"] != pin["baseline_commit"]
            for pin in self.manifest["remotes"]
        ))
        local = [
            item
            for item in self.manifest["checkouts"]
            if item["remote_checkability"] == "historical_local_only"
        ]
        self.assertEqual(len(local), 1)
        self.assertIn("ggualerz", local[0]["url"])
        report, code = broad.check(self.manifest, probe=fake_probe)
        self.assertEqual(code, 0)
        self.assertEqual(report["decision"], "NO_CHANGE")
        self.assertEqual(report["summary"]["current"], 45)
        self.assertEqual(report["summary"]["checkable_checkout_aliases"], 56)
        self.assertEqual(report["summary"]["historical_local_only"], 1)
        self.assertTrue(any(len(item["checkouts"]) > 1 for item in report["results"]))
        self.assertFalse(report["authority"]["execution_authorized"])

    def test_changed_ref_and_remote_error_are_distinct(self):
        def changed(pin, timeout=30):
            result = fake_probe(pin, timeout)
            if pin["name"] == self.manifest["remotes"][0]["id"]:
                result["observed_commit"] = "f" * 40
                if result["observed_commit"] == pin["commit"]:
                    result["observed_commit"] = "e" * 40
                result["status"] = "changed"
            return result

        report, code = broad.check(self.manifest, probe=changed)
        self.assertEqual((report["decision"], code), ("REVIEW_REQUIRED", 1))
        self.assertEqual(report["summary"]["changed"], 1)

        def unreachable(pin, timeout=30):
            if pin["name"] == self.manifest["remotes"][1]["id"]:
                return {
                    "name": pin["name"],
                    "url": pin["url"],
                    "ref": pin["ref"],
                    "pinned_commit": pin["commit"],
                    "status": "remote_error",
                    "reason": "HTTP 404",
                }
            return changed(pin, timeout)

        report, code = broad.check(self.manifest, probe=unreachable)
        self.assertEqual((report["decision"], code), ("REMOTE_ERROR", 2))
        self.assertEqual(report["summary"]["changed"], 1)
        self.assertEqual(report["summary"]["remote_error"], 1)

    def test_exception_or_malformed_probe_never_reports_current(self):
        def broken(pin, timeout=30):
            if pin["name"] == self.manifest["remotes"][0]["id"]:
                raise OSError("network failure")
            return fake_probe(pin, timeout)

        report, code = broad.check(self.manifest, probe=broken)
        self.assertEqual(code, 2)
        self.assertIn("OSError", report["results"][0]["reason"])

        def malformed(pin, timeout=30):
            result = fake_probe(pin, timeout)
            if pin["name"] == self.manifest["remotes"][0]["id"]:
                result.pop("observed_commit")
            return result

        report, code = broad.check(self.manifest, probe=malformed)
        self.assertEqual(code, 2)
        self.assertEqual(report["results"][0]["status"], "remote_error")

    def test_manifest_refuses_alias_loss_duplicate_and_mismatch(self):
        scenarios = []
        missing = copy.deepcopy(self.manifest)
        missing["checkouts"].pop()
        scenarios.append(missing)
        duplicate = copy.deepcopy(self.manifest)
        duplicate["checkouts"][1]["checkout"] = duplicate["checkouts"][0]["checkout"]
        scenarios.append(duplicate)
        wrong_pin = copy.deepcopy(self.manifest)
        wrong_pin["checkouts"][0]["pin_id"] = "git-999"
        scenarios.append(wrong_pin)
        bad_url = copy.deepcopy(self.manifest)
        bad_url["remotes"][0]["url"] = "file:///tmp/redirect.git"
        scenarios.append(bad_url)
        wrong_hash = copy.deepcopy(self.manifest)
        wrong_hash["checkouts"][0]["ledger_remote_commit"] = "a" * 40
        scenarios.append(wrong_hash)
        false_baseline = copy.deepcopy(self.manifest)
        first_pin = false_baseline["remotes"][0]
        first_pin["baseline_commit"] = (
            "a" * 40 if first_pin["baseline_commit"] != "a" * 40 else "b" * 40
        )
        scenarios.append(false_baseline)
        for candidate in scenarios:
            with self.subTest(candidate=candidate["checkouts"][0]["checkout"]):
                with self.assertRaises(broad.InventoryError):
                    broad.load_manifest(self.write(candidate))

    def test_duplicate_json_key_and_impossible_date_fail(self):
        path = self.write(self.manifest)
        path.write_text('{"schema":"one","schema":"two"}', encoding="utf-8")
        with self.assertRaisesRegex(broad.InventoryError, "duplicate"):
            broad.load_manifest(path)
        candidate = copy.deepcopy(self.manifest)
        candidate["constructed_utc"] = "2026-99-99T14:00:00Z"
        with self.assertRaisesRegex(broad.InventoryError, "real UTC date"):
            broad.load_manifest(self.write(candidate))

    def test_validate_only_does_not_probe(self):
        buffer = io.StringIO()
        with mock.patch.object(
            broad.priority, "probe", side_effect=AssertionError("network")
        ):
            with redirect_stdout(buffer):
                code = broad.main(["--validate-only"])
        self.assertEqual(code, 0)
        report = json.loads(buffer.getvalue())
        self.assertEqual(report["decision"], "MANIFEST_VALIDATED_ONLY")
        self.assertEqual(report["summary"]["remote_queries"], 0)


if __name__ == "__main__":
    unittest.main()
