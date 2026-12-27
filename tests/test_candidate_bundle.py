#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline integrity tests for standalone planner evidence."""

import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
TOOL_PATH = ROOT / "tools" / "170hx_candidate_plan.py"
NATIVE_CAPTURE = (
    WORKSPACE / "research-evidence" /
    "170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23" / "bundle" /
    "observations" / "observation-003" / "capture.json"
)
LEGACY_LIVE = (
    WORKSPACE / "research-evidence" /
    "170hx-ray-ai-ws-live-3.4.0-2026-11-23" /
    "level2-all-safe-exact.json"
)
EXTERNAL_EVIDENCE_AVAILABLE = NATIVE_CAPTURE.is_file() and LEGACY_LIVE.is_file()


def load_module():
    spec = importlib.util.spec_from_file_location(
        "xray_candidate_bundle_test", TOOL_PATH
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {TOOL_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = load_module()


class CandidateBundleTests(unittest.TestCase):
    def test_recovery_margin_uses_only_contiguous_stable_append_tail(self):
        baseline = {(1, 5): 0}
        final = {(1, 5): 1}
        operations = [{"chain": 1, "block": 5}]
        for boundary in (488, 504):
            with self.subTest(boundary=boundary):
                result = TOOL.build_recovery(
                    baseline, final, operations, first_free=470,
                    boundary=boundary,
                )
                self.assertEqual(result["records"][0]["row"], 470)
                self.assertEqual(result["remaining_unquarantined_rows"], 16)
                self.assertTrue(result["margin_satisfied"])

        scarce = TOOL.build_recovery(
            baseline, final, operations, first_free=472, boundary=504,
        )
        self.assertEqual(scarce["remaining_unquarantined_rows"], 14)
        self.assertFalse(scarce["margin_satisfied"])

        with self.assertRaisesRegex(
            TOOL.PlanFailure, "execution-stable append tail"
        ):
            TOOL.build_recovery(
                baseline, final, operations, first_free=487, boundary=504,
            )

    @unittest.skipUnless(
        EXTERNAL_EVIDENCE_AVAILABLE,
        "retained hardware evidence is intentionally outside the source release",
    )
    def test_declared_formats_are_enforced_before_legacy_normalization(self):
        xray = TOOL.load_python_module(
            ROOT / "170HX-XRAY.py", "xray_candidate_format_test_decoder"
        )
        with self.assertRaisesRegex(TOOL.PlanFailure, "does not match"):
            TOOL.validate_physical_capture(
                xray, NATIVE_CAPTURE, "0000:01:00.0",
                declared_input_format="xray-native-level3-json",
            )
        with self.assertRaisesRegex(TOOL.PlanFailure, "does not match"):
            TOOL.validate_live_capture(
                LEGACY_LIVE, xray, declared_input_format="xray-level2-json"
            )
        physical = TOOL.validate_physical_capture(
            xray, NATIVE_CAPTURE, "0000:01:00.0",
            declared_input_format="auto",
        )
        self.assertEqual(
            physical["input_format"],
            {
                "declared": "auto",
                "detected": "legacy-ray-native-level3-json",
                "legacy_normalization_applied": True,
            },
        )

    @unittest.skipUnless(
        EXTERNAL_EVIDENCE_AVAILABLE,
        "retained hardware evidence is intentionally outside the source release",
    )
    def test_cli_output_format_export_all_and_collision(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            primary = root / "candidate.txt"
            exports = root / "all"
            self.assertEqual(TOOL.main([
                "--root", str(WORKSPACE),
                "--physical-capture", str(NATIVE_CAPTURE),
                "--physical-card", "0000:01:00.0",
                "--same-capture-context",
                "--profile", "review-ss0-iff",
                "--output", str(primary),
                "--output-format", "text",
                "--export-all-dir", str(exports),
            ]), 0)
            report = TOOL.deserialize_plan_export(primary.read_bytes(), "text")
            self.assertEqual(
                report["cards"][0]["physical_capture"]["input_format"]["detected"],
                "legacy-ray-native-level3-json",
            )
            self.assertEqual(len(list(exports.iterdir())), 4)
            collision = root / "collision"
            with self.assertRaisesRegex(TOOL.PlanFailure, "collide"):
                TOOL.main([
                    "--root", str(WORKSPACE),
                    "--physical-dir", "unused",
                    "--same-capture-context",
                    "--output", str(collision / "candidate-plan.json"),
                    "--export-all-dir", str(collision),
                ])

    @unittest.skipUnless(
        EXTERNAL_EVIDENCE_AVAILABLE,
        "retained hardware evidence is intentionally outside the source release",
    )
    def test_cli_rejects_explicit_current_label_for_legacy_physical_input(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(TOOL.PlanFailure, "does not match"):
                TOOL.main([
                    "--root", str(WORKSPACE),
                    "--physical-capture", str(NATIVE_CAPTURE),
                    "--physical-card", "0000:01:00.0",
                    "--physical-input-format", "xray-native-level3-json",
                    "--same-capture-context",
                    "--profile", "review-ss0-iff",
                    "--output", str(Path(directory) / "unused.json"),
                ])

    def test_plan_export_formats_are_lossless_and_not_otp_images(self):
        document = {
            "schema": TOOL.SCHEMA,
            "execution_authorized": False,
            "executable": False,
            "nested": {"z": 2, "a": [1, "two"]},
        }
        self.assertEqual(
            TOOL.PLAN_OUTPUT_FORMATS,
            ("json", "jsonl", "text", "canonical-json-bin"),
        )
        for output_format in TOOL.PLAN_OUTPUT_FORMATS:
            with self.subTest(output_format=output_format):
                payload = TOOL.serialize_plan_export(document, output_format)
                self.assertEqual(
                    TOOL.deserialize_plan_export(payload, output_format), document
                )
        binary = TOOL.serialize_plan_export(document, "canonical-json-bin")
        self.assertTrue(binary.startswith(b"{"))
        self.assertNotIn(b"OTP", binary)

    def test_export_all_is_create_only_and_complete(self):
        document = {
            "schema": TOOL.SCHEMA,
            "execution_authorized": False,
            "executable": False,
        }
        with tempfile.TemporaryDirectory() as directory:
            export_dir = Path(directory) / "exports"
            paths = TOOL.write_all_plan_exports(export_dir, document)
            self.assertEqual(set(paths), set(TOOL.PLAN_OUTPUT_FORMATS))
            self.assertEqual(export_dir.stat().st_mode & 0o777, 0o700)
            for output_format, path in paths.items():
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(
                    TOOL.deserialize_plan_export(path.read_bytes(), output_format),
                    document,
                )
            with self.assertRaises(TOOL.PlanFailure):
                TOOL.write_all_plan_exports(export_dir, document)

    def test_export_all_rejects_symlink_directory(self):
        document = {"schema": TOOL.SCHEMA}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            actual = root / "actual"
            actual.mkdir()
            alias = root / "alias"
            alias.symlink_to(actual, target_is_directory=True)
            with self.assertRaisesRegex(TOOL.PlanFailure, "real directory"):
                TOOL.write_all_plan_exports(alias, document)

    def test_plan_export_parsers_reject_ambiguous_containers(self):
        duplicate = (
            '{"schema":"%s","duplicate":1,"duplicate":2}' % TOOL.SCHEMA
        ).encode("ascii")
        for output_format in ("json", "canonical-json-bin"):
            with self.subTest(output_format=output_format):
                with self.assertRaisesRegex(TOOL.PlanFailure, "duplicate"):
                    TOOL.deserialize_plan_export(duplicate, output_format)
        one = TOOL.serialize_plan_export({"schema": TOOL.SCHEMA}, "jsonl")
        with self.assertRaisesRegex(TOOL.PlanFailure, "exactly one record"):
            TOOL.deserialize_plan_export(one + one, "jsonl")
        with self.assertRaisesRegex(TOOL.PlanFailure, "markers"):
            TOOL.deserialize_plan_export(b"not a marked plan", "text")
        duplicate_text = (
            "heading\n%s\n%s\n%s\n" % (
                TOOL.PLAN_TEXT_BEGIN, duplicate.decode("ascii"),
                TOOL.PLAN_TEXT_END,
            )
        ).encode("utf-8")
        with self.assertRaisesRegex(TOOL.PlanFailure, "duplicate"):
            TOOL.deserialize_plan_export(duplicate_text, "text")

    def test_cli_rejects_live_format_with_same_capture_context(self):
        with self.assertRaisesRegex(TOOL.PlanFailure, "inapplicable"):
            TOOL.main([
                "--physical-dir", "unused",
                "--same-capture-context",
                "--live-input-format", "xray-level2-json",
                "--output", "unused.json",
            ])

    def test_input_formats_and_review_only_profiles_are_explicit(self):
        self.assertEqual(
            TOOL.PHYSICAL_INPUT_FORMATS,
            ("auto", "xray-native-level3-json"),
        )
        self.assertEqual(
            TOOL.LIVE_INPUT_FORMATS, ("auto", "xray-level2-json")
        )
        review_ids = {
            "review-ss0-iff", "review-ss1-iff",
            "review-dp-conventional", "review-ecc-conventional",
            "review-nvenc-unsupported",
            "review-nvlink-per-link-unsupported",
            "review-reconfig-last-sm-ff", "review-speed-select-ff",
            "review-row-remapper-conventional",
            "review-vgx-conventional", "review-opengl-conventional",
            "review-ttu-conventional",
        }
        profiles = {item["id"]: item for item in TOOL.PROFILE_SPECS}
        self.assertTrue(review_ids.issubset(profiles))
        for profile_id in review_ids:
            profile = profiles[profile_id]
            self.assertEqual(profile["stages"], [])
            self.assertEqual(
                profile["review_only"]["operation_count_required"], 0
            )
            self.assertFalse(profile["review_only"]["compiler_eligible"])
            self.assertFalse(profile["review_only"]["runtime_eligible"])

        perlink = profiles["review-nvlink-per-link-unsupported"]["review_only"][
            "subjects"
        ][0]
        self.assertEqual(perlink["physical_coordinate_certainty_percent"], 0)
        self.assertEqual(perlink["source_candidate_coordinate"], {
            "chain": 1, "start_bit": 380, "width": 12,
        })
        self.assertEqual(perlink["source_candidate_certainty_percent"], 35)
        operations, *_ = TOOL.build_operations(
            profiles["review-nvlink-per-link-unsupported"], {},
            {"registers": {}}, first_row=300, boundary=488,
        )
        self.assertEqual(operations, [])

        nvenc = profiles["review-nvenc-unsupported"]["review_only"][
            "subjects"
        ][0]
        self.assertEqual(nvenc["option_control_defect_status_width_bits"], 2)
        self.assertEqual(nvenc["instance_count_register_width_bits"], 5)
        self.assertTrue(nvenc["ptop_instance_count_is_inventory_only"])
        self.assertEqual(
            nvenc["direct_registers"],
            [
                "OPT_NVENC_DISABLE", "OPT_NVENC_DISABLE_CP",
                "OPT_NVENC_DEFECTIVE", "CTRL_OPT_NVENC",
                "STATUS_OPT_NVENC", "PTOP_SCAL_NUM_NVENCS",
            ],
        )

        reconfig = profiles["review-reconfig-last-sm-ff"]["review_only"][
            "subjects"
        ][0]
        self.assertEqual(
            (reconfig["reported_chain"], reconfig["reported_block"],
             reconfig["reported_word"]),
            (1, 26, "0x00000681"),
        )
        self.assertEqual(reconfig["portable_target_certainty_percent"], 0)
        self.assertEqual(
            [
                (item["gpc"], item["chain"], item["block"], item["shift"])
                for item in reconfig["newer_map_bytes"]
            ],
            [
                (0, 1, 24, 8), (1, 1, 25, 0), (2, 1, 25, 8),
                (3, 1, 26, 0), (4, 1, 26, 8), (5, 1, 27, 0),
                (6, 1, 27, 8), (7, 1, 28, 0),
            ],
        )
        self.assertEqual(
            {
                item["gpc"] for item in reconfig["newer_map_bytes"]
                if item["evidence"] == "stride extrapolation"
            },
            {0, 1, 2, 6},
        )

        speed = profiles["review-speed-select-ff"]["review_only"][
            "subjects"
        ][0]
        self.assertEqual(
            speed["reported_records"],
            [
                {"chain": 2, "block": 78, "word": "0x00001382"},
                {"chain": 2, "block": 79, "word": "0x2e0013c2"},
            ],
        )
        self.assertEqual(speed["portable_target_certainty_percent"], 0)

    def test_media_pair_is_logically_inseparable_but_physically_sequential(self):
        profiles = {item["id"]: item for item in TOOL.PROFILE_SPECS}
        profile = profiles["specimen-media-mig-to-defect-experimental"]
        stage = next(
            item for item in profile["stages"]
            if item["name"] == "nvjpg-ofa-inseparable-pair"
        )
        purpose = stage["purpose"]
        self.assertIn("inseparable logical intent", purpose)
        self.assertIn("sequential append operations", purpose)
        self.assertIn("unavoidable asymmetric prefix", purpose)
        self.assertNotIn("atomic planning unit", purpose)

    def test_changed_block_without_prior_replay_is_rejected(self):
        profile = {
            "id": "missing-prior-replay",
            "model_type": "specimen-derived",
            "intent": "regression test",
            "stages": [TOOL.stage("identity", TOOL.IDENTITY_FIELDS)],
        }
        with self.assertRaisesRegex(
            TOOL.PlanFailure, "without a prior effective FF record"
        ):
            TOOL.build_operations(
                profile, {}, {"registers": {}}, first_row=300, boundary=488
            )
        with self.assertRaisesRegex(
            TOOL.PlanFailure,
            "chain 2 block 38 without a prior effective FF record",
        ):
            TOOL.build_operations(
                profile, {(2, 37): 0x4184}, {"registers": {}},
                first_row=300, boundary=488,
            )

    def test_dual_routes_label_two_ended_gen4_ladder_as_runtime_only(self):
        projection = {
            "memory": {
                "defect_preserving_target_hbm_gib": 80,
                "current_effective_hbm_gib": 64,
                "density": {"gib_per_subpartition": 5},
            },
            "compute": {
                "defect_preserving_target_sm": 124,
                "post_target_reconfig_active_no_override_sm": 120,
                "current_effective_sm": 104,
            },
        }
        routes = TOOL.dual_path_plan_models(projection, [])
        for route in routes:
            step = next(
                item for item in route["steps"]
                if item["name"] == "isolated-permanent-pcie-gates"
            )
            ladder = step["experimental_runtime_ladder"]
            self.assertIn("runtime bring-up evidence only", ladder["authority"])
            self.assertIn("no fuse coordinate", ladder["authority"])
            self.assertIn("reverse encoded", ladder["encoding"])
            self.assertEqual(len(ladder["sequence"]), 5)

    def test_a100_route_binds_reviewed_rom_only_for_80gb_projection(self):
        projection: dict[str, dict[str, Any]] = {
            "memory": {
                "defect_preserving_target_hbm_gib": 80,
                "current_effective_hbm_gib": 64,
                "density": {"gib_per_subpartition": 5},
            },
            "compute": {
                "defect_preserving_target_sm": 124,
                "post_target_reconfig_active_no_override_sm": 120,
                "current_effective_sm": 104,
            },
        }
        path = next(
            value for value in TOOL.dual_path_plan_models(projection, [])
            if value["id"] == "path-a-a100-identity-vbios-software-sm"
        )
        flash = next(
            value for value in path["steps"]
            if value["name"] == "flash-matching-signed-a100-vbios"
        )
        gate = flash["capacity_compatibility_gate"]
        identity = gate["reviewed_80gb_reference"]
        self.assertEqual(
            identity["canonical_filename"],
            "A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom",
        )
        self.assertEqual(
            identity["sha256"],
            "4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c",
        )
        self.assertEqual(identity["size_bytes"], 1048576)
        self.assertTrue(gate["reviewed_reference_selected"])
        self.assertEqual(gate["known_public_reference_class"], "A100 PCIe 80-GB")
        self.assertFalse(gate["match_proven_here"])
        for capacity in (64, 96):
            other = copy.deepcopy(projection)
            other["memory"]["defect_preserving_target_hbm_gib"] = capacity
            other_path = next(
                value for value in TOOL.dual_path_plan_models(other, [])
                if value["id"] == "path-a-a100-identity-vbios-software-sm"
            )
            other_gate = next(
                value for value in other_path["steps"]
                if value["name"] == "flash-matching-signed-a100-vbios"
            )["capacity_compatibility_gate"]
            self.assertFalse(other_gate["reviewed_reference_selected"])
            self.assertIn("stopped-capacity-mismatch", other_gate["route_status"])

    def test_bundled_public_sources_and_audit_are_hash_bound(self):
        bundled = [ROOT / relative for relative in
                   TOOL.BUNDLED_PUBLIC_SOURCE_PATHS.values()]
        bundled.append(ROOT / "evidence/public/public-plan-audit.json")
        if not all(path.is_file() for path in bundled):
            self.skipTest(
                "third-party public-source fixtures are not redistributed"
            )
        public_hashes = {}
        for name, relative in TOOL.BUNDLED_PUBLIC_SOURCE_PATHS.items():
            path = ROOT / relative
            self.assertTrue(path.is_file())
            digest = TOOL.sha256_file(path)
            self.assertEqual(
                digest, TOOL.PUBLIC_SOURCE_METADATA[name]["expected_sha256"]
            )
            public_hashes[name] = {"sha256": digest}
        with tempfile.TemporaryDirectory() as directory:
            result = TOOL.validate_public_faithful_audit(
                Path(directory), public_hashes
            )
        self.assertEqual(result["path"], "evidence/public/public-plan-audit.json")
        self.assertTrue(result["all_models_pass"])
        self.assertTrue(result["lineage_hashes_match"])

    def test_hash_only_public_lineage_is_complete_and_non_authorizing(self):
        path, document = TOOL.load_bundled_public_lineage(ROOT)
        self.assertEqual(
            path, ROOT / "evidence/public/public-source-lineage.json"
        )
        self.assertFalse(document["raw_sources_redistributed"])
        self.assertFalse(document["execution_authorized"])
        self.assertEqual(
            set(document["sources"]), set(TOOL.PUBLIC_SOURCE_METADATA)
        )
        public_hashes = {
            name: {"sha256": source["source_sha256"]}
            for name, source in document["sources"].items()
        }
        with tempfile.TemporaryDirectory() as directory:
            result = TOOL.validate_public_faithful_audit(
                Path(directory), public_hashes
            )
        self.assertTrue(result["all_models_pass"])
        self.assertTrue(result["lineage_hashes_match"])


if __name__ == "__main__":
    unittest.main()
