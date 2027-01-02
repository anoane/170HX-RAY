# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded, read-only host log and backup inventory for GA100 investigations.

Console 18d369 introduced multi-boot system logs and host support data. This
independent implementation returns evidence-graded samples. Raw log messages
are omitted by default and are never added to XRAY support ZIPs automatically.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import select
import stat
import subprocess  # nosec B404
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

SCHEMA = "170hx-xray-system-diagnostics-v1"
SOURCE_COMMIT = "18d36920e896ccbff45aea7e720834c9bfede17f"
MAX_BOOT_COUNT = 12
MAX_EVENTS = 2000
MAX_JOURNAL_BYTES = 2 * 1024 * 1024
MAX_SYSLOG_BYTES = 4 * 1024 * 1024
MAX_MESSAGE_CHARS = 1000
MAX_BACKUP_FILES = 256
MAX_BACKUP_ENTRIES = 4096
MAX_BACKUP_FILE_BYTES = 256 * 1024 * 1024
MAX_BACKUP_TOTAL_BYTES = 1024 * 1024 * 1024
MAX_HOST_FILE_BYTES = 16 * 1024
MAX_PSTORE_ENTRIES = 128
MAX_PSTORE_FILES = 20
MAX_PSTORE_FILE_BYTES = 2 * 1024 * 1024
MAX_PSTORE_TOTAL_BYTES = 16 * 1024 * 1024
COMMAND_TIMEOUT_SECONDS = 10.0
SOURCES = frozenset(("all", "gpu", "kernel", "xray", "console"))
LEVELS = frozenset((3, 4, 7))
JOURNAL_BINARIES = (Path("/usr/bin/journalctl"), Path("/bin/journalctl"))
SYSLOG_FILES = (Path("/var/log/syslog"), Path("/var/log/messages"))
HOST_FILES = {
    "os_release": Path("/etc/os-release"),
    "nvidia_module_version": Path("/sys/module/nvidia/version"),
    "nvidia_driver_version": Path("/proc/driver/nvidia/version"),
    "board_vendor": Path("/sys/class/dmi/id/board_vendor"),
    "board_name": Path("/sys/class/dmi/id/board_name"),
    "bios_version": Path("/sys/class/dmi/id/bios_version"),
}
PCI_DEVICES = Path("/sys/bus/pci/devices")
PSTORE_ROOTS = (("systemd-pstore", Path("/var/lib/systemd/pstore")),
                ("kernel-pstore", Path("/sys/fs/pstore")))
GPU_RE = re.compile(r"\bnvrm\b|\bnvidia\b|\bxid\b|\bga100\b|\b10de\b|gpu[-_]unlock", re.IGNORECASE)
XID_RE = re.compile(r"\bXid\b(?:\s*\([^)]{0,80}\))?\s*:\s*(\d{1,4})?", re.IGNORECASE)
AER_RE = re.compile(r"\bAER\b|PCIe Bus Error|bridge window|resource sanity", re.IGNORECASE)
XRAY_RE = re.compile(r"170hx[-_]xray|\bxray\b", re.IGNORECASE)
CONSOLE_RE = re.compile(
    r"\bga100[-_][a-z0-9._-]+\.service\b|\bga100[-_]fuse[-_]console\b",
    re.IGNORECASE)
SECRET_RE = (
    re.compile(r"\b(?:Bearer\s+)[^\s,;]+", re.IGNORECASE),
    re.compile(r"\b(?:ghp_|github_pat_|glpat-|sk-)[A-Za-z0-9_-]{10,}"),
    re.compile(
        r"\b(?:password|passwd|passphrase|token|secret|wallet|api[-_]?key)"
        r"\s*[=:]\s*['\"]?[^\s,;'\"]+", re.IGNORECASE),
    re.compile(r"\w+://[^\s:/@]+:[^\s/@]+@"),
)


class SystemDiagnosticsError(ValueError):
    """The requested read cannot be represented or safely bounded."""


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _strict_int(value: object) -> bool:
    """Reject bool values where a numeric limit or boot index is required."""
    return isinstance(value, int) and not isinstance(value, bool)


