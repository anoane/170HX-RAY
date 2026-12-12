#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adversarial tests for the offline physical-evidence intake gate."""

from __future__ import annotations

import ast
import copy
import datetime
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_physical_evidence_test", ROOT / "xray_physical_evidence.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load the XRAY physical-evidence module")
EVIDENCE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = EVIDENCE
SPEC.loader.exec_module(EVIDENCE)


def digest(label):
    return EVIDENCE.sha256_hex(label.encode("ascii"))


CLAIMS = {
    "held-2080": {
        "observed_device_id": "0x2080",
        "independent_held_reads": 2,
        "control_classes": ["ordinary", "partial", "link-loss"],
        "same_device_epoch": True,
        "dsov_observed_zero": True,
        "controller_idle_observed": True,
        "crc_valid_observed": True,
        "main_rir_double_pass_equal": True,
        "otp_eligibility_claimed": False,
    },
    "converted-20b5": {
        "observed_device_id": "0x20b5",
        "same_die_all_epochs": True,
        "cold_power_removed": True,
        "cold_cycles": 2,
        "durable_journal_complete": True,
        "full_hbm_bytes_tested": 80 * 1024 ** 3,
        "hbm_data_passed": True,
        "ecc_validation_passed": True,
    },
    "electrical-programming": {
        "instrument_calibration_current": True,
        "package_or_vrm_probed": True,
        "source_voltage_measured": True,
        "source_current_measured": True,
        "reset_measured": True,
        "all_relevant_rails_measured": True,
        "min_typ_max_established": True,
        "source_low_independently_detected": True,
    },
    "power-loss": {
        "expected_boundaries": 12,
        "tested_boundaries": 12,
        "command_phases_complete": True,
        "ambiguous_pulses": 3,
        "automatic_retries_after_ambiguous": 0,
        "poison_survived_rebind_reboot": True,
        "cleanup_writes_while_unknown": False,
    },
    "plane-cold-recovery": {
        "plane": "FF",
        "cold_boots": 3,
        "controls": ["blank", "noop", "partial", "complete"],
        "pre_post_same_die": True,
        "state_persisted": True,
        "functional_validation_passed": True,
    },
    "feature-ab": {
        "feature_id": "OPT_EXAMPLE",
        "coordinate": "row-6-bit-28",
        "same_board_revision": True,
        "only_intended_coordinate_differs": True,
        "workloads": ["known-answer", "cold-replay"],
        "a_b_difference_observed": True,
        "cold_persistence_observed": True,
    },
    "swiff-volatile-ab": {
        "hypothesis_id": "hbm-stack-5-volatile",
        "feature_id": "HBM_CAPACITY",
        "target_ids": ["FBP_DISABLE", "FBP_DEFECTIVE"],
        "transition": "flr",
        "same_die_all_epochs": True,
        "held_goldilocks_observed": True,
        "held_main_rir_double_pass_equal": True,
        "only_intended_swiff_difference": True,
        "saved_image_complete": True,
        "applied_readback_equal": True,
        "post_transition_readback_equal": True,
        "a_b_workloads_passed": True,
        "restored_readback_equal": True,
        "post_cold_main_rir_equal_to_normal": True,
        "cold_power_removed": True,
        "permanent_burn_count": 0,
        "controller_uncertainty_observed": False,
    },
    "nvlink-routing": {
        "expected_links": 4,
        "mapped_links": 4,
        "global_and_per_link_distinguished": True,
        "board_routing_recorded": True,
        "bridge_power_routing_recorded": True,
        "training_passed": True,
        "bidirectional_traffic_passed": True,
        "post_traffic_counters_clean": True,
    },
    "independent-reproduction": {
        "origin_team": "origin-team",
        "reproducer_team": "operator-team",
        "published_bundle_sha256": digest("published-bundle"),
        "private_signing_keys_shared": False,
        "mutable_host_state_shared": False,
        "same_policy_and_firmware": True,
        "negative_partial_results_retained": True,
        "result": "PASS",
    },
}


