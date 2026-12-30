# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic A100 PCIe ROM flash fixtures; no real NVFlash command runs."""

import hashlib
import json
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from xray_vbios_apply import VbiosApplyError, flash_a100_vbios, inspect_a100_pcie_rom


def rom(device=0x20B5):
    raw = bytearray(0x40000)
    raw[:2] = b"\x55\xaa"
    raw[0x20:0x24] = b"PCIR"
    raw[0x24:0x26] = (0x10DE).to_bytes(2, "little")
    raw[0x26:0x28] = device.to_bytes(2, "little")
    return bytes(raw)


def ifr():
    blob = bytearray(176)
    blob[:8] = b"ROM\x01\x02\x70\x00\x00"
    blob[14:19] = b"IMG" + (112).to_bytes(2, "little")
    blob[112:120] = b"IMG\x01\x00\x40\x00\x00"
    return bytes(blob)


class FakeNvflash:
    def __init__(self, source_rom, target_rom, fail=False):
        self.source_rom = source_rom
        self.target_rom = target_rom
        self.fail = fail
        self.flash_count = 0

    def __call__(self, argv, **_kwargs):
        assert argv[1] == "--pcisegbus=0000:01:00.0"
        if "--save" in argv:
            path = Path(argv[-1])
            if path.suffix == ".ifr":
                path.write_bytes(ifr())
            else:
                path.write_bytes(self.target_rom if path.name == "readback.rom"
                                 else self.source_rom)
            return SimpleNamespace(returncode=0, stdout=b"saved")
        self.flash_count += 1
        return SimpleNamespace(returncode=1 if self.fail else 0,
                               stdout=b"flash attempted")


class VbiosApplyTests(unittest.TestCase):
    def test_pcir_and_digest_are_both_required(self):
        blob = rom()
        digest = hashlib.sha256(blob).hexdigest()
        self.assertEqual(inspect_a100_pcie_rom(blob, expected_sha256=digest,
                                               allow_test_digest=True)["nvidia_pcir_device_ids"],
                         ["0x20b5"])
        with self.assertRaisesRegex(VbiosApplyError, "PCIR"):
            wrong = rom(0x20B0)
            inspect_a100_pcie_rom(wrong, expected_sha256=hashlib.sha256(wrong).hexdigest(),
                                  allow_test_digest=True)

    def fixture(self, base, fake):
        bdf = "0000:01:00.0"
        device = base / "pci" / bdf
        device.mkdir(parents=True)
        for field, value in (("vendor", 0x10DE), ("device", 0x20B5),
                             ("subsystem_vendor", 0x10DE), ("subsystem_device", 0x1533)):
            (device / field).write_text(f"0x{value:04x}\n")
        (base / "modules").write_text("")
        (base / "sys_module").mkdir()
        tool = base / "nvflash"
        tool.write_text("#!/bin/sh\nexit 1\n")
        tool.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        digest = hashlib.sha256(fake.target_rom).hexdigest()
        recovery = base / "spi-recovery.json"
        recovery.write_text(json.dumps({
            "bdf": bdf, "rom_sha256": digest,
            "external_spi_programmer_ready": True,
            "verified_factory_spi_backup": True,
        }))
        return bdf, device, tool, recovery

    def run_flash(self, base, fake, *, allow=True):
        bdf, device, tool, recovery = self.fixture(base, fake)
        digest = hashlib.sha256(fake.target_rom).hexdigest()
        return flash_a100_vbios(
            bdf=bdf, rom=fake.target_rom, nvflash_path=str(tool),
            nvflash_sha256=hashlib.sha256(tool.read_bytes()).hexdigest(),
            expected_subsystem=0x1533,
            expected_current_rom_sha256=hashlib.sha256(fake.source_rom).hexdigest(),
            expected_physical_path=str(device.resolve()), output_dir=base / "out",
            confirm=f"FLASH-VBIOS:{bdf}:{digest}", spi_recovery_record=recovery,
            interactive_confirm=lambda _prompt: allow, runner=fake,
            sysfs_root=base / "pci", proc_modules_path=base / "modules",
            sys_module_root=base / "sys_module", lock_path=base / "lock",
            expected_rom_sha256=digest, allow_test_digest=True,
        )

    def test_double_backup_flash_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            fake = FakeNvflash(rom(0x20C2), rom())
            result = self.run_flash(base, fake)
            self.assertEqual(fake.flash_count, 1)
            self.assertIn("cold-boot", result["status"])
            events = [json.loads(row)["event"] for row in
                      (base / "out" / "journal.jsonl").read_text().splitlines()]
            self.assertLess(events.index("vbios-flash-command-begun"),
                            events.index("vbios-readback-verified"))

    def test_flash_nonzero_is_poisoned_without_retry(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            fake = FakeNvflash(rom(0x20C2), rom(), fail=True)
            with self.assertRaisesRegex(VbiosApplyError, "uncertain"):
                self.run_flash(base, fake)
            self.assertEqual(fake.flash_count, 1)

    def test_tty_decline_runs_no_flash(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            fake = FakeNvflash(rom(0x20C2), rom())
            with self.assertRaisesRegex(VbiosApplyError, "interactive"):
                self.run_flash(base, fake, allow=False)
            self.assertEqual(fake.flash_count, 0)


if __name__ == "__main__":
    unittest.main()
