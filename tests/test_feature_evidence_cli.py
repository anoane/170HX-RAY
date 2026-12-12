# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""CLI/bundle tests for the shared feature evidence engine."""

import importlib.util
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SPEC = importlib.util.spec_from_file_location(
    "xray_feature_evidence_cli", ROOT / "tools" / "170hx_feature_evidence.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load feature evidence CLI module")
CLI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CLI)


def evidence(stage, claims, coordinate="known"):
    return {
        "feature": "pcie",
        "stage": stage,
        "source": "test://pcie/" + stage,
        "reason": "offline fixture",
        "confidence": 90,
        "observed_at": "2026-12-02T10:00:00+00:00",
        "coordinate_status": coordinate,
        "claims": claims,
        "disposition": "supports",
        "artifact_sha256": "a" * 64,
        "scope": "specimen",
        "supersedes": [],
    }


class FeatureEvidenceCliTests(unittest.TestCase):
    def test_bundle_uses_shared_state_machine_and_denies_authority(self):
        bundle = {
            "schema": CLI.BUNDLE_SCHEMA,
            "records": [
                evidence("observed", {}, "unknown"),
                evidence("representable", {}),
                evidence("plannable", {
                    "complete_pre_state": True,
                    "complete_post_state": True,
                    "defect_floor_preserved": True,
                    "route_scoped": True,
                }),
            ],
            "routes": [{
                "route_id": "pcie-stage",
                "description": "PCIe planning evidence",
                "requirements": [{
                    "feature": "pcie",
                    "minimum_stage": "plannable",
                    "optional": False,
                }],
            }],
        }
        result = CLI.evaluate_bundle(bundle)
        self.assertEqual(result["features"]["pcie"]["maximum_stage"], "plannable")
        self.assertTrue(result["routes"][0]["passed"])
        self.assertFalse(result["authority"]["execution_authority"])

    def test_unknown_keys_and_floats_fail_closed(self):
        with self.assertRaises(CLI.stages.EvidenceStageError):
            CLI.evaluate_bundle({"schema": CLI.BUNDLE_SCHEMA, "records": [], "routes": [], "extra": 1})
        with self.assertRaises(CLI.stages.EvidenceStageError):
            CLI._reject("1.2")


if __name__ == "__main__":
    unittest.main()
