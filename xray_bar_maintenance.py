#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Experimental, exact-card PCI BAR1 resize under an unloaded-driver gate.

This changes only one card's Resizable BAR control and asks the PCI core to
enumerate that card again. It never writes upstream bridge windows or binds a
driver. An incomplete transaction stays marked uncertain for cold recovery.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import struct
import time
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
from xray_inforom_backup import _check_nvidia_modules, _read_pci_identity

GA100_IDS = frozenset((0x20C2, 0x20B5, 0x2082, 0x20F1))


class BarResizeError(InfoRomApplyError):
    """The BAR1 transaction was refused or became uncertain."""


def _u32(data: bytes, pos: int) -> int:
    if pos < 0 or pos + 4 > len(data):
        raise BarResizeError("PCI configuration space is truncated")
    return struct.unpack_from("<I", data, pos)[0]


def review_rebar(config: bytes) -> dict[str, Any]:
    """Decode the BAR1 resizable-BAR extended capability, without writes."""
    if not isinstance(config, bytes) or len(config) < 0x104:
        raise BarResizeError("complete PCI extended configuration is required")
    pos = 0x100
    visited: set[int] = set()
    while pos:
        if pos in visited or pos % 4 or pos < 0x100 or pos + 12 > len(config):
            raise BarResizeError("PCI extended-capability chain is invalid")
        visited.add(pos)
        header = _u32(config, pos)
        if header == 0xFFFFFFFF:
            raise BarResizeError("PCI configuration is inaccessible")
        if header & 0xFFFF == 0x15:
            # Linux PCI_REBAR_CTRL_NBAR_MASK=0xE0, SHIFT=5: bits 7:5.
            count = (_u32(config, pos + 8) >> 5) & 7
            if count == 0:
                raise BarResizeError("Resizable BAR capability has no entries")
            for index in range(count):
                base = pos + 4 + 8 * index
                control = _u32(config, base + 4)
                if control & 7 == 1:
                    mask = _u32(config, base) >> 4
                    sizes = [code for code in range(28) if mask & (1 << code)]
                    current = (control >> 8) & 0x1F
                    if not sizes or current not in sizes:
                        raise BarResizeError("BAR1 current size disagrees with supported sizes")
                    return {
                        "schema": "170hx-xray-bar1-capability-v1",
                        "capability_offset": pos,
                        "control_offset": base + 4,
                        "control_value": control,
                        "supported_codes_log2_mib": sizes,
                        "current_code_log2_mib": current,
                        "current_gib": (1 << current) / 1024,
                        "configuration_sha256": hashlib.sha256(config).hexdigest(),
                    }
            raise BarResizeError("Resizable BAR capability has no BAR1 entry")
        nxt = (header >> 20) & 0xFFF
        if nxt and (nxt <= pos or nxt >= len(config)):
            raise BarResizeError("PCI extended-capability next pointer is invalid")
        pos = nxt
    raise BarResizeError("BAR1 resizable capability is absent")


def _all_nvidia_unbound(sysfs_root: Path) -> None:
    try:
        devices = list(sysfs_root.iterdir())
    except OSError as exc:
        raise BarResizeError("PCI device inventory is unavailable") from exc
    for path in devices:
        try:
            vendor = int((path / "vendor").read_text().strip(), 16)
        except (OSError, ValueError) as exc:
            raise BarResizeError(
                f"PCI vendor inventory is incomplete at {path.name}"
            ) from exc
        if vendor == 0x10DE and (path / "driver").is_symlink():
            raise BarResizeError("another NVIDIA function is driver-bound")


def _resource_placed(data: str, target_code: int) -> bool:
    try:
        lines = [line.split() for line in data.splitlines()]
        if len(lines) < 2 or any(len(lines[index]) < 2 for index in (0, 1)):
            return False
        bar0_start, bar0_end = (int(value, 16) for value in lines[0][:2])
        bar1_start, bar1_end = (int(value, 16) for value in lines[1][:2])
        return (bar0_start != 0 and bar0_end >= bar0_start and
                bar1_start != 0 and bar1_end >= bar1_start and
                bar1_end - bar1_start + 1 == 1 << (20 + target_code))
    except ValueError:
        return False