def _protected_executable(candidates: tuple[Path, ...]) -> str | None:
    for candidate in candidates:
        try:
            mode = candidate.lstat()
        except OSError:
            continue
        if (stat.S_ISREG(mode.st_mode) and not candidate.is_symlink()
                and mode.st_uid == 0 and not mode.st_mode & 0o022
                and os.access(candidate, os.X_OK)):
            return str(candidate)
    return None


# The explicit process lifecycle is needed to kill on a byte/timeout bound.
def _bounded_command(command: list[str], *, maximum: int = MAX_JOURNAL_BYTES,
                     timeout: float = COMMAND_TIMEOUT_SECONDS) -> dict[str, Any]:
    # pylint: disable=too-many-locals
    """Read a bounded pipe; timeout and truncation remain visible to callers."""
    if maximum <= 0 or timeout <= 0:
        raise SystemDiagnosticsError("command bounds must be positive")
    try:
        process = subprocess.Popen(  # nosec B603  # pylint: disable=consider-using-with
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, close_fds=True)
    except OSError as exc:
        return {"status": "unavailable", "returncode": None, "data": b"",
                "truncated": False, "timed_out": False,
                "reason": type(exc).__name__}
    if process.stdout is None:
        process.kill()
        process.wait()
        raise SystemDiagnosticsError("journalctl pipe unavailable")
    stream = process.stdout
    data = bytearray()
    deadline = time.monotonic() + timeout
    timed_out = False
    truncated = False
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            ready, _writable, _exceptional = select.select(
                [stream], [], [], min(remaining, 0.25))
            if not ready:
                continue
            chunk = os.read(stream.fileno(), min(65536, maximum + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > maximum:
                del data[maximum:]
                truncated = True
                break
    finally:
        if (timed_out or truncated) and process.poll() is None:
            process.kill()
        try:
            returncode = process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            process.kill()
            returncode = process.wait()
        stream.close()
    return {"status": "bounded-sample", "returncode": returncode,
            "data": bytes(data), "truncated": truncated,
            "timed_out": timed_out, "reason": None}


def _redact(value: str) -> str:
    text = value[:MAX_MESSAGE_CHARS]
    for pattern in SECRET_RE:
        text = pattern.sub("[redacted]", text)
    return "".join(character if character.isprintable() else " " for character in text)


def _message(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list) and len(value) <= 8192 and all(
            _strict_int(byte) and 0 <= byte <= 255 for byte in value):
        return bytes(value).decode("utf-8", "replace")
    return ""


def _event_kind(message: str, origin: str) -> tuple[str, int | None]:
    match = XID_RE.search(message)
    if match:
        return "xid", int(match.group(1)) if match.group(1) else None
    if AER_RE.search(message):
        return "pcie-or-aer", None
    if CONSOLE_RE.search(message + " " + origin):
        return "console", None
    if XRAY_RE.search(message + " " + origin):
        return "xray", None
    if GPU_RE.search(message + " " + origin):
        return "gpu-or-driver", None
    return "other", None


def _event_from_journal(line: bytes, *, include_messages: bool) -> dict[str, Any] | None:
    try:
        record = json.loads(line.decode("utf-8", "replace"),
                            parse_constant=lambda _value: (_ for _ in ()).throw(ValueError()))
        if not isinstance(record, dict):
            return None
        message = _message(record.get("MESSAGE"))
        origin = _message(record.get("SYSLOG_IDENTIFIER") or record.get("_COMM"))
        unit = _message(record.get("_SYSTEMD_UNIT") or record.get("UNIT"))
        if unit:
            origin = f"{origin} {unit}".strip()
        priority = int(record.get("PRIORITY", 6))
        timestamp = int(record.get("__REALTIME_TIMESTAMP", 0))
        if not 0 <= priority <= 7 or timestamp < 0:
            return None
        kind, xid = _event_kind(message, origin)
        event: dict[str, Any] = {
            "kind": kind, "xid_code": xid, "priority": priority,
            "timestamp_utc": (datetime.datetime.fromtimestamp(
                timestamp / 1_000_000, datetime.timezone.utc).isoformat()
                if timestamp else None),
        }
        if include_messages:
            event["message_best_effort_redacted"] = _redact(message)
            event["origin_best_effort_redacted"] = _redact(origin)
        return event
    except (ValueError, OverflowError, OSError, TypeError):
        return None


def _matches_source(event: dict[str, Any], source: str) -> bool:
    if source == "all":
        return True
    if source == "gpu":
        return str(event["kind"]) in ("xid", "gpu-or-driver", "pcie-or-aer")
    if source in ("xray", "console"):
        return str(event["kind"]) == source
    return True  # kernel filtering is performed by journalctl --dmesg


def _summarize(events: list[dict[str, Any]]) -> dict[str, Any]:
    by_kind: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    for event in events:
        kind = str(event["kind"])
        priority = str(event["priority"]) if event["priority"] is not None else "unknown"
        by_kind[kind] = by_kind.get(kind, 0) + 1
        by_priority[priority] = by_priority.get(priority, 0) + 1
    return {"sampled_events": len(events), "by_kind": by_kind,
            "by_priority": by_priority,
            "sampled_errors": sum(event["priority"] is not None and
                                  event["priority"] <= 3 for event in events),
            "sampled_warnings": sum(event["priority"] == 4 for event in events),
            "sampled_xids": by_kind.get("xid", 0),
            "absence_proven": False}


def _read_syslog_tail(path: Path) -> dict[str, Any]:
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode):
                raise SystemDiagnosticsError("fallback syslog is not a regular file")
            start = max(0, info.st_size - MAX_SYSLOG_BYTES)
            os.lseek(descriptor, start, os.SEEK_SET)
            data = os.read(descriptor, MAX_SYSLOG_BYTES)
            after = os.fstat(descriptor)
            if (info.st_dev, info.st_ino, info.st_size) != (
                    after.st_dev, after.st_ino, after.st_size):
                raise SystemDiagnosticsError("fallback syslog changed during read")
            return {"data": data, "tail_omitted": start > 0}
        finally:
            os.close(descriptor)
    except OSError as exc:
        raise SystemDiagnosticsError(
            f"fallback syslog cannot be read: {type(exc).__name__}") from exc


def list_journal_boots() -> dict[str, Any]:
    """List available boot indexes without inferring an absent boot from failure."""
    result: dict[str, Any] = {
        "schema": SCHEMA, "generated_utc": _utc_now(),
        "hardware_access_performed": False, "execution_authorized": False,
        "boots": [], "complete_boot_list": False,
    }
    executable = _protected_executable(JOURNAL_BINARIES)
    if executable is None:
        result.update(status="unavailable", reason="protected journalctl unavailable")
        return result
    output = _bounded_command([executable, "--list-boots", "--no-pager", "-o", "json"])
    result.update(returncode=output["returncode"], timed_out=output["timed_out"],
                  truncated=output["truncated"], raw_bytes_examined=len(output["data"]))
    if output["returncode"] != 0 or output["timed_out"] or output["truncated"]:
        result.update(status="incomplete",
                      reason="journalctl did not return a bounded complete list")
        return result
    try:
        source = json.loads(output["data"].decode("utf-8", "replace"))
        if not isinstance(source, list):
            raise TypeError("unexpected boot-list shape")
        rows: list[dict[str, int | str]] = []
        for item in source:
            if not isinstance(item, dict):
                continue
            index = int(item["index"])
            if not -1000 <= index <= 0:
                continue
            start = int(item["first_entry"])
            end = int(item["last_entry"])
            if start < 0 or end < start:
                continue
            rows.append({
                "boot": index,
                "start_utc": datetime.datetime.fromtimestamp(
                    start / 1_000_000, datetime.timezone.utc).isoformat(),
                "end_utc": datetime.datetime.fromtimestamp(
                    end / 1_000_000, datetime.timezone.utc).isoformat(),
            })
        rows.sort(key=lambda item: int(item["boot"]), reverse=True)
    except (ValueError, KeyError, TypeError, OverflowError, OSError):
        result.update(status="unparseable", reason="journal boot-list shape or value invalid")
        return result
    result.update(status="complete", boots=rows[:MAX_BOOT_COUNT],
                  complete_boot_list=len(rows) <= MAX_BOOT_COUNT,
                  boots_omitted=max(0, len(rows) - MAX_BOOT_COUNT))
    return result


def collect_log_snapshot(*, boot: int = 0, source: str = "gpu", level: int = 7,
                         find: str = "", max_events: int = 200,
                         include_messages: bool = False) -> dict[str, Any]:
    # pylint: disable=too-many-arguments,too-many-locals,too-many-branches,too-many-statements
    """Collect one bounded boot sample without any GPU query or state change.

    The command and fallback paths are fixed; the CLI accepts neither an
    executable nor an arbitrary filesystem path for host-log collection.
    """
    if not _strict_int(boot) or not -11 <= boot <= 0:
        raise SystemDiagnosticsError("boot must be 0 through -11")
    if (source not in SOURCES or not _strict_int(level) or level not in LEVELS
            or not _strict_int(max_events) or not 1 <= max_events <= MAX_EVENTS):
        raise SystemDiagnosticsError("source or event bound differs")
    if (not isinstance(find, str) or len(find) > 200 or
            any(not character.isprintable() for character in find)):
        raise SystemDiagnosticsError("find must be at most 200 printable characters")
    find = find.strip().lower()
    if not isinstance(include_messages, bool):
        raise SystemDiagnosticsError("include_messages must be Boolean")
    executable = _protected_executable(JOURNAL_BINARIES)
    snapshot: dict[str, Any] = {
        "schema": SCHEMA, "generated_utc": _utc_now(),
        "boot": boot, "source_filter": source, "priority_ceiling": level,
        "find_applied_after_redaction": bool(find), "max_events": max_events,
        "includes_message_text": include_messages,
        "message_redaction_is_complete": False,
        "hardware_access_performed": False, "execution_authorized": False,
    }
    if executable is not None:
        command = [executable, f"--boot={boot}", f"--priority={level}",
                   "--reverse", "--output=json", "--no-pager", "--quiet",
                   "-n", str(MAX_EVENTS)]
        if source == "kernel":
            command.append("--dmesg")
        elif source == "console":
            command.append("--unit=ga100-*")
        result = _bounded_command(command)
        data = result["data"]
        rows = data.split(b"\n")
        if not data.endswith(b"\n"):
            rows.pop()  # a truncated final JSON record must not become evidence
        parsed = [_event_from_journal(row, include_messages=True)
                  for row in rows if row]
        events = []
        for event in parsed:
            if event is None or not _matches_source(event, source):
                continue
            if find and find not in (event["message_best_effort_redacted"] + " " +
                                     event["origin_best_effort_redacted"]).lower():
                continue
            if not include_messages:
                event.pop("message_best_effort_redacted")
                event.pop("origin_best_effort_redacted")
            events.append(event)
            if len(events) >= max_events:
                break
        snapshot.update({
            "origin": "systemd-journal", "status": result["status"],
            "returncode": result["returncode"], "timed_out": result["timed_out"],
            "truncated": result["truncated"],
            "parse_errors": len(parsed) - sum(item is not None for item in parsed),
            "raw_bytes_examined": len(data), "events": events,
            "summary": _summarize(events),
            "complete_boot_log": False,
        })
        if result["timed_out"] or result["truncated"]:
            snapshot["status"] = "incomplete"
        elif result["returncode"] not in (0, None):
            snapshot["status"] = "command-failed"
        return snapshot
    if boot != 0:
        snapshot.update({"origin": None, "status": "unavailable",
                         "reason": "historical boots require systemd journal",
                         "events": [], "summary": _summarize([]),
                         "complete_boot_log": False})
        return snapshot
    for path in SYSLOG_FILES:
        try:
            tail = _read_syslog_tail(path)
        except SystemDiagnosticsError:
            continue
        if level != 7:
            snapshot.update({
                "origin": "syslog-file-tail", "status": "severity-unavailable",
                "fallback_file": str(path), "events": [],
                "summary": _summarize([]), "complete_boot_log": False,
            })
            return snapshot
        lines = tail["data"].decode("utf-8", "replace").splitlines()
        events = []
        for line in reversed(lines):
            if source == "kernel" and re.search(r"\bkernel(?:\[\d+\])?:", line,
                                                 re.IGNORECASE) is None:
                continue
            kind, xid = _event_kind(line, "")
            event = {"kind": kind, "xid_code": xid, "priority": None,
                     "timestamp_utc": None}
            if source not in ("all", "kernel") and not _matches_source(event, source):
                continue
            redacted = _redact(line)
            if find and find not in redacted.lower():
                continue
            if include_messages:
                event["message_best_effort_redacted"] = redacted
            events.append(event)
            if len(events) >= max_events:
                break
        snapshot.update({
            "origin": "syslog-file-tail", "status": "bounded-sample",
            "fallback_file": str(path), "tail_omitted": tail["tail_omitted"],
            "severity_available": False, "events": events,
            "summary": _summarize(events), "complete_boot_log": False,
        })
        return snapshot
    snapshot.update({"origin": None, "status": "unavailable",
                     "reason": "no readable systemd journal or syslog file",
                     "events": [], "summary": _summarize([]),
                     "complete_boot_log": False})
    return snapshot


def inventory_backups(root: Path) -> dict[str, Any]:
    # pylint: disable=too-many-statements
    """Hash regular backup files beneath a chosen root, never copying bytes."""
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise SystemDiagnosticsError("backup root must be an absolute real directory")
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise SystemDiagnosticsError("platform lacks safe no-follow directory reads")
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    root_fd = os.open(root, flags)
    files: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    cumulative = 0
    entries_seen = 0

    def scan(directory_fd: int, relative: str, depth: int) -> None:
        # pylint: disable=too-many-locals,too-many-branches,too-many-statements
        nonlocal cumulative, entries_seen
        if depth > 4:
            skipped.append({"path": relative, "reason": "depth-limit"})
            return
        with os.scandir(directory_fd) as entries:
            names = []
            for entry in entries:
                names.append(entry.name)
                if entries_seen + len(names) > MAX_BACKUP_ENTRIES:
                    raise SystemDiagnosticsError("backup inventory entry budget exceeded")
            names.sort()
        for name in names:
            entries_seen += 1
            if entries_seen > MAX_BACKUP_ENTRIES:
                raise SystemDiagnosticsError("backup inventory entry budget exceeded")
            path = f"{relative}/{name}" if relative else name
            info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode):
                skipped.append({"path": path, "reason": "symlink"})
                continue
            if stat.S_ISDIR(info.st_mode):
                child_fd = os.open(name, flags, dir_fd=directory_fd)
                try:
                    scan(child_fd, path, depth + 1)
                finally:
                    os.close(child_fd)
                continue
            if not stat.S_ISREG(info.st_mode):
                skipped.append({"path": path, "reason": "not-regular"})
                continue
            if len(files) >= MAX_BACKUP_FILES:
                raise SystemDiagnosticsError("backup inventory file count exceeded")
            fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW,
                         dir_fd=directory_fd)
            try:
                before = os.fstat(fd)
                if not stat.S_ISREG(before.st_mode):
                    raise SystemDiagnosticsError("backup changed to a non-regular file")
                if before.st_size > MAX_BACKUP_FILE_BYTES:
                    skipped.append({"path": path, "reason": "file-size-limit"})
                    continue
                cumulative += before.st_size
                if cumulative > MAX_BACKUP_TOTAL_BYTES:
                    raise SystemDiagnosticsError("backup inventory byte budget exceeded")
                digest = hashlib.sha256()
                actual = 0
                while True:
                    chunk = os.read(fd, 1024 * 1024)
                    if not chunk:
                        break
                    actual += len(chunk)
                    if actual > MAX_BACKUP_FILE_BYTES:
                        raise SystemDiagnosticsError("backup grew beyond size limit")
                    digest.update(chunk)
                after = os.fstat(fd)
                previous = (before.st_dev, before.st_ino,
                            before.st_size, before.st_mtime_ns)
                current = (after.st_dev, after.st_ino,
                           after.st_size, after.st_mtime_ns)
                if previous != current or actual != before.st_size:
                    raise SystemDiagnosticsError("backup changed during hashing")
                files.append({"relative_path": path, "size_bytes": actual,
                              "sha256": digest.hexdigest()})
            finally:
                os.close(fd)

    try:
        scan(root_fd, "", 0)
    finally:
        os.close(root_fd)
    return {"schema": "170hx-xray-backup-inventory-v1",
            "root": str(root), "files": files, "skipped": skipped,
            "backup_bytes_copied": False, "execution_authorized": False,
            "hardware_access_performed": False}


