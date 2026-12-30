# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only NVFlash backup contracts, exercised without a GPU or NVFlash."""

import json
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from xray_inforom_backup import BackupBlocked, capture_nvflash_card, inspect_flat_ifr


def _ifr():
    raw = bytearray(144)
    raw[:8] = b"ROM\x01\x02\x70\x00\x00"
    raw[14:19] = b"IMG\x70\x00"
    raw[112:120] = b"IMG\x01\x00\x20\x00\x00"
    raw[120:144] = bytes(range(24))
    return bytes(raw)


def _rom(marker=0):
    return b"\x55\xaa" + bytes([marker]) * (0x40000 - 2)


def _host(tmp_path, bound=False, modules="", device="0x20c2"):
    root = tmp_path / "sysfs"
    card = root / "0000:01:00.0"
    card.mkdir(parents=True)
    for name, value in (
        ("vendor", "0x10de"),
        ("device", device),
        ("subsystem_vendor", "0x10de"),
        ("subsystem_device", "0x1585"),
    ):
        (card / name).write_text(value)
    if bound:
        (card / "driver").symlink_to(tmp_path)
    modules_path = tmp_path / "modules"
    modules_path.write_text(modules)
    nvflash = tmp_path / "nvflash"
    nvflash.write_text("#!/bin/sh\n")
    nvflash.chmod(0o700)
    return root, modules_path, nvflash


class InfoRomBackupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_ifr_inventory_has_object_hashes_and_rejects_bad_directory(self):
        valid = _ifr()
        parsed = inspect_flat_ifr(valid)
        self.assertEqual([item["tag"] for item in parsed["objects"]], ["ROM", "IMG"])
        self.assertEqual(parsed["covered_bytes"], len(valid))
        self.assertEqual(parsed["objects"][1]["bytes"], 32)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            broken = bytearray(valid)
            broken[19:24] = b"IMG\x70\x00"
            inspect_flat_ifr(bytes(broken))

    def test_two_separate_raw_exports_are_card_bound_and_private(self):
        sysfs, modules, nvflash = _host(self.root)
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            name = Path(command[-1]).name
            Path(command[-1]).write_bytes(_ifr() if name.endswith(".ifr") else _rom())
            return subprocess.CompletedProcess(command, 0, stdout=b"read complete")

        output = self.root / "private" / "card-serial-1234" / "nvflash"
        record = capture_nvflash_card(
            "0000:01:00.0",
            output,
            nvflash_path=str(nvflash),
            card_identity={"serial": "1234", "die_id_sha256": "a" * 64},
            sysfs_root=sysfs,
            proc_modules_path=modules,
            sys_module_root=self.root / "sysmodules",
            runner=fake_run,
        )
        self.assertEqual(record["status"], "complete")
        self.assertEqual(record["identity_before"], record["identity_after"])
        self.assertEqual(record["card_identity"]["die_id_sha256"], "a" * 64)
        self.assertEqual(
            record["artifacts"]["original.ifr"]["inventory"]["object_count"], 2
        )
        self.assertEqual(
            record["artifacts"]["original.rom"]["physical_spi_complete"], "unproven"
        )
        self.assertEqual(
            [Path(command[-1]).suffix for command in calls],
            [".ifr", ".ifr", ".rom", ".rom"],
        )
        self.assertTrue(record["double_export_equal_ifr"])
        self.assertTrue(record["double_export_equal_rom"])
        self.assertTrue(
            all(
                "--save" in command and "--flashinforom" not in command
                for command in calls
            )
        )
        self.assertTrue(all(command[1] == "--pcisegbus=0000:01:00.0" for command in calls))
        self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o700)
        self.assertTrue(
            all(
                stat.S_IMODE((output / name).stat().st_mode) == 0o600
                for name in (
                    "original.ifr",
                    "verify.ifr",
                    "original.rom",
                    "verify.rom",
                    "manifest.json",
                )
            )
        )
        self.assertEqual(
            json.loads((output / "manifest.json").read_text())["status"], "complete"
        )
        with self.assertRaisesRegex(BackupBlocked, "empty"):
            capture_nvflash_card(
                "0000:01:00.0",
                output,
                nvflash_path=str(nvflash),
                sysfs_root=sysfs,
                proc_modules_path=modules,
                sys_module_root=self.root / "sysmodules",
                runner=fake_run,
            )

    def test_busy_host_is_blocked_before_nvflash(self):
        for bound, module_text, reason in (
            (True, "", "driver-bound"),
            (False, "nvidia 100 0 - Live 0x0\n", "NVIDIA kernel modules"),
        ):
            with self.subTest(bound=bound):
                root = self.root / ("bound" if bound else "module")
                root.mkdir()
                sysfs, modules_path, nvflash = _host(
                    root, bound=bound, modules=module_text
                )
                with self.assertRaisesRegex(BackupBlocked, reason):
                    capture_nvflash_card(
                        "0000:01:00.0",
                        root / "backup",
                        nvflash_path=str(nvflash),
                        sysfs_root=sysfs,
                        proc_modules_path=modules_path,
                        sys_module_root=root / "sysmodules",
                    )
                self.assertFalse((root / "backup").exists())

    def test_partial_ifr_is_retained_and_rom_is_still_exported(self):
        sysfs, modules, nvflash = _host(self.root)
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            if command[-1].endswith(".ifr"):
                Path(command[-1]).write_bytes(b"not a flat IFR")
                return subprocess.CompletedProcess(
                    command, 2, stdout=b"IFR export failed"
                )
            Path(command[-1]).write_bytes(_rom())
            return subprocess.CompletedProcess(
                command, 0, stdout=b"ROM export complete"
            )

        output = self.root / "partial"
        record = capture_nvflash_card(
            "0000:01:00.0",
            output,
            nvflash_path=str(nvflash),
            sysfs_root=sysfs,
            proc_modules_path=modules,
            sys_module_root=self.root / "sysmodules",
            runner=fake_run,
        )
        self.assertEqual(len(calls), 4)
        self.assertEqual(record["status"], "incomplete")
        self.assertEqual(
            record["artifacts"]["original.ifr"]["format_status"], "unrecognized"
        )
        self.assertEqual((output / "original.ifr").read_bytes(), b"not a flat IFR")
        self.assertIn("original.rom", record["artifacts"])

    def test_two_cards_have_independent_private_backups(self):
        records = []
        for label, device, marker in (("first", "0x20c2", 1), ("second", "0x20b5", 2)):
            root = self.root / label
            root.mkdir()
            sysfs, modules, nvflash = _host(root, device=device)

            def fake_run(command, marker=marker, **kwargs):
                if command[-1].endswith(".ifr"):
                    raw = bytearray(_ifr())
                    raw[-1] = marker
                    Path(command[-1]).write_bytes(raw)
                else:
                    Path(command[-1]).write_bytes(_rom(marker))
                return subprocess.CompletedProcess(command, 0, stdout=b"ok")

            record = capture_nvflash_card(
                "0000:01:00.0",
                root / "backup",
                nvflash_path=str(nvflash),
                card_identity={"serial": label},
                sysfs_root=sysfs,
                proc_modules_path=modules,
                sys_module_root=root / "sysmodules",
                runner=fake_run,
            )
            records.append(record)
        self.assertEqual(
            [record["status"] for record in records], ["complete", "complete"]
        )
        self.assertNotEqual(
            records[0]["artifacts"]["original.ifr"]["sha256"],
            records[1]["artifacts"]["original.ifr"]["sha256"],
        )
        self.assertEqual(
            [record["card_identity"]["serial"] for record in records],
            ["first", "second"],
        )

    def test_non_ga100_id_requires_explicit_allowlist(self):
        sysfs, modules, nvflash = _host(self.root, device="0x2684")
        with self.assertRaisesRegex(BackupBlocked, "allowlist"):
            capture_nvflash_card(
                "0000:01:00.0",
                self.root / "backup",
                nvflash_path=str(nvflash),
                sysfs_root=sysfs,
                proc_modules_path=modules,
                sys_module_root=self.root / "sysmodules",
            )

    def test_prior_capture_pci_identity_must_match(self):
        sysfs, modules, nvflash = _host(self.root)
        with self.assertRaisesRegex(BackupBlocked, "live PCI device differs"):
            capture_nvflash_card(
                "0000:01:00.0",
                self.root / "backup",
                nvflash_path=str(nvflash),
                sysfs_root=sysfs,
                proc_modules_path=modules,
                sys_module_root=self.root / "sysmodules",
                card_identity={
                    "pci_identity": {"vendor": "0x10de", "device": "0x20b5"}
                },
            )
        self.assertFalse((self.root / "backup").exists())

    def test_double_export_mismatch_retains_both_images(self):
        sysfs, modules, nvflash = _host(self.root)

        def fake_run(command, **kwargs):
            name = Path(command[-1]).name
            data = _ifr() if name.endswith(".ifr") else _rom()
            if name == "verify.ifr":
                changed = bytearray(data)
                changed[-1] ^= 1
                data = bytes(changed)
            Path(command[-1]).write_bytes(data)
            return subprocess.CompletedProcess(command, 0, stdout=b"ok")

        output = self.root / "mismatch"
        record = capture_nvflash_card(
            "0000:01:00.0",
            output,
            nvflash_path=str(nvflash),
            sysfs_root=sysfs,
            proc_modules_path=modules,
            sys_module_root=self.root / "sysmodules",
            runner=fake_run,
        )
        self.assertEqual(record["status"], "incomplete")
        self.assertFalse(record["double_export_equal_ifr"])
        self.assertTrue(record["double_export_equal_rom"])
        self.assertNotEqual(
            (output / "original.ifr").read_bytes(), (output / "verify.ifr").read_bytes()
        )
        self.assertTrue(any("differ" in error for error in record["errors"]))

    def test_output_symlink_is_rejected(self):
        sysfs, modules, nvflash = _host(self.root)
        real = self.root / "real"
        real.mkdir(mode=0o700)
        alias = self.root / "alias"
        alias.symlink_to(real, target_is_directory=True)
        with self.assertRaisesRegex(BackupBlocked, "symlink"):
            capture_nvflash_card(
                "0000:01:00.0",
                alias,
                nvflash_path=str(nvflash),
                sysfs_root=sysfs,
                proc_modules_path=modules,
                sys_module_root=self.root / "sysmodules",
            )

    def test_driver_load_during_export_stops_later_commands(self):
        sysfs, modules, nvflash = _host(self.root)
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            Path(command[-1]).write_bytes(_ifr())
            modules.write_text("nvidia 100 0 - Live 0x0\n")
            return subprocess.CompletedProcess(command, 0, stdout=b"ok")

        record = capture_nvflash_card(
            "0000:01:00.0",
            self.root / "stopped",
            nvflash_path=str(nvflash),
            sysfs_root=sysfs,
            proc_modules_path=modules,
            sys_module_root=self.root / "sysmodules",
            runner=fake_run,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(record["status"], "incomplete")
        self.assertTrue(any("modules" in error for error in record["errors"]))
