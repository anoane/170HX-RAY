# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert checks for historical release bundle verification policy."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = (
    ROOT.parent / "170HX-XRAY-FULL-OUTPUT-2026-11-28" /
    "release-bundle-final"
)
spec = importlib.util.spec_from_file_location(
    "xray_release_bundle_compat", ROOT / "tools" / "170hx_full_release_bundle.py"
)
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load release bundle tool")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


class ReleaseBundleCompatibilityTests(unittest.TestCase):
    def test_current_v2_policy_is_unchanged(self):
        index = {
            "tool": {"version": bundle.VERSION, "sha256":
                     bundle.sha256_file(ROOT / "tools" /
                                        "170hx_full_release_bundle.py")},
            "implementation_dependencies": {
                "schema": bundle.IMPLEMENTATION_DEPENDENCY_SCHEMA,
            },
        }
        profiles, roles, hashes = bundle._select_verify_policy(index)
        self.assertEqual(profiles, bundle.CANDIDATE_PROFILES)
        self.assertIn("rate-reconfig-reviewer", roles)
        self.assertIsNone(hashes)
        index["tool"]["version"] = []
        with self.assertRaises(bundle.BundleError):
            bundle._select_verify_policy(index)

    def test_pinned_v1_role_and_profile_inventory(self):
        index = {
            "tool": {"version": "0.6.0", "sha256":
                     bundle.LEGACY_PACKAGER_HASHES["0.6.0"]},
            "implementation_dependencies": {
                "schema": bundle.LEGACY_IMPLEMENTATION_DEPENDENCY_SCHEMA,
            },
        }
        profiles, roles, hashes = bundle._select_verify_policy(index)
        self.assertEqual(len(profiles), 24)
        self.assertEqual(set(roles), set(hashes))
        self.assertNotIn("rate-reconfig-reviewer", roles)

        index["tool"]["sha256"] = "0" * 64
        with self.assertRaises(bundle.BundleError):
            bundle._select_verify_policy(index)
        index["tool"]["sha256"] = bundle.LEGACY_PACKAGER_HASHES["0.6.0"]
        index["implementation_dependencies"]["schema"] = (
            bundle.IMPLEMENTATION_DEPENDENCY_SCHEMA
        )
        with self.assertRaises(bundle.BundleError):
            bundle._select_verify_policy(index)
        index["implementation_dependencies"]["schema"] = (
            bundle.LEGACY_IMPLEMENTATION_DEPENDENCY_SCHEMA
        )
        index["tool"]["version"] = "0.5.0"
        with self.assertRaises(bundle.BundleError):
            bundle._select_verify_policy(index)

    @unittest.skipUnless(HISTORICAL.is_dir(), "retained historical bundle unavailable")
    def test_retained_v1_release_remains_verifiable(self):
        report = bundle.verify(HISTORICAL)
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["manifest_entries"], 824)
        self.assertIs(report["hardware_access_performed"], False)


if __name__ == "__main__":
    unittest.main()