def _read_host_file(path: Path) -> str:
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise SystemDiagnosticsError("host source is not a regular file")
        data = os.read(descriptor, MAX_HOST_FILE_BYTES + 1)
        if len(data) > MAX_HOST_FILE_BYTES:
            raise SystemDiagnosticsError("host source exceeds read bound")
        return data.decode("utf-8", "replace")
    finally:
        os.close(descriptor)


def collect_host_inventory() -> dict[str, Any]:
    # pylint: disable=too-many-branches
    """Fixed-path host and driver inventory; never call nvidia-smi or load a driver."""
    kernel = platform.uname()
    output: dict[str, Any] = {
        "schema": "170hx-xray-host-inventory-v1",
        "generated_utc": _utc_now(),
        "kernel": {"system": kernel.system, "release": kernel.release,
                   "version": kernel.version, "machine": kernel.machine},
        "fixed_sources": {}, "nvidia_pci_devices": [], "missing_sources": [],
        "message_redaction_is_complete": False,
        "hardware_access_performed": False, "execution_authorized": False,
    }
    for name, path in HOST_FILES.items():
        try:
            value = _read_host_file(path)
        except (OSError, SystemDiagnosticsError) as exc:
            output["missing_sources"].append({"source": name,
                                              "reason": type(exc).__name__})
            continue
        if name == "os_release":
            fields = {}
            for line in value.splitlines():
                if "=" not in line:
                    continue
                key, raw = line.split("=", 1)
                if key in ("ID", "VERSION_ID", "PRETTY_NAME"):
                    fields[key] = _redact(raw.strip().strip('"\''))
            output["fixed_sources"][name] = fields
        else:
            output["fixed_sources"][name] = _redact(value.strip())
    try:
        entries = sorted(PCI_DEVICES.iterdir(), key=lambda path: path.name)
        if len(entries) > 1024:
            raise SystemDiagnosticsError("PCI directory entry budget exceeded")
        for entry in entries:
            if re.fullmatch(
                    r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]",
                    entry.name) is None:
                continue
            try:
                if _read_host_file(entry / "vendor").strip().lower() != "0x10de":
                    continue
                fields = {"bdf": entry.name}
                for field in ("device", "subsystem_vendor", "subsystem_device"):
                    value = _read_host_file(entry / field).strip().lower()
                    if re.fullmatch(r"0x[0-9a-f]{4}", value) is None:
                        raise SystemDiagnosticsError("PCI identifier has unexpected shape")
                    fields[field] = value
                output["nvidia_pci_devices"].append(fields)
            except (OSError, SystemDiagnosticsError):
                output["missing_sources"].append({"source": f"pci:{entry.name}",
                                                  "reason": "unreadable-or-invalid"})
    except (OSError, SystemDiagnosticsError) as exc:
        output["missing_sources"].append({"source": "pci-device-list",
                                          "reason": type(exc).__name__})
    return output


