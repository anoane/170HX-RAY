# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic, hardware-free InfoROM prepare and NVFlash transaction tests."""

import hashlib
import json
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from xray_inforom_apply import (
    InfoRomApplyError,
    _host_lock,
    _private_empty_dir,
    flash_candidate,
    make_candidate,
)
from xray_inforom_semantics import inspect_semantics


def flat_ifr(*objects):
    data = bytearray(112)
    data[:8] = b"ROM\x01\x02\x70\x00\x00"
    for index, obj in enumerate(objects):
        pos = len(data)
        data[14 + 5 * index:19 + 5 * index] = obj[:3] + pos.to_bytes(2, "little")
        data.extend(obj)
    return bytes(data)


def img(device=0x20C2, subsystem=0x1585):
    data = bytearray(b"IMG\x01\x00\x40\x00\x00" + bytes(56))
    for pos, value in ((24, device), (26, 0x10DE), (28, subsystem), (30, 0x10DE)):
        data[pos:pos + 2] = value.to_bytes(2, "little")
    return bytes(data)


class FakeNvflash:
    def __init__(self, source, candidate, *, flash_rc=0, mismatch=False,
                 bad_ifr_banner=False, rom_as_ifr=False):
        self.source = source
        self.candidate = candidate
        self.flash_rc = flash_rc
        self.mismatch = mismatch
        self.bad_ifr_banner = bad_ifr_banner
        self.rom_as_ifr = rom_as_ifr
        self.burn_calls = 0
        self.commands = []

    def __call__(self, argv, **_kwargs):
        assert argv[1] == "--pcisegbus=0000:01:00.0"
        self.commands.append(argv)
        if "--flashinforom" in argv:
            self.burn_calls += 1
            return SimpleNamespace(returncode=self.flash_rc, stdout=b"flash attempt")
        target = Path(argv[-1])
        if target.suffix == ".ifr":
            data = (b"\x55\xaa" + bytes(0x40000 - 2) if self.rom_as_ifr else
                    self.candidate if target.name == "readback.ifr" else self.source)
            if self.mismatch and target.name == "readback.ifr":
                data = self.source
        else:
            data = b"\x55\xaa" + bytes(0x40000 - 2)
        target.write_bytes(data)
        banner = (b"saved" if self.bad_ifr_banner else
                  b"Primary InfoROM (IR) Configuration Data saved")
        return SimpleNamespace(returncode=0, stdout=banner if target.suffix == ".ifr" else b"VBIOS saved")


