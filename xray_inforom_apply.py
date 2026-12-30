#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Card-bound native InfoROM candidate construction and guarded NVFlash apply.

This is an independent implementation of the documented ROM v1.2 object
format. It does not import the console's GPL-2.0-only patcher. A successful
byte readback establishes only storage agreement; ECC operation needs a cold
boot and functional verification. No automatic retry follows an uncertain
flash command.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import stat
import subprocess  # nosec B404
import sys
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from xray_inforom_backup import (
    BackupBlocked,
    _check_nvidia_modules,
    _read_pci_identity,
    capture_nvflash_card,
    inspect_flat_ifr,
)
from xray_inforom_semantics import (
    EEN_HEADER,
    IMG_HEADER,
    inspect_semantics,
    review_identity_candidate,
    review_provision_candidate,
)

SOURCE_CONSOLE = "160ae9a518e1b96299ed14c429a21f5ecf0de369"
LIVE_HOST_LOCK = Path("/run/lock/170hx-xray-live.lock")
SOURCE_CIMP = "00ae163296bfd2f23e58e493fc73ee523fb99a0b"
MAX_IFR_BYTES = 0x20000
SUPPORTED_DEVICE_IDS = frozenset((0x20C2, 0x20B5, 0x2082, 0x20F1))
EEN_DEFAULT = EEN_HEADER + b"\xff" * 104
ECC_DEFAULT = b"ECC\x06\x10\xe0\x4d\x01" + bytes(19928)
IDENTITY_ROUTES = {
    (0x20C2, 0x10DE, 0x1585, 0x10DE): {(0x20B5, 0x10DE, 0x1585, 0x10DE),
                                          (0x20B5, 0x10DE, 0x1533, 0x10DE)},
    (0x2082, 0x10DE, 0x1557, 0x10DE): {(0x20F1, 0x10DE, 0x1557, 0x10DE),
                                          (0x20F1, 0x10DE, 0x145F, 0x10DE)},
    (0x20F1, 0x10DE, 0x1557, 0x10DE): {(0x20F1, 0x10DE, 0x145F, 0x10DE)},
}


