#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Require every selected source-native producer regression to actually run.

Portable fixtures are useful importer regressions, but a passing fixture
test does not rerun an upstream generator. This offline gate fails when any
pinned producer test skips, fails, errors, or is not discovered.
"""

from __future__ import annotations

import importlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

discover_native_producer_tests = importlib.import_module(
    "tests.native_producer_marker"
).discover_native_producer_tests

TEST_NAMES = (
    "tests.test_native_ffcalc_console_bundle.NativeFfcalcConsoleBundleTests."
    "test_pinned_archive_uses_committed_bytes_when_checkout_is_dirty",
    "tests.test_native_ffcalc_console_bundle.NativeFfcalcConsoleBundleTests."
    "test_optional_pinned_native_generator_exact_bundle",
    "tests.test_native_ffcalc_console_bundle.NativeFfcalcConsoleBundleTests."
    "test_optional_two_native_generators_replay_same_post_eco_image",
    "tests.test_native_ffcalc_console_bundle.NativeFfcalcConsoleBundleTests."
    "test_optional_two_native_generators_replay_same_pcie_image",
    "tests.test_native_ffcalc_console_bundle.NativeFfcalcConsoleBundleTests."
    "test_optional_two_native_generators_replay_same_hbm_image",
    "tests.test_native_ffcalc_console_bundle.NativeFfcalcConsoleBundleTests."
    "test_optional_xpatrik_native_hbm_is_not_four_word_intersection",
    "tests.test_native_ffcalc_console_bundle.NativeFfcalcConsoleBundleTests."
    "test_optional_current_console_column_allowlist_matches",
    "tests.test_native_sm_intersection.NativeSmIntersectionTests."
    "test_pinned_native_plans_share_one_tpc_ff_change",
    "tests.test_native_three_way_nvlink.NativeThreeWayNvlinkTests."
    "test_pinned_generators_replay_identical_global_nvlink_plan",
    "tests.test_native_media_mig_intersections.NativeMediaMigIntersections."
    "test_pinned_native_media_and_mig_plans_replay_complete_images",
    "tests.test_native_media_mig_intersections.NativeMediaMigIntersections."
    "test_missing_ffcalc_media_proof_does_not_become_a_plan",
    "tests.test_native_identity_routes.NativeIdentityRoutesTests."
    "test_pinned_native_identity_routes_preserve_a_b_divergence",
    "tests.test_native_speed_dp_intersection.NativeSpeedDpIntersectionTests."
    "test_exact_pinned_generators_reproduce_retained_outputs",
    "tests.test_native_ecc_policy_intersection.NativeEccPolicyIntersectionTests."
    "test_exact_pinned_generators_reproduce_policy_matrix",
    "tests.test_phase1_shadow_only_boundary.ShadowOnlyBoundaryTests."
    "test_pinned_native_shadow_only_never_serializes_row_members",
    "tests.test_native_perlink_guard.NativePerlinkGuardTests."
    "test_pinned_console_guard_accepts_synthetic_nonzero_and_missing_block",
    "tests.test_phase1_inferred_option_claim.InferredOptionClaimTests."
    "test_pinned_ff_dump_option_map_matches_importer",
    "tests.test_native_historical_ff_table.NativeHistoricalFFTableTests."
    "test_pinned_printer_populated_and_empty_tables_round_trip",
    "tests.test_cimp_native_differential.CiMPNativeDifferentialTests."
    "test_pinned_native_green_and_red_exports_match_typed_replay",
    "tests.test_cimp_ffcalc_pcie_native_intersection."
    "CiMPFfcalcPcieNativeIntersectionTests."
    "test_two_pinned_native_generators_reproduce_retained_outputs",
    "tests.test_phase1_cross_format_cmpglitch_native.CMPGlitchNativeModeTests."
    "test_pinned_ff_derive_emits_only_native_noop_and_unlock",
    "tests.test_phase1_cross_format_cmpglitch_native.CMPGlitchNativeModeTests."
    "test_pinned_ff_dump_custom_range_preserves_native_chains_without_b3",
)


class _RecordingResult(unittest.TextTestResult):
    def __init__(self, stream, descriptions, verbosity):
        super().__init__(stream, descriptions, verbosity)
        self.executed_ids: list[str] = []

    def startTest(self, test):
        self.executed_ids.append(test.id())
        super().startTest(test)


def _result_document(result: unittest.TestResult) -> dict:
    skipped = [{"test": test.id(), "reason": reason} for test, reason in result.skipped]
    failures = [test.id() for test, _trace in result.failures]
    errors = [test.id() for test, _trace in result.errors]
    expected_failures = [test.id() for test, _trace in result.expectedFailures]
    executed_ids = getattr(result, "executed_ids", [])
    complete = result.testsRun == len(TEST_NAMES) and executed_ids == list(TEST_NAMES)
    passed = complete and not (
        skipped or failures or errors or expected_failures or result.unexpectedSuccesses
    )
    return {
        "schema": "170hx-xray-native-provenance-gate-v1",
        "status": "PASS" if passed else "FAIL",
        "scope": "offline source-native generator and archive checks only",
        "expected_tests": len(TEST_NAMES),
        "tests_run": result.testsRun,
        "tests": list(TEST_NAMES),
        "executed_test_ids": executed_ids,
        "skipped": skipped,
        "failures": failures,
        "errors": errors,
        "expected_failures": expected_failures,
        "unexpected_successes": [test.id() for test in result.unexpectedSuccesses],
        "authority": {
            "hardware_effect_verified": False,
            "plan_correctness_verified": False,
            "execution_authorized": False,
        },
    }


def _registry_document(marked_ids: tuple[str, ...], error: str | None = None) -> dict:
    listed = set(TEST_NAMES)
    marked = set(marked_ids)
    return {
        "complete": (
            error is None
            and len(listed) == len(TEST_NAMES)
            and len(marked) == len(marked_ids)
            and listed == marked
        ),
        "marked_test_ids": list(marked_ids),
        "unlisted_marked_tests": sorted(marked - listed),
        "listed_without_marker": sorted(listed - marked),
        "discovery_error": error,
    }


def main() -> int:
    try:
        registry = _registry_document(discover_native_producer_tests())
    except Exception as exc:  # noqa: BLE001 - any discovery error fails the gate
        registry = _registry_document((), f"{type(exc).__name__}: {exc}")
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromNames(TEST_NAMES)
    result = unittest.TextTestRunner(
        stream=io.StringIO(), verbosity=0, resultclass=_RecordingResult
    ).run(suite)
    document = _result_document(result)
    document["registry"] = registry
    if not registry["complete"]:
        document["status"] = "FAIL"
    print(json.dumps(document, sort_keys=True, indent=2))
    return 0 if document["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
