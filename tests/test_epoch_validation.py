#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline post-epoch functional-evidence contract tests."""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_epoch_validation_test", ROOT / "xray_epoch_validation.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load epoch validation module")
VALIDATION = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = VALIDATION
SPEC.loader.exec_module(VALIDATION)


def digest(data):
    return VALIDATION.sha256_hex(data)


def build_fixture(root):
    power_trace = b"".join(
        VALIDATION.canonical_json({
            "elapsed_ms": index * 100,
            "limit_mw": 150000,
            "draw_mw": 100000 if index % 2 == 0 else 120000,
        }) + b"\n"
        for index in range(10)
    )
    payloads = {
        "capture.bin": b"complete-cold-capture",
        "cold-receipt.json": b"cold-receipt",
        "attestation.json": b"power-attestation",
        "validator.bin": b"validator-tool",
        "evidence.json": b"test-evidence",
        "power.jsonl": power_trace,
    }
    artifacts = []
    for path, data in payloads.items():
        (root / path).write_bytes(data)
        artifacts.append({
            "path": path,
            "role": path.rsplit(".", 1)[0],
            "media_type": "application/octet-stream",
            "sha256": digest(data),
            "size_bytes": len(data),
        })
    by_path = {item["path"]: item["sha256"] for item in artifacts}
    manifest = {
        "schema": VALIDATION.MANIFEST_SCHEMA,
        "canonicalization": VALIDATION.CANONICALIZATION,
        "created_utc": "2026-12-02T12:00:00+00:00",
        "campaign_id": "campaign-001",
        "route_id": "retain-cmp-20c2",
        "epoch_index": 1,
        "epoch_label": "001-post-common-cold",
        "target": {
            "bdf": "0000:01:00.0",
            "vendor": "0x10de",
            "device": "0x20c2",
            "subsystem_vendor": "0x10de",
            "subsystem_device": "0x1585",
            "revision": "0xa1",
            "gpu_uuid": "GPU-fixture",
            "serial": "SERIAL-fixture",
            "board_id": "board-fixture",
            "board_revision": "rev-a",
        },
        "state_binding": {
            "main_idv2": "1" * 64,
            "main_sha256": "2" * 64,
            "rir_sha256": "3" * 64,
            "capture_artifact_sha256": by_path["capture.bin"],
            "cold_receipt_artifact_sha256": by_path["cold-receipt.json"],
            "prior_epoch_validation_sha256": "4" * 64,
        },
        "cold_cycle": {
            "attestation_artifact_sha256": by_path["attestation.json"],
            "power_removed": True,
            "off_time_ms": 30000,
            "boot_id": "boot-fixture-001",
            "cold_boot_ordinal": 1,
        },
        "epoch_binding_sha256": "0" * 64,
        "power_policy": {
            "requested_limit_mw": 150000,
            "allowed_limit_drift_mw": 500,
            "sampling_interval_ms": 100,
            "minimum_samples": 10,
        },
        "artifacts": artifacts,
        "toolchain": [{
            "role": "epoch-validator",
            "name": "fixture-validator",
            "version": "1",
            "artifact_sha256": by_path["validator.bin"],
            "size_bytes": len(payloads["validator.bin"]),
        }],
        "test_results": [],
        "execution": {
            "mode": "evidence-only",
            "hardware_access": "absent",
            "execution_authorized": False,
        },
    }
    manifest["epoch_binding_sha256"] = VALIDATION.epoch_binding_sha256(manifest)
    for test_id, assertion_ids in VALIDATION.TEST_ASSERTIONS.items():
        manifest["test_results"].append({
            "test_id": test_id,
            "status": "PASS",
            "reason": "all required assertions passed",
            "started_utc": "2026-12-02T12:00:00+00:00",
            "ended_utc": "2026-12-02T12:00:01+00:00",
            "duration_ms": 1000,
            "epoch_binding_sha256": manifest["epoch_binding_sha256"],
            "tool_role": "epoch-validator",
            "command_artifact_sha256": by_path["evidence.json"],
            "parameters_artifact_sha256": by_path["evidence.json"],
            "measurement_artifact_sha256": by_path["evidence.json"],
            "log_artifact_sha256": by_path["evidence.json"],
            "assertions": [{
                "id": assertion_id,
                "status": "PASS",
                "reason": "fixture assertion",
                "evidence_artifact_sha256": by_path["evidence.json"],
            } for assertion_id in assertion_ids],
            "power": {
                "collection_status": "collected",
                "requested_limit_mw": 150000,
                "limit_min_mw": 150000,
                "limit_max_mw": 150000,
                "limit_avg_mw": 150000,
                "draw_min_mw": 100000,
                "draw_max_mw": 120000,
                "draw_avg_mw": 110000,
                "sample_count": 10,
                "sample_interval_ms": 100,
                "trace_artifact_sha256": by_path["power.jsonl"],
            },
        })
    return manifest


class EpochValidationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.manifest = build_fixture(self.root)

    def tearDown(self):
        self.temporary.cleanup()

    def report(self, manifest=None, root=True):
        value = manifest or self.manifest
        raw = VALIDATION.canonical_json(value)
        return VALIDATION.aggregate_manifest(
            value, raw_bytes=raw, evidence_root=self.root if root else None
        )

    def replace_power_trace(self, manifest, data):
        (self.root / "power.jsonl").write_bytes(data)
        artifact = next(
            item for item in manifest["artifacts"] if item["path"] == "power.jsonl"
        )
        artifact["sha256"] = digest(data)
        artifact["size_bytes"] = len(data)
        for result in manifest["test_results"]:
            if result["power"]["collection_status"] == "collected":
                result["power"]["trace_artifact_sha256"] = artifact["sha256"]

    def test_complete_closed_evidence_passes(self):
        report = self.report()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["power_trace_validation"], "v2-trace-checked")
        self.assertTrue(report["functional_validation_complete"])
        self.assertFalse(report["physically_validated"])
        self.assertEqual(report["reported_test_count"], len(VALIDATION.TEST_ASSERTIONS))
        self.assertTrue(all(
            item["status"] == "PASS" for item in report["domains"].values()
        ))

    def test_legacy_v1_opaque_trace_is_readable_but_never_complete(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["schema"] = VALIDATION.LEGACY_MANIFEST_SCHEMA
        self.replace_power_trace(manifest, b"legacy-opaque-power-trace")
        report = self.report(manifest)
        self.assertTrue(report["artifact_bytes"]["verified"])
        self.assertEqual(report["overall_status"], "INCOMPLETE")
        self.assertEqual(report["power_trace_validation"], "legacy-v1-unparsed")
        self.assertFalse(report["functional_validation_complete"])

    def test_incomplete_v2_without_collected_trace_is_labeled_precisely(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["test_results"] = []
        manifest["artifacts"] = [
            item for item in manifest["artifacts"]
            if item["path"] not in ("evidence.json", "power.jsonl")
        ]
        (self.root / "evidence.json").unlink()
        (self.root / "power.jsonl").unlink()
        report = self.report(manifest)
        self.assertTrue(report["artifact_bytes"]["verified"])
        self.assertEqual(report["overall_status"], "INCOMPLETE")
        self.assertEqual(report["power_trace_validation"], "v2-no-collected-trace")

    def test_collected_power_metrics_are_recomputed_from_raw_trace(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["test_results"][0]["power"]["draw_avg_mw"] = 110001
        report = self.report(manifest)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any(
            "draw_avg_mw differs from samples" in error
            for error in report["artifact_bytes"]["errors"]
        ))

    def test_rehashed_power_trace_with_clustered_samples_is_refused(self):
        manifest = copy.deepcopy(self.manifest)
        rows = (self.root / "power.jsonl").read_bytes().splitlines()
        sample = VALIDATION.strict_json_loads(rows[1])
        sample["elapsed_ms"] = 1
        rows[1] = VALIDATION.canonical_json(sample)
        self.replace_power_trace(manifest, b"\n".join(rows) + b"\n")
        report = self.report(manifest)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any(
            "sampling intervals differ" in error
            for error in report["artifact_bytes"]["errors"]
        ))

    def test_power_trace_must_cover_the_declared_test_duration(self):
        manifest = copy.deepcopy(self.manifest)
        result = manifest["test_results"][0]
        result["ended_utc"] = "2026-12-02T12:00:05+00:00"
        result["duration_ms"] = 5000
        report = self.report(manifest)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any(
            "does not cover the test duration" in error
            for error in report["artifact_bytes"]["errors"]
        ))

    def test_rehashed_power_trace_duplicate_keys_are_refused(self):
        manifest = copy.deepcopy(self.manifest)
        rows = (self.root / "power.jsonl").read_bytes().splitlines()
        rows[0] = b'{"draw_mw":100000,"draw_mw":120000,"elapsed_ms":0,"limit_mw":150000}'
        self.replace_power_trace(manifest, b"\n".join(rows) + b"\n")
        report = self.report(manifest)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any(
            "duplicate JSON key" in error
            for error in report["artifact_bytes"]["errors"]
        ))

    def test_rehashed_power_trace_without_final_newline_is_refused(self):
        manifest = copy.deepcopy(self.manifest)
        data = (self.root / "power.jsonl").read_bytes().removesuffix(b"\n")
        self.replace_power_trace(manifest, data)
        report = self.report(manifest)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any(
            "must end with newline" in error
            for error in report["artifact_bytes"]["errors"]
        ))

    def test_inspection_without_evidence_bytes_never_passes(self):
        report = self.report(root=False)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertFalse(report["physically_validated"])
        self.assertIn("not checked", report["artifact_bytes"]["errors"][0])

    def test_missing_required_test_is_incomplete(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["test_results"] = manifest["test_results"][:-1]
        report = self.report(manifest)
        self.assertEqual(report["overall_status"], "INCOMPLETE")
        self.assertEqual(len(report["missing_tests"]), 1)

    def test_declared_failure_is_failure(self):
        manifest = copy.deepcopy(self.manifest)
        result = manifest["test_results"][0]
        result["status"] = "FAIL"
        result["reason"] = "data mismatch"
        result["assertions"][0]["status"] = "FAIL"
        result["assertions"][0]["reason"] = "mismatch observed"
        report = self.report(manifest)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertFalse(report["physically_validated"])

    def test_skipped_result_records_limit_but_no_fake_samples(self):
        manifest = copy.deepcopy(self.manifest)
        result = manifest["test_results"][0]
        result["status"] = "SKIPPED"
        result["reason"] = "feature not enabled in this epoch"
        for assertion in result["assertions"]:
            assertion["status"] = "UNKNOWN"
            assertion["reason"] = "not run"
        result["power"].update({
            "collection_status": "not-collected",
            "limit_min_mw": None,
            "limit_max_mw": None,
            "limit_avg_mw": None,
            "draw_min_mw": None,
            "draw_max_mw": None,
            "draw_avg_mw": None,
            "sample_count": 0,
            "trace_artifact_sha256": None,
        })
        report = self.report(manifest)
        self.assertEqual(report["overall_status"], "INCOMPLETE")
        self.assertEqual(result["power"]["requested_limit_mw"], 150000)

    def test_pass_requires_every_typed_assertion(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["test_results"][0]["assertions"].pop()
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "assertion set"):
            VALIDATION.validate_manifest(manifest)
        manifest = copy.deepcopy(self.manifest)
        manifest["test_results"][0]["assertions"][0]["status"] = "UNKNOWN"
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "declares PASS"):
            VALIDATION.validate_manifest(manifest)

    def test_power_min_average_max_and_limit_are_checked(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["test_results"][0]["power"]["draw_avg_mw"] = 130000
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "ordering"):
            VALIDATION.validate_manifest(manifest)
        manifest = copy.deepcopy(self.manifest)
        manifest["test_results"][0]["power"]["limit_max_mw"] = 151000
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "drift"):
            VALIDATION.validate_manifest(manifest)

    def test_power_sample_span_must_fit_test_duration(self):
        manifest = copy.deepcopy(self.manifest)
        result = manifest["test_results"][0]
        result["power"]["sample_count"] = 11
        VALIDATION.validate_manifest(manifest)  # 10 intervals fit exactly in 1 s.
        result["power"]["sample_count"] = 12
        with self.assertRaisesRegex(
            VALIDATION.EpochValidationError, "exceed test duration"
        ):
            VALIDATION.validate_manifest(manifest)

    def test_epoch_binding_detects_card_or_state_change(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["target"]["serial"] = "different-card"
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "epoch_binding"):
            VALIDATION.validate_manifest(manifest)

    def test_artifact_hash_mismatch_and_manifest_closure_fail(self):
        (self.root / "evidence.json").write_bytes(b"tampered")
        report = self.report()
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any("bytes differ" in item for item in report["artifact_bytes"]["errors"]))
        (self.root / "evidence.json").write_bytes(b"test-evidence")
        (self.root / "unmanifested.txt").write_text("extra", encoding="ascii")
        report = self.report()
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertEqual(report["artifact_bytes"]["unmanifested"], ["unmanifested.txt"])

    def test_symlinks_are_not_evidence(self):
        target = self.root / "evidence.json"
        target.unlink()
        os.symlink("capture.bin", target)
        report = self.report()
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any("symlink" in item for item in report["artifact_bytes"]["errors"]))

    def test_tree_change_during_hashing_is_detected(self):
        original = VALIDATION._hash_relative_file
        changed = {"done": False}

        def mutate(root_fd, relative, parse_power=False):
            result = original(root_fd, relative, parse_power=parse_power)
            if not changed["done"]:
                (self.root / "appeared-during-verification.bin").write_bytes(b"race")
                changed["done"] = True
            return result

        with mock.patch.object(VALIDATION, "_hash_relative_file", side_effect=mutate):
            report = self.report()
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any(
            "tree changed" in item for item in report["artifact_bytes"]["errors"]
        ))

    def test_artifact_path_traversal_and_unused_artifacts_are_rejected(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["artifacts"][0]["path"] = "../capture.bin"
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "safe canonical"):
            VALIDATION.validate_manifest(manifest)
        manifest = copy.deepcopy(self.manifest)
        manifest["artifacts"].append({
            "path": "unused.bin", "role": "unused",
            "media_type": "application/octet-stream", "sha256": "f" * 64,
            "size_bytes": 1,
        })
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "unreferenced"):
            VALIDATION.validate_manifest(manifest)

    def test_cold_power_removal_and_inert_boundary_are_mandatory(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["cold_cycle"]["power_removed"] = False
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "must be true"):
            VALIDATION.validate_manifest(manifest)
        manifest = copy.deepcopy(self.manifest)
        manifest["execution"]["hardware_access"] = "present"
        with self.assertRaisesRegex(VALIDATION.EpochValidationError, "hardware-inert"):
            VALIDATION.validate_manifest(manifest)

    def test_duplicate_float_and_noncanonical_inputs_do_not_gain_proof(self):
        with self.assertRaises(VALIDATION.EpochValidationError):
            VALIDATION.strict_json_loads('{"a":1,"a":2}')
        with self.assertRaises(VALIDATION.EpochValidationError):
            VALIDATION.strict_json_loads('{"a":1.5}')
        raw = json.dumps(self.manifest, indent=2).encode("ascii")
        value = VALIDATION.load_manifest(raw)
        report = VALIDATION.aggregate_manifest(value, raw_bytes=raw, evidence_root=self.root)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertFalse(report["input_canonical"])


class EpochValidationCliTests(unittest.TestCase):
    def test_cli_has_no_run_or_execute_command(self):
        script = ROOT / "tools" / "170hx_validate_epoch.py"
        completed = subprocess.run(
            [sys.executable, str(script), "--help"], check=False,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("verify", completed.stdout)
        usage = completed.stdout.splitlines()[0]
        self.assertNotIn(",execute", usage)
        self.assertNotIn(",run", usage)

    def test_cli_verifies_closed_fixture(self):
        script = ROOT / "tools" / "170hx_validate_epoch.py"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = build_fixture(root)
            manifest_path = root.parent / (root.name + "-manifest.json")
            output_path = root.parent / (root.name + "-report.json")
            manifest_path.write_bytes(VALIDATION.canonical_json(manifest))
            try:
                completed = subprocess.run(
                    [
                        sys.executable, str(script), "verify", str(manifest_path),
                        "--evidence-root", str(root), "--output", str(output_path),
                    ],
                    check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True,
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)
                report = json.loads(output_path.read_text(encoding="ascii"))
                self.assertEqual(report["overall_status"], "PASS")
                self.assertFalse(report["hardware_access_performed"])
            finally:
                manifest_path.unlink(missing_ok=True)
                output_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