class InfoRomApplyError(RuntimeError):
    """The requested transition or live maintenance operation was refused."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _require_native_ifr_export(data: bytes, log: bytes) -> None:
    """Accept only the pinned NVFlash .ifr export behavior, never a VBIOS save."""
    if b"Primary InfoROM (IR) Configuration Data saved" not in log:
        raise InfoRomApplyError("NVFlash did not identify this export as Primary InfoROM")
    try:
        inspect_flat_ifr(data)
    except (TypeError, ValueError) as exc:
        raise InfoRomApplyError("NVFlash output is not a native flat InfoROM") from exc


def _word(value: int, name: str) -> int:
    if type(value) is not int or not 0 <= value <= 0xFFFF:
        raise InfoRomApplyError(f"{name} must be a 16-bit unsigned integer")
    return value


def _objects(data: bytes) -> dict[str, dict[str, Any]]:
    return {entry["tag"]: entry for entry in inspect_flat_ifr(data)["objects"]}


def _een_request(data: bytes, entry: dict[str, Any]) -> bool:
    base = entry["offset"]
    payload = data[base:base + entry["bytes"]]
    if len(payload) != 112 or payload[:8] != EEN_HEADER:
        raise InfoRomApplyError("EEN object is not the supported v1.0 journal")
    for pos in range(8, 112, 4):
        value = int.from_bytes(payload[pos:pos + 4], "little")
        if value:
            return bool(bin(value).count("1") & 1)  # noqa: FURB161 -- Python 3.9
    raise InfoRomApplyError("EEN journal is exhausted")


def _toggle_een(image: bytearray, entry: dict[str, Any], requested: bool) -> None:
    base = entry["offset"]
    if _een_request(bytes(image), entry) == requested:
        return
    for pos in range(base + 8, base + 112, 4):
        value = int.from_bytes(image[pos:pos + 4], "little")
        if value:
            image[pos:pos + 4] = (value & (value - 1)).to_bytes(4, "little")
            if _een_request(bytes(image), entry) != requested:
                raise InfoRomApplyError("EEN parity did not reach the requested state")
            return
    raise InfoRomApplyError("EEN journal has no bit available")


def _append_object(image: bytearray, objects: dict[str, dict[str, Any]],
                   tag: str, payload: bytes) -> None:
    count = len(objects) - 1  # ROM is not a directory entry.
    slot = 14 + 5 * count
    if slot > 104 or image[slot:slot + 5] != bytes(5):
        raise InfoRomApplyError("IFR directory has no empty entry")
    offset = len(image)
    if offset > 0xFFFF or offset + len(payload) > MAX_IFR_BYTES:
        raise InfoRomApplyError("IFR append exceeds native address or size limit")
    image[slot:slot + 5] = tag.encode("ascii") + offset.to_bytes(2, "little")
    image.extend(payload)
    objects[tag] = {"tag": tag, "offset": offset, "bytes": len(payload)}


def make_candidate(source: bytes, *, ecc: str = "preserve",
                   provision: bool = False,
                   target_device: int | None = None,
                   target_subsystem: int | None = None) -> tuple[bytes, dict[str, Any]]:
    """Return a byte-exact IFR candidate and a non-authorizing review record."""
    if ecc not in ("preserve", "on", "off"):
        raise InfoRomApplyError("ECC request must be preserve, on or off")
    if (target_device is None) != (target_subsystem is None):
        raise InfoRomApplyError("target device and subsystem must be supplied together")
    if target_device is not None:
        _word(target_device, "target device")
        _word(target_subsystem, "target subsystem")  # type: ignore[arg-type]
    if not isinstance(source, bytes):
        raise InfoRomApplyError("source IFR must be bytes")
    objects = _objects(source)
    image = bytearray(source)
    if provision:
        missing = [tag for tag in ("EEN", "ECC") if tag not in objects]
        if missing:
            if source[8:10] != bytes(2):
                raise InfoRomApplyError("ROM total-data-size is nonzero")
            furthest = max(item["offset"] + item["bytes"] for item in objects.values())
            if furthest != len(source):
                raise InfoRomApplyError("unmapped trailing bytes prevent a safe object append")
        for tag, payload in (("EEN", EEN_DEFAULT), ("ECC", ECC_DEFAULT)):
            if tag not in objects:
                _append_object(image, objects, tag, payload)
    if ecc != "preserve":
        if "EEN" not in objects:
            raise InfoRomApplyError("EEN is absent; request explicit provisioning")
        _toggle_een(image, objects["EEN"], ecc == "on")
    stage1 = bytes(image)
    if stage1 != source:
        review_provision_candidate(source, stage1, ecc)

    identity_review = None
    if target_device is not None:
        if target_subsystem is None:
            raise InfoRomApplyError("target subsystem is required with target device")
        img = objects.get("IMG")
        if img is None or img["bytes"] != 64:
            raise InfoRomApplyError("supported IMG object is required")
        base = img["offset"]
        if image[base:base + 8] != IMG_HEADER:
            raise InfoRomApplyError("IMG header is not v1.0")
        prior = (
            int.from_bytes(image[base + 24:base + 26], "little"),
            int.from_bytes(image[base + 26:base + 28], "little"),
            int.from_bytes(image[base + 28:base + 30], "little"),
            int.from_bytes(image[base + 30:base + 32], "little"),
        )
        desired = (target_device, 0x10DE, target_subsystem, 0x10DE)
        if desired != prior and desired not in IDENTITY_ROUTES.get(prior, set()):
            raise InfoRomApplyError("IMG identity transition is outside reviewed routes")
        image[base + 24:base + 26] = target_device.to_bytes(2, "little")
        image[base + 28:base + 30] = target_subsystem.to_bytes(2, "little")
        identity_review = review_identity_candidate(
            stage1, bytes(image), target_device, target_subsystem
        )
    result = bytes(image)
    _objects(result)
    return result, {
        "schema": "170hx-xray-inforom-native-candidate-v1",
        "source_console_commit": SOURCE_CONSOLE,
        "source_cimp_commit": SOURCE_CIMP,
        "source_sha256": _sha(source),
        "candidate_sha256": _sha(result),
        "source_bytes": len(source),
        "candidate_bytes": len(result),
        "ecc_request": ecc,
        "provision_requested": provision,
        "target_device": None if target_device is None else f"0x{target_device:04x}",
        "target_subsystem": None if target_subsystem is None else f"0x{target_subsystem:04x}",
        "identity_review": identity_review,
        "candidate_semantics": inspect_semantics(result),
        "same_card_identity_proven": False,
        "flash_authorized": False,
        "functional_ecc_proven": False,
    }


def _exclusive_bytes(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    _fsync_dir(path.parent)


def _json_bytes(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _private_empty_dir(path: Path) -> Path:
    if path.is_symlink():
        raise InfoRomApplyError("output directory must not be a symlink")
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = path.stat()
    if (not path.is_dir() or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) & 0o077):
        raise InfoRomApplyError("output directory must be owned and private (mode 0700)")
    if any(path.iterdir()):
        raise InfoRomApplyError("output directory must be empty")
    return path


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) |
                 getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _journal(path: Path, event: str, **fields: Any) -> None:
    record = {"utc": datetime.now(timezone.utc).isoformat(), "event": event,  # noqa: UP017 -- Python 3.9
              **fields}
    fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as handle:
        metadata = os.fstat(handle.fileno())
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid()
                or stat.S_IMODE(metadata.st_mode) & 0o077):
            raise InfoRomApplyError("maintenance journal ownership or mode changed")
        handle.write((json.dumps(record, sort_keys=True) + "\n").encode("utf-8"))
        handle.flush()
        os.fsync(handle.fileno())
    _fsync_dir(path.parent)


@contextlib.contextmanager
def _host_lock(path: Path):
    if path.is_symlink():
        raise InfoRomApplyError("maintenance lock must not be a symlink")
    fd = os.open(path, os.O_CREAT | os.O_RDWR |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) & 0o077):
            raise InfoRomApplyError("maintenance lock ownership or mode is unsafe")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise InfoRomApplyError("another XRAY maintenance transaction owns the host") from exc
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def _tty_confirm(prompt: str) -> bool:
    if not sys.stdin.isatty():
        return False
    return input(prompt + "\nType yes to continue: ").strip() == "yes"


def flash_candidate(*, bdf: str, source: bytes, candidate: bytes,
                    nvflash_path: str, nvflash_sha256: str,
                    expected_device: int, expected_subsystem: int,
                    backup_dir: Path, confirm: str,
                    ecc: str = "preserve", provision: bool = False,
                    runner: Callable[..., Any] | None = None,
                    interactive_confirm: Callable[[str], bool] | None = None,
                    sysfs_root: Path = Path("/sys/bus/pci/devices"),
                    proc_modules_path: Path = Path("/proc/modules"),
                    sys_module_root: Path = Path("/sys/module"),
                    lock_path: Path = LIVE_HOST_LOCK) -> dict[str, Any]:
    """Apply one fully backed-up IFR candidate under a host transaction lock."""
    if confirm != f"FLASH-INFOROM:{bdf.lower()}:{_sha(candidate)}":
        raise InfoRomApplyError("exact BDF and candidate digest confirmation is required")
    with _host_lock(lock_path):
        return _flash_candidate_locked(
            bdf=bdf, source=source, candidate=candidate,
            nvflash_path=nvflash_path, nvflash_sha256=nvflash_sha256,
            expected_device=expected_device, expected_subsystem=expected_subsystem,
            backup_dir=backup_dir, confirm=confirm, ecc=ecc, provision=provision,
            runner=runner, interactive_confirm=interactive_confirm,
            sysfs_root=sysfs_root,
            proc_modules_path=proc_modules_path, sys_module_root=sys_module_root,
        )


def _flash_candidate_locked(*, bdf: str, source: bytes, candidate: bytes,
                            nvflash_path: str, nvflash_sha256: str,
                            expected_device: int, expected_subsystem: int,
                            backup_dir: Path, confirm: str,
                            ecc: str, provision: bool,
                            runner: Callable[..., Any] | None,
                            interactive_confirm: Callable[[str], bool] | None,
                            sysfs_root: Path, proc_modules_path: Path,
                            sys_module_root: Path) -> dict[str, Any]:
    """The single transaction body; an uncertain flash is never retried."""
    _word(expected_device, "expected PCI device")
    _word(expected_subsystem, "expected PCI subsystem")
    if expected_device not in SUPPORTED_DEVICE_IDS:
        raise InfoRomApplyError("live device ID is outside reviewed GA100 routes")
    actual_candidate, _ = make_candidate(
        source, ecc=ecc, provision=provision,
        target_device=expected_device, target_subsystem=expected_subsystem,
    )
    if actual_candidate != candidate or source == candidate:
        raise InfoRomApplyError("candidate is not the declared native transition")
    digest = _sha(candidate)
    if confirm != f"FLASH-INFOROM:{bdf.lower()}:{digest}":
        raise InfoRomApplyError("exact BDF and candidate digest confirmation is required")
    executable = shutil.which(nvflash_path)
    if not executable:
        raise InfoRomApplyError("NVFlash is unavailable")
    executable = str(Path(executable).resolve())
    if not Path(executable).is_file():
        raise InfoRomApplyError("NVFlash path is not a regular file")
    tool_bytes = Path(executable).read_bytes()
    if _sha(tool_bytes) != nvflash_sha256:
        raise InfoRomApplyError("NVFlash bytes differ from the pinned SHA-256")
    identity = _read_pci_identity(bdf, sysfs_root, SUPPORTED_DEVICE_IDS)
    if (identity["device"], identity["subsystem_device"]) != (
            expected_device, expected_subsystem):
        raise InfoRomApplyError("live PCI identity differs from the declared card")
    _check_nvidia_modules(proc_modules_path, sys_module_root)
    directory = _private_empty_dir(Path(backup_dir))
    pinned_tool = directory / "nvflash.pinned"
    _exclusive_bytes(pinned_tool, tool_bytes)
    pinned_tool.chmod(0o700)
    executable = str(pinned_tool)
    journal = directory / "journal.jsonl"
    _journal(journal, "preflight", bdf=identity["bdf"], pci=identity,
             source_sha256=_sha(source), candidate_sha256=digest,
             nvflash_sha256=nvflash_sha256)
    invoke = runner or subprocess.run

    def backup_invoke(argv: list[str], **kwargs: Any) -> Any:
        _journal(journal, "backup-command-begun", command=argv)
        try:
            completed = invoke(argv, **kwargs)
        except (OSError, subprocess.TimeoutExpired) as exc:
            _journal(journal, "backup-command-error", reason=str(exc))
            raise
        _journal(journal, "backup-command-returned", returncode=completed.returncode)
        return completed

    backup = capture_nvflash_card(
        bdf, directory / "exports", executable,
        card_identity={"bdf": identity["bdf"], "pci_identity": identity},
        sysfs_root=sysfs_root, proc_modules_path=proc_modules_path,
        sys_module_root=sys_module_root, runner=backup_invoke,
        allowed_devices=SUPPORTED_DEVICE_IDS,
    )
    if backup["status"] != "complete":
        _journal(journal, "refused", reason="fresh double-pass backup incomplete")
        raise InfoRomApplyError("fresh double-pass InfoROM/VBIOS backup is incomplete")
    try:
        for name in ("original.ifr", "verify.ifr"):
            _require_native_ifr_export(
                (directory / "exports" / name).read_bytes(),
                (directory / "exports" / (name + ".nvflash.log")).read_bytes(),
            )
    except (OSError, InfoRomApplyError) as exc:
        _journal(journal, "refused", reason=str(exc))
        raise InfoRomApplyError("fresh InfoROM export provenance is uncertain") from exc
    exported = (directory / "exports" / "original.ifr").read_bytes()
    if exported != source:
        _journal(journal, "refused", reason="fresh source IFR differs")
        raise InfoRomApplyError("fresh card InfoROM differs from candidate source")
    _exclusive_bytes(directory / "candidate.ifr", candidate)
    if (_read_pci_identity(bdf, sysfs_root, SUPPORTED_DEVICE_IDS) != identity
            or _sha(Path(executable).read_bytes()) != nvflash_sha256):
        _journal(journal, "refused", reason="identity or tool changed")
        raise InfoRomApplyError("identity or NVFlash changed before flash")
    _check_nvidia_modules(proc_modules_path, sys_module_root)
    ask = interactive_confirm or _tty_confirm
    if not ask(f"Flash InfoROM on {bdf.lower()} with SHA-256 {digest}?"):
        _journal(journal, "refused", reason="interactive confirmation declined or unavailable")
        raise InfoRomApplyError("interactive TTY confirmation was not granted")
    command = [executable, f"--pcisegbus={bdf.lower()}", "--auto", "--noconfirm",
               "--flashinforom", str(directory / "candidate.ifr")]
    _journal(journal, "flash-command-begun", command=command, candidate_sha256=digest)
    try:
        result = invoke(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, timeout=180, check=False)
        output = result.stdout or b""
        if isinstance(output, str):
            output = output.encode("utf-8", "replace")
        _exclusive_bytes(directory / "flash.log", output)
        _journal(journal, "flash-command-returned", returncode=result.returncode,
                 log_sha256=_sha(output))
        if result.returncode:
            raise InfoRomApplyError("NVFlash returned nonzero after possible write; no retry")
    except (OSError, subprocess.TimeoutExpired, InfoRomApplyError) as exc:
        _journal(journal, "poisoned", reason=str(exc))
        raise InfoRomApplyError("flash outcome is uncertain; preserve evidence and do not retry") from exc

    try:
        if (_read_pci_identity(bdf, sysfs_root, SUPPORTED_DEVICE_IDS) != identity
                or _sha(Path(executable).read_bytes()) != nvflash_sha256):
            raise InfoRomApplyError("PCI identity or NVFlash changed after flash")
        _check_nvidia_modules(proc_modules_path, sys_module_root)
    except (OSError, BackupBlocked, InfoRomApplyError) as exc:
        _journal(journal, "poisoned", reason=str(exc))
        raise InfoRomApplyError("post-flash identity is uncertain; preserve evidence") from exc
    readback = directory / "readback.ifr"
    _journal(journal, "readback-command-begun", output_path=str(readback))
    try:
        result = invoke([executable, f"--pcisegbus={bdf.lower()}", "--save", str(readback)],
                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, timeout=120, check=False)
        if result.returncode or not readback.is_file() or readback.is_symlink():
            raise InfoRomApplyError("NVFlash readback failed")
        observed = readback.read_bytes()
        output = result.stdout or b""
        if isinstance(output, str):
            output = output.encode("utf-8", "replace")
        _exclusive_bytes(directory / "readback.nvflash.log", output)
        _require_native_ifr_export(observed, output)
        if observed != candidate:
            raise InfoRomApplyError("InfoROM readback differs byte-for-byte")
    except (OSError, subprocess.TimeoutExpired, InfoRomApplyError) as exc:
        _journal(journal, "poisoned", reason=str(exc))
        raise InfoRomApplyError("readback is uncertain; preserve evidence and do not retry") from exc
    try:
        if (_read_pci_identity(bdf, sysfs_root, SUPPORTED_DEVICE_IDS) != identity
                or _sha(Path(executable).read_bytes()) != nvflash_sha256):
            raise InfoRomApplyError("PCI identity or NVFlash changed after readback")
        _check_nvidia_modules(proc_modules_path, sys_module_root)
    except (OSError, BackupBlocked, InfoRomApplyError) as exc:
        _journal(journal, "poisoned", reason=str(exc))
        raise InfoRomApplyError("post-readback identity is uncertain; preserve evidence") from exc
    _journal(journal, "readback-verified", readback_sha256=_sha(observed))
    report = {
        "schema": "170hx-xray-inforom-flash-result-v1",
        "bdf": bdf.lower(), "pci_identity": identity,
        "source_sha256": _sha(source), "candidate_sha256": digest,
        "backup_manifest": str(directory / "exports" / "manifest.json"),
        "journal": str(journal), "readback_sha256": _sha(observed),
        "status": "verified-readback-cold-functional-validation-pending",
        "cold_boot_required": True,
        "ecc_functional_proof": False,
    }
    _exclusive_bytes(directory / "result.json", _json_bytes(report))
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Native IFR patch and guarded NVFlash maintenance")
    sub = parser.add_subparsers(dest="action", required=True)
    prepare = sub.add_parser("prepare", help="make a native candidate, no GPU access")
    prepare.add_argument("--source", type=Path, required=True)
    prepare.add_argument("--candidate", type=Path, required=True)
    prepare.add_argument("--report", type=Path, required=True)
    prepare.add_argument("--ecc", choices=("preserve", "on", "off"), default="preserve")
    prepare.add_argument("--provision-ecc-objects", action="store_true")
    prepare.add_argument("--target-device", type=lambda s: int(s, 0))
    prepare.add_argument("--target-subsystem", type=lambda s: int(s, 0))
    flash = sub.add_parser("flash", help="back up, flash, read back; Linux only")
    flash.add_argument("--source", type=Path, required=True)
    flash.add_argument("--candidate", type=Path, required=True)
    flash.add_argument("--bdf", required=True)
    flash.add_argument("--expected-device", type=lambda s: int(s, 0), required=True)
    flash.add_argument("--expected-subsystem", type=lambda s: int(s, 0), required=True)
    flash.add_argument("--nvflash", required=True)
    flash.add_argument("--nvflash-sha256", required=True)
    flash.add_argument("--backup-dir", type=Path, required=True)
    flash.add_argument("--ecc", choices=("preserve", "on", "off"), default="preserve")
    flash.add_argument("--provision-ecc-objects", action="store_true")
    flash.add_argument("--confirm", required=True,
                       help="FLASH-INFOROM:<full-bdf>:<full-candidate-sha256>")
    args = parser.parse_args(argv)
    try:
        if args.action == "prepare":
            candidate, report = make_candidate(
                args.source.read_bytes(), ecc=args.ecc,
                provision=args.provision_ecc_objects,
                target_device=args.target_device,
                target_subsystem=args.target_subsystem,
            )
            _exclusive_bytes(args.candidate, candidate)
            _exclusive_bytes(args.report, _json_bytes(report))
            print(json.dumps({"candidate": str(args.candidate), "report": str(args.report),
                              "candidate_sha256": report["candidate_sha256"]}, sort_keys=True))
        else:
            result = flash_candidate(
                bdf=args.bdf, source=args.source.read_bytes(),
                candidate=args.candidate.read_bytes(), nvflash_path=args.nvflash,
                nvflash_sha256=args.nvflash_sha256,
                expected_device=args.expected_device,
                expected_subsystem=args.expected_subsystem,
                backup_dir=args.backup_dir, confirm=args.confirm,
                ecc=args.ecc, provision=args.provision_ecc_objects,
            )
            print(json.dumps(result, sort_keys=True))
    except (InfoRomApplyError, BackupBlocked, OSError, ValueError) as exc:
        parser.exit(2, f"refused: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