def collect_pstore_inventory(
        roots: tuple[tuple[str, Path], ...] = PSTORE_ROOTS) -> dict[str, Any]:
    """Hash bounded crash records without exporting filenames or log text.

    Empty readable directories are not proof that no crash occurred: pstore
    support, retention, and systemd collection policy vary by host.
    """
    entries: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    total_bytes = 0
    complete = True
    for label, root in roots:
        source: dict[str, Any] = {"source": label, "status": "unavailable"}
        sources.append(source)
        try:
            if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
                raise SystemDiagnosticsError("no-follow directory access unavailable")
            directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                with os.scandir(directory) as iterator:
                    names = []
                    for child in iterator:
                        names.append(child.name)
                        if len(names) > MAX_PSTORE_ENTRIES:
                            raise SystemDiagnosticsError("pstore entry budget exceeded")
                source["status"] = "bounded-scan"
                source["entries_examined"] = len(names)
                for name in sorted(names):
                    before_path = os.stat(name, dir_fd=directory, follow_symlinks=False)
                    if not stat.S_ISREG(before_path.st_mode):
                        continue
                    if len(entries) >= MAX_PSTORE_FILES:
                        raise SystemDiagnosticsError("pstore file count exceeded")
                    if before_path.st_size > MAX_PSTORE_FILE_BYTES:
                        raise SystemDiagnosticsError("pstore file size exceeded")
                    fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW,
                                 dir_fd=directory)
                    try:
                        before = os.fstat(fd)
                        if not stat.S_ISREG(before.st_mode):
                            raise SystemDiagnosticsError("pstore file changed type")
                        if (before.st_dev, before.st_ino) != (
                                before_path.st_dev, before_path.st_ino):
                            raise SystemDiagnosticsError("pstore file changed before open")
                        digest = hashlib.sha256()
                        size = 0
                        while True:
                            chunk = os.read(fd, 65536)
                            if not chunk:
                                break
                            size += len(chunk)
                            total_bytes += len(chunk)
                            if size > MAX_PSTORE_FILE_BYTES or total_bytes > MAX_PSTORE_TOTAL_BYTES:
                                raise SystemDiagnosticsError("pstore byte budget exceeded")
                            digest.update(chunk)
                        after = os.fstat(fd)
                        before_id = (before.st_dev, before.st_ino, before.st_size,
                                     before.st_mtime_ns)
                        after_id = (after.st_dev, after.st_ino, after.st_size,
                                    after.st_mtime_ns)
                        if before_id != after_id or size != before.st_size:
                            raise SystemDiagnosticsError("pstore file changed during read")
                        entries.append({"source": label,
                                        "name_sha256": hashlib.sha256(name.encode()).hexdigest(),
                                        "size_bytes": size, "content_sha256": digest.hexdigest()})
                    finally:
                        os.close(fd)
            finally:
                os.close(directory)
        except (OSError, SystemDiagnosticsError) as exc:
            complete = False
            source["status"] = "incomplete"
            source["reason"] = type(exc).__name__
    return {"schema": "170hx-xray-pstore-inventory-v1",
            "generated_utc": _utc_now(),
            "status": "bounded-scan" if complete else "incomplete",
            "sources": sources, "entries": entries,
            "content_bytes_examined": total_bytes,
            "raw_filenames_included": False, "raw_content_included": False,
            "absence_proven": False, "hardware_access_performed": False,
            "execution_authorized": False}


