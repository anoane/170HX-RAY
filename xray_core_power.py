#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exact-card driver-mediated GA100 core/power controls.

This module uses NVML rather than direct userspace BAR0 stores. A successful
NVML call is a driver acknowledgement, not a measured frequency or stability
result. Direct memory-PLL and VBIOS registry override routes are distinct.
"""

from __future__ import annotations

import argparse
import ctypes as C
import hashlib
import json
import re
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

_BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\Z")
_DRIVER_VERSION = re.compile(r"([0-9]+)(?:\.[0-9]+)+\Z")
GA100_IDS = frozenset((0x20C2, 0x20B5, 0x2082, 0x20F1))
MIN_OC_OVERRIDE_DRIVER_MAJOR = 615


class CorePowerError(InfoRomApplyError):
    """The core/power action was refused or became uncertain."""


class _ClockOffset(C.Structure):
    _fields_ = [("version", C.c_uint), ("type", C.c_uint),
                ("pstate", C.c_uint), ("cur", C.c_int),
                ("minimum", C.c_int), ("maximum", C.c_int)]


class NvmlDriver:
    """Small typed NVML transport opened only after the driver gate."""

    def __init__(self, path: Path):
        self.library = C.CDLL(str(path))
        self.library.nvmlInit_v2.restype = C.c_int
        self.library.nvmlShutdown.restype = C.c_int
        self.library.nvmlDeviceGetHandleByPciBusId_v2.argtypes = [
            C.c_char_p, C.POINTER(C.c_void_p)]
        self.library.nvmlDeviceGetHandleByPciBusId_v2.restype = C.c_int
        self.library.nvmlDeviceGetUUID.argtypes = [C.c_void_p, C.c_void_p, C.c_uint]
        self.library.nvmlDeviceGetUUID.restype = C.c_int
        self.library.nvmlDeviceGetPowerManagementLimit.argtypes = [
            C.c_void_p, C.POINTER(C.c_uint)]
        self.library.nvmlDeviceGetPowerManagementLimit.restype = C.c_int
        self.library.nvmlDeviceGetPowerManagementLimitConstraints.argtypes = [
            C.c_void_p, C.POINTER(C.c_uint), C.POINTER(C.c_uint)]
        self.library.nvmlDeviceGetPowerManagementLimitConstraints.restype = C.c_int
        self.library.nvmlDeviceSetPowerManagementLimit.argtypes = [C.c_void_p, C.c_uint]
        self.library.nvmlDeviceSetPowerManagementLimit.restype = C.c_int
        self.library.nvmlDeviceGetMaxClockInfo.argtypes = [
            C.c_void_p, C.c_uint, C.POINTER(C.c_uint)]
        self.library.nvmlDeviceGetMaxClockInfo.restype = C.c_int
        self.library.nvmlDeviceGetClockInfo.argtypes = [
            C.c_void_p, C.c_uint, C.POINTER(C.c_uint)]
        self.library.nvmlDeviceGetClockInfo.restype = C.c_int
        self.library.nvmlDeviceSetGpuLockedClocks.argtypes = [
            C.c_void_p, C.c_uint, C.c_uint]
        self.library.nvmlDeviceSetGpuLockedClocks.restype = C.c_int
        self.library.nvmlDeviceResetGpuLockedClocks.argtypes = [C.c_void_p]
        self.library.nvmlDeviceResetGpuLockedClocks.restype = C.c_int
        if self.library.nvmlInit_v2():
            raise CorePowerError("NVML initialization failed")
        self.handle: C.c_void_p | None = None

    def close(self) -> None:
        self.library.nvmlShutdown()

    def card(self, bdf: str) -> None:
        handle = C.c_void_p()
        if self.library.nvmlDeviceGetHandleByPciBusId_v2(bdf.encode(), C.byref(handle)):
            raise CorePowerError("NVML cannot bind the exact PCI BDF")
        self.handle = handle

    def _handle(self) -> C.c_void_p:
        if self.handle is None:
            raise CorePowerError("NVML card is not selected")
        return self.handle

    def uuid(self) -> str:
        buf = C.create_string_buffer(96)
        if self.library.nvmlDeviceGetUUID(self._handle(), buf, len(buf)):
            raise CorePowerError("NVML GPU UUID is unavailable")
        return buf.value.decode("ascii")

    def driver_version(self) -> str:
        """Version of the loaded driver as observed through NVML."""
        get = getattr(self.library, "nvmlSystemGetDriverVersion", None)
        if get is None:
            raise CorePowerError("NVML loaded-driver version API is unavailable")
        get.argtypes = [C.c_void_p, C.c_uint]
        get.restype = C.c_int
        buf = C.create_string_buffer(96)
        if get(buf, len(buf)):
            raise CorePowerError("NVML loaded-driver version is unavailable")
        try:
            return buf.value.decode("ascii")
        except UnicodeDecodeError as exc:
            raise CorePowerError("NVML loaded-driver version is not ASCII") from exc

    def power_limit(self) -> int:
        value = C.c_uint()
        if self.library.nvmlDeviceGetPowerManagementLimit(self._handle(), C.byref(value)):
            raise CorePowerError("NVML power limit is unavailable")
        return value.value

    def power_range(self) -> tuple[int, int]:
        low, high = C.c_uint(), C.c_uint()
        if self.library.nvmlDeviceGetPowerManagementLimitConstraints(
                self._handle(), C.byref(low), C.byref(high)):
            raise CorePowerError("NVML power range is unavailable")
        return low.value, high.value

    def max_core_clock(self) -> int:
        value = C.c_uint()
        if self.library.nvmlDeviceGetMaxClockInfo(self._handle(), 1, C.byref(value)):
            raise CorePowerError("NVML maximum core clock is unavailable")
        return value.value

    def current_core_clock(self) -> int | None:
        value = C.c_uint()
        if self.library.nvmlDeviceGetClockInfo(self._handle(), 1, C.byref(value)):
            return None
        return value.value

    def offset(self) -> tuple[int, int, int] | None:
        if C.sizeof(_ClockOffset) != 24:
            return None
        get = getattr(self.library, "nvmlDeviceGetClockOffsets", None)
        if get is None:
            return None
        get.argtypes = [C.c_void_p, C.POINTER(_ClockOffset)]
        get.restype = C.c_int
        record = _ClockOffset(C.sizeof(_ClockOffset) | (1 << 24), 0, 0)
        if get(self._handle(), C.byref(record)):
            return None
        return record.cur, record.minimum, record.maximum

    def set_clock(self, max_mhz: int) -> None:
        if max_mhz:
            rc = self.library.nvmlDeviceSetGpuLockedClocks(self._handle(), 210, max_mhz)
        else:
            rc = self.library.nvmlDeviceResetGpuLockedClocks(self._handle())
        if rc:
            raise CorePowerError("NVML refused the core clock limit")

    def set_power(self, milliwatts: int) -> None:
        if self.library.nvmlDeviceSetPowerManagementLimit(self._handle(), milliwatts):
            raise CorePowerError("NVML refused the power limit")

    def set_offset(self, mhz: int) -> None:
        if C.sizeof(_ClockOffset) != 24:
            raise CorePowerError("NVML clock-offset ABI size is unsupported")
        put = getattr(self.library, "nvmlDeviceSetClockOffsets", None)
        if put is None:
            raise CorePowerError("NVML core offset API is unavailable")
        put.argtypes = [C.c_void_p, C.POINTER(_ClockOffset)]
        put.restype = C.c_int
        record = _ClockOffset(C.sizeof(_ClockOffset) | (1 << 24), 0, 0, mhz)
        if put(self._handle(), C.byref(record)):
            raise CorePowerError("NVML refused the core offset")


def _pci_identity(bdf: str, root: Path) -> dict[str, Any]:
    if not _BDF.fullmatch(bdf):
        raise CorePowerError("canonical full BDF is required")
    device = root / bdf
    try:
        values = {name: int((device / name).read_text().strip(), 16)
                  for name in ("vendor", "device", "subsystem_device")}
    except (OSError, ValueError) as exc:
        raise CorePowerError("PCI identity is unavailable") from exc
    if values["vendor"] != 0x10DE or values["device"] not in GA100_IDS:
        raise CorePowerError("target is outside the reviewed GA100 PCI IDs")
    if not (device / "driver").is_symlink():
        raise CorePowerError("NVIDIA driver must be bound for NVML controls")
    if (device / "driver").resolve().name != "nvidia":
        raise CorePowerError("the bound driver is not nvidia")
    return {"bdf": bdf, **values, "physical_path": str(device.resolve())}


def _driver_major(version: Any) -> int | None:
    """Parse a full numeric NVIDIA version; unknown forms never pass a gate."""
    if not isinstance(version, str):
        return None
    match = _DRIVER_VERSION.fullmatch(version)
    return int(match.group(1)) if match else None


def apply_core_power(*, bdf: str, expected_uuid: str,
                     expected_device: int, expected_subsystem: int,
                     expected_physical_path: str,
                     nvml_path: Path, nvml_sha256: str,
                     power_watts: int, core_max_mhz: int, offset_mhz: int | None,
                     output_dir: Path, confirm: str,
                     sysfs_root: Path = Path("/sys/bus/pci/devices"),
                     sys_module_root: Path = Path("/sys/module"),
                     lock_path: Path = LIVE_HOST_LOCK,
                     interactive_confirm: Callable[[str], bool] | None = None,
                     backend_factory: Callable[[Path], Any] = NvmlDriver) -> dict[str, Any]:
    """Apply one volatile profile; journal before each driver command."""
    if not expected_uuid or len(expected_uuid) > 128:
        raise CorePowerError("an exact GPU UUID is required")
    profile = (f"CORE-POWER:{bdf}:{expected_uuid}:{power_watts}:"
               f"{core_max_mhz}:{offset_mhz}:{nvml_sha256}")
    if confirm != profile:
        raise CorePowerError("exact card and profile confirmation is required")
    if (type(power_watts) is not int or type(core_max_mhz) is not int
            or (offset_mhz is not None and type(offset_mhz) is not int)):
        raise CorePowerError("profile values must be integers")
    if not (0 <= core_max_mhz <= 3000 and
            (offset_mhz is None or 0 <= offset_mhz <= 450) and
            1 <= power_watts <= 500):
        raise CorePowerError("profile is outside conservative bounds")
    if nvml_path.is_symlink() or not nvml_path.is_file():
        raise CorePowerError("NVML library must be a regular exact path")
    library_bytes = nvml_path.read_bytes()
    if hashlib.sha256(library_bytes).hexdigest() != nvml_sha256:
        raise CorePowerError("NVML library bytes differ from pinned digest")
    with _host_lock(lock_path):
        identity = _pci_identity(bdf, sysfs_root)
        if ((identity["device"], identity["subsystem_device"], identity["physical_path"])
                != (expected_device, expected_subsystem, expected_physical_path)):
            raise CorePowerError("PCI card differs from profile identity")
        if not (sys_module_root / "nvidia").is_dir():
            raise CorePowerError("NVIDIA driver module is not loaded")
        directory = _private_empty_dir(output_dir)
        # Load the exact approved library bytes from a private file. The
        # original path can change between the digest check and dlopen().
        pinned_nvml = directory / "libnvidia-ml.pinned.so.1"
        _exclusive_bytes(pinned_nvml, library_bytes)
        pinned_nvml.chmod(0o500)
        if hashlib.sha256(pinned_nvml.read_bytes()).hexdigest() != nvml_sha256:
            raise CorePowerError("private NVML copy differs from pinned digest")
        journal = directory / "journal.jsonl"
        _journal(journal, "preflight", pci=identity, uuid=expected_uuid,
                 nvml_sha256=nvml_sha256, nvml_loaded_path=str(pinned_nvml),
                 power_watts=power_watts,
                 core_max_mhz=core_max_mhz, offset_mhz=offset_mhz)
        try:
            backend = backend_factory(pinned_nvml)
        except (CorePowerError, OSError) as exc:
            _journal(journal, "refused", reason=str(exc))
            raise
        commands_started: list[str] = []
        try:
            backend.card(bdf)
            if backend.uuid() != expected_uuid:
                raise CorePowerError("NVML UUID differs from exact-card profile")
            try:
                driver_version = backend.driver_version()
            except (CorePowerError, AttributeError) as exc:
                if offset_mhz is not None:
                    raise CorePowerError(
                        "core offset requires a verified loaded NVIDIA driver "
                        f"version >= {MIN_OC_OVERRIDE_DRIVER_MAJOR}"
                    ) from exc
                driver_version = ""
            driver_major = _driver_major(driver_version)
            offset_gate_passed = (
                offset_mhz is None
                or driver_major is not None
                and driver_major >= MIN_OC_OVERRIDE_DRIVER_MAJOR
            )
            _journal(journal, "loaded-driver-version-checked",
                     driver_version=driver_version, driver_major=driver_major,
                     offset_gate_passed=offset_gate_passed)
            if not offset_gate_passed:
                raise CorePowerError(
                    "core offset requires a verified loaded NVIDIA driver "
                    f"version >= {MIN_OC_OVERRIDE_DRIVER_MAJOR}; observed {driver_version!r}"
                )
            current_power = backend.power_limit()
            current_clock = backend.current_core_clock()
            low, high = backend.power_range()
            max_core = backend.max_core_clock()
            current_offset = backend.offset()
            if not low <= power_watts * 1000 <= high:
                raise CorePowerError("power target is outside live NVML limits")
            # A newly applied offset can raise the driver's reported maximum.
            # The additive bound is only a preflight hypothesis: query NVML
            # again after the offset before asking for the higher clock.
            post_offset_bound = max_core
            if offset_mhz is not None and current_offset is not None:
                post_offset_bound = max_core - current_offset[0] + offset_mhz
            if core_max_mhz and not 210 <= core_max_mhz <= post_offset_bound:
                raise CorePowerError("core clock target is outside the offset-adjusted NVML bound")
            if (offset_mhz is not None and
                    (current_offset is None or offset_mhz > current_offset[2]
                     or offset_mhz < max(0, current_offset[1]))):
                raise CorePowerError("offset target is unsupported on this driver/card")
            _exclusive_bytes(directory / "baseline.json", (
                json.dumps({"pci": identity, "uuid": expected_uuid,
                            "power_limit_mw": current_power,
                            "current_core_mhz": current_clock,
                            "locked_clock_bounds": "NVML exact readback unavailable",
                            "offset": current_offset,
                            "loaded_driver_version": driver_version,
                            "power_range_mw": [low, high],
                            "max_core_mhz": max_core},
                           sort_keys=True, indent=2) + "\n").encode())
            if not (interactive_confirm or _tty_confirm)(
                    f"Apply power {power_watts} W, core max {core_max_mhz} MHz, "
                    f"offset {offset_mhz} MHz on {bdf} / {expected_uuid}?"):
                _journal(journal, "refused", reason="interactive confirmation declined")
                raise CorePowerError("interactive TTY confirmation was not granted")
            if (_pci_identity(bdf, sysfs_root) != identity
                    or backend.uuid() != expected_uuid
                    or hashlib.sha256(pinned_nvml.read_bytes()).hexdigest() != nvml_sha256):
                raise CorePowerError("card or NVML library changed before action")
            staged_core = min(core_max_mhz, max_core) if core_max_mhz else 0
            _journal(journal, "core-clock-command-begun", target_mhz=staged_core,
                     final_target_mhz=core_max_mhz)
            commands_started.append("core-clock")
            backend.set_clock(staged_core)
            _journal(journal, "core-clock-command-returned")
            _journal(journal, "power-command-begun", target_mw=power_watts * 1000)
            commands_started.append("power")
            backend.set_power(power_watts * 1000)
            if backend.power_limit() != power_watts * 1000:
                raise CorePowerError("power limit readback differs")
            _journal(journal, "power-command-verified")
            if offset_mhz is not None:
                _journal(journal, "offset-command-begun", target_mhz=offset_mhz)
                commands_started.append("offset")
                backend.set_offset(offset_mhz)
                final_offset = backend.offset()
                if final_offset is None or final_offset[0] != offset_mhz:
                    raise CorePowerError("offset readback differs")
                _journal(journal, "offset-command-verified")
            if core_max_mhz > max_core:
                observed_max = backend.max_core_clock()
                _journal(journal, "post-offset-max-read", observed_max_mhz=observed_max,
                         requested_mhz=core_max_mhz)
                if observed_max < core_max_mhz:
                    raise CorePowerError("NVML did not expose the requested post-offset maximum")
                if _pci_identity(bdf, sysfs_root) != identity or backend.uuid() != expected_uuid:
                    raise CorePowerError("card identity changed before final core-clock command")
                _journal(journal, "final-core-clock-command-begun",
                         target_mhz=core_max_mhz)
                commands_started.append("final-core-clock")
                backend.set_clock(core_max_mhz)
                _journal(journal, "final-core-clock-command-returned")
            if _pci_identity(bdf, sysfs_root) != identity or backend.uuid() != expected_uuid:
                raise CorePowerError("card identity changed after profile")
            post_clock = backend.current_core_clock()
        except (CorePowerError, OSError) as exc:
            _journal(journal, "partial-volatile-profile" if commands_started else "refused",
                     reason=str(exc), commands_started=commands_started,
                     automatic_rollback=False)
            raise
        finally:
            backend.close()
        report = {
            "schema": "170hx-xray-core-power-profile-v1",
            "bdf": bdf, "uuid": expected_uuid,
            "loaded_driver_version": driver_version,
            "previous_power_limit_mw": current_power,
            "applied_power_limit_mw": power_watts * 1000,
            "core_max_mhz_driver_ack": core_max_mhz,
            "core_locked_clock_readback": "unavailable; driver acknowledgement only",
            "current_core_mhz_before": current_clock,
            "current_core_mhz_after": post_clock,
            "core_offset_mhz_readback": offset_mhz,
            "frequency_measured_under_load": False,
            "status": "volatile-profile-driver-acknowledged; workload-validation-pending",
            "journal": str(journal),
        }
        _exclusive_bytes(directory / "result.json",
                         (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())
        return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exact-card volatile NVML clock/power profile")
    parser.add_argument("--bdf", required=True)
    parser.add_argument("--expected-uuid", required=True)
    parser.add_argument("--expected-device", type=lambda s: int(s, 0), required=True)
    parser.add_argument("--expected-subsystem", type=lambda s: int(s, 0), required=True)
    parser.add_argument("--expected-physical-path", required=True)
    parser.add_argument("--nvml-path", type=Path, required=True)
    parser.add_argument("--nvml-sha256", required=True)
    parser.add_argument("--power-watts", type=int, required=True)
    parser.add_argument("--core-max-mhz", type=int, required=True)
    parser.add_argument("--offset-mhz", type=int)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--confirm", required=True)
    args = parser.parse_args(argv)
    try:
        report = apply_core_power(
            bdf=args.bdf, expected_uuid=args.expected_uuid,
            expected_device=args.expected_device,
            expected_subsystem=args.expected_subsystem,
            expected_physical_path=args.expected_physical_path,
            nvml_path=args.nvml_path, nvml_sha256=args.nvml_sha256,
            power_watts=args.power_watts, core_max_mhz=args.core_max_mhz,
            offset_mhz=args.offset_mhz, output_dir=args.output_dir,
            confirm=args.confirm,
        )
    except (CorePowerError, OSError, ValueError) as exc:
        parser.exit(2, f"refused: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