def build_fixture(root, campaign_type):
    artifacts = []
    roles = list(EVIDENCE.CAMPAIGN_REQUIRED_ROLES[campaign_type])
    if campaign_type == "swiff-volatile-ab":
        roles.insert(roles.index("post-transition-readback"), "swiff-transition-log")
    converted_times = {
        "pre-main-rir": "2026-12-02T12:00:10+00:00",
        "immediate-post-main-rir": "2026-12-02T12:00:20+00:00",
        "post-cold-main-rir": "2026-12-02T12:01:00+00:00",
    }
    for index, role in enumerate(roles):
        path = "%02d-%s.bin" % (index, role.replace("/", "-"))
        payload = (campaign_type + ":" + role).encode("ascii")
        (root / path).write_bytes(payload)
        artifacts.append({
            "path": path,
            "role": role,
            "media_type": "application/octet-stream",
            "sha256": EVIDENCE.sha256_hex(payload),
            "size_bytes": len(payload),
            "producer_id": (
                "reviewer-1" if role == "independent-review" else
                ("operator-1" if index % 2 == 0 else "witness-1")
            ),
            "capture_utc": (
                (
                    datetime.datetime(
                        2026, 12, 2, 12, 0, tzinfo=datetime.timezone.utc
                    ) + datetime.timedelta(seconds=index + 1)
                ).isoformat()
                if campaign_type == "swiff-volatile-ab"
                else converted_times.get(role, "2026-12-02T12:01:00+00:00")
            ),
        })
    hash_fields = (
        "host_boot_id_sha256", "kernel_sha256", "driver_sha256",
        "tool_sha256", "helper_sha256", "firmware_sha256", "vbios_sha256",
        "spi_sha256", "board_profile_sha256", "waveform_profile_sha256",
    )
    return {
        "schema": EVIDENCE.MANIFEST_SCHEMA,
        "canonicalization": EVIDENCE.CANONICALIZATION,
        "created_utc": "2026-12-02T12:02:00+00:00",
        "campaign_id": "campaign-" + campaign_type,
        "campaign_type": campaign_type,
        "interval": {
            "start_utc": "2026-12-02T12:00:00+00:00",
            "end_utc": "2026-12-02T12:02:00+00:00",
        },
        "actors": {
            "operator": {"id": "operator-1", "team": "operator-team", "role": "operator"},
            "witness": {"id": "witness-1", "team": "witness-team", "role": "witness"},
            "reviewer": {"id": "reviewer-1", "team": "reviewer-team", "role": "reviewer"},
        },
        "target": {
            "bdf": "0000:01:00.0",
            "vendor": "0x10de",
            "device": "0x20c2",
            "subsystem_vendor": "0x10de",
            "subsystem_device": "0x1585",
            "gpu_uuid": "GPU-fixture",
            "serial": "SERIAL-fixture",
            "die_identity_sha256": digest("die"),
            "board_identity_sha256": digest("board"),
            "board_revision": "rev-a",
        },
        "environment": {key: digest(key) for key in hash_fields},
        "claims": copy.deepcopy(CLAIMS[campaign_type]),
        "artifacts": artifacts,
        "execution": {
            "mode": "evidence-only",
            "hardware_access_performed_by_validator": False,
            "execution_authorized": False,
        },
    }


class PhysicalEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def report(self, campaign_type="held-2080", mutate=None, canonical=True):
        manifest = build_fixture(self.root, campaign_type)
        if mutate is not None:
            mutate(manifest)
        raw = EVIDENCE.canonical_json(manifest)
        if not canonical:
            raw += b"\n"
        return manifest, EVIDENCE.assess_manifest(
            manifest, raw_bytes=raw, evidence_root=self.root
        )

    def test_all_campaign_types_reach_review_ready_only(self):
        self.assertEqual(set(CLAIMS), set(EVIDENCE.CAMPAIGN_REQUIRED_ROLES))
        for campaign_type in EVIDENCE.CAMPAIGN_REQUIRED_ROLES:
            with self.subTest(campaign_type=campaign_type):
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    manifest = build_fixture(root, campaign_type)
                    raw = EVIDENCE.canonical_json(manifest)
                    report = EVIDENCE.assess_manifest(
                        manifest, raw_bytes=raw, evidence_root=root
                    )
                    self.assertEqual(report["overall_status"], "REVIEW_READY")
                    self.assertEqual(report["evidence_stage"], "observed")
                    self.assertTrue(report["eligible_for_independent_physical_review"])
                    self.assertFalse(report["plannable"])
                    self.assertFalse(report["execution_eligible"])
                    self.assertFalse(report["physically_validated"])
                    self.assertFalse(report["execution_authorized"])

    def test_inspection_without_bytes_never_passes(self):
        manifest = build_fixture(self.root, "held-2080")
        raw = EVIDENCE.canonical_json(manifest)
        report = EVIDENCE.assess_manifest(manifest, raw_bytes=raw)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertFalse(report["package_complete"])

    def test_noncanonical_manifest_fails_even_with_matching_files(self):
        _, report = self.report(canonical=False)
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertFalse(report["input_canonical"])

    def test_negative_claim_is_retained_but_not_review_ready(self):
        def mutate(manifest):
            manifest["claims"]["dsov_observed_zero"] = False

        _, report = self.report(mutate=mutate)
        self.assertEqual(report["overall_status"], "INCOMPLETE")
        self.assertTrue(report["package_complete"])
        self.assertFalse(report["claimed_conditions_complete"])

    def test_volatile_ab_requires_restoration_and_no_permanent_burn(self):
        for field, value in (
            ("restored_readback_equal", False),
            ("post_cold_main_rir_equal_to_normal", False),
            ("permanent_burn_count", 1),
            ("controller_uncertainty_observed", True),
        ):
            with self.subTest(field=field):
                manifest = build_fixture(self.root, "swiff-volatile-ab")
                manifest["claims"][field] = value
                report = EVIDENCE.assess_manifest(
                    manifest,
                    raw_bytes=EVIDENCE.canonical_json(manifest),
                    evidence_root=self.root,
                )
                self.assertEqual(report["overall_status"], "INCOMPLETE")
                self.assertFalse(report["eligible_for_independent_physical_review"])

    def test_converted_claimed_state_capture_order_is_required(self):
        manifest = build_fixture(self.root, "converted-20b5")
        self.assertEqual(
            EVIDENCE.assess_manifest(
                manifest,
                raw_bytes=EVIDENCE.canonical_json(manifest),
                evidence_root=self.root,
            )["overall_status"],
            "REVIEW_READY",
        )
        for earlier, later in (
            ("pre-main-rir", "immediate-post-main-rir"),
            ("immediate-post-main-rir", "post-cold-main-rir"),
        ):
            for backwards in (False, True):
                with self.subTest(earlier=earlier, later=later, backwards=backwards):
                    changed = copy.deepcopy(manifest)
                    by_role = {item["role"]: item for item in changed["artifacts"]}
                    by_role[later]["capture_utc"] = by_role[earlier]["capture_utc"]
                    if backwards:
                        by_role[later]["capture_utc"] = "2026-12-02T12:00:00+00:00"
                    with self.assertRaisesRegex(
                        EVIDENCE.PhysicalEvidenceError, "chronology"
                    ):
                        EVIDENCE.validate_manifest(changed)

    def test_converted_review_artifact_has_no_declared_epoch_order(self):
        manifest = build_fixture(self.root, "converted-20b5")
        by_role = {item["role"]: item for item in manifest["artifacts"]}
        by_role["independent-review"]["capture_utc"] = "2026-12-02T12:00:15+00:00"
        self.assertEqual(
            EVIDENCE.assess_manifest(
                manifest,
                raw_bytes=EVIDENCE.canonical_json(manifest),
                evidence_root=self.root,
            )["overall_status"],
            "REVIEW_READY",
        )

    def test_volatile_ab_refuses_missing_transition_capture(self):
        for missing in (
            "post-transition-readback", "swiff-transition-log",
            "swiff-apply-command", "swiff-restore-command",
            "swiff-command-transcript",
        ):
            with self.subTest(missing=missing):
                manifest = build_fixture(self.root, "swiff-volatile-ab")
                manifest["artifacts"] = [
                    item for item in manifest["artifacts"]
                    if item["role"] != missing
                ]
                with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "missing required"):
                    EVIDENCE.validate_manifest(manifest)

    def test_volatile_ab_without_transition_can_omit_transition_log(self):
        manifest = build_fixture(self.root, "swiff-volatile-ab")
        manifest["claims"]["transition"] = "none"
        manifest["artifacts"] = [
            item for item in manifest["artifacts"]
            if item["role"] != "swiff-transition-log"
        ]
        self.assertTrue(EVIDENCE.validate_manifest(manifest)["claims_complete"])

    def test_volatile_ab_malformed_claims_reports_schema_error(self):
        manifest = build_fixture(self.root, "swiff-volatile-ab")
        manifest["claims"] = []
        with self.assertRaises(EVIDENCE.PhysicalEvidenceError):
            EVIDENCE.validate_manifest(manifest)

    def test_volatile_ab_refuses_inverted_transition_log_timestamp(self):
        manifest = build_fixture(self.root, "swiff-volatile-ab")
        role = {item["role"]: item for item in manifest["artifacts"]}
        role["swiff-transition-log"]["capture_utc"] = "2026-12-02T12:00:01+00:00"
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "chronology"):
            EVIDENCE.validate_manifest(manifest)

    def test_volatile_ab_refuses_post_cold_timestamp_before_normal_capture(self):
        manifest = build_fixture(self.root, "swiff-volatile-ab")
        role = {item["role"]: item for item in manifest["artifacts"]}
        role["post-cold-main-rir-pass-1"]["capture_utc"] = (
            "2026-12-02T12:00:01+00:00"
        )
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "chronology"):
            EVIDENCE.validate_manifest(manifest)

    def test_volatile_ab_refuses_intent_timestamp_after_held_capture(self):
        manifest = build_fixture(self.root, "swiff-volatile-ab")
        role = {item["role"]: item for item in manifest["artifacts"]}
        role["swiff-intent"]["capture_utc"] = "2026-12-02T12:01:59+00:00"
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "chronology"):
            EVIDENCE.validate_manifest(manifest)

    def test_missing_required_role_is_rejected(self):
        manifest = build_fixture(self.root, "held-2080")
        manifest["artifacts"] = manifest["artifacts"][1:]
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "missing required"):
            EVIDENCE.validate_manifest(manifest)

    def test_capture_outside_interval_and_path_traversal_are_rejected(self):
        manifest = build_fixture(self.root, "held-2080")
        manifest["artifacts"][0]["capture_utc"] = "2026-12-02T12:03:00+00:00"
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "outside"):
            EVIDENCE.validate_manifest(manifest)
        manifest = build_fixture(self.root, "held-2080")
        manifest["artifacts"][0]["path"] = "../escape.bin"
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "unsafe"):
            EVIDENCE.validate_manifest(manifest)
        manifest = build_fixture(self.root, "held-2080")
        manifest["artifacts"][0]["path"] = "nested\\escape.bin"
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "separator"):
            EVIDENCE.validate_manifest(manifest)

    def test_timestamps_must_use_one_canonical_utc_spelling(self):
        manifest = build_fixture(self.root, "held-2080")
        manifest["created_utc"] = "2026-12-02 12:02:00+00:00"
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "canonical"):
            EVIDENCE.validate_manifest(manifest)

    def test_actor_and_team_separation_is_mandatory(self):
        manifest = build_fixture(self.root, "held-2080")
        manifest["actors"]["reviewer"]["team"] = "operator-team"
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "teams must differ"):
            EVIDENCE.validate_manifest(manifest)

    def test_review_artifact_must_come_from_declared_reviewer(self):
        manifest = build_fixture(self.root, "held-2080")
        review = next(
            item for item in manifest["artifacts"]
            if item["role"] == "independent-review"
        )
        review["producer_id"] = "operator-1"
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "produced by"):
            EVIDENCE.validate_manifest(manifest)

    def test_artifact_producer_must_be_a_canonical_actor_identifier(self):
        manifest = build_fixture(self.root, "held-2080")
        manifest["artifacts"][0]["producer_id"] = ["operator-1"]
        with self.assertRaisesRegex(
            EVIDENCE.PhysicalEvidenceError, "string|identifier"
        ):
            EVIDENCE.validate_manifest(manifest)

    def test_execution_authority_and_validator_hardware_access_are_rejected(self):
        for field in ("execution_authorized", "hardware_access_performed_by_validator"):
            manifest = build_fixture(self.root, "held-2080")
            manifest["execution"][field] = True
            with self.subTest(field=field), self.assertRaises(EVIDENCE.PhysicalEvidenceError):
                EVIDENCE.validate_manifest(manifest)

    def test_unmanifested_file_fails_closure(self):
        manifest = build_fixture(self.root, "held-2080")
        (self.root / "surprise.bin").write_bytes(b"not manifested")
        report = EVIDENCE.assess_manifest(
            manifest, raw_bytes=EVIDENCE.canonical_json(manifest),
            evidence_root=self.root,
        )
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertEqual(report["artifact_bytes"]["unmanifested"], ["surprise.bin"])

    def test_mutated_bytes_fail_closure(self):
        manifest = build_fixture(self.root, "held-2080")
        (self.root / manifest["artifacts"][0]["path"]).write_bytes(b"changed")
        report = EVIDENCE.assess_manifest(
            manifest, raw_bytes=EVIDENCE.canonical_json(manifest),
            evidence_root=self.root,
        )
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(
            any("size differs" in error for error in report["artifact_bytes"]["errors"])
        )

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO unavailable")
    def test_fifo_swap_is_rejected_without_blocking(self):
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        root_fd = os.open(self.root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            with self.assertRaisesRegex(OSError, "not a regular file"):
                EVIDENCE._hash_relative_file(root_fd, "fifo", 1)
        finally:
            os.close(root_fd)

    @unittest.skipUnless(hasattr(os, "symlink"), "symlinks unavailable")
    def test_symlink_is_rejected(self):
        manifest = build_fixture(self.root, "held-2080")
        artifact = manifest["artifacts"][0]
        path = self.root / artifact["path"]
        target = self.root / "outside.bin"
        target.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(target)
        report = EVIDENCE.assess_manifest(
            manifest, raw_bytes=EVIDENCE.canonical_json(manifest),
            evidence_root=self.root,
        )
        self.assertEqual(report["overall_status"], "FAIL")
        self.assertTrue(any("symlink" in error for error in report["artifact_bytes"]["errors"]))

    def test_independent_reproduction_must_not_share_team_or_keys(self):
        manifest = build_fixture(self.root, "independent-reproduction")
        manifest["claims"]["private_signing_keys_shared"] = True
        report = EVIDENCE.assess_manifest(
            manifest, raw_bytes=EVIDENCE.canonical_json(manifest),
            evidence_root=self.root,
        )
        self.assertEqual(report["overall_status"], "INCOMPLETE")
        self.assertFalse(report["eligible_for_independent_physical_review"])

    def test_all_zero_digest_is_rejected(self):
        manifest = build_fixture(self.root, "held-2080")
        manifest["environment"]["tool_sha256"] = "0" * 64
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "all-zero"):
            EVIDENCE.validate_manifest(manifest)

    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaisesRegex(EVIDENCE.PhysicalEvidenceError, "duplicate"):
            EVIDENCE.strict_json_loads('{"schema":"one","schema":"two"}')

    def test_module_has_no_live_transport_imports(self):
        source = (ROOT / "xray_physical_evidence.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        forbidden = {"ctypes", "fcntl", "mmap", "socket", "subprocess"}
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".", 1)[0])
        self.assertFalse(imported & forbidden)

    def test_cli_schema_template_and_verify(self):
        cli = ROOT / "tools" / "170hx_physical_evidence.py"
        schema = subprocess.run(
            [sys.executable, str(cli), "schema"], check=True,
            capture_output=True, text=True,
        )
        catalog = json.loads(schema.stdout)
        self.assertEqual(catalog["schema"], EVIDENCE.CATALOG_SCHEMA)
        self.assertEqual(catalog["manifest_schema"], EVIDENCE.MANIFEST_SCHEMA)
        self.assertEqual(catalog["hardware_access"], "absent")
        template = subprocess.run(
            [sys.executable, str(cli), "template", "--campaign-type", "held-2080"],
            check=True, capture_output=True, text=True,
        )
        self.assertFalse(json.loads(template.stdout)["execution_authorized"])
        volatile_template = subprocess.run(
            [sys.executable, str(cli), "template", "--campaign-type", "swiff-volatile-ab"],
            check=True, capture_output=True, text=True,
        )
        self.assertIn(
            "post-transition-readback",
            json.loads(volatile_template.stdout)["required_artifact_roles"],
        )
        self.assertEqual(
            json.loads(volatile_template.stdout)["conditional_artifact_roles"]["flr"],
            ["swiff-transition-log"],
        )
        manifest = build_fixture(self.root, "held-2080")
        manifest_path = self.root.parent / "manifest.json"
        manifest_path.write_bytes(EVIDENCE.canonical_json(manifest))
        try:
            verified = subprocess.run(
                [sys.executable, str(cli), "verify", str(manifest_path),
                 "--evidence-root", str(self.root)],
                check=True, capture_output=True, text=True,
            )
        finally:
            manifest_path.unlink(missing_ok=True)
        report = json.loads(verified.stdout)
        self.assertEqual(report["overall_status"], "REVIEW_READY")
        self.assertFalse(report["physically_validated"])

    def test_cli_refuses_symlink_input_and_output_overwrite(self):
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks unavailable")
        cli = ROOT / "tools" / "170hx_physical_evidence.py"
        manifest = build_fixture(self.root, "held-2080")
        real = self.root.parent / "manifest-real.json"
        link = self.root.parent / "manifest-link.json"
        output = self.root.parent / "inspection.json"
        real.write_bytes(EVIDENCE.canonical_json(manifest))
        link.symlink_to(real)
        output.write_text("preserve\n", encoding="ascii")
        try:
            linked = subprocess.run(
                [sys.executable, str(cli), "inspect", str(link)],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(linked.returncode, 2)
            self.assertIn("error:", linked.stderr)
            overwrite = subprocess.run(
                [sys.executable, str(cli), "inspect", str(real),
                 "--output", str(output)],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(overwrite.returncode, 2)
            self.assertEqual(output.read_text(encoding="ascii"), "preserve\n")
        finally:
            link.unlink(missing_ok=True)
            real.unlink(missing_ok=True)
            output.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
