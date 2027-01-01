# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic host-stage tests; never touch a real GPU, boot image or /etc."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import xray_oc_override_install as install


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class SyntheticHost(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.rom = b"\x55\xaa" + b"\0" * (1024 * 1024 - 2)
        self.bdf = "0000:01:00.0"
        self.uuid = "GPU-aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        self.physical = self.root / "pci-physical"
        self.physical.mkdir()
        for key, value in (("vendor", "0x10de"), ("device", "0x20b5"),
                           ("subsystem_vendor", "0x10de"),
                           ("subsystem_device", "0x1585")):
            (self.physical / key).write_text(value)
        pci = self.root / "sys/bus/pci/devices"
        pci.mkdir(parents=True)
        (pci / self.bdf).symlink_to(self.physical, target_is_directory=True)
        for path in ("etc/modprobe.d", "etc/initramfs-tools/hooks", "etc/dracut.conf.d",
                     "lib/firmware/nvidia", "run/modprobe.d", "usr/lib/modprobe.d",
                     "boot", "sys/module", "lib/modules/test-kernel/kernel/drivers/video"):
            (self.root / path).mkdir(parents=True)
        (self.root / "proc/modules").parent.mkdir(parents=True)
        (self.root / "proc/modules").write_text("")
        (self.root / "boot_id").write_text("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa\n")
        self.initrd = self.root / "boot/initrd.img-test-kernel"
        self.initrd.write_bytes(b"old-initrd")
        self.rom_path = self.root / "full-spi.rom"
        self.rom_path.write_bytes(self.rom)
        self.nvflash = self.root / "nvflash"
        self.nvflash.write_bytes(b"nvflash-bin")
        self.mod = self.root / "lib/modules/test-kernel/kernel/drivers/video/nvidia.ko"
        self.mod.write_bytes(b"nvidia-ko")
        self.modinfo_binary = self.root / "kmod"
        self.modinfo_binary.write_bytes(b"kmod-bin")
        self.modinfo = self.root / "modinfo"
        self.modinfo.symlink_to(self.modinfo_binary)
        self.module_version = "615.71.09"
        self.loaded_driver_version = "615.71.09"
        self.tool = self.root / "update-initramfs"
        self.tool.write_bytes(b"update-initramfs")
        self.extractor = self.root / "unmkinitramfs"
        self.extractor.write_bytes(b"unmkinitramfs")
        self.smi = self.root / "nvidia-smi"
        self.smi.write_bytes(b"nvidia-smi")
        self.params = self.root / "proc/driver/nvidia/params"
        self.params.parent.mkdir(parents=True)
        self.paths = install.HostPaths(
            pci=pci, proc_modules=self.root / "proc/modules",
            sys_modules=self.root / "sys/module", boot_id=self.root / "boot_id",
            firmware=self.root / "lib/firmware/nvidia/ga100-console",
            config=self.root / "etc/modprobe.d/170hx-xray-rom-overrides.conf",
            modprobe_dirs=(self.root / "etc/modprobe.d",
                           self.root / "usr/lib/modprobe.d", self.root / "run/modprobe.d"),
            initramfs_hook=self.root / "etc/initramfs-tools/hooks/170hx-xray-rom-overrides",
            dracut_conf=self.root / "etc/dracut.conf.d/170hx-xray-rom-overrides.conf",
            boot_dir=self.root / "boot", modules_dir=self.root / "lib/modules")
        self.manifest: dict[str, Any] = {
            "schema": install.SCHEMA, "boot_id": self.paths.boot_id.read_text().strip(),
            "cards": [{"bdf": self.bdf, "uuid": self.uuid,
                       "subsystem_device": 0x1585,
                       "physical_path": str(self.physical.resolve())}],
            "watts": 325, "rom_sha256": sha(self.rom),
            "nvflash_sha256": sha(self.nvflash.read_bytes()),
            "driver_module_sha256": sha(self.mod.read_bytes()),
            "modinfo_sha256": sha(self.modinfo_binary.read_bytes()),
            "driver_version": self.module_version,
            "initramfs_tool_sha256": sha(self.tool.read_bytes()),
            "initramfs_extractor_sha256": sha(self.extractor.read_bytes()),
            "initrd_sha256": sha(self.initrd.read_bytes()),
            "initramfs_mode": "update-initramfs", "kernel_release": "test-kernel",
        }
        canonical = (json.dumps(self.manifest, sort_keys=True, separators=(",", ":")) + "\n").encode()
        self.confirm = f"OC-OVERRIDE:{sha(canonical)}:325"
        self.patches = (mock.patch.object(install, "A100_80GB_PCIE_SHA256", sha(self.rom)),
                        mock.patch.object(install, "replay_embedded_images", return_value={}))
        for patch in self.patches:
            patch.start()
            self.addCleanup(patch.stop)

    def capture(self, _bdf: str, export_dir: Path, _nvflash: str, **_kw: object) -> dict[str, str]:
        export_dir.mkdir()
        window = self.rom[install.EMBEDDED_IMAGE_BASES[0]:
                          install.EMBEDDED_IMAGE_BASES[0] + install.EMBEDDED_IMAGE_SIZE]
        for name in ("original.rom", "verify.rom"):
            (export_dir / name).write_bytes(window)
        for name in ("original.ifr", "verify.ifr"):
            (export_dir / name).write_bytes(b"synthetic-ifr")
        return {"status": "complete"}

    def runner(self, argv: list[str], **_kw: object) -> subprocess.CompletedProcess[bytes]:
        command = Path(argv[0]).name
        if command == "modinfo":
            return subprocess.CompletedProcess(argv, 0,
                                               (self.module_version + "\n").encode())
        if command == "update-initramfs":
            self.initrd.write_bytes(b"rebuilt-initrd-with-target-files")
        elif command == "unmkinitramfs":
            root = Path(argv[2]) / "main"
            firmware = root / "lib/firmware/nvidia/ga100-console"
            firmware.mkdir(parents=True)
            for record in self.paths.firmware.iterdir():
                (firmware / record.name).write_bytes(record.read_bytes())
            target = root / "etc/modprobe.d"
            target.mkdir(parents=True)
            (target / self.paths.config.name).write_bytes(self.paths.config.read_bytes())
        elif command == "nvidia-smi.pinned":
            return subprocess.CompletedProcess(argv, 0,
                (f"{self.uuid}, {self.bdf}, 92.00.A0.00.03, "
                 f"{self.loaded_driver_version}, 100.00, 325.00, 150.00\n").encode())
        return subprocess.CompletedProcess(argv, 0, b"ok")

    def stage(self, **overrides: Any) -> dict[str, Any]:
        arguments: dict[str, Any] = {
            "manifest": self.manifest, "rom_path": self.rom_path,
            "nvflash_path": self.nvflash,
            "driver_module_path": self.mod, "modinfo_path": self.modinfo,
            "initramfs_tool_path": self.tool,
            "initramfs_extractor_path": self.extractor, "initrd_path": self.initrd,
            "output_dir": self.root / "recovery", "confirm": self.confirm,
            "paths": self.paths, "lock_path": self.root / "maintenance.lock",
            "runner": self.runner, "capture": self.capture,
            "interactive_confirm": lambda _prompt: True, "require_root": False,
        }
        arguments.update(overrides)
        return install.stage_overrides(**arguments)

    def refresh_confirmation(self) -> None:
        canonical = (json.dumps(self.manifest, sort_keys=True,
                                separators=(",", ":")) + "\n").encode()
        self.confirm = f"OC-OVERRIDE:{sha(canonical)}:325"

    def verify(self, *, output_dir: Path | None = None) -> dict[str, Any]:
        driver = self.root / "nvidia"
        driver.mkdir(exist_ok=True)
        if not (self.physical / "driver").exists():
            (self.physical / "driver").symlink_to(driver, target_is_directory=True)
        option = install.encode_option_text([self.bdf], 325)
        self.params.write_text(f'RegistryBinaryFilePerDevice: "{option}"\n')
        stage_file = self.root / "recovery/result.json"
        return install.verify_overrides(
            manifest=self.manifest, stage_result_path=stage_file,
            stage_result_sha256=sha(stage_file.read_bytes()),
            nvidia_smi_path=self.smi, nvidia_smi_sha256=sha(self.smi.read_bytes()),
            output_dir=output_dir or self.root / "verification", paths=self.paths,
            proc_params=self.params, lock_path=self.root / "maintenance.lock",
            runner=self.runner)

    def test_exact_window_stage_and_archive_closure(self) -> None:
        result = self.stage()
        self.assertIn("host-staged", str(result["status"]))
        self.assertEqual(result["on_disk_driver_version"], "615.71.09")
        self.assertEqual(result["nvflash_vbios_export_forms"][self.bdf],
                         "exact-0x42400-embedded-VBIOS-window")
        self.assertFalse(result["full_spi_proven_per_card"][self.bdf])
        self.assertEqual(len(result["initramfs_byte_closure_sha256"]), 7)
        journal = (self.root / "recovery/journal.jsonl").read_text()
        self.assertIn("initramfs-byte-closure-verified", journal)
        self.assertIn("host-stage-complete", journal)

    def test_wrong_initrd_path_refused_without_host_writes(self) -> None:
        with self.assertRaisesRegex(install.OverrideInstallError, "running kernel"):
            self.stage(initrd_path=self.root / "other.img")
        self.assertFalse(self.paths.firmware.exists())

    def test_driver_below_615_manifest_refused_before_host_writes(self) -> None:
        self.manifest["driver_version"] = "614.99.99"
        self.refresh_confirmation()
        with self.assertRaisesRegex(install.OverrideInstallError, "615 or newer"):
            self.stage()
        self.assertFalse(self.paths.firmware.exists())

    def test_unknown_driver_version_manifest_refused(self) -> None:
        for version in ("", "N/A", "615", "615.71.09 extra"):
            with self.subTest(version=version):
                value = {**self.manifest, "driver_version": version}
                with self.assertRaisesRegex(install.OverrideInstallError, "615 or newer"):
                    install._validate_manifest(value)

    def test_modinfo_mismatch_refused_before_host_writes(self) -> None:
        self.module_version = "616.01"
        with self.assertRaisesRegex(install.OverrideInstallError, "on-disk NVIDIA module"):
            self.stage()
        self.assertFalse(self.paths.firmware.exists())

    def test_modinfo_unreadable_or_old_refused_before_host_writes(self) -> None:
        for version in ("", "unknown", "614.99.99"):
            with self.subTest(version=version):
                self.module_version = version
                with self.assertRaises(install.OverrideInstallError):
                    self.stage(output_dir=self.root / ("recovery-" + str(len(version))))
                self.assertFalse(self.paths.firmware.exists())

    def test_modinfo_digest_mismatch_refused_before_host_writes(self) -> None:
        self.modinfo_binary.write_bytes(b"changed-kmod")
        with self.assertRaisesRegex(install.OverrideInstallError, "SHA-256 differs"):
            self.stage()
        self.assertFalse(self.paths.firmware.exists())

    def test_zero_exit_unchanged_initrd_poisoned(self) -> None:
        def unchanged(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            if Path(argv[0]).name == "update-initramfs":
                return subprocess.CompletedProcess(argv, 0, b"false-success")
            return self.runner(argv, **kwargs)
        with self.assertRaisesRegex(install.OverrideInstallError, "uncertain"):
            self.stage(runner=unchanged)
        journal = (self.root / "recovery/journal.jsonl").read_text()
        self.assertIn("poisoned", journal)
        self.assertNotIn("host-stage-complete", journal)

    def test_zero_exit_missing_config_in_archive_poisoned(self) -> None:
        def omit_config(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            result = self.runner(argv, **kwargs)
            if Path(argv[0]).name == "unmkinitramfs":
                (Path(argv[2]) / "main/etc/modprobe.d/170hx-xray-rom-overrides.conf").unlink()
            return result
        with self.assertRaisesRegex(install.OverrideInstallError, "uncertain"):
            self.stage(runner=omit_config)
        journal = (self.root / "recovery/journal.jsonl").read_text()
        self.assertIn("poisoned", journal)
        self.assertNotIn("host-stage-complete", journal)

    def test_duplicate_manifest_key_refused(self) -> None:
        path = self.root / "duplicate.json"
        path.write_text('{"schema":"x","schema":"y"}')
        with self.assertRaisesRegex(install.OverrideInstallError, "duplicate key"):
            install.load_manifest(path)

    def test_external_output_cap_enforced_while_running(self) -> None:
        with (mock.patch.object(install, "MAX_COMMAND_OUTPUT_BYTES", 16),
              self.assertRaisesRegex(install.OverrideInstallError, "output exceeded")):
            install._bounded_runner(
                [sys.executable, "-c", "print('x' * 1000)"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, timeout=5, check=False)

    def test_five_cards_refused_by_exact_shape(self) -> None:
        value = dict(self.manifest)
        value["cards"] = self.manifest["cards"] * 5
        with self.assertRaisesRegex(install.OverrideInstallError, "one through four"):
            install._validate_manifest(value)

    def test_four_card_option_fits_limit(self) -> None:
        value = dict(self.manifest)
        value["cards"] = [
            {**self.manifest["cards"][0], "bdf": f"0000:{i:02x}:00.0"}
            for i in range(1, 5)
        ]
        self.assertEqual(len(install.encode_option_text(
            [card["bdf"] for card in value["cards"]], 325).encode("ascii")),
            1004)
        self.assertIs(install._validate_manifest(value), value)

    def test_global_modprobe_option_collision_refused(self) -> None:
        (self.root / "run/modprobe.d/other.conf").write_text(
            "options nvidia NVreg_RegistryBinaryFilePerDevice=foo\n")
        with self.assertRaisesRegex(install.OverrideInstallError, "another modprobe file"):
            self.stage()
        self.assertFalse(self.paths.firmware.exists())

    def test_interruption_after_host_write_is_poisoned(self) -> None:
        def interrupted(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            if Path(argv[0]).name == "update-initramfs":
                raise KeyboardInterrupt("synthetic interruption")
            return self.runner(argv, **kwargs)
        with self.assertRaisesRegex(install.OverrideInstallError, "uncertain"):
            self.stage(runner=interrupted)
        journal = (self.root / "recovery/journal.jsonl").read_text()
        self.assertIn("poisoned", journal)
        self.assertNotIn("host-stage-complete", journal)

    def test_archive_decoy_path_does_not_satisfy_closure(self) -> None:
        def decoy(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            result = self.runner(argv, **kwargs)
            if Path(argv[0]).name == "unmkinitramfs":
                original = Path(argv[2]) / "main/etc/modprobe.d/170hx-xray-rom-overrides.conf"
                target = Path(argv[2]) / "unrelated/etc/modprobe.d"
                target.mkdir(parents=True)
                original.rename(target / original.name)
            return result
        with self.assertRaisesRegex(install.OverrideInstallError, "uncertain"):
            self.stage(runner=decoy)
        self.assertNotIn("host-stage-complete",
                         (self.root / "recovery/journal.jsonl").read_text())

    def test_postload_verify_observes_uuid_option_and_power_range(self) -> None:
        self.stage()
        driver = self.root / "nvidia"
        driver.mkdir()
        (self.physical / "driver").symlink_to(driver, target_is_directory=True)
        option = install.encode_option_text([self.bdf], 325)
        self.params.write_text(f'RegistryBinaryFilePerDevice: "{option}"\n')
        stage_file = self.root / "recovery/result.json"
        report = install.verify_overrides(
            manifest=self.manifest, stage_result_path=stage_file,
            stage_result_sha256=sha(stage_file.read_bytes()),
            nvidia_smi_path=self.smi, nvidia_smi_sha256=sha(self.smi.read_bytes()),
            output_dir=self.root / "verification", paths=self.paths,
            proc_params=self.params, lock_path=self.root / "maintenance.lock",
            runner=self.runner)
        self.assertTrue(report["loaded_option_exact"])
        self.assertTrue(report["cards"][0]["selected_maximum_accepted"])
        self.assertTrue(report["cards"][0]["driver_version_accepted"])
        self.assertFalse(report["loaded_driver_module_hash_verified"])

    def test_postload_wrong_option_is_non_success(self) -> None:
        self.stage()
        driver = self.root / "nvidia"
        driver.mkdir()
        (self.physical / "driver").symlink_to(driver, target_is_directory=True)
        self.params.write_text('RegistryBinaryFilePerDevice: "wrong"\n')
        stage_file = self.root / "recovery/result.json"
        report = install.verify_overrides(
            manifest=self.manifest, stage_result_path=stage_file,
            stage_result_sha256=sha(stage_file.read_bytes()),
            nvidia_smi_path=self.smi, nvidia_smi_sha256=sha(self.smi.read_bytes()),
            output_dir=self.root / "verification", paths=self.paths,
            proc_params=self.params, lock_path=self.root / "maintenance.lock",
            runner=self.runner)
        self.assertFalse(report["loaded_option_exact"])
        self.assertIn("refused", report["status"])

    def test_postload_driver_unknown_old_or_different_is_non_success(self) -> None:
        self.stage()
        for version in ("", "unknown", "614.99.99", "616.01"):
            with self.subTest(version=version):
                self.loaded_driver_version = version
                report = self.verify(output_dir=self.root / f"verification-{len(version)}")
                self.assertFalse(report["cards"][0]["driver_version_accepted"])
                self.assertIn("refused", report["status"])


if __name__ == "__main__":
    unittest.main()