def resize_bar1(*, bdf: str, expected_device: int, expected_subsystem: int,
                expected_physical_path: str, expected_config_sha256: str,
                expected_current_code: int, target_code: int,
                output_dir: Path, confirm: str,
                sysfs_root: Path = Path("/sys/bus/pci/devices"),
                proc_modules_path: Path = Path("/proc/modules"),
                sys_module_root: Path = Path("/sys/module"),
                lock_path: Path = LIVE_HOST_LOCK,
                interactive_confirm: Callable[[str], bool] | None = None,
                sleeper: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Run one BAR1 resize; a lost card or failed readback is never retried."""
    if confirm != f"RESIZE-BAR1:{bdf.lower()}:{target_code}:{expected_config_sha256}":
        raise BarResizeError("exact card, target and configuration digest confirmation is required")
    if type(target_code) is not int or type(expected_current_code) is not int:
        raise BarResizeError("BAR size codes must be integers")
    with _host_lock(lock_path):
        identity = _read_pci_identity(bdf, sysfs_root, GA100_IDS)
        if (identity["device"], identity["subsystem_device"]) != (
                expected_device, expected_subsystem):
            raise BarResizeError("live PCI identity differs from expected card")
        _check_nvidia_modules(proc_modules_path, sys_module_root)
        _all_nvidia_unbound(sysfs_root)
        device = sysfs_root / bdf.lower()
        if str(device.resolve()) != expected_physical_path:
            raise BarResizeError("physical PCI path changed since plan")
        config_path = device / "config"
        if config_path.is_symlink():
            raise BarResizeError("PCI config leaf must not be a symlink")
        pre_config = config_path.read_bytes()
        decoded = review_rebar(pre_config)
        if (decoded["configuration_sha256"] != expected_config_sha256
                or decoded["current_code_log2_mib"] != expected_current_code
                or target_code not in decoded["supported_codes_log2_mib"]
                or target_code == expected_current_code):
            raise BarResizeError("BAR size proposal differs from exact-current capability")
        autoprobe = sysfs_root.parent / "drivers_autoprobe"
        rescan = sysfs_root.parent / "rescan"
        if not autoprobe.is_file() or autoprobe.read_text().strip() not in ("0", "1"):
            raise BarResizeError("PCI drivers_autoprobe state is unavailable")
        if not rescan.is_file() or not (device / "remove").is_file():
            raise BarResizeError("PCI remove/rescan controls are unavailable")
        original_autoprobe = autoprobe.read_text().strip()
        prior_resource = (device / "resource").read_text()
        directory = _private_empty_dir(output_dir)
        _exclusive_bytes(directory / "pre-config.bin", pre_config)
        _exclusive_bytes(directory / "pre-resource.txt", prior_resource.encode())
        journal = directory / "journal.jsonl"
        _journal(journal, "preflight", bdf=identity["bdf"], pci=identity,
                 physical_path=expected_physical_path,
                 config_sha256=expected_config_sha256,
                 current_code=expected_current_code, target_code=target_code)
        if not (interactive_confirm or _tty_confirm)(
                f"Resize BAR1 on {bdf.lower()} from code {expected_current_code} "
                f"to {target_code}; PCI remove/rescan may lose the card?"):
            _journal(journal, "refused", reason="interactive confirmation declined")
            raise BarResizeError("interactive TTY confirmation was not granted")
        if (_read_pci_identity(bdf, sysfs_root, GA100_IDS) != identity
                or config_path.read_bytes() != pre_config):
            _journal(journal, "refused", reason="card changed before write")
            raise BarResizeError("PCI identity or config changed before write")
        _check_nvidia_modules(proc_modules_path, sys_module_root)
        _all_nvidia_unbound(sysfs_root)
        _journal(journal, "autoprobe-disable-begun", old=original_autoprobe)
        if autoprobe.write_text("0") != 1:
            _journal(journal, "poisoned", reason="PCI autoprobe disable was a short write")
            raise BarResizeError("PCI autoprobe disable outcome is uncertain")
        _journal(journal, "autoprobe-disabled")
        fd = os.open(config_path, os.O_RDWR | getattr(os, "O_SYNC", 0) |
                     getattr(os, "O_NOFOLLOW", 0))
        try:
            metadata = os.fstat(fd)
            if not stat.S_ISREG(metadata.st_mode):
                raise BarResizeError("PCI config is not a regular sysfs file")
            command = os.pread(fd, 2, 4)
            control_offset = decoded["control_offset"]
            control_raw = os.pread(fd, 4, control_offset)
            if len(command) != 2 or len(control_raw) != 4:
                raise BarResizeError("PCI config changed during preflight")
            control = int.from_bytes(control_raw, "little")
            if control != decoded["control_value"]:
                raise BarResizeError("BAR control changed before write")
            _journal(journal, "pci-command-disable-begun", old=command.hex())
            if os.pwrite(fd, (int.from_bytes(command, "little") & ~0x6).to_bytes(2, "little"), 4) != 2:
                raise BarResizeError("PCI command disable was a short write")
            _journal(journal, "bar-control-write-begun", offset=control_offset)
            target_control = (control & ~0x1F00) | target_code << 8
            if os.pwrite(fd, target_control.to_bytes(4, "little"), control_offset) != 4:
                raise BarResizeError("BAR control was a short write")
            actual = os.pread(fd, 4, control_offset)
            if actual != target_control.to_bytes(4, "little"):
                raise BarResizeError("BAR control readback differs after write")
            _journal(journal, "bar-control-readback", control=target_control)
        except (OSError, BarResizeError) as exc:
            _journal(journal, "poisoned", reason=str(exc))
            raise BarResizeError("BAR control outcome uncertain; cold recovery required") from exc
        finally:
            os.close(fd)
        try:
            _journal(journal, "pci-remove-begun", bdf=bdf.lower())
            if (device / "remove").write_text("1") != 1:
                raise BarResizeError("PCI remove was a short write")
            sleeper(0.5)
            _journal(journal, "pci-rescan-begun")
            if rescan.write_text("1") != 1:
                raise BarResizeError("PCI rescan was a short write")
            sleeper(1.0)
            if not device.exists() or not (device / "resource").is_file():
                raise BarResizeError("card did not return after PCI rescan")
            after = _read_pci_identity(bdf, sysfs_root, GA100_IDS)
            observed = review_rebar(config_path.read_bytes())
            resource = (device / "resource").read_text()
            if (after != identity or observed["current_code_log2_mib"] != target_code
                    or not _resource_placed(resource, target_code)):
                raise BarResizeError("post-rescan identity, BAR code or resources differ")
            _exclusive_bytes(directory / "post-config.bin", config_path.read_bytes())
            _exclusive_bytes(directory / "post-resource.txt", resource.encode())
            _journal(journal, "post-rescan-verified", pci=after,
                     bar1_code=target_code)
        except (OSError, BarResizeError) as exc:
            _journal(journal, "poisoned", reason=str(exc),
                     autoprobe_state="held-off")
            raise BarResizeError("PCI rescan outcome uncertain; no automatic retry") from exc
        if autoprobe.write_text(original_autoprobe) != len(original_autoprobe):
            _journal(journal, "poisoned", reason="PCI autoprobe restore was a short write")
            raise BarResizeError("PCI autoprobe restoration is uncertain")
        _journal(journal, "autoprobe-restored", value=original_autoprobe)
        report = {"schema": "170hx-xray-bar1-resize-v1", "bdf": bdf.lower(),
                  "pre_config_sha256": expected_config_sha256,
                  "post_config_sha256": observed["configuration_sha256"],
                  "bar1_code_log2_mib": target_code,
                  "status": "resized-and-resource-placed; bridge-routing-unproven",
                  "journal": str(journal), "driver_bound": False}
        _exclusive_bytes(directory / "result.json",
                         (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())
        return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exact-card BAR1 capability and resize")
    sub = parser.add_subparsers(dest="action", required=True)
    review = sub.add_parser("review")
    review.add_argument("--config", type=Path, required=True)
    resize = sub.add_parser("resize")
    resize.add_argument("--bdf", required=True)
    resize.add_argument("--expected-device", type=lambda s: int(s, 0), required=True)
    resize.add_argument("--expected-subsystem", type=lambda s: int(s, 0), required=True)
    resize.add_argument("--expected-physical-path", required=True)
    resize.add_argument("--expected-config-sha256", required=True)
    resize.add_argument("--expected-current-code", type=int, required=True)
    resize.add_argument("--target-code", type=int, required=True)
    resize.add_argument("--output-dir", type=Path, required=True)
    resize.add_argument("--confirm", required=True)
    args = parser.parse_args(argv)
    try:
        result = (review_rebar(args.config.read_bytes()) if args.action == "review"
                  else resize_bar1(
                      bdf=args.bdf, expected_device=args.expected_device,
                      expected_subsystem=args.expected_subsystem,
                      expected_physical_path=args.expected_physical_path,
                      expected_config_sha256=args.expected_config_sha256,
                      expected_current_code=args.expected_current_code,
                      target_code=args.target_code, output_dir=args.output_dir,
                      confirm=args.confirm,
                  ))
    except (BarResizeError, OSError, ValueError) as exc:
        parser.exit(2, f"refused: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