def write_support_bundle(output: Path, *, backup_root: Path | None = None,
                         boot_count: int = 3) -> dict[str, Any]:
    # pylint: disable=too-many-locals,too-many-branches
    """Create an explicit mode-0600 ZIP of bounded summaries and checksums.

    This does not copy backup bytes or log messages. The manifest hashes all
    payload entries; its own self-hash is intentionally omitted.
    """
    if not _strict_int(boot_count) or not 1 <= boot_count <= 3:
        raise SystemDiagnosticsError("boot count must be 1 through 3")
    if not output.is_absolute() or output.suffix.lower() != ".zip":
        raise SystemDiagnosticsError("support output must be an absolute .zip path")
    if not output.parent.is_dir() or output.parent.is_symlink() or os.path.lexists(output):
        raise SystemDiagnosticsError("output parent invalid or support ZIP already exists")
    entries: dict[str, bytes] = {}
    missing: list[dict[str, str]] = []

    def add(name: str, value: dict[str, Any]) -> None:
        entries[name] = (json.dumps(value, sort_keys=True, indent=2,
                                    allow_nan=False) + "\n").encode("utf-8")

    host = collect_host_inventory()
    add("host.json", host)
    missing.extend(host["missing_sources"])
    pstore = collect_pstore_inventory()
    add("crash-pstore.json", pstore)
    for source in pstore["sources"]:
        if source["status"] != "bounded-scan":
            missing.append({"source": source["source"], "reason": source["status"]})
    boots = list_journal_boots()
    add("journal-boots.json", boots)
    if boots["status"] != "complete":
        missing.append({"source": "journal-boot-list", "reason": boots["status"]})
    available = {row["boot"] for row in boots["boots"]} if boots["status"] == "complete" else {0}
    for index in range(boot_count):
        boot = -index
        if boot not in available and boot != 0:
            missing.append({"source": f"journal-boot:{boot}",
                            "reason": "not-listed-or-list-unavailable"})
            continue
        for source in ("all", "gpu", "xray", "console"):
            snapshot = collect_log_snapshot(boot=boot, source=source,
                                            max_events=500, include_messages=False)
            add(f"logs/boot-{index}-{source}.json", snapshot)
            if snapshot["status"] != "bounded-sample":
                missing.append({"source": f"journal-boot:{boot}:{source}",
                                "reason": snapshot["status"]})
    if backup_root is None:
        missing.append({"source": "backup-inventory", "reason": "not-requested"})
    else:
        try:
            inventory = inventory_backups(backup_root)
            # Support archives retain a stable file association without
            # exporting arbitrary filenames or the operator's root path.
            inventory["root_sha256"] = hashlib.sha256(
                str(inventory.pop("root")).encode()).hexdigest()
            for record in inventory["files"] + inventory["skipped"]:
                record["relative_path_sha256"] = hashlib.sha256(
                    str(record.pop("relative_path", record.pop("path", ""))).encode()).hexdigest()
            add("backup-inventory.json", inventory)
        except (OSError, SystemDiagnosticsError) as exc:
            missing.append({"source": "backup-inventory",
                            "reason": type(exc).__name__})
    manifest = {
        "schema": "170hx-xray-private-host-support-v1",
        "generated_utc": _utc_now(), "source_commit": SOURCE_COMMIT,
        "message_text_included": False, "raw_backup_bytes_included": False,
        "redaction_certified": False, "hardware_access_performed": False,
        "execution_authorized": False, "missing_sources": missing,
        "entries": [{"name": name, "size_bytes": len(value),
                     "sha256": hashlib.sha256(value).hexdigest()}
                    for name, value in sorted(entries.items())],
        "manifest_self_hash": "omitted-by-design",
    }
    add("manifest.json", manifest)
    descriptor, temporary = tempfile.mkstemp(
        prefix=".170hx-xray-support-", suffix=".tmp", dir=output.parent)
    try:
        with os.fdopen(descriptor, "w+b") as stream:
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED,
                                 compresslevel=6, allowZip64=False) as archive:
                for name, value in sorted(entries.items()):
                    archive.writestr(name, value)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, output)
    finally:
        os.unlink(temporary)
    return {"schema": manifest["schema"], "output": str(output),
            "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "entry_count": len(entries), "missing_sources": missing,
            "mode": stat.S_IMODE(output.stat().st_mode)}


