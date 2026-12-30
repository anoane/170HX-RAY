#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Digest-bound, card-bound A100 PCIe VBIOS flash with cold-verify hold.

External SPI recovery remains an operator prerequisite. NVFlash readback is
required byte-for-byte; an ambiguous command is never automatically retried.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess  # nosec B404
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from xray_inforom_apply import (
    LIVE_HOST_LOCK,
    InfoRomApplyError,
    _exclusive_bytes,
    _host_lock,
    _journal,
    _private_empty_dir,
    _tty_confirm,
)
from xray_inforom_backup import (
    BackupBlocked,
    _check_nvidia_modules,
    _read_pci_identity,
    capture_nvflash_card,
)

KNOWN_A100_80G_ROM_SHA256 = "4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c"
KNOWN_A100_80G_FILENAME = "A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom"


class VbiosApplyError(InfoRomApplyError):
    """The VBIOS route was refused or became uncertain."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inspect_a100_pcie_rom(data: bytes, *, expected_sha256: str = KNOWN_A100_80G_ROM_SHA256,
                          allow_test_digest: bool = False) -> dict[str, Any]:
    """Check the complete supplied bytes and all NVIDIA PCIR identities."""
    if not isinstance(data, bytes) or not 0x40000 <= len(data) <= 0x200000:
        raise VbiosApplyError("A100 PCIe ROM size must be 256 KiB to 2 MiB")
    if data[:2] != b"\x55\xaa":
        raise VbiosApplyError("VBIOS has no PCI option-ROM header")
    digest = _sha(data)
    if digest != expected_sha256 or (not allow_test_digest and
                                    expected_sha256 != KNOWN_A100_80G_ROM_SHA256):
        raise VbiosApplyError("VBIOS bytes differ from the pinned A100 80 GB image")
    positions = [pos for pos in range(len(data) - 8) if data[pos:pos + 4] == b"PCIR"]
    ids = {int.from_bytes(data[pos + 6:pos + 8], "little")
           for pos in positions if int.from_bytes(data[pos + 4:pos + 6], "little") == 0x10DE}
    if not ids or ids != {0x20B5}:
        raise VbiosApplyError("NVIDIA PCIR entries are absent or not exclusively A100 80GB PCIe")
    return {"schema": "170hx-xray-a100-vbios-candidate-v1",
            "sha256": digest, "bytes": len(data), "nvidia_pcir_device_ids": ["0x20b5"],
            "reference_filename": KNOWN_A100_80G_FILENAME,
            "source": "console 2.0 VBIOS command model and CiMP A100 PCIe route",
            "flash_authorized": False}


def flash_a100_vbios(*, bdf: str, rom: bytes, nvflash_path: str,
                     nvflash_sha256: str, expected_subsystem: int,
                     expected_current_rom_sha256: str,
                     expected_physical_path: str, output_dir: Path,
                     confirm: str, spi_recovery_record: Path,
                     allow_overridesub: bool = False,
                     allow_nopowerchk: bool = False,
                     allow_downgrade: bool = False,
                     interactive_confirm: Callable[[str], bool] | None = None,
                     runner: Callable[..., Any] | None = None,
                     sysfs_root: Path = Path("/sys/bus/pci/devices"),
                     proc_modules_path: Path = Path("/proc/modules"),
                     sys_module_root: Path = Path("/sys/module"),
                     lock_path: Path = LIVE_HOST_LOCK,
                     expected_rom_sha256: str = KNOWN_A100_80G_ROM_SHA256,
                     allow_test_digest: bool = False) -> dict[str, Any]:
    """Flash one ROM after double backups; never retry uncertain writes."""
    review = inspect_a100_pcie_rom(rom, expected_sha256=expected_rom_sha256,
                                   allow_test_digest=allow_test_digest)
    digest = review["sha256"]
    if confirm != f"FLASH-VBIOS:{bdf.lower()}:{digest}":
        raise VbiosApplyError("exact BDF and ROM digest confirmation is required")
    if type(expected_subsystem) is not int or not 0 <= expected_subsystem <= 0xFFFF:
        raise VbiosApplyError("expected subsystem device must be a 16-bit integer")
    if spi_recovery_record.is_symlink() or not spi_recovery_record.is_file():
        raise VbiosApplyError("external SPI recovery record is required")
    try:
        recovery_bytes = spi_recovery_record.read_bytes()
        recovery = json.loads(recovery_bytes)
    except (OSError, ValueError) as exc:
        raise VbiosApplyError("SPI recovery record is unreadable") from exc
    if (recovery.get("bdf") != bdf.lower() or
            recovery.get("rom_sha256") != digest or
            recovery.get("external_spi_programmer_ready") is not True or
            recovery.get("verified_factory_spi_backup") is not True):
        raise VbiosApplyError("SPI recovery record is not bound to this card and ROM")
    source_binary = shutil.which(nvflash_path)
    if not source_binary:
        raise VbiosApplyError("NVFlash is unavailable")
    source_binary = str(Path(source_binary).resolve())
    if not Path(source_binary).is_file():
        raise VbiosApplyError("NVFlash is not a regular file")
    binary_bytes = Path(source_binary).read_bytes()
    if _sha(binary_bytes) != nvflash_sha256:
        raise VbiosApplyError("NVFlash bytes differ from pinned digest")
    with _host_lock(lock_path):
        identity = _read_pci_identity(bdf, sysfs_root, frozenset((0x20B5,)))
        if (identity["subsystem_device"] != expected_subsystem or
                str((sysfs_root / bdf.lower()).resolve()) != expected_physical_path):
            raise VbiosApplyError("live A100 identity or physical path differs")
        _check_nvidia_modules(proc_modules_path, sys_module_root)
        directory = _private_empty_dir(output_dir)
        _exclusive_bytes(directory / "nvflash.pinned", binary_bytes)
        (directory / "nvflash.pinned").chmod(0o700)
        executable = str(directory / "nvflash.pinned")
        _exclusive_bytes(directory / "candidate.rom", rom)
        _exclusive_bytes(directory / "spi-recovery-record.json", recovery_bytes)
        journal = directory / "journal.jsonl"
        _journal(journal, "preflight", pci=identity, rom_sha256=digest,
                 nvflash_sha256=nvflash_sha256,
                 spi_record_sha256=_sha(recovery_bytes),
                 expected_current_rom_sha256=expected_current_rom_sha256,
                 physical_path=expected_physical_path)
        invoke = runner or subprocess.run

        def backup_invoke(argv: list[str], **kwargs: Any) -> Any:
            _journal(journal, "backup-command-begun", command=argv)
            completed = invoke(argv, **kwargs)
            _journal(journal, "backup-command-returned", returncode=completed.returncode)
            return completed

        backup = capture_nvflash_card(
            bdf, directory / "exports", executable,
            card_identity={"bdf": identity["bdf"], "pci_identity": identity},
            sysfs_root=sysfs_root, proc_modules_path=proc_modules_path,
            sys_module_root=sys_module_root, runner=backup_invoke,
            allowed_devices=frozenset((0x20B5,)),
        )
        if backup["status"] != "complete":
            _journal(journal, "refused", reason="fresh IFR/VBIOS double backup incomplete")
            raise VbiosApplyError("fresh double backup is incomplete")
        if _sha((directory / "exports" / "original.rom").read_bytes()) != expected_current_rom_sha256:
            _journal(journal, "refused", reason="fresh VBIOS differs from expected source")
            raise VbiosApplyError("fresh VBIOS differs from expected current ROM")
        if (_read_pci_identity(bdf, sysfs_root, frozenset((0x20B5,))) != identity
                or _sha(Path(executable).read_bytes()) != nvflash_sha256):
            _journal(journal, "refused", reason="card or tool changed")
            raise VbiosApplyError("card or tool changed before flash")
        if not (interactive_confirm or _tty_confirm)(
                f"Flash A100 PCIe VBIOS SHA-256 {digest} on {bdf.lower()}? "
                "An external SPI recovery setup is required."):
            _journal(journal, "refused", reason="interactive confirmation declined")
            raise VbiosApplyError("interactive TTY confirmation was not granted")
        options = ["--auto"]
        if allow_overridesub:
            options.append("--overridesub")
        if allow_nopowerchk:
            options.append("--nopowerchk")
        if allow_downgrade:
            options.append("--allowdowngrade")
        command = [executable, f"--pcisegbus={bdf.lower()}", *options,
                   str(directory / "candidate.rom")]
        _journal(journal, "vbios-flash-command-begun", command=command)
        try:
            completed = invoke(command, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=300, check=False)
            output = completed.stdout or b""
            if isinstance(output, str):
                output = output.encode("utf-8", "replace")
            _exclusive_bytes(directory / "flash.log", output)
            _journal(journal, "vbios-flash-command-returned", returncode=completed.returncode,
                     log_sha256=_sha(output))
            if completed.returncode:
                raise VbiosApplyError("NVFlash returned nonzero after possible SPI write")
        except (OSError, subprocess.TimeoutExpired, VbiosApplyError) as exc:
            _journal(journal, "poisoned", reason=str(exc))
            raise VbiosApplyError("VBIOS flash outcome uncertain; do not retry") from exc
        readback = directory / "readback.rom"
        _journal(journal, "vbios-readback-command-begun")
        try:
            completed = invoke([executable, f"--pcisegbus={bdf.lower()}",
                                "--save", str(readback)],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=120, check=False)
            if completed.returncode or not readback.is_file() or readback.is_symlink():
                raise VbiosApplyError("NVFlash VBIOS readback failed")
            observed = readback.read_bytes()
            if observed != rom:
                raise VbiosApplyError("VBIOS readback differs byte-for-byte")
        except (OSError, subprocess.TimeoutExpired, VbiosApplyError) as exc:
            _journal(journal, "poisoned", reason=str(exc))
            raise VbiosApplyError("VBIOS readback uncertain; do not retry") from exc
        try:
            if (_read_pci_identity(bdf, sysfs_root, frozenset((0x20B5,))) != identity
                    or _sha(Path(executable).read_bytes()) != nvflash_sha256):
                raise VbiosApplyError("card or tool changed after readback")
            _check_nvidia_modules(proc_modules_path, sys_module_root)
        except (OSError, VbiosApplyError, BackupBlocked) as exc:
            _journal(journal, "poisoned", reason=str(exc))
            raise VbiosApplyError("post-readback identity is uncertain") from exc
        _journal(journal, "vbios-readback-verified", readback_sha256=_sha(observed))
        report = {"schema": "170hx-xray-a100-vbios-flash-v1", "bdf": bdf.lower(),
                  "rom_sha256": digest, "reference_filename": KNOWN_A100_80G_FILENAME,
                  "backup_manifest": str(directory / "exports" / "manifest.json"),
                  "readback_sha256": _sha(observed), "journal": str(journal),
                  "status": "verified-readback; cold-boot-and-functional-validation-pending",
                  "external_spi_recovery_required": True}
        _exclusive_bytes(directory / "result.json",
                         (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())
        return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Known-digest A100 80GB PCIe VBIOS flash")
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--bdf", required=True)
    parser.add_argument("--expected-subsystem", type=lambda s: int(s, 0), required=True)
    parser.add_argument("--expected-physical-path", required=True)
    parser.add_argument("--nvflash", required=True)
    parser.add_argument("--nvflash-sha256", required=True)
    parser.add_argument("--expected-current-rom-sha256", required=True)
    parser.add_argument("--spi-recovery-record", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--allow-overridesub", action="store_true")
    parser.add_argument("--allow-nopowerchk", action="store_true")
    parser.add_argument("--allow-downgrade", action="store_true")
    parser.add_argument("--confirm", required=True)
    args = parser.parse_args(argv)
    try:
        result = flash_a100_vbios(
            bdf=args.bdf, rom=args.rom.read_bytes(), nvflash_path=args.nvflash,
            nvflash_sha256=args.nvflash_sha256,
            expected_current_rom_sha256=args.expected_current_rom_sha256,
            expected_subsystem=args.expected_subsystem,
            expected_physical_path=args.expected_physical_path,
            output_dir=args.output_dir, confirm=args.confirm,
            spi_recovery_record=args.spi_recovery_record,
            allow_overridesub=args.allow_overridesub,
            allow_nopowerchk=args.allow_nopowerchk,
            allow_downgrade=args.allow_downgrade,
        )
    except (VbiosApplyError, OSError, ValueError) as exc:
        parser.exit(2, f"refused: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
