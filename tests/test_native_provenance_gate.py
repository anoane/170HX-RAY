# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A fixture-only or skipped producer run cannot pass the release gate."""

from __future__ import annotations

import importlib
import runpy
import unittest
from pathlib import Path

from tests.native_producer_marker import (
    discover_native_producer_tests,
    native_producer_test,
)

ROOT = Path(__file__).resolve().parents[1]
GATE = runpy.run_path(
    str(ROOT / "tools/170hx_native_provenance.py"),
    run_name="xray_native_provenance_test",
)
TEST_NAMES = GATE["TEST_NAMES"]
result_document = GATE["_result_document"]
registry_document = GATE["_registry_document"]


class NativeTestResult(unittest.TestResult):
    executed_ids: list[str]


def _result(count: int) -> NativeTestResult:
    result = NativeTestResult()
    result.testsRun = count
    result.executed_ids = list(TEST_NAMES[:count])
    return result


class NativeProvenanceGateTests(unittest.TestCase):
    def test_registry_covers_independently_marked_producer_tests(self):
        marked = discover_native_producer_tests()
        registry = registry_document(marked)
        self.assertTrue(registry["complete"], registry)
        self.assertEqual(len(marked), len(TEST_NAMES))

    def test_new_marked_producer_cannot_silently_leave_gate_complete(self):
        module = importlib.import_module("tests.test_native_speed_dp_intersection")
        test_class = module.NativeSpeedDpIntersectionTests
        name = "test_future_pinned_native_producer"

        def future_producer(_self):
            return None

        setattr(test_class, name, native_producer_test(future_producer))
        try:
            marked = discover_native_producer_tests()
            future_id = f"{module.__name__}.{test_class.__qualname__}.{name}"
            self.assertIn(future_id, marked)
            registry = registry_document(marked)
            self.assertFalse(registry["complete"])
            self.assertEqual(registry["unlisted_marked_tests"], [future_id])
        finally:
            delattr(test_class, name)

    def test_only_complete_non_skipped_run_passes(self):
        document = result_document(_result(len(TEST_NAMES)))
        self.assertEqual(document["status"], "PASS")
        self.assertEqual(document["expected_tests"], len(TEST_NAMES))
        self.assertFalse(document["authority"]["execution_authorized"])

    def test_missing_or_skipped_producer_is_failure(self):
        missing = result_document(_result(len(TEST_NAMES) - 1))
        self.assertEqual(missing["status"], "FAIL")

        substituted = _result(len(TEST_NAMES))
        substituted.executed_ids[-1] = "tests.unrelated.test_placeholder"
        self.assertEqual(result_document(substituted)["status"], "FAIL")

        case = unittest.FunctionTestCase(lambda: None)
        skipped_result = _result(len(TEST_NAMES))
        skipped_result.skipped.append((case, "pinned upstream checkout absent"))
        skipped = result_document(skipped_result)
        self.assertEqual(skipped["status"], "FAIL")
        self.assertEqual(len(skipped["skipped"]), 1)

    def test_failure_or_error_is_failure(self):
        case = unittest.FunctionTestCase(lambda: None)
        failed_result = _result(len(TEST_NAMES))
        failed_result.failures.append((case, "wrong post image"))
        self.assertEqual(result_document(failed_result)["status"], "FAIL")

        errored_result = _result(len(TEST_NAMES))
        errored_result.errors.append((case, "producer unavailable"))
        self.assertEqual(result_document(errored_result)["status"], "FAIL")

        expected_failure_result = _result(len(TEST_NAMES))
        expected_failure_result.expectedFailures.append((case, "known bug"))
        self.assertEqual(result_document(expected_failure_result)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