def main(argv: list[str] | None = None) -> int:
    """Dispatch the deliberately small, read-only host diagnostic CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("boots", help="list available systemd journal boots")
    sub.add_parser("pstore", help="bounded saved-crash hashes, no raw log text")
    logs = sub.add_parser("logs", help="bounded journal/syslog sample, no GPU access")
    logs.add_argument("--boot", type=int, default=0)
    logs.add_argument("--source", choices=sorted(SOURCES), default="gpu")
    logs.add_argument("--level", type=int, choices=sorted(LEVELS), default=7)
    logs.add_argument("--find", default="")
    logs.add_argument("--max-events", type=int, default=200)
    logs.add_argument("--include-messages", action="store_true")
    inventory = sub.add_parser("backup-inventory", help="hash local backups without copying")
    inventory.add_argument("--root", type=Path, required=True)
    support = sub.add_parser("support-collect", help="explicit private host support ZIP")
    support.add_argument("--output", type=Path, required=True)
    support.add_argument("--backup-root", type=Path)
    support.add_argument("--boot-count", type=int, default=3)
    args = parser.parse_args(argv)
    try:
        if args.action == "boots":
            result = list_journal_boots()
        elif args.action == "pstore":
            result = collect_pstore_inventory()
        elif args.action == "logs":
            result = collect_log_snapshot(
                boot=args.boot, source=args.source, level=args.level,
                find=args.find,
                max_events=args.max_events,
                include_messages=args.include_messages)
        elif args.action == "support-collect":
            result = write_support_bundle(args.output, backup_root=args.backup_root,
                                          boot_count=args.boot_count)
        else:
            result = inventory_backups(args.root)
    except (OSError, SystemDiagnosticsError) as exc:
        print(f"system diagnostics refused: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
