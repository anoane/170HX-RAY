# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline planner integration tests for evidence-only rate/RECONFIG review."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
REVIEWER = ROOT / "xray_rate_reconfig_review.py"
NATIVE_CAPTURE = (
    WORKSPACE
    / "research-evidence"
    / "170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23"
    / "bundle"
    / "observations"
    / "observation-003"
    / "capture.json"
)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PLANNER = load_module(
    "xray_rate_integration_candidate", ROOT / "tools" / "170hx_candidate_plan.py"
)
BUNDLE = load_module(
    "xray_rate_integration_bundle", ROOT / "tools" / "170hx_full_release_bundle.py"
)
RATE_NAMES = (
    "FFMA",
    "FMLA16",
    "FMLA32",
    "IMLA0",
    "IMLA1",
    "IMLA2",
    "IMLA3",
    "IMLA4",
)


def observed(raw, status="ok"):
    return {"status": status, "raw": raw}


def live_fixture():
    regs = {
        "OPT_GPC_DISABLE": observed("0x00"),
        "GPC_DEFECTIVE": observed("0x00"),
        "STATUS_OPT_GPC": observed("0x00"),
        "OPT_SM_SPEED_SELECT_DP": observed("0x1"),
    }
    for name in RATE_NAMES:
        regs[f"OPT_SM_SPEED_SELECT_{name}"] = observed("0x5")
    for gpc in range(8):
        reconfig = 1 if gpc in (3, 4) else 0
        for prefix, value in (
            ("OPT_TPC_GPC%d_RECONFIG", reconfig),
            ("STATUS_OPT_TPC_GPC%d", reconfig),
            ("OPT_TPC_GPC%d_DISABLE", 0),
            ("TPC_GPC%d_DEFECTIVE", 0),
            ("RECONFIG_OVERRIDE_TPC_GPC%d", 0),
            ("CTRL_OPT_TPC_GPC%d", 0),
        ):
            regs[prefix % gpc] = observed(f"0x{value:x}")
    return {"registers": regs}


def block_fixture():
    blocks = {(1, block): 0 for block in range(24, 29)}
    blocks.update({(1, 26): 0x0101, (2, 78): 0xDB6D, (2, 79): 0x6DB6})
    return blocks


class CandidateRateReconfigIntegrationTests(unittest.TestCase):
    def test_complete_live_values_are_extracted_without_any_write(self):
        report = PLANNER.rate_reconfig_review(block_fixture(), live_fixture())
        self.assertEqual(report["unavailable_or_out_of_range_live_readings"], [])
        self.assertTrue(report["rate_select"]["uniform_live_agreement"])
        self.assertEqual(report["rate_select"]["o79_unassigned_upper_byte"], 0x6D)
        self.assertEqual(report["reconfig"]["gpcs"][3]["status_witness"], 1)
        self.assertEqual(report["reconfig"]["gpcs"][4]["status_witness"], 1)
        self.assertEqual(report["physical_writes"], [])
        self.assertFalse(report["execution_eligible"])

    def test_missing_and_malformed_optional_reads_stay_unknown(self):
        live = live_fixture()
        del live["registers"]["OPT_SM_SPEED_SELECT_IMLA4"]
        live["registers"]["OPT_SM_SPEED_SELECT_FFMA"] = observed("bad-word")
        live["registers"]["OPT_TPC_GPC3_RECONFIG"] = observed("0x100")
        live["registers"]["CTRL_OPT_TPC_GPC4"] = observed(None)
        report = PLANNER.rate_reconfig_review(block_fixture(), live)
        issues = report["unavailable_or_out_of_range_live_readings"]
        self.assertTrue(any("IMLA4 is unavailable" in item for item in issues))
        self.assertTrue(any("FFMA has a malformed" in item for item in issues))
        self.assertTrue(any("GPC3_RECONFIG=0x100 exceeds" in item for item in issues))
        self.assertTrue(
            any("CTRL_OPT_TPC_GPC4 has a malformed" in item for item in issues)
        )
        self.assertIsNone(report["rate_select"]["uniform_live_agreement"])
        self.assertIsNone(report["reconfig"]["gpcs"][3]["live_reconfig"])
        self.assertIsNone(report["reconfig"]["gpcs"][4]["latch"])

    def test_gpc_defect_or_missing_parent_masks_never_yield_witness(self):
        live = live_fixture()
        live["registers"]["GPC_DEFECTIVE"] = observed("0x08")
        defective = PLANNER.rate_reconfig_review(block_fixture(), live)
        self.assertIsNone(defective["reconfig"]["gpcs"][3]["status_witness"])
        del live["registers"]["GPC_DEFECTIVE"]
        unknown = PLANNER.rate_reconfig_review(block_fixture(), live)
        self.assertIsNone(unknown["reconfig"]["gpcs"][3]["status_witness"])

    def test_hash_binding_is_shared_by_candidate_and_release_inventory(self):
        digest = PLANNER.sha256_file(REVIEWER)
        report = PLANNER.rate_reconfig_review(block_fixture(), live_fixture())
        self.assertEqual(report["source"]["sha256"], digest)
        self.assertEqual(report["source"]["path"], REVIEWER.name)
        self.assertEqual(
            BUNDLE.IMPLEMENTATION_DEPENDENCY_PATHS["rate-reconfig-reviewer"],
            "implementation/xray_rate_reconfig_review.py",
        )
        self.assertEqual(
            BUNDLE._implementation_source_paths(ROOT, ROOT / "170HX-XRAY.py")[
                "rate-reconfig-reviewer"
            ],
            REVIEWER,
        )

    @unittest.skipUnless(
        NATIVE_CAPTURE.is_file(), "external hardware capture unavailable"
    )
    def test_generated_candidate_binds_reviewer_hash_and_keeps_review_inert(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "candidate.json"
            result = PLANNER.main(
                [
                    "--root",
                    str(WORKSPACE),
                    "--physical-capture",
                    str(NATIVE_CAPTURE),
                    "--physical-card",
                    "0000:01:00.0",
                    "--same-capture-context",
                    "--profile",
                    "review-ss0-iff",
                    "--output",
                    str(output),
                ]
            )
            self.assertEqual(result, 0)
            candidate = json.loads(output.read_text(encoding="utf-8"))
            digest = PLANNER.sha256_file(REVIEWER)
            self.assertEqual(
                candidate["sources"]["rate_reconfig_reviewer"]["sha256"], digest
            )
            card = candidate["cards"][0]
            review = card["rate_reconfig_review"]
            self.assertEqual(review["source"]["sha256"], digest)
            self.assertEqual(review["physical_writes"], [])
            self.assertFalse(review["execution_eligible"])
            native = card["native_column_target_review"]
            self.assertFalse(native["authority"])
            self.assertFalse(native["evidence_stages"]["plannable"])
            self.assertEqual(native["details"]["main_sha256"],
                             card["baseline"]["complete_main_u32le_sha256"])
            self.assertEqual(native["details"]["rir_sha256"],
                             card["baseline"]["complete_rir_u32le_sha256"])
            self.assertEqual(
                candidate["sources"]["native_column_reviewer"]["sha256"],
                PLANNER.sha256_file(ROOT / "xray_storage_planes.py"),
            )
            cfg1 = card["hbm_cfg1_runtime_review"]
            self.assertFalse(cfg1["physical_package_density_proven"])
            self.assertFalse(cfg1["addressability_proven"])
            self.assertEqual(
                candidate["sources"]["hbm_cfg1_runtime_reviewer"]["sha256"],
                PLANNER.sha256_file(ROOT / "xray_hbm_cfg1.py"),
            )


if __name__ == "__main__":
    unittest.main()
