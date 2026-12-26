# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Card-bound, read-only NVFlash exports of InfoROM and VBIOS.

This module never flashes, unbinds a driver, or changes a PCI register itself.
NVFlash is an external program and its read command can perform operational
control writes. A live call therefore belongs to a maintenance semantic-read
level, never to passive or BAR-only observation.
"""

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_ACCESS_LEVEL = "semantic-read"
BACKUP_SCOPE = "nvflash-ifr-and-vbios-export"
# The 0x2080 glitch phenotype is intentionally excluded from external NVFlash
# reads. A held-state MAIN/RIR capture belongs to the separate semantic path.
DEFAULT_GA100_DEVICE_IDS = frozenset((0x20C2, 0x20B5))
_BDF = re.compile(r"^[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]$")
_IFR_MAX_BYTES = 0x20000
_IFR_DIRECTORY_SLOTS = tuple(range(14, 109, 5))
_GA100_ROM_MIN_BYTES = 0x40000


class BackupBlocked(RuntimeError):
    """The card or host is not in the required maintenance state."""


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _read_pci_identity(bdf, sysfs_root, allowed_devices):
    if not _BDF.fullmatch(bdf):
        raise BackupBlocked("a full domain:bus:device.function BDF is required")
    device = Path(sysfs_root) / bdf.lower()
    try:
        result = {
            "bdf": bdf.lower(),
            "vendor": int((device / "vendor").read_text().strip(), 16),
            "device": int((device / "device").read_text().strip(), 16),
            "subsystem_vendor": int(
                (device / "subsystem_vendor").read_text().strip(), 16
            ),
            "subsystem_device": int(
                (device / "subsystem_device").read_text().strip(), 16
            ),
        }
    except (OSError, ValueError) as exc:
        raise BackupBlocked(f"PCI identity is unavailable: {exc}") from exc
    if result["vendor"] != 0x10DE:
        raise BackupBlocked("target is not an NVIDIA PCI function")
    if result["device"] not in allowed_devices:
        raise BackupBlocked("target device ID is outside the validated GA100 allowlist")
    if (device / "driver").is_symlink():
        raise BackupBlocked("target is driver-bound; no automatic unbind is performed")
    return result


def _check_nvidia_modules(proc_modules_path, sys_module_root):
    try:
        names = {
            line.split()[0]
            for line in Path(proc_modules_path).read_text().splitlines()
            if line.split()
        }
    except OSError as exc:
        raise BackupBlocked(f"cannot inspect loaded modules: {exc}") from exc
    if (
        any(name == "nvidia" or name.startswith("nvidia_") for name in names)
        or (Path(sys_module_root) / "nvidia").exists()
    ):
        raise BackupBlocked(
            "NVIDIA kernel modules are loaded; no automatic unload is performed"
        )


def _check_expected_pci(before, card_identity):
    if not isinstance(card_identity, dict):
        raise BackupBlocked("card identity must be a mapping")
    if card_identity.get("bdf") not in (None, before["bdf"]):
        raise BackupBlocked("requested BDF differs from prior card observation")
    expected = card_identity.get("pci_identity")
    if expected is None:
        return
    if not isinstance(expected, dict):
        raise BackupBlocked("prior PCI identity must be a mapping")
    for field in ("vendor", "device", "subsystem_vendor", "subsystem_device"):
        if expected.get(field) is None:
            continue
        value = expected[field]
        try:
            if isinstance(value, bool):
                raise TypeError("boolean PCI identity")
            word = int(value, 16) if isinstance(value, str) else int(value)
        except (TypeError, ValueError) as exc:
            raise BackupBlocked(f"prior PCI {field} is invalid") from exc
        if word != before[field]:
            raise BackupBlocked(f"live PCI {field} differs from prior card observation")


def inspect_flat_ifr(data):
    """Inventory a native flat IFR while retaining *all* raw bytes separately.

    This is deliberately a structural parser, not an ECC/row-remap decoder.
    An unsupported export still remains useful as raw backup, but it must not
    be described as a verified InfoROM object inventory.
    """
    if not isinstance(data, bytes):
        raise TypeError("IFR data must be bytes")
    if not 112 <= len(data) <= _IFR_MAX_BYTES:
        raise ValueError("IFR size is outside the 112..131072-byte flat-export bound")
    if data[:8] != b"ROM\x01\x02\x70\x00\x00":
        raise ValueError("not a supported flat IFR ROM v1.2 directory")
    objects = [
        {
            "tag": "ROM",
            "offset": 0,
            "bytes": 112,
            "version": [data[3], data[4]],
            "sha256": _sha256(data[:112]),
        }
    ]
    occupied = [(0, 112)]
    seen = {"ROM"}
    ended = False
    for slot in _IFR_DIRECTORY_SLOTS:
        entry = data[slot : slot + 5]
        if entry == b"\x00" * 5:
            ended = True
            continue
        tag_bytes = entry[:3]
        if ended or not re.fullmatch(rb"[A-Z0-9]{3}", tag_bytes):
            raise ValueError("invalid or noncontiguous IFR directory entry")
        tag = tag_bytes.decode("ascii")
        if tag in seen:
            raise ValueError(f"duplicate IFR object {tag}")
        offset = int.from_bytes(entry[3:5], "little")
        if offset < 112 or offset + 8 > len(data):
            raise ValueError(f"IFR object {tag} offset is out of bounds")
        size = int.from_bytes(data[offset + 5 : offset + 7], "little")
        end = offset + size
        if size < 8 or end > len(data) or data[offset : offset + 3] != tag_bytes:
            raise ValueError(f"IFR object {tag} header or length is invalid")
        if any(offset < stop and end > start for start, stop in occupied):
            raise ValueError(f"IFR object {tag} overlaps another object")
        occupied.append((offset, end))
        seen.add(tag)
        objects.append(
            {
                "tag": tag,
                "offset": offset,
                "bytes": size,
                "version": [data[offset + 3], data[offset + 4]],
                "sha256": _sha256(data[offset:end]),
            }
        )
    covered = sum(stop - start for start, stop in occupied)
    return {
        "format": "nvflash-flat-ifr-rom-v1.2",
        "objects": objects,
        "object_count": len(objects),
        "covered_bytes": covered,
        "other_raw_bytes": len(data) - covered,
        "interpretation_limit": "object inventory only; RRL/EEN/ECC effects are not proven",
    }


def _private_directory(path):
    requested = Path(path)
    if requested.is_symlink():
        raise BackupBlocked("backup output must not be a symlink")
    # Resolve any pre-existing parent symlinks before creation. On macOS,
    # system paths such as /tmp may themselves be symlinks.
    path = requested.resolve(strict=False)
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.is_symlink() or not path.is_dir():
        raise BackupBlocked("backup output must be a real directory")
    if stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise BackupBlocked(
            "backup directory must not be accessible to group or others"
        )
    if any(path.iterdir()):
        raise BackupBlocked(
            "backup directory must be empty; prior backups are immutable"
        )
    return path


def _write_json(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _artifact(data, scope):
    return {"bytes": len(data), "sha256": _sha256(data), "scope": scope}


def capture_nvflash_card(
    bdf,
    output_dir,
    nvflash_path="nvflash",
    card_identity=None,
    sysfs_root=Path("/sys/bus/pci/devices"),
    proc_modules_path=Path("/proc/modules"),
    sys_module_root=Path("/sys/module"),
    timeout_seconds=120,
    runner=None,
    allowed_devices=None,
):
    """Export one card's native IFR and NVFlash VBIOS image, without flashing.

    The caller must put each card in its own private directory and can supply
    a previously measured die hash and serial. Those values are recorded as
    caller evidence, not rediscovered or authenticated by this function.
    ``runner`` is an injectable subprocess-compatible function for tests.
    """
    if allowed_devices is None:
        allowed_devices = DEFAULT_GA100_DEVICE_IDS
    else:
        allowed_devices = frozenset(allowed_devices)
        if not allowed_devices or any(
            not isinstance(value, int) or value < 0 or value > 0xFFFF
            for value in allowed_devices
        ):
            raise BackupBlocked(
                "explicit device allowlist must contain 16-bit integers"
            )
    before = _read_pci_identity(bdf, sysfs_root, allowed_devices)
    _check_expected_pci(before, card_identity or {})
    _check_nvidia_modules(proc_modules_path, sys_module_root)
    executable = shutil.which(str(nvflash_path))
    if not executable:
        raise BackupBlocked("NVFlash executable is unavailable")
    executable = str(Path(executable).resolve())
    if not Path(executable).is_file():
        raise BackupBlocked("NVFlash path is not a regular file")
    directory = _private_directory(output_dir)
    manifest = {
        "schema": "xray-card-nvflash-backup-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),  # noqa: UP017 - Python 3.9
        "access_level": REQUIRED_ACCESS_LEVEL,
        "operation": "read-only export; external NVFlash may make operational control writes",
        "identity_before": before,
        "allowed_device_ids": [f"{value:04x}" for value in sorted(allowed_devices)],
        "identity_provenance": "PCI fields live from sysfs; additional identity supplied by caller",
        "card_identity": card_identity or {},
        "nvflash": {
            "path": executable,
            "sha256": _sha256(Path(executable).read_bytes()),
        },
        "artifacts": {},
        "errors": [],
        "status": "incomplete",
    }
    invoke = runner or subprocess.run
    for name, scope in (
        ("original.ifr", "native flat InfoROM export; includes all raw bytes"),
        ("verify.ifr", "second native flat InfoROM export for byte-equality"),
        ("original.rom", "NVFlash VBIOS export; not necessarily complete physical SPI"),
        ("verify.rom", "second NVFlash VBIOS export for byte-equality"),
    ):
        command = [
            executable,
            "--pcisegbus",
            bdf.lower(),
            "--save",
            str(directory / name),
        ]
        try:
            result = invoke(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=timeout_seconds,
                check=False,
            )
            log = result.stdout or b""
            if isinstance(log, str):
                log = log.encode("utf-8", "replace")
            log_name = name + ".nvflash.log"
            fd = os.open(
                directory / log_name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
            )
            with os.fdopen(fd, "wb") as handle:
                handle.write(log)
                handle.flush()
                os.fsync(handle.fileno())
            manifest["artifacts"][log_name] = _artifact(log, "NVFlash command output")
            path = directory / name
            if path.is_symlink():
                raise RuntimeError(f"NVFlash created a symlink for {name}")
            if not path.is_file():
                raise RuntimeError(
                    f"NVFlash did not create a regular {name} export (exit {result.returncode})"
                )
            os.chmod(path, 0o600)
            with path.open("rb") as saved:
                os.fsync(saved.fileno())
            data = path.read_bytes()
            if not data:
                raise RuntimeError(f"NVFlash returned an empty {name} export")
            record = _artifact(data, scope)
            record["nvflash_exit_code"] = result.returncode
            if name.endswith(".ifr"):
                try:
                    record["inventory"] = inspect_flat_ifr(data)
                    from xray_inforom_semantics import inspect_semantics
                    record["semantic_review"] = inspect_semantics(data)
                    record["format_status"] = "recognized"
                except (TypeError, ValueError) as exc:
                    record["format_status"] = "unrecognized"
                    record["format_error"] = str(exc)
                    manifest["errors"].append(
                        f"IFR export is not a verified flat InfoROM: {exc}"
                    )
            else:
                record["prefix_55aa"] = data[:2] == b"\x55\xaa"
                record["physical_spi_complete"] = "unproven"
                if not record["prefix_55aa"] or len(data) < _GA100_ROM_MIN_BYTES:
                    manifest["errors"].append(
                        f"{name} is too small or lacks a PCI ROM header; raw bytes retained"
                    )
            manifest["artifacts"][name] = record
            if result.returncode:
                manifest["errors"].append(
                    f"NVFlash {name} export exited {result.returncode}; raw bytes retained"
                )
            if _read_pci_identity(bdf, sysfs_root, allowed_devices) != before:
                raise RuntimeError("PCI identity changed during export")
            _check_nvidia_modules(proc_modules_path, sys_module_root)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            manifest["errors"].append(str(exc))
            path = directory / name
            if (
                not path.is_symlink()
                and path.is_file()
                and name not in manifest["artifacts"]
            ):
                try:
                    os.chmod(path, 0o600)
                    with path.open("rb") as saved:
                        os.fsync(saved.fileno())
                    manifest["artifacts"][name] = dict(
                        _artifact(path.read_bytes(), scope), status="partial-unverified"
                    )
                except OSError as retain_exc:
                    manifest["errors"].append(
                        f"could not retain partial {name}: {retain_exc}"
                    )
            if isinstance(exc, (BackupBlocked, subprocess.TimeoutExpired)) or (
                "PCI identity changed" in str(exc)
            ):
                break
    try:
        manifest["identity_after"] = _read_pci_identity(
            bdf, sysfs_root, allowed_devices
        )
    except BackupBlocked as exc:
        manifest["errors"].append(f"post-export PCI identity unavailable: {exc}")
    if manifest.get("identity_after") != before:
        manifest["errors"].append("PCI identity did not remain stable")
    for suffix in ("ifr", "rom"):
        first = directory / ("original." + suffix)
        second = directory / ("verify." + suffix)
        if (
            first.is_file()
            and second.is_file()
            and not first.is_symlink()
            and not second.is_symlink()
        ):
            equal = first.read_bytes() == second.read_bytes()
            manifest["double_export_equal_" + suffix] = equal
            if not equal:
                manifest["errors"].append(
                    f"two {suffix.upper()} exports differ; both raw files retained"
                )
        else:
            manifest["double_export_equal_" + suffix] = False
            manifest["errors"].append(
                f"two complete {suffix.upper()} exports are unavailable"
            )
    manifest["status"] = (
        "complete"
        if not manifest["errors"]
        and all(
            name in manifest["artifacts"]
            for name in ("original.ifr", "verify.ifr", "original.rom", "verify.rom")
        )
        else "incomplete"
    )
    _write_json(directory / "manifest.json", manifest)
    return manifest