class InfoRomApplyTests(unittest.TestCase):
    def test_prepare_provisions_and_updates_object_relative_identity(self):
        before = flat_ifr(img())
        after, report = make_candidate(before, ecc="on", provision=True,
                                       target_device=0x20B5, target_subsystem=0x1533)
        self.assertEqual(report["source_sha256"], hashlib.sha256(before).hexdigest())
        self.assertNotEqual(before, after)
        fields = inspect_semantics(after)["fields"]
        self.assertTrue(next(x["requested_enabled"] for x in fields if x["object"] == "EEN"))
        self.assertEqual(next(x["value"] for x in fields if x.get("field") == "pciDeviceId"),
                         0x20B5)
        self.assertFalse(report["flash_authorized"])

    def test_rejects_foreign_identity_and_unmapped_trailer(self):
        before = flat_ifr(img())
        with self.assertRaisesRegex(InfoRomApplyError, "outside reviewed routes"):
            make_candidate(before, target_device=0x20F1, target_subsystem=0x145F)
        with self.assertRaisesRegex(InfoRomApplyError, "trailing"):
            make_candidate(before + b"opaque", ecc="on", provision=True)

    def setup_live(self, base):
        bdf = "0000:01:00.0"
        pci = base / "pci" / bdf
        pci.mkdir(parents=True)
        for field, value in (("vendor", 0x10DE), ("device", 0x20B5),
                             ("subsystem_vendor", 0x10DE),
                             ("subsystem_device", 0x1533)):
            (pci / field).write_text(f"0x{value:04x}\n")
        (base / "modules").write_text("")
        (base / "sys_module").mkdir()
        nvflash = base / "nvflash"
        nvflash.write_text("#!/bin/sh\nexit 1\n")
        nvflash.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        return bdf, nvflash

    def invoke_flash(self, base, fake, *, allow=True):
        bdf, nvflash = self.setup_live(base)
        digest = hashlib.sha256(fake.candidate).hexdigest()
        return flash_candidate(
            bdf=bdf, source=fake.source, candidate=fake.candidate,
            nvflash_path=str(nvflash), nvflash_sha256=hashlib.sha256(nvflash.read_bytes()).hexdigest(),
            expected_device=0x20B5, expected_subsystem=0x1533,
            backup_dir=base / "backup", confirm=f"FLASH-INFOROM:{bdf}:{digest}",
            ecc="on", provision=True, runner=fake,
            interactive_confirm=lambda _prompt: allow,
            sysfs_root=base / "pci", proc_modules_path=base / "modules",
            sys_module_root=base / "sys_module", lock_path=base / "lock",
        )

    def test_fresh_backup_flash_and_exact_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = flat_ifr(img())
            candidate, _ = make_candidate(source, ecc="on", provision=True,
                                          target_device=0x20B5, target_subsystem=0x1533)
            fake = FakeNvflash(source, candidate)
            result = self.invoke_flash(base, fake)
            self.assertEqual(fake.burn_calls, 1)
            self.assertEqual(result["status"], "verified-readback-cold-functional-validation-pending")
            events = [json.loads(line)["event"] for line in
                      (base / "backup" / "journal.jsonl").read_text().splitlines()]
            self.assertLess(events.index("flash-command-begun"),
                            events.index("flash-command-returned"))
            self.assertLess(events.index("readback-command-begun"),
                            events.index("readback-verified"))

    def test_nonzero_flash_poisoned_without_retry(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = flat_ifr(img())
            candidate, _ = make_candidate(source, ecc="on", provision=True,
                                          target_device=0x20B5, target_subsystem=0x1533)
            fake = FakeNvflash(source, candidate, flash_rc=1)
            with self.assertRaisesRegex(InfoRomApplyError, "uncertain"):
                self.invoke_flash(base, fake)
            self.assertEqual(fake.burn_calls, 1)
            self.assertEqual(json.loads((base / "backup" / "journal.jsonl").read_text().splitlines()[-1])["event"],
                             "poisoned")

    def test_interactive_decline_keeps_all_flash_commands_absent(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = flat_ifr(img())
            candidate, _ = make_candidate(source, ecc="on", provision=True,
                                          target_device=0x20B5, target_subsystem=0x1533)
            fake = FakeNvflash(source, candidate)
            with self.assertRaisesRegex(InfoRomApplyError, "interactive"):
                self.invoke_flash(base, fake, allow=False)
            self.assertEqual(fake.burn_calls, 0)

    def test_refuses_ambiguous_ifr_export_banner_before_flash(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = flat_ifr(img())
            candidate, _ = make_candidate(source, ecc="on", provision=True,
                                          target_device=0x20B5, target_subsystem=0x1533)
            fake = FakeNvflash(source, candidate, bad_ifr_banner=True)
            with self.assertRaisesRegex(InfoRomApplyError, "provenance is uncertain"):
                self.invoke_flash(base, fake)
            self.assertEqual(fake.burn_calls, 0)

    def test_refuses_vbios_bytes_saved_with_ifr_suffix(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = flat_ifr(img())
            candidate, _ = make_candidate(source, ecc="on", provision=True,
                                          target_device=0x20B5, target_subsystem=0x1533)
            fake = FakeNvflash(source, candidate, rom_as_ifr=True)
            with self.assertRaisesRegex(InfoRomApplyError, "backup is incomplete"):
                self.invoke_flash(base, fake)
            self.assertEqual(fake.burn_calls, 0)

    def test_missing_exact_confirmation_causes_no_process_call(self):
        source = flat_ifr(img())
        candidate, _ = make_candidate(source, ecc="on", provision=True,
                                      target_device=0x20B5, target_subsystem=0x1533)
        with self.assertRaisesRegex(InfoRomApplyError, "confirmation"):
            flash_candidate(bdf="0000:01:00.0", source=source, candidate=candidate,
                            nvflash_path="nvflash", nvflash_sha256="0" * 64,
                            expected_device=0x20B5, expected_subsystem=0x1533,
                            backup_dir=Path("unused"), confirm="no",
                            ecc="on", provision=True)

    def test_private_output_and_lock_refuse_symlink_or_open_permissions(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            target = base / "target"
            target.mkdir(mode=0o700)
            alias = base / "alias"
            alias.symlink_to(target, target_is_directory=True)
            with self.assertRaisesRegex(InfoRomApplyError, "symlink"):
                _private_empty_dir(alias)
            target.chmod(0o755)
            with self.assertRaisesRegex(InfoRomApplyError, "owned and private"):
                _private_empty_dir(target)
            lock = base / "lock"
            lock.write_text("")
            lock.chmod(0o644)
            with self.assertRaisesRegex(InfoRomApplyError, "lock ownership or mode"), _host_lock(lock):
                pass
            link = base / "lock-link"
            link.symlink_to(lock)
            with self.assertRaisesRegex(InfoRomApplyError, "symlink"), _host_lock(link):
                pass


if __name__ == "__main__":
    unittest.main()
