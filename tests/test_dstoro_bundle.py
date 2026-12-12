#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Danylo backup-directory compatibility and B0 regression tests."""

import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_dstoro_test_frontend", ROOT / "170HX-XRAY.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load 170HX-XRAY.py")
XRAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(XRAY)
BUNDLE = XRAY.DSTORO_BUNDLE


def words_hash(words):
    return hashlib.sha256(
        b"".join(struct.pack("<I", value) for value in words)
    ).hexdigest()


def make_bundle(root):
    root.mkdir()
    main = list(range(512))
    rir = list(range(8))
    backup = {
        "schema": 1,
        "policy": "ga100-20c2-xpatrik-pcie-v2",
        "map_hash": "1" * 64,
        "utc": "2026-12-02T12:00:00+00:00",
        "bdf": "0000:01:00.0",
        "identity": {"serial": "12345678", "pci_id": "10de:20c2", "die": {}},
        "control": {},
        "named": {},
        "main": main,
        "rir": rir,
        "complete": True,
        "shadow_matches_main": True,
        "main_hash": words_hash(main),
        "rir_hash": words_hash(rir),
        "collector_sha256": "2" * 64,
    }
    (root / "backup.json").write_text(
        json.dumps(backup, sort_keys=True), encoding="utf-8"
    )
    for pass_index in (1, 2):
        (root / ("main-pass%d.jsonl" % pass_index)).write_text(
            "".join(
                json.dumps({"row": row, "value": value}) + "\n"
                for row, value in enumerate(main)
            ),
            encoding="utf-8",
        )
    (root / "opaque.bin").write_bytes(b"retained producer payload")
    manifest = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.iterdir()
    }
    (root / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True), encoding="utf-8"
    )
    return main


class DstoroBundleTests(unittest.TestCase):
    def test_bundle_verification_and_b0_reemission(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            destination = Path(directory) / "copy"
            make_bundle(source)
            report = BUNDLE.inspect_bundle(source)
            self.assertEqual(report["roundtrip_level"], "B1/B2")
            self.assertEqual(report["main_passes_verified"], 2)
            self.assertFalse(report["planning_authority"])
            copied = BUNDLE.reemit_bundle(source, destination)
            self.assertEqual(copied["roundtrip_level"], "B0")
            for source_file in source.iterdir():
                self.assertEqual(
                    source_file.read_bytes(),
                    (destination / source_file.name).read_bytes(),
                )

    def test_missing_to_zero_and_unmanifested_files_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            make_bundle(source)
            pass_path = source / "main-pass2.jsonl"
            pass_path.write_text(
                "\n".join(pass_path.read_text(encoding="utf-8").splitlines()[:-1])
                + "\n",
                encoding="utf-8",
            )
            manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
            manifest[pass_path.name] = hashlib.sha256(pass_path.read_bytes()).hexdigest()
            (source / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(BUNDLE.BundleError, "incomplete"):
                BUNDLE.inspect_bundle(source)

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            make_bundle(source)
            (source / "unmanifested.txt").write_text("unknown", encoding="ascii")
            with self.assertRaisesRegex(BUNDLE.BundleError, "unmanifested"):
                BUNDLE.inspect_bundle(source)

    def test_three_retained_native_bundles_validate_when_available(self):
        retained = ROOT.parent / "research-sources" / "dstoro-2026-11-17-fuse-dumps"
        if not retained.is_dir():
            self.skipTest("retained Danylo evidence is not part of this checkout")
        for name in ("before", "after-program", "after-cold-boot"):
            with self.subTest(name=name):
                report = BUNDLE.inspect_bundle(retained / name)
                self.assertEqual(report["main_passes_verified"], 2)
                self.assertTrue(report["complete_physical_state"])


if __name__ == "__main__":
    unittest.main()
