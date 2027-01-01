# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Experimental, card-bound host staging for Console 2.1 ROM overrides.

This changes firmware/config/initramfs files, but never reloads a driver or
changes a GPU power limit.  A successful stage is not proof of driver uptake
or safe operation at the selected maximum.  A failed rebuild poisons the
transaction; recovery uses the retained exact initramfs/config evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import selectors
import shutil
import signal
import stat
import subprocess  # nosec B404
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from xray_core_power import _pci_identity as _bound_pci_identity
from xray_inforom_apply import (
    LIVE_HOST_LOCK,
    _exclusive_bytes,
    _fsync_dir,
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
from xray_oc_override_review import (
    CHOICES_WATTS,
    EMBEDDED_IMAGE_BASES,
    EMBEDDED_IMAGE_SIZE,
    OPTION_FIRMWARE_NAME,
    OPTION_MAX_BYTES,
    derive_records,
    encode_option_text,
    replay_embedded_images,
)
from xray_vbios_catalog import A100_80GB_PCIE_SHA256, A100_80GB_PCIE_SIZE_BYTES

SCHEMA = "170hx-xray-oc-override-host-stage-v2"
UUID_RE = re.compile(r"GPU-[0-9a-fA-F-]{36}\Z")
BDF_RE = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\Z")
HEX_SHA = re.compile(r"[0-9a-f]{64}\Z")
DRIVER_VERSION = re.compile(r"[0-9]{3,4}(?:\.[0-9]{1,4}){1,3}\Z")
MIN_DRIVER_MAJOR = 615
OPTION = "NVreg_RegistryBinaryFilePerDevice"
MAX_INITRD_BYTES = 512 * 1024 * 1024
MAX_CONF_BYTES = 1024 * 1024
MAX_EXTRACTED_ENTRIES = 100000
MAX_EXTRACTED_BYTES = 1024 * 1024 * 1024
MAX_COMMAND_OUTPUT_BYTES = 4 * 1024 * 1024


class OverrideInstallError(RuntimeError):
    """The host stage is refused or has an uncertain outcome."""


def _bounded_runner(argv: Sequence[str], *, stdin: Any, stdout: Any,
                    stderr: Any, timeout: int, check: bool) -> subprocess.CompletedProcess[bytes]:
    """Run a pinned command with an actual output and time budget."""
    if (stdin != subprocess.DEVNULL or stdout != subprocess.PIPE or
            stderr != subprocess.STDOUT or check is not False):
        raise OverrideInstallError("unexpected subprocess capture contract")
    # The executable digest was pinned by stage/verify before this call.
    process = subprocess.Popen(  # nosec B603
        list(argv), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, start_new_session=True)
    if process.stdout is None:
        process.kill()
        process.wait()
        raise OverrideInstallError("bounded command stdout pipe is unavailable")
    output = bytearray()
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    deadline = time.monotonic() + timeout
    try:
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(argv, timeout)
            for key, _mask in selector.select(remaining):
                chunk = os.read(key.fd, 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                output.extend(chunk)
                if len(output) > MAX_COMMAND_OUTPUT_BYTES:
                    raise OverrideInstallError("external command output exceeded 4 MiB")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(argv, timeout)
        return subprocess.CompletedProcess(list(argv), process.wait(timeout=remaining),
                                           bytes(output))
    except BaseException:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        raise
    finally:
        selector.close()
        process.stdout.close()


@dataclass(frozen=True)
class HostPaths:
    pci: Path = Path("/sys/bus/pci/devices")
    proc_modules: Path = Path("/proc/modules")
    sys_modules: Path = Path("/sys/module")
    boot_id: Path = Path("/proc/sys/kernel/random/boot_id")
    firmware: Path = Path("/lib/firmware/nvidia/ga100-console")
    config: Path = Path("/etc/modprobe.d/170hx-xray-rom-overrides.conf")
    modprobe_dirs: tuple[Path, ...] = (Path("/etc/modprobe.d"),
                                       Path("/usr/lib/modprobe.d"),
                                       Path("/lib/modprobe.d"),
                                       Path("/run/modprobe.d"))
    initramfs_hook: Path = Path("/etc/initramfs-tools/hooks/170hx-xray-rom-overrides")
    dracut_conf: Path = Path("/etc/dracut.conf.d/170hx-xray-rom-overrides.conf")
    boot_dir: Path = Path("/boot")
    modules_dir: Path = Path("/lib/modules")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, item in pairs:
        if key in result:
            raise OverrideInstallError("duplicate key in stage manifest")
        result[key] = item
    return result


def load_manifest(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 * 1024:
        raise OverrideInstallError("stage manifest must be a bounded regular file")
    try:
        value = json.loads(path.read_text(encoding="utf-8"),
                           object_pairs_hook=_strict_pairs,
                           parse_constant=lambda _v: (_ for _ in ()).throw(
                               OverrideInstallError("nonfinite JSON value")))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise OverrideInstallError("stage manifest is unreadable or malformed") from exc
    return _validate_manifest(value)


def _read_regular_bounded(path: Path, *, maximum: int) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise OverrideInstallError("input is absent or symlinked")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= maximum:
        raise OverrideInstallError("input is not a bounded regular file")
    data = path.read_bytes()
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise OverrideInstallError("input changed while read")
    return data


def _read_pinned(path: Path, digest: str, *, maximum: int = 1024 * 1024 * 1024) -> bytes:
    if not HEX_SHA.fullmatch(digest):
        raise OverrideInstallError("pinned input digest is invalid")
    data = _read_regular_bounded(path, maximum=maximum)
    if _sha(data) != digest:
        raise OverrideInstallError("pinned input SHA-256 differs")
    return data


def _read_pinned_modinfo(path: Path, digest: str) -> bytes:
    """Resolve a kmod-backed modinfo symlink before copying its pinned bytes.

    kmod dispatches by argv[0], so the private copy must be named `modinfo`.
    """
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise OverrideInstallError("modinfo path cannot be resolved") from exc
    return _read_pinned(resolved, digest, maximum=64 * 1024 * 1024)


def _driver_major(version: str) -> int | None:
    if not DRIVER_VERSION.fullmatch(version):
        return None
    return int(version.split(".", 1)[0])


def _module_version(*, pinned_modinfo: Path, module: Path,
                    runner: Callable[..., Any]) -> str:
    completed = runner([str(pinned_modinfo), "-F", "version", str(module)],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=15, check=False)
    output = completed.stdout or b""
    if (completed.returncode or not isinstance(output, bytes) or
            len(output) > 512):
        raise OverrideInstallError("pinned modinfo could not identify NVIDIA module version")
    try:
        version = output.decode("ascii").strip()
    except UnicodeError as exc:
        raise OverrideInstallError("NVIDIA module version is not ASCII") from exc
    if _driver_major(version) is None:
        raise OverrideInstallError("NVIDIA module version is absent or malformed")
    return version


def _snapshot_identity(card: dict[str, Any], paths: HostPaths) -> dict[str, Any]:
    bdf = card["bdf"]
    identity = _read_pci_identity(bdf, paths.pci, frozenset((0x20B5,)))
    if (identity["subsystem_device"] != card["subsystem_device"]
            or str((paths.pci / bdf).resolve()) != card["physical_path"]):
        raise OverrideInstallError("exact PCI subsystem or physical path differs")
    return {**identity, "physical_path": str((paths.pci / bdf).resolve())}


def _validate_manifest(value: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
            "schema", "boot_id", "cards", "watts", "rom_sha256",
            "nvflash_sha256", "driver_module_sha256", "modinfo_sha256",
            "driver_version", "initramfs_tool_sha256",
            "initrd_sha256", "initramfs_mode", "initramfs_extractor_sha256",
            "kernel_release"}:
        raise OverrideInstallError("exact host-stage manifest shape is required")
    if value["schema"] != SCHEMA or value["watts"] not in CHOICES_WATTS:
        raise OverrideInstallError("stage schema or power choice is unsupported")
    if (value["rom_sha256"] != A100_80GB_PCIE_SHA256 or
            any(not isinstance(value[k], str) or not HEX_SHA.fullmatch(value[k])
                for k in ("nvflash_sha256", "driver_module_sha256", "modinfo_sha256",
                          "initramfs_tool_sha256", "initrd_sha256",
                          "initramfs_extractor_sha256"))):
        raise OverrideInstallError("exact ROM or tool digests are invalid")
    if (not isinstance(value["driver_version"], str) or
            (major := _driver_major(value["driver_version"])) is None or
            major < MIN_DRIVER_MAJOR):
        raise OverrideInstallError("NVIDIA driver version 615 or newer is required")
    if (not isinstance(value["boot_id"], str) or
            not re.fullmatch(r"[0-9a-f-]{36}", value["boot_id"])):
        raise OverrideInstallError("current host boot ID is required")
    if value["initramfs_mode"] != "update-initramfs":
        raise OverrideInstallError("only update-initramfs has an exact archive closure verifier")
    if (not isinstance(value["kernel_release"], str) or
            not re.fullmatch(r"[A-Za-z0-9._+-]{1,128}", value["kernel_release"])):
        raise OverrideInstallError("exact running kernel release is required")
    cards = value["cards"]
    if not isinstance(cards, list) or not 1 <= len(cards) <= 4:
        raise OverrideInstallError("stage requires one through four exact cards")
    seen: set[str] = set()
    for card in cards:
        if not isinstance(card, dict) or set(card) != {
                "bdf", "uuid", "subsystem_device", "physical_path"}:
            raise OverrideInstallError("card entry has missing or unknown fields")
        bdf = card["bdf"]
        if (not isinstance(bdf, str) or not BDF_RE.fullmatch(bdf)
                or bdf in seen or not isinstance(card["uuid"], str)
                or not UUID_RE.fullmatch(card["uuid"])
                or type(card["subsystem_device"]) is not int
                or not 0 <= card["subsystem_device"] <= 0xffff
                or not isinstance(card["physical_path"], str)
                or not card["physical_path"].startswith("/")):
            raise OverrideInstallError("card identity is invalid or repeated")
        seen.add(bdf)
    encode_option_text(sorted(seen), value["watts"])
    return value


def _read_boot_id(paths: HostPaths) -> str:
    try:
        return paths.boot_id.read_text(encoding="ascii").strip().lower()
    except (OSError, UnicodeError) as exc:
        raise OverrideInstallError("host boot ID is unavailable") from exc


def _option_conflicts(paths: HostPaths) -> None:
    if (paths.config.exists() or paths.config.is_symlink() or
            paths.firmware.exists() or paths.firmware.is_symlink()):
        raise OverrideInstallError("XRAY override files already exist; refuse implicit replacement")
    if (paths.initramfs_hook.exists() or paths.initramfs_hook.is_symlink() or
            paths.dracut_conf.exists() or paths.dracut_conf.is_symlink()):
        raise OverrideInstallError("XRAY initramfs configuration already exists")
    if not paths.initramfs_hook.parent.is_dir() or paths.initramfs_hook.parent.is_symlink():
        raise OverrideInstallError("initramfs hook directory is absent or linked")
    if paths.dracut_conf.parent.exists() and (
            not paths.dracut_conf.parent.is_dir() or paths.dracut_conf.parent.is_symlink()):
        raise OverrideInstallError("dracut config parent is unsafe")
    if not paths.config.parent.is_dir() or paths.config.parent.is_symlink():
        raise OverrideInstallError("modprobe config directory is absent or linked")
    if not paths.firmware.parent.is_dir() or paths.firmware.parent.is_symlink():
        raise OverrideInstallError("firmware parent directory is absent or linked")
    for directory in paths.modprobe_dirs:
        if not directory.exists():
            continue
        if not directory.is_dir() or directory.is_symlink():
            raise OverrideInstallError("modprobe directory is not a real directory")
        entries = sorted(directory.glob("*.conf"))
        if len(entries) > 256:
            raise OverrideInstallError("modprobe config inventory exceeds bound")
        for path in entries:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_CONF_BYTES:
                raise OverrideInstallError("modprobe config is linked or oversized")
            text = path.read_text(encoding="utf-8", errors="replace")
            if OPTION.lower() in text.lower():
                raise OverrideInstallError("another modprobe file mentions the ROM override option")


def _stage_host_file(path: Path, data: bytes, mode: int, journal: Path) -> None:
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise OverrideInstallError("host stage path exists or parent is absent")
    _journal(journal, "host-file-create-begun", file_path=str(path), sha256=_sha(data))
    temporary = path.with_name("." + path.name + ".xray-staged")
    if temporary.exists() or temporary.is_symlink():
        raise OverrideInstallError("host staging temporary path already exists")
    _exclusive_bytes(temporary, data)
    temporary.chmod(mode)
    try:
        os.link(temporary, path, follow_symlinks=False)
        _fsync_dir(path.parent)
    finally:
        temporary.unlink(missing_ok=True)
        _fsync_dir(path.parent)
    if path.read_bytes() != data:
        raise OverrideInstallError("host stage file readback differs")
    _journal(journal, "host-file-create-verified", file_path=str(path), sha256=_sha(data))


def _require_exact_names(paths: HostPaths) -> None:
    # API dependency injection is for synthetic tests. The CLI supplies only
    # these fixed paths and cannot direct privileged writes elsewhere.
    if paths.firmware.name != OPTION_FIRMWARE_NAME or paths.config.suffix != ".conf":
        raise OverrideInstallError("host path profile is unsupported")


def _new_private_recovery_dir(path: Path) -> Path:
    if path.exists() or path.is_symlink():
        raise OverrideInstallError("recovery directory must be new")
    if not path.parent.is_dir() or path.parent.is_symlink():
        raise OverrideInstallError("recovery parent must be an existing real directory")
    directory = _private_empty_dir(path)
    _fsync_dir(directory.parent)
    return directory


def _verify_extracted_closure(extracted: Path, expected: dict[str, bytes]) -> dict[str, str]:
    """Require exact record/config bytes in the rebuilt archive, not names only."""
    if extracted.is_symlink() or not extracted.is_dir():
        raise OverrideInstallError("extracted initramfs directory is absent")
    found: dict[str, str] = {}
    entries = 0
    total = 0
    for path in extracted.rglob("*"):
        entries += 1
        if entries > MAX_EXTRACTED_ENTRIES:
            raise OverrideInstallError("initramfs extraction exceeds entry budget")
        if path.is_symlink():
            relative = path.relative_to(extracted).as_posix()
            if any(relative == suffix or relative.endswith("/" + suffix)
                   for suffix in expected):
                raise OverrideInstallError("initramfs target file is a symlink")
            continue
        if not path.is_file():
            continue
        info = path.stat()
        total += info.st_size
        if total > MAX_EXTRACTED_BYTES:
            raise OverrideInstallError("initramfs extraction exceeds byte budget")
        relative = path.relative_to(extracted).as_posix()
        for suffix, data in expected.items():
            if re.fullmatch(r"(?:early|main)\d*/" + re.escape(suffix), relative):
                if suffix in found:
                    raise OverrideInstallError("initramfs contains duplicate target file")
                if info.st_size != len(data) or path.read_bytes() != data:
                    raise OverrideInstallError("initramfs target file bytes differ")
                found[suffix] = _sha(data)
    if set(found) != set(expected):
        raise OverrideInstallError("rebuilt initramfs omits override files or module config")
    return found


def stage_overrides(*, manifest: dict[str, Any], rom_path: Path,
                    nvflash_path: Path, driver_module_path: Path, modinfo_path: Path,
                    initramfs_tool_path: Path, initramfs_extractor_path: Path,
                    initrd_path: Path,
                    output_dir: Path, confirm: str,
                    paths: HostPaths = HostPaths(), lock_path: Path = LIVE_HOST_LOCK,
                    runner: Callable[..., Any] = _bounded_runner,
                    capture: Callable[..., dict[str, Any]] = capture_nvflash_card,
                    interactive_confirm: Callable[[str], bool] = _tty_confirm,
                    require_root: bool = True) -> dict[str, Any]:
    """Stage exact source records and rebuild startup image once, no reload.

    UUID is a prior observation while the driver was bound. The unbound
    transaction can recheck PCI identity/path but cannot independently read
    UUID; post-load verification must bind it again before power use.
    """
    value = _validate_manifest(manifest)
    _require_exact_names(paths)
    if require_root and os.geteuid() != 0:
        raise OverrideInstallError("host stage requires root")
    manifest_bytes = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    manifest_hash = _sha(manifest_bytes)
    if confirm != f"OC-OVERRIDE:{manifest_hash}:{value['watts']}":
        raise OverrideInstallError("exact stage manifest and watt confirmation is required")
    if _read_boot_id(paths) != value["boot_id"]:
        raise OverrideInstallError("host boot ID differs from stage manifest")
    if value["kernel_release"] != os.uname().release and require_root:
        raise OverrideInstallError("manifest kernel release differs from running kernel")
    module_root = (paths.modules_dir / value["kernel_release"]).resolve()
    module_resolved = driver_module_path.resolve()
    if (module_resolved.name not in ("nvidia.ko", "nvidia.ko.xz",
                                     "nvidia.ko.zst", "nvidia.ko.gz") or
            module_root not in module_resolved.parents):
        raise OverrideInstallError("driver module is not a NVIDIA module inside this kernel's tree")
    exact_initrd = paths.boot_dir / ("initrd.img-" + value["kernel_release"])
    if initrd_path != exact_initrd:
        raise OverrideInstallError("initrd path is not the running kernel's update-initramfs image")
    rom = _read_pinned(rom_path, A100_80GB_PCIE_SHA256,
                       maximum=A100_80GB_PCIE_SIZE_BYTES)
    if len(rom) != A100_80GB_PCIE_SIZE_BYTES:
        raise OverrideInstallError("full-SPI A100 image size differs")
    records = derive_records(value["watts"])
    replay_embedded_images(rom, records)
    nvflash = _read_pinned(nvflash_path, value["nvflash_sha256"])
    _read_pinned(driver_module_path, value["driver_module_sha256"])
    modinfo = _read_pinned_modinfo(modinfo_path, value["modinfo_sha256"])
    _read_pinned(initramfs_tool_path, value["initramfs_tool_sha256"])
    _read_pinned(initramfs_extractor_path, value["initramfs_extractor_sha256"])
    if initramfs_tool_path.name != value["initramfs_mode"]:
        raise OverrideInstallError("initramfs executable name and mode differ")
    if initramfs_extractor_path.name != "unmkinitramfs":
        raise OverrideInstallError("unmkinitramfs is required for archive byte closure")
    initrd = _read_pinned(initrd_path, value["initrd_sha256"],
                          maximum=MAX_INITRD_BYTES)
    option = encode_option_text([card["bdf"] for card in value["cards"]],
                                value["watts"])
    if len(option.encode("ascii")) > OPTION_MAX_BYTES:
        raise OverrideInstallError("driver option exceeds Linux limit")
    with _host_lock(lock_path):
        _check_nvidia_modules(paths.proc_modules, paths.sys_modules)
        identities = [_snapshot_identity(card, paths) for card in value["cards"]]
        _option_conflicts(paths)
        directory = _new_private_recovery_dir(output_dir)
        journal = directory / "journal.jsonl"
        _exclusive_bytes(directory / "manifest.json", manifest_bytes)
        _exclusive_bytes(directory / "original-initramfs.img", initrd)
        _exclusive_bytes(directory / "nvflash.pinned", nvflash)
        (directory / "nvflash.pinned").chmod(0o700)
        pinned_modinfo = directory / "modinfo"
        _exclusive_bytes(pinned_modinfo, modinfo)
        pinned_modinfo.chmod(0o700)
        module_version = _module_version(pinned_modinfo=pinned_modinfo,
                                         module=module_resolved, runner=runner)
        if module_version != value["driver_version"]:
            raise OverrideInstallError("on-disk NVIDIA module version differs from manifest")
        _journal(journal, "preflight", manifest_sha256=manifest_hash,
                 initial_initrd_sha256=_sha(initrd), option_ascii_bytes=len(option),
                 driver_version=module_version,
                 modinfo_sha256=value["modinfo_sha256"],
                 cards=identities, prior_uuid_claims=[card["uuid"] for card in value["cards"]],
                 prior_uuid_live_verified=False)
        backup_forms: dict[str, str] = {}
        for card, identity in zip(value["cards"], identities):
            bdf = card["bdf"]
            export_dir = directory / ("backup-" + bdf)
            def invoke(argv: list[str], _bdf: str = bdf, **kwargs: Any) -> Any:
                _journal(journal, "backup-command-begun", bdf=_bdf, command=argv)
                result = runner(argv, **kwargs)
                _journal(journal, "backup-command-returned", bdf=_bdf,
                         returncode=result.returncode)
                return result
            backup = capture(
                bdf, export_dir, str(directory / "nvflash.pinned"),
                card_identity={"bdf": bdf, "pci_identity": identity,
                               "prior_uuid_claim": card["uuid"]},
                sysfs_root=paths.pci, proc_modules_path=paths.proc_modules,
                sys_module_root=paths.sys_modules, runner=invoke,
                allowed_devices=frozenset((0x20B5,)),
            )
            if backup.get("status") != "complete":
                _journal(journal, "refused", reason="fresh double backup incomplete", bdf=bdf)
                raise OverrideInstallError("fresh double backup is incomplete")
            observed_forms: list[str] = []
            for name in ("original.rom", "verify.rom"):
                image = _read_regular_bounded(export_dir / name,
                                              maximum=A100_80GB_PCIE_SIZE_BYTES)
                if len(image) == A100_80GB_PCIE_SIZE_BYTES and image == rom:
                    observed_forms.append("exact-1MiB-full-SPI")
                elif (len(image) == EMBEDDED_IMAGE_SIZE and
                      image == rom[EMBEDDED_IMAGE_BASES[0]:
                                   EMBEDDED_IMAGE_BASES[0] + EMBEDDED_IMAGE_SIZE]):
                    observed_forms.append("exact-0x42400-embedded-VBIOS-window")
                else:
                    raise OverrideInstallError(
                        "NVFlash export matches neither pinned full SPI nor exact "
                        "embedded VBIOS window; card host stage unsupported")
            if len(set(observed_forms)) != 1:
                raise OverrideInstallError("NVFlash double export forms differ")
            backup_forms[bdf] = observed_forms[0]
            _journal(journal, "vbios-double-export-verified", bdf=bdf,
                     export_form=observed_forms[0],
                     full_spi_proven=observed_forms[0] == "exact-1MiB-full-SPI")
            if _snapshot_identity(card, paths) != identity:
                raise OverrideInstallError("card identity changed during backup")
        if (_read_boot_id(paths) != value["boot_id"] or
                _read_pinned(nvflash_path, value["nvflash_sha256"]) != nvflash or
                _read_pinned(initrd_path, value["initrd_sha256"],
                             maximum=MAX_INITRD_BYTES) != initrd):
            raise OverrideInstallError("boot, tool or initrd changed before stage")
        _check_nvidia_modules(paths.proc_modules, paths.sys_modules)
        _option_conflicts(paths)
        if not interactive_confirm(
                f"Stage {value['watts']} W maximum driver override for "
                f"{len(value['cards'])} A100 card(s)? No driver reload or power raise follows."):
            _journal(journal, "refused", reason="interactive confirmation declined")
            raise OverrideInstallError("interactive TTY confirmation was not granted")
        if _read_boot_id(paths) != value["boot_id"] or any(
                _snapshot_identity(card, paths) != identity
                for card, identity in zip(value["cards"], identities)):
            raise OverrideInstallError("boot/card identity changed immediately before stage")
        _check_nvidia_modules(paths.proc_modules, paths.sys_modules)
        _option_conflicts(paths)
        _read_pinned(driver_module_path, value["driver_module_sha256"])
        if (_read_pinned_modinfo(modinfo_path, value["modinfo_sha256"]) != modinfo or
                _module_version(pinned_modinfo=pinned_modinfo,
                                module=module_resolved, runner=runner) !=
                value["driver_version"]):
            raise OverrideInstallError("modinfo or NVIDIA module version changed before host writes")
        _read_pinned(initramfs_extractor_path, value["initramfs_extractor_sha256"])
        _read_pinned(rom_path, A100_80GB_PCIE_SHA256,
                     maximum=A100_80GB_PCIE_SIZE_BYTES)
        _read_pinned(initrd_path, value["initrd_sha256"], maximum=MAX_INITRD_BYTES)
        firmware_files = [f"A0{value['watts']}{i}.bin" for i in range(6)]
        host_started = False
        try:
            _journal(journal, "firmware-directory-create-begun", file_path=str(paths.firmware))
            host_started = True
            paths.firmware.mkdir(mode=0o755)
            _fsync_dir(paths.firmware.parent)
            for name, record in zip(firmware_files, records):
                _stage_host_file(paths.firmware / name, record.wire_bytes(), 0o644, journal)
            config = ("# 170HX-XRAY experimental, exact-manifest staged override\n"
                      f'options nvidia {OPTION}="{option}"\n').encode("ascii")
            _stage_host_file(paths.config, config, 0o644, journal)
            hook = ("#!/bin/sh\n[ \"$1\" = prereqs ] && exit 0\n"
                    ". /usr/share/initramfs-tools/hook-functions\n"
                    f'mkdir -p "$DESTDIR{paths.firmware}"\n'
                    f'cp {paths.firmware}/*.bin "$DESTDIR{paths.firmware}/"\n'
                    f'mkdir -p "$DESTDIR{paths.config.parent}"\n'
                    f'cp {paths.config} "$DESTDIR{paths.config}"\n').encode("ascii")
            _stage_host_file(paths.initramfs_hook, hook, 0o755, journal)
            command = [str(initramfs_tool_path), "-u", "-k", value["kernel_release"]]
            if _read_boot_id(paths) != value["boot_id"]:
                raise OverrideInstallError("boot changed before initramfs rebuild")
            _read_pinned(initramfs_tool_path, value["initramfs_tool_sha256"])
            _journal(journal, "initramfs-rebuild-begun", command=command,
                     initial_sha256=_sha(initrd))
            completed = runner(command, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=900, check=False)
            log = completed.stdout or b""
            if isinstance(log, str):
                log = log.encode("utf-8", "replace")
            if len(log) > MAX_COMMAND_OUTPUT_BYTES:
                raise OverrideInstallError("initramfs output exceeded 4 MiB evidence bound")
            _exclusive_bytes(directory / "initramfs-rebuild.log", log)
            _journal(journal, "initramfs-rebuild-returned", returncode=completed.returncode,
                     log_sha256=_sha(log))
            if completed.returncode:
                raise OverrideInstallError("initramfs rebuild failed after host files were staged")
            if _read_boot_id(paths) != value["boot_id"]:
                raise OverrideInstallError("boot changed during stage")
            rebuilt = _read_regular_bounded(initrd_path, maximum=MAX_INITRD_BYTES)
            if _sha(rebuilt) == _sha(initrd):
                raise OverrideInstallError("rebuild exited zero but initramfs did not change")
            _journal(journal, "initramfs-rebuild-verified", sha256=_sha(rebuilt),
                     bytes=len(rebuilt))
            for name, record in zip(firmware_files, records):
                if (paths.firmware / name).read_bytes() != record.wire_bytes():
                    raise OverrideInstallError("firmware record readback differs")
            if paths.config.read_bytes() != config:
                raise OverrideInstallError("module config readback differs")
            extracted = directory / "initrd-extracted"
            _journal(journal, "initramfs-extract-begun",
                     extractor_sha256=value["initramfs_extractor_sha256"],
                     image_sha256=_sha(rebuilt))
            _read_pinned(initramfs_extractor_path, value["initramfs_extractor_sha256"])
            inspected = runner([str(initramfs_extractor_path), str(initrd_path),
                                str(extracted)], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=300, check=False)
            if inspected.returncode:
                raise OverrideInstallError("initramfs extraction failed")
            if len(inspected.stdout or b"") > MAX_COMMAND_OUTPUT_BYTES:
                raise OverrideInstallError("initramfs extraction output exceeded 4 MiB")
            expected_archive = {
                ("lib/firmware/nvidia/" + OPTION_FIRMWARE_NAME + "/" + name):
                record.wire_bytes()
                for name, record in zip(firmware_files, records)
            }
            expected_archive["etc/modprobe.d/170hx-xray-rom-overrides.conf"] = config
            closure = _verify_extracted_closure(extracted, expected_archive)
            _journal(journal, "initramfs-byte-closure-verified",
                     file_sha256=closure)
            shutil.rmtree(extracted)
            result = {
                "schema": SCHEMA, "status": "host-staged; next-driver-load-verification-pending",
                "manifest_sha256": manifest_hash, "cards": identities,
                "prior_uuid_claims": [card["uuid"] for card in value["cards"]],
                "prior_uuid_live_verified_at_stage": False,
                "nvflash_vbios_export_forms": backup_forms,
                "full_spi_proven_per_card": {
                    bdf: form == "exact-1MiB-full-SPI"
                    for bdf, form in backup_forms.items()},
                "selected_highest_watts": value["watts"],
                "on_disk_driver_version": module_version,
                "power_limit_changed": False, "driver_reloaded": False,
                "initramfs_before_sha256": _sha(initrd),
                "initramfs_after_sha256": _sha(rebuilt),
                "initramfs_byte_closure_sha256": closure,
                "option_ascii_bytes": len(option.encode("ascii")),
                "journal": str(journal),
                "recovery_dir": str(directory),
                "board_power_qualified": False,
                "bootloader_selected_rebuilt_initrd_verified": False,
                "loaded_driver_module_hash_verified": False,
                "loaded_vbios_image_bytes_verified": False,
                "uuid_die_identity_live_verified_at_stage": False,
            }
            _exclusive_bytes(directory / "result.json",
                             (json.dumps(result, sort_keys=True, indent=2) + "\n").encode())
            _journal(journal, "host-stage-complete", result_sha256=_sha(
                (directory / "result.json").read_bytes()))
            return result
        except BaseException as exc:
            try:
                _journal(journal, "poisoned" if host_started else "refused",
                         reason=str(exc), host_files_may_be_partial=host_started,
                         automatic_rollback=False)
            except BaseException as journal_exc:
                raise OverrideInstallError(
                    "host stage uncertain and poison journal failed; "
                    "inspect pre-command recovery evidence, do not retry") from journal_exc
            raise OverrideInstallError("host stage uncertain; inspect recovery directory, do not retry") from exc


def _read_loaded_option(proc_params: Path) -> str | None:
    text = _read_regular_bounded(proc_params, maximum=MAX_CONF_BYTES).decode(
        "utf-8", "replace")
    matches = re.findall(r'^RegistryBinaryFilePerDevice:\s*"([^"\n]*)"\s*$',
                         text, flags=re.MULTILINE)
    if len(matches) != 1:
        return None
    return matches[0]


def verify_overrides(*, manifest: dict[str, Any], stage_result_path: Path,
                     stage_result_sha256: str, nvidia_smi_path: Path,
                     nvidia_smi_sha256: str, output_dir: Path,
                     paths: HostPaths = HostPaths(),
                     proc_params: Path = Path("/proc/driver/nvidia/params"),
                     lock_path: Path = LIVE_HOST_LOCK,
                     runner: Callable[..., Any] = _bounded_runner) -> dict[str, Any]:
    """Read only: prove next-load option and NVML-reported range per exact card."""
    value = _validate_manifest(manifest)
    stage_raw = _read_pinned(stage_result_path, stage_result_sha256,
                             maximum=MAX_CONF_BYTES)
    try:
        stage = json.loads(stage_raw, object_pairs_hook=_strict_pairs)
    except (ValueError, UnicodeError) as exc:
        raise OverrideInstallError("stage result is not strict JSON") from exc
    canonical = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if (not isinstance(stage, dict) or stage.get("schema") != SCHEMA or
            stage.get("manifest_sha256") != _sha(canonical) or
            stage.get("selected_highest_watts") != value["watts"] or
            stage.get("status") != "host-staged; next-driver-load-verification-pending"):
        raise OverrideInstallError("stage result does not bind this manifest")
    smi = _read_pinned(nvidia_smi_path, nvidia_smi_sha256)
    expected_option = encode_option_text([card["bdf"] for card in value["cards"]],
                                         value["watts"])
    with _host_lock(lock_path):
        option_loaded = _read_loaded_option(proc_params)
        directory = _new_private_recovery_dir(output_dir)
        pinned_smi = directory / "nvidia-smi.pinned"
        _exclusive_bytes(pinned_smi, smi)
        pinned_smi.chmod(0o700)
        rows = []
        for card in value["cards"]:
            bdf = card["bdf"]
            identity = _bound_pci_identity(bdf, paths.pci)
            if (identity["device"] != 0x20B5 or
                    identity["subsystem_device"] != card["subsystem_device"] or
                    identity["physical_path"] != card["physical_path"]):
                raise OverrideInstallError("post-load PCI identity differs")
            command = [str(pinned_smi), "-i", card["uuid"],
                       "--query-gpu=uuid,pci.bus_id,vbios_version,driver_version,power.min_limit,power.max_limit,power.limit",
                       "--format=csv,noheader,nounits"]
            completed = runner(command, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=15, check=False)
            output = completed.stdout or b""
            if isinstance(output, bytes):
                output = output.decode("utf-8", "replace")
            if completed.returncode or len(output) > 4096:
                raise OverrideInstallError("post-load nvidia-smi query failed")
            lines = [line.strip() for line in output.splitlines() if line.strip()]
            if len(lines) != 1:
                raise OverrideInstallError("post-load nvidia-smi returned multiple rows")
            fields = [part.strip() for part in lines[0].split(",")]
            if len(fields) != 7:
                raise OverrideInstallError("post-load nvidia-smi row is malformed")
            observed_uuid, observed_bdf, version, loaded_driver_version = fields[:4]
            domain, sep, rest = observed_bdf.lower().partition(":")
            if (not sep or not re.fullmatch(r"[0-9a-f]{4}|[0-9a-f]{8}", domain)
                    or not re.fullmatch(r"[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]", rest)):
                raise OverrideInstallError("post-load PCI BDF is malformed")
            observed_bdf = f"{int(domain, 16):04x}:{rest}"
            if (observed_uuid != card["uuid"] or observed_bdf != bdf or
                    version != "92.00.A0.00.03"):
                raise OverrideInstallError("post-load UUID/BDF/VBIOS version differs")
            try:
                minimum, maximum, current = [float(item) for item in fields[4:]]
            except ValueError as exc:
                raise OverrideInstallError("post-load power range is unavailable") from exc
            if not (all(math.isfinite(x) for x in (minimum, maximum, current)) and
                    0 < minimum <= current <= maximum <= 500):
                raise OverrideInstallError("post-load power range is incoherent")
            rows.append({"bdf": bdf, "uuid": observed_uuid,
                         "vbios_version": version,
                         "loaded_driver_version": loaded_driver_version,
                         "driver_version_accepted": (
                             loaded_driver_version == value["driver_version"] and
                             (major := _driver_major(loaded_driver_version)) is not None and
                             major >= MIN_DRIVER_MAJOR),
                         "minimum_watts": minimum,
                         "maximum_watts": maximum, "current_watts": current,
                         "selected_maximum_accepted": abs(maximum - value["watts"]) <= 0.5,
                         "100w_floor_accepted": abs(minimum - 100.0) <= 0.5})
        option_stable = option_loaded == _read_loaded_option(proc_params)
        report = {
            "schema": "170hx-xray-oc-override-postload-v1",
            "status": ("driver-option-and-range-observed; image-and-board-unqualified"
                       if option_stable and option_loaded == expected_option and
                       all(row["driver_version_accepted"] and
                           row["selected_maximum_accepted"] and
                           row["100w_floor_accepted"] for row in rows)
                       else "driver-option-version-or-power-choice-refused"),
            "stage_result_sha256": stage_result_sha256,
            "loaded_option_exact": option_stable and option_loaded == expected_option,
            "option_ascii_bytes": len(expected_option.encode("ascii")),
            "cards": rows, "driver_image_bytes_observed": False,
            "loaded_driver_module_hash_verified": False,
            "offset_range_verified": False, "board_power_qualified": False,
            "power_limit_changed": False, "driver_reloaded": False,
        }
        _exclusive_bytes(directory / "result.json",
                         (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())
        return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    review = commands.add_parser("review", help="validate manifest and show confirmation token")
    review.add_argument("--manifest", type=Path, required=True)
    stage = commands.add_parser("stage", help="stage host files and rebuild initramfs")
    stage.add_argument("--manifest", type=Path, required=True)
    stage.add_argument("--rom", type=Path, required=True)
    stage.add_argument("--nvflash", type=Path, required=True)
    stage.add_argument("--driver-module", type=Path, required=True)
    stage.add_argument("--modinfo", type=Path, required=True)
    stage.add_argument("--initramfs-tool", type=Path, required=True)
    stage.add_argument("--initramfs-extractor", type=Path, required=True)
    stage.add_argument("--initrd", type=Path, required=True)
    stage.add_argument("--output-dir", type=Path, required=True)
    stage.add_argument("--confirm", required=True)
    verify = commands.add_parser("verify", help="read-only post-load uptake check")
    verify.add_argument("--manifest", type=Path, required=True)
    verify.add_argument("--stage-result", type=Path, required=True)
    verify.add_argument("--stage-result-sha256", required=True)
    verify.add_argument("--nvidia-smi", type=Path, required=True)
    verify.add_argument("--nvidia-smi-sha256", required=True)
    verify.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = load_manifest(args.manifest)
        if args.action == "review":
            canonical = (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode()
            report = {
                "schema": SCHEMA,
                "manifest_sha256": _sha(canonical),
                "confirmation_token": f"OC-OVERRIDE:{_sha(canonical)}:{manifest['watts']}",
                "cards": [card["bdf"] for card in manifest["cards"]],
                "selected_highest_watts": manifest["watts"],
                "status": "manifest-shape-reviewed; no live identity or backup check",
            }
        elif args.action == "stage":
            report = stage_overrides(
                manifest=manifest, rom_path=args.rom, nvflash_path=args.nvflash,
                driver_module_path=args.driver_module,
                modinfo_path=args.modinfo,
                initramfs_tool_path=args.initramfs_tool,
                initramfs_extractor_path=args.initramfs_extractor,
                initrd_path=args.initrd, output_dir=args.output_dir,
                confirm=args.confirm,
            )
        else:
            report = verify_overrides(
                manifest=manifest, stage_result_path=args.stage_result,
                stage_result_sha256=args.stage_result_sha256,
                nvidia_smi_path=args.nvidia_smi,
                nvidia_smi_sha256=args.nvidia_smi_sha256,
                output_dir=args.output_dir,
            )
    except (OverrideInstallError, BackupBlocked, OSError, ValueError) as exc:
        parser.exit(2, f"refused: {exc}\n")
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
