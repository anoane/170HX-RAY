# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Safe offline operational store and UX contracts for 170HX-XRAY.

There is deliberately no subprocess, shell, device, MMIO, firmware-flash,
VBIOS-flash, driver-management, or power-control surface in this module.
"""

from __future__ import annotations

import datetime
import hashlib
import hmac
import io
import json
import math
import os
import re
import secrets
import stat
import zipfile
from collections.abc import Mapping
from pathlib import Path, PurePosixPath

STORE_SCHEMA = "170hx-xray-operational-store-v1"
EVENT_SCHEMA = "170hx-xray-campaign-history-event-v1"
WORKFLOW_SCHEMA = "170hx-xray-guided-workflow-v1"
RECOVERY_SCHEMA = "170hx-xray-recovery-guidance-v1"
SUPPORT_SCHEMA = "170hx-xray-support-bundle-v1"
CAPABILITIES_SCHEMA = "170hx-xray-operational-capabilities-v1"
ADMISSION_SCHEMA = "170hx-xray-operational-artifact-admission-v1"
CANDIDATE_PLAN_SCHEMA = "170hx-xray-candidate-plan-v1"
FULL_REPORT_SCHEMA = "170hx-xray-full-report-v1"
MAX_JSON_BYTES = 1024 * 1024
MAX_ADMISSION_PLAN_BYTES = 64 * 1024 * 1024
MAX_ADMISSION_JSON_NODES = 2_000_000
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_SUPPORT_BYTES = 256 * 1024 * 1024
MAX_SUPPORT_FILES = 4096
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_FILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,191}$")
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
DIRECTORIES = ("history", "artifacts", "vbios", "support")
EVENT_STATUSES = (
    "planned",
    "observed",
    "completed",
    "failed",
    "blocked",
    "not-supported",
)
WORKFLOW_KINDS = (
    "driver-management",
    "cold-power-cycle",
    "pico-firmware-flash",
    "vbios-backup",
    "vbios-restore",
    "vbios-flash",
    "irreversible-otp",
)
RECOVERY_SCENARIOS = (
    "controller-uncertain",
    "link-loss",
    "failed-vbios",
    "ambiguous-pulse",
    "post-cold-mismatch",
)
ADMISSION_KINDS = ("candidate-plan", "full-report")
COMPONENT_STATUSES = frozenset(
    ("completed", "failed", "skipped", "not-requested", "not-yet-supported")
)
# This is the component floor emitted by tools/170hx_full_report.py v0.8.2
# in both report modes, including when a requested collector fails.  It is a
# structural check of a source claim, not authenticated producer provenance.
FULL_REPORT_PRODUCER_VERSION = "0.8.2"
FULL_REPORT_REVIEWED_VERSIONS = frozenset(("0.8.1", FULL_REPORT_PRODUCER_VERSION))
FULL_REPORT_REQUIRED_COMPONENTS = frozenset((
    "host-inventory",
    "nvidia-driver-patch-assessment",
    "benchmark-power-limit",
    "ordinary-read-dump-plan",
    "glitch-read-dump-plan",
    "glitch-read-export-coverage",
    "read-plan-export-coverage",
    "exact-current-permanent-plans",
    "guarded-experimental-write-manifests",
    "route-aware-output-layout",
    "three-planning-layer-coverage",
    "authenticated-native-plan-capsule-surfaces",
    "diagnostics-benchmarks",
    "archbench-acceptance-235",
    "ecc-injection",
    "nvenc-permanent-coordinate",
    "otp-vbios-reset",
))
FULL_REPORT_FIXED_STATUSES = {
    "ecc-injection": "not-yet-supported",
    "nvenc-permanent-coordinate": "not-yet-supported",
    "otp-vbios-reset": "skipped",
}


class OperationalUXError(ValueError):
    """Malformed input, unsafe path, failed closure, or unavailable action."""


def _duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise OperationalUXError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_number(value):
    raise OperationalUXError(f"floating-point/nonfinite JSON is forbidden: {value}")


def strict_json_loads(data, maximum=MAX_JSON_BYTES):
    if not isinstance(data, (bytes, str)):
        raise OperationalUXError("JSON input must be bytes or text")
    raw = data.encode("utf-8") if isinstance(data, str) else data
    if len(raw) > maximum:
        raise OperationalUXError("JSON input exceeds the size limit")
    try:
        text = raw.decode("utf-8", errors="strict")
        return json.loads(
            text,
            object_pairs_hook=_duplicates,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
    except OperationalUXError:
        raise
    except (RecursionError, UnicodeError, ValueError) as exc:
        raise OperationalUXError(f"invalid UTF-8 JSON: {exc}") from exc


def _validate_json_tree(value, maximum_nodes=100_000):
    stack = [(value, "$", 0)]
    nodes = 0
    while stack:
        item, path, depth = stack.pop()
        nodes += 1
        if nodes > maximum_nodes or depth > 64:
            raise OperationalUXError("JSON structure exceeds safety limits")
        if item is None or isinstance(item, (str, bool, int)):
            continue
        if isinstance(item, float):
            raise OperationalUXError(f"{path} contains floating-point JSON")
        if isinstance(item, list):
            stack.extend(
                (child, f"{path}[{index}]", depth + 1)
                for index, child in enumerate(item)
            )
            continue
        if isinstance(item, Mapping):
            for key, child in item.items():
                if not isinstance(key, str):
                    raise OperationalUXError(f"{path} contains a non-string key")
                stack.append((child, f"{path}.{key}", depth + 1))
            continue
        raise OperationalUXError(f"{path} contains a non-JSON value")


def canonical_json(value, maximum_nodes=100_000):
    _validate_json_tree(value, maximum_nodes)
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("ascii")
    except (RecursionError, TypeError, ValueError) as exc:
        raise OperationalUXError(f"value is not canonical JSON: {exc}") from exc


def _admission_json_loads(data, maximum):
    """Strict duplicate/nonfinite parser for native XRAY artifacts.

    Candidate plans and reports intentionally contain finite measurements, so
    this admission-only parser preserves finite JSON numbers while the
    operational control schemas continue to forbid all floats.
    """
    if not isinstance(data, (bytes, str)):
        raise OperationalUXError("admission JSON input must be bytes or text")
    raw = data.encode("utf-8") if isinstance(data, str) else data
    if len(raw) > maximum:
        raise OperationalUXError("admission JSON exceeds the size limit")
    try:
        value = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_duplicates,
            parse_constant=_reject_number,
        )
    except OperationalUXError:
        raise
    except (RecursionError, UnicodeError, ValueError) as exc:
        raise OperationalUXError(f"invalid admission JSON: {exc}") from exc
    stack = [(value, 0)]
    nodes = 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        if nodes > MAX_ADMISSION_JSON_NODES or depth > 64:
            raise OperationalUXError("admission JSON structure exceeds safety limits")
        if item is None or isinstance(item, (str, bool, int)):
            continue
        if isinstance(item, float):
            if not math.isfinite(item):
                raise OperationalUXError("admission JSON contains a nonfinite number")
            continue
        if isinstance(item, list):
            stack.extend((child, depth + 1) for child in item)
            continue
        if isinstance(item, Mapping):
            stack.extend((child, depth + 1) for child in item.values())
            continue
        raise OperationalUXError("admission JSON contains an unsupported value")
    return value


def _admission_canonical_json(value):
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("ascii")
    except (RecursionError, TypeError, ValueError) as exc:
        raise OperationalUXError(f"admission value is not canonical JSON: {exc}") from exc


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _exact(value, required, label):
    if not isinstance(value, Mapping) or set(value) != set(required):
        raise OperationalUXError(f"{label} has an invalid key set")
    return value


def _identifier(value, label):
    if not isinstance(value, str) or ID_RE.fullmatch(value) is None:
        raise OperationalUXError(f"{label} is not a canonical identifier")
    return value


def _digest(value, label, nullable=False):
    if nullable and value is None:
        return value
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise OperationalUXError(f"{label} must be lowercase SHA-256")
    return value


def _timestamp(value, label):
    if not isinstance(value, str) or not value:
        raise OperationalUXError(f"{label} must be a timestamp")
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise OperationalUXError(f"{label} must be ISO-8601") from exc
    if parsed.tzinfo is None:
        raise OperationalUXError(f"{label} must include a timezone")
    return parsed.astimezone(datetime.timezone.utc)  # noqa: UP017 - Python 3.9


def utc_now_text():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()  # noqa: UP017


def _safe_leaf(value, label="filename"):
    if not isinstance(value, str) or SAFE_FILE_RE.fullmatch(value) is None:
        raise OperationalUXError(f"{label} is not a safe leaf name")
    if value in (".", "..") or "/" in value or "\\" in value:
        raise OperationalUXError(f"{label} contains traversal")
    return value


def _safe_zip_name(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise OperationalUXError("support entry name is unsafe")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise OperationalUXError("support entry name contains traversal")
    return value


def _regular_mode(mode):
    return stat.S_ISREG(mode)


def _directory_mode(mode):
    return stat.S_ISDIR(mode)


def _no_follow_flag():
    return getattr(os, "O_NOFOLLOW", 0)


def _reject_symlink_components(path):
    absolute = Path(path).absolute()
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        try:
            info = os.lstat(current)
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) and not _protected_system_alias(current, info):
            raise OperationalUXError(f"path contains symlink component {current}")
    return absolute


def _protected_system_alias(path, info):
    """Permit only exact, immutable macOS root aliases.

    Root ownership and a non-writable parent are not sufficient: a process
    running as root can create an attacker-controlled symlink below a private
    root-owned temporary directory.  The only aliases needed by this project
    are the three fixed Darwin compatibility links at the filesystem root.
    """
    aliases = {
        Path("/etc"): "private/etc",
        # Fixed Darwin symlink identity, never an output directory.
        Path("/tmp"): "private/tmp",  # nosec B108
        Path("/var"): "private/var",
    }
    expected_target = aliases.get(Path(path))
    if expected_target is None:
        return False
    try:
        parent = os.lstat(path.parent)
        target = os.readlink(path)
    except OSError:
        return False
    return (
        target == expected_target
        and info.st_uid == 0
        and path.parent == Path("/")
        and stat.S_ISDIR(parent.st_mode)
        and parent.st_uid == 0
        and not parent.st_mode & 0o022
    )


def _open_directory(path):
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | _no_follow_flag()
    descriptor = os.open(path, flags)
    info = os.fstat(descriptor)
    if not _directory_mode(info.st_mode):
        os.close(descriptor)
        raise OperationalUXError("path is not a directory")
    return descriptor


def _read_regular_at(
    directory_fd, name, maximum=MAX_FILE_BYTES, portable_name=False
):
    if portable_name:
        validated = _manifest_relative(name, "portable file name")
        if "/" in validated:
            raise OperationalUXError("portable file name must be one component")
    else:
        _safe_leaf(name)
    descriptor = os.open(
        name,
        os.O_RDONLY | _no_follow_flag() | getattr(os, "O_NONBLOCK", 0),
        dir_fd=directory_fd,
    )
    try:
        before = os.fstat(descriptor)
        if not _regular_mode(before.st_mode):
            raise OperationalUXError(f"{name} is not a regular file")
        if before.st_size > maximum:
            raise OperationalUXError(f"{name} exceeds the size limit")
        chunks = []
        total = 0
        while True:
            chunk = os.read(descriptor, min(1024 * 1024, maximum - total + 1))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > maximum:
                raise OperationalUXError(f"{name} grew past the size limit")
        after = os.fstat(descriptor)
        identity_before = (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
            before.st_ctime_ns,
        )
        identity_after = (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        )
        if identity_before != identity_after:
            raise OperationalUXError(f"{name} changed while it was read")
        return b"".join(chunks), before
    finally:
        os.close(descriptor)


def _chmod_regular_at(directory_fd, name, mode):
    _safe_leaf(name)
    descriptor = os.open(
        name,
        os.O_RDONLY | _no_follow_flag() | getattr(os, "O_NONBLOCK", 0),
        dir_fd=directory_fd,
    )
    try:
        if not _regular_mode(os.fstat(descriptor).st_mode):
            raise OperationalUXError(f"{name} is not a regular file")
        os.fchmod(descriptor, mode)
    finally:
        os.close(descriptor)


def _atomic_write_at(directory_fd, name, data, mode=0o600):
    _safe_leaf(name)
    if not isinstance(data, bytes):
        raise OperationalUXError("atomic output must be bytes")
    temporary = f".tmp-{secrets.token_hex(16)}"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | _no_follow_flag()
    descriptor = os.open(temporary, flags, mode, dir_fd=directory_fd)
    try:
        offset = 0
        while offset < len(data):
            written = os.write(descriptor, data[offset:])
            if written <= 0:
                raise OSError("atomic write made no progress")
            offset += written
        os.fsync(descriptor)
    except BaseException:
        os.close(descriptor)
        try:
            os.unlink(temporary, dir_fd=directory_fd)
        except OSError:
            pass
        raise
    else:
        os.close(descriptor)
    try:
        os.link(
            temporary,
            name,
            src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd,
            follow_symlinks=False,
        )
        os.unlink(temporary, dir_fd=directory_fd)
        os.fsync(directory_fd)
    except BaseException:
        try:
            os.unlink(temporary, dir_fd=directory_fd)
        except OSError:
            pass
        raise


def _read_external_regular(path, maximum=MAX_FILE_BYTES):
    """Read one explicitly selected regular file without following symlinks."""
    source = _reject_symlink_components(path)
    _safe_leaf(source.name, "artifact source")
    directory_fd = _open_directory(source.parent)
    try:
        return _read_regular_at(directory_fd, source.name, maximum)[0]
    finally:
        os.close(directory_fd)


def _manifest_relative(value, label):
    if (
        not isinstance(value, str)
        or not value
        or "\\" in value
        or "\x00" in value
        or "\n" in value
        or "\r" in value
    ):
        raise OperationalUXError(f"{label} is not a portable relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise OperationalUXError(f"{label} contains traversal")
    if any(len(part.encode("utf-8")) > 255 for part in path.parts):
        raise OperationalUXError(f"{label} contains an overlong component")
    return value


def _report_files(path):
    """Read a bounded report tree through directory descriptors.

    The returned mapping includes every regular file and rejects symlinks,
    sockets, FIFOs, devices, excessive depth/count/size, or a changing file.
    """
    root = _reject_symlink_components(path)
    if root.is_symlink() or not root.is_dir():
        raise OperationalUXError("full report source must be a real directory")
    def capture_once():
        root_fd = _open_directory(root)
        files: dict[str, bytes] = {}
        identities = {}
        total = 0

        def directory_identity(info):
            return (
                info.st_dev,
                info.st_ino,
                info.st_mode,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )

        def file_identity(info):
            return (
                info.st_dev,
                info.st_ino,
                info.st_mode,
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )

        def walk(directory_fd, prefix, depth):
            nonlocal total
            if depth > 32:
                raise OperationalUXError("full report directory nesting is excessive")
            before = os.fstat(directory_fd)
            identities[f"directory:{prefix}"] = directory_identity(before)
            entries = sorted(os.scandir(directory_fd), key=lambda entry: entry.name)
            for entry in entries:
                _manifest_relative(entry.name, "full report entry")
                relative = entry.name if not prefix else f"{prefix}/{entry.name}"
                _manifest_relative(relative, "full report entry")
                if entry.is_symlink():
                    raise OperationalUXError(
                        f"full report contains a symlink: {relative}"
                    )
                if entry.is_dir(follow_symlinks=False):
                    child_fd = os.open(
                        entry.name,
                        os.O_RDONLY
                        | getattr(os, "O_DIRECTORY", 0)
                        | _no_follow_flag(),
                        dir_fd=directory_fd,
                    )
                    try:
                        walk(child_fd, relative, depth + 1)
                    finally:
                        os.close(child_fd)
                    continue
                if not entry.is_file(follow_symlinks=False):
                    raise OperationalUXError(
                        f"full report contains a special object: {relative}"
                    )
                if len(files) >= MAX_SUPPORT_FILES:
                    raise OperationalUXError("full report has too many files")
                data, info = _read_regular_at(
                    directory_fd,
                    entry.name,
                    MAX_FILE_BYTES,
                    portable_name=True,
                )
                total += len(data)
                if total > MAX_SUPPORT_BYTES:
                    raise OperationalUXError(
                        "full report exceeds the total size limit"
                    )
                files[relative] = data
                identities[f"file:{relative}"] = file_identity(info)
            after = os.fstat(directory_fd)
            if directory_identity(before) != directory_identity(after):
                raise OperationalUXError(
                    "full report directory changed during admission"
                )

        try:
            walk(root_fd, "", 0)
        finally:
            os.close(root_fd)
        return files, identities

    files, identities = capture_once()
    repeated_files, repeated_identities = capture_once()
    if files != repeated_files or identities != repeated_identities:
        raise OperationalUXError(
            "full report changed between independent admission passes"
        )
    if not files:
        raise OperationalUXError("full report directory is empty")
    return root.name, files


def _parse_report_manifest(data):
    try:
        text = data.decode("ascii", errors="strict")
    except UnicodeError as exc:
        raise OperationalUXError("full report SHA256SUMS is not ASCII") from exc
    lines = text.splitlines()
    if not lines or text != "\n".join(lines) + "\n":
        raise OperationalUXError("full report SHA256SUMS is not canonical")
    entries = []
    seen = set()
    expression = re.compile(r"^([0-9a-f]{64})  (.+)$")
    for ordinal, line in enumerate(lines, 1):
        match = expression.fullmatch(line)
        if match is None:
            raise OperationalUXError(
                f"full report SHA256SUMS line {ordinal} is malformed"
            )
        digest, relative = match.groups()
        relative = _manifest_relative(relative, "full report manifest path")
        if relative == "SHA256SUMS" or relative in seen:
            raise OperationalUXError("full report manifest path is duplicate/reserved")
        seen.add(relative)
        entries.append((relative, digest))
    if [relative for relative, _digest_value in entries] != sorted(seen):
        raise OperationalUXError("full report manifest paths are not sorted")
    return entries


def _authority_flags_are_false(value, path="$"):
    """Reject positive authority claims in admitted planner/report metadata."""
    authority_keys = {
        "burn_eligible",
        "eligible_to_burn",
        "execution_authorized",
        "execution_eligible",
        "hardware_backend_invoked",
        "may_execute",
        "physically_validated",
        "physical_truth_verified",
    }
    if isinstance(value, Mapping):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            if key in authority_keys and child is not False:
                raise OperationalUXError(
                    f"{child_path} must remain false for offline admission"
                )
            _authority_flags_are_false(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _authority_flags_are_false(child, f"{path}[{index}]")


def _candidate_plan_admission(source):
    data = _read_external_regular(source, MAX_ADMISSION_PLAN_BYTES)
    value = _admission_json_loads(data, MAX_ADMISSION_PLAN_BYTES)
    if not isinstance(value, dict) or value.get("schema") != CANDIDATE_PLAN_SCHEMA:
        raise OperationalUXError("candidate plan schema mismatch")
    _authority_flags_are_false(value)
    if value.get("execution_authorized") is not False or value.get("executable") is not False:
        raise OperationalUXError("candidate plan is not explicitly non-executable")
    boundary = value.get("safety_boundary")
    if not isinstance(boundary, dict) or (
        boundary.get("offline_only") is not True
        or boundary.get("contains_mmio_backend") is not False
        or boundary.get("contains_controller_write_primitive") is not False
        or boundary.get("contains_otp_apply_mode") is not False
        or boundary.get("separate_future_authorization_required") is not True
    ):
        raise OperationalUXError("candidate plan safety boundary is incomplete")
    profiles = value.get("selected_profiles")
    cards = value.get("cards")
    if not isinstance(profiles, list) or not profiles or not all(
        isinstance(item, str) and ID_RE.fullmatch(item) is not None
        for item in profiles
    ):
        raise OperationalUXError("candidate plan selected_profiles are invalid")
    if len(profiles) != len(set(profiles)):
        raise OperationalUXError("candidate plan repeats a selected profile")
    if not isinstance(cards, list) or not cards:
        raise OperationalUXError("candidate plan contains no card records")
    for index, card in enumerate(cards):
        if not isinstance(card, dict) or BDF_RE.fullmatch(str(card.get("bdf", ""))) is None:
            raise OperationalUXError(f"candidate plan card {index} has an invalid BDF")
    card_bdfs = [card["bdf"] for card in cards]
    if len(card_bdfs) != len(set(card_bdfs)):
        raise OperationalUXError("candidate plan repeats a card BDF")
    claimed = value.get("report_content_sha256_excluding_self")
    _digest(claimed, "candidate plan self digest")
    content = dict(value)
    del content["report_content_sha256_excluding_self"]
    actual = sha256_hex(_admission_canonical_json(content))
    if actual != claimed:
        raise OperationalUXError("candidate plan self digest mismatch")
    return {
        "artifact_schema": CANDIDATE_PLAN_SCHEMA,
        "source_size_bytes": len(data),
        "source_sha256": sha256_hex(data),
        "canonical_sha256": sha256_hex(_admission_canonical_json(value)),
        "self_digest_verified": True,
        "selected_profiles": list(profiles),
        "card_bdfs": card_bdfs,
        # Admission intentionally checks only the non-executable envelope and
        # native self digest.  It does not validate every planner route or
        # promote the candidate to a semantic plan.
        "envelope_verified": True,
        "semantic_correctness_verified": False,
        "physical_truth_verified": False,
    }


def _full_report_admission(source):
    source_leaf, files = _report_files(source)
    manifest_data = files.get("SHA256SUMS")
    index_data = files.get("report-index.json")
    if manifest_data is None or index_data is None:
        raise OperationalUXError("full report lacks SHA256SUMS or report-index.json")
    manifest_entries = _parse_report_manifest(manifest_data)
    declared = {relative: digest for relative, digest in manifest_entries}
    actual_paths = set(files) - {"SHA256SUMS"}
    if set(declared) != actual_paths:
        raise OperationalUXError("full report manifest closure mismatch")
    entry_records = []
    for relative, expected in manifest_entries:
        payload = files[relative]
        actual = sha256_hex(payload)
        if actual != expected:
            raise OperationalUXError(f"full report digest mismatch: {relative}")
        entry_records.append(
            {"path": relative, "size_bytes": len(payload), "sha256": actual}
        )
    markdown = [
        path
        for path in actual_paths
        if "/" not in path
        and path.startswith("170HX-XRAY_REPORT_")
        and path.endswith(".md")
    ]
    if len(markdown) != 1:
        raise OperationalUXError("full report must contain one root report Markdown")
    index = _admission_json_loads(index_data, MAX_JSON_BYTES)
    if not isinstance(index, dict) or index.get("schema") != FULL_REPORT_SCHEMA:
        raise OperationalUXError("full report index schema mismatch")
    _authority_flags_are_false(index)
    tool = index.get("tool")
    if not isinstance(tool, dict) or (
        tool.get("name") != "170hx_full_report"
        or tool.get("version") not in FULL_REPORT_REVIEWED_VERSIONS
    ):
        raise OperationalUXError(
            "full report producer marker/version is outside reviewed coverage"
        )
    _digest(tool.get("sha256"), "full report self-declared producer digest")
    _timestamp(index.get("generated_utc"), "full report generated_utc")
    declared_report_mode = index.get("report_mode")
    report_mode = (
        "legacy-unspecified"
        if declared_report_mode is None
        else declared_report_mode
    )
    status_value = index.get("status")
    if report_mode not in ("report", "report+bench", "legacy-unspecified"):
        raise OperationalUXError("full report mode is unsupported")
    if status_value not in ("complete", "complete-with-explicit-skips", "failed"):
        raise OperationalUXError("full report status is unsupported")
    selected_bdfs = index.get("selected_bdfs")
    if not isinstance(selected_bdfs, list) or not selected_bdfs or not all(
        isinstance(item, str) and BDF_RE.fullmatch(item) is not None
        for item in selected_bdfs
    ):
        raise OperationalUXError("full report selected_bdfs are invalid")
    components = index.get("components")
    counts = index.get("component_status_counts")
    if not isinstance(components, list) or not isinstance(counts, dict):
        raise OperationalUXError("full report component ledger is absent")
    if not components:
        raise OperationalUXError("full report component ledger is empty")
    recomputed = {name: 0 for name in sorted(COMPONENT_STATUSES)}
    component_ids = []
    for ordinal, component in enumerate(components):
        if not isinstance(component, dict) or component.get("status") not in COMPONENT_STATUSES:
            raise OperationalUXError(
                f"full report component {ordinal} has an invalid status"
            )
        component_ids.append(
            _identifier(component.get("id"), f"full report component {ordinal} id")
        )
        recomputed[component["status"]] += 1
    if len(component_ids) != len(set(component_ids)):
        raise OperationalUXError("full report component IDs are not unique")
    missing = FULL_REPORT_REQUIRED_COMPONENTS - set(component_ids)
    if missing:
        raise OperationalUXError(
            "full report component coverage is incomplete: "
            + ", ".join(sorted(missing))
        )
    by_id = {component["id"]: component["status"] for component in components}
    if any(by_id[name] != required for name, required in FULL_REPORT_FIXED_STATUSES.items()):
        raise OperationalUXError(
            "full report fixed producer skip/unsupported statuses are inconsistent"
        )
    if counts != recomputed:
        raise OperationalUXError("full report component status counts mismatch")
    if recomputed["failed"]:
        expected_status = "failed"
    elif any(
        recomputed[name]
        for name in ("skipped", "not-requested", "not-yet-supported")
    ):
        expected_status = "complete-with-explicit-skips"
    else:
        expected_status = "complete"
    if status_value != expected_status:
        raise OperationalUXError(
            "full report status disagrees with its component ledger"
        )
    if status_value == "complete":
        raise OperationalUXError(
            "full report complete claim is unqualified by this producer version"
        )
    if len(selected_bdfs) != len(set(selected_bdfs)):
        raise OperationalUXError("full report selected_bdfs contain duplicates")
    safety = index.get("safety")
    if not isinstance(safety, dict) or (
        safety.get("otp_commands") != 0
        or safety.get("vbios_writes") != 0
        or safety.get("gpu_resets") != 0
        or safety.get("generic_user_shell") is not False
    ):
        raise OperationalUXError("full report safety declaration is unsafe")
    artifact = {
        "artifact_schema": FULL_REPORT_SCHEMA,
        "source_leaf": source_leaf,
        "manifest_sha256": sha256_hex(manifest_data),
        "report_index_sha256": sha256_hex(index_data),
        "report_markdown_sha256": declared[markdown[0]],
        "report_mode": report_mode,
        "report_mode_declared": declared_report_mode is not None,
        "status": status_value,
        "selected_bdfs": list(selected_bdfs),
        "component_status_counts": recomputed,
        "entries": entry_records,
        "content_closure_verified": True,
        "semantic_correctness_verified": False,
        "physical_truth_verified": False,
    }
    if len(canonical_json(artifact)) > MAX_JSON_BYTES // 2:
        raise OperationalUXError("full report admission record is too large")
    return artifact


def validate_artifact_admission(value):
    _exact(
        value,
        (
            "schema",
            "admission_id",
            "admitted_utc",
            "kind",
            "artifact",
            "admission_scope",
            "execution_authorized",
            "hardware_access_performed",
        ),
        "artifact admission",
    )
    if value["schema"] != ADMISSION_SCHEMA:
        raise OperationalUXError("artifact admission schema mismatch")
    _identifier(value["admission_id"], "admission_id")
    _timestamp(value["admitted_utc"], "admitted_utc")
    if value["kind"] not in ADMISSION_KINDS:
        raise OperationalUXError("artifact admission kind is unsupported")
    if not isinstance(value["artifact"], dict):
        raise OperationalUXError("artifact admission payload is invalid")
    artifact = value["artifact"]
    canonical_json(artifact)
    common_false = ("semantic_correctness_verified", "physical_truth_verified")
    if any(artifact.get(key) is not False for key in common_false):
        raise OperationalUXError("artifact admission must not claim semantic/physical proof")
    if value["kind"] == "candidate-plan":
        _exact(
            artifact,
            (
                "artifact_schema",
                "source_size_bytes",
                "source_sha256",
                "canonical_sha256",
                "self_digest_verified",
                "selected_profiles",
                "card_bdfs",
                "envelope_verified",
                "semantic_correctness_verified",
                "physical_truth_verified",
            ),
            "candidate-plan admission payload",
        )
        if artifact["artifact_schema"] != CANDIDATE_PLAN_SCHEMA:
            raise OperationalUXError("candidate-plan admission schema mismatch")
        if (
            isinstance(artifact["source_size_bytes"], bool)
            or not isinstance(artifact["source_size_bytes"], int)
            or not 0 < artifact["source_size_bytes"] <= MAX_ADMISSION_PLAN_BYTES
        ):
            raise OperationalUXError("candidate-plan admission size is invalid")
        _digest(artifact["source_sha256"], "candidate-plan source digest")
        _digest(artifact["canonical_sha256"], "candidate-plan canonical digest")
        if (
            artifact["self_digest_verified"] is not True
            or artifact["envelope_verified"] is not True
        ):
            raise OperationalUXError("candidate-plan admission verification flags are invalid")
        if (
            not isinstance(artifact["selected_profiles"], list)
            or not artifact["selected_profiles"]
            or len(artifact["selected_profiles"])
            != len(set(artifact["selected_profiles"]))
            or not all(
                isinstance(item, str) and ID_RE.fullmatch(item) is not None
                for item in artifact["selected_profiles"]
            )
        ):
            raise OperationalUXError("candidate-plan admitted profiles are invalid")
        if not isinstance(artifact["card_bdfs"], list) or not artifact["card_bdfs"] or not all(
            isinstance(item, str) and BDF_RE.fullmatch(item) is not None
            for item in artifact["card_bdfs"]
        ):
            raise OperationalUXError("candidate-plan admitted BDFs are invalid")
        if len(artifact["card_bdfs"]) != len(set(artifact["card_bdfs"])):
            raise OperationalUXError("candidate-plan admitted BDFs are repeated")
    else:
        _exact(
            artifact,
            (
                "artifact_schema",
                "source_leaf",
                "manifest_sha256",
                "report_index_sha256",
                "report_markdown_sha256",
                "report_mode",
                "report_mode_declared",
                "status",
                "selected_bdfs",
                "component_status_counts",
                "entries",
                "content_closure_verified",
                "semantic_correctness_verified",
                "physical_truth_verified",
            ),
            "full-report admission payload",
        )
        if artifact["artifact_schema"] != FULL_REPORT_SCHEMA:
            raise OperationalUXError("full-report admission schema mismatch")
        source_leaf = _manifest_relative(
            artifact["source_leaf"], "full-report source leaf"
        )
        if "/" in source_leaf:
            raise OperationalUXError("full-report source leaf must be one component")
        for key in (
            "manifest_sha256",
            "report_index_sha256",
            "report_markdown_sha256",
        ):
            _digest(artifact[key], f"full-report {key}")
        if artifact["report_mode"] not in (
            "report",
            "report+bench",
            "legacy-unspecified",
        ) or artifact[
            "status"
        ] not in ("complete-with-explicit-skips", "failed"):
            raise OperationalUXError("full-report admitted mode/status is invalid")
        if artifact["report_mode_declared"] != (
            artifact["report_mode"] != "legacy-unspecified"
        ):
            raise OperationalUXError("full-report mode declaration flag is invalid")
        if artifact["content_closure_verified"] is not True:
            raise OperationalUXError("full-report closure flag is invalid")
        if not isinstance(artifact["selected_bdfs"], list) or not artifact[
            "selected_bdfs"
        ] or not all(
            isinstance(item, str) and BDF_RE.fullmatch(item) is not None
            for item in artifact["selected_bdfs"]
        ):
            raise OperationalUXError("full-report admitted BDFs are invalid")
        if len(artifact["selected_bdfs"]) != len(set(artifact["selected_bdfs"])):
            raise OperationalUXError("full-report admitted BDFs are repeated")
        counts = artifact["component_status_counts"]
        if not isinstance(counts, dict) or set(counts) != COMPONENT_STATUSES or any(
            isinstance(count, bool) or not isinstance(count, int) or count < 0
            for count in counts.values()
        ):
            raise OperationalUXError("full-report admitted component counts are invalid")
        if counts["failed"]:
            expected_status = "failed"
        elif any(
            counts[name] for name in ("skipped", "not-requested", "not-yet-supported")
        ):
            expected_status = "complete-with-explicit-skips"
        else:
            expected_status = "complete"
        if artifact["status"] != expected_status:
            raise OperationalUXError(
                "full-report admitted status disagrees with component counts"
            )
        entries = artifact["entries"]
        if not isinstance(entries, list) or not entries or len(entries) > MAX_SUPPORT_FILES:
            raise OperationalUXError("full-report admitted entries are invalid")
        seen = set()
        for ordinal, entry in enumerate(entries):
            _exact(entry, ("path", "size_bytes", "sha256"), f"full-report entry {ordinal}")
            relative = _manifest_relative(entry["path"], "full-report admitted path")
            if relative in seen:
                raise OperationalUXError("full-report admitted path is repeated")
            seen.add(relative)
            if (
                isinstance(entry["size_bytes"], bool)
                or not isinstance(entry["size_bytes"], int)
                or not 0 <= entry["size_bytes"] <= MAX_FILE_BYTES
            ):
                raise OperationalUXError("full-report admitted size is invalid")
            _digest(entry["sha256"], "full-report admitted digest")
        if [entry["path"] for entry in entries] != sorted(seen):
            raise OperationalUXError("full-report admitted entries are not sorted")
    if value["admission_scope"] != (
        "offline structural/hash admission only; not semantic correctness, "
        "authorization, execution eligibility, or physical truth"
    ):
        raise OperationalUXError("artifact admission scope mismatch")
    if (
        value["execution_authorized"] is not False
        or value["hardware_access_performed"] is not False
    ):
        raise OperationalUXError("artifact admission authority flags must remain false")
    return value


def initialize_state_root(path):
    root = _reject_symlink_components(path)
    if root.exists() and root.is_symlink():
        raise OperationalUXError("state root must not be a symlink")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    _reject_symlink_components(root)
    root_fd = _open_directory(root)
    try:
        os.fchmod(root_fd, 0o700)  # nosemgrep: python.lang.security.audit.insecure-file-permissions.insecure-file-permissions
        for name in DIRECTORIES:
            try:
                os.mkdir(name, mode=0o700, dir_fd=root_fd)
            except FileExistsError:
                pass
            child_fd = os.open(
                name,
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | _no_follow_flag(),
                dir_fd=root_fd,
            )
            try:
                if not _directory_mode(os.fstat(child_fd).st_mode):
                    raise OperationalUXError(f"state subdirectory {name} is unsafe")
                os.fchmod(child_fd, 0o700)  # nosemgrep: python.lang.security.audit.insecure-file-permissions.insecure-file-permissions
            finally:
                os.close(child_fd)
        marker_value = {
            "schema": STORE_SCHEMA,
            "created_utc": utc_now_text(),
            "execution_authorized": False,
            "hardware_access_performed": False,
        }
        try:
            _read_regular_at(root_fd, "store.json", MAX_JSON_BYTES)
        except FileNotFoundError:
            _atomic_write_at(root_fd, "store.json", canonical_json(marker_value))
        try:
            _read_regular_at(root_fd, "api-token", 4096)
        except FileNotFoundError:
            _atomic_write_at(
                root_fd, "api-token", secrets.token_urlsafe(32).encode("ascii")
            )
        _chmod_regular_at(root_fd, "api-token", 0o600)
    finally:
        os.close(root_fd)
    with OperationalStore(root) as initialized:
        initialized.read_token()
    return root


class OperationalStore:
    """An explicitly rooted, no-symlink offline artifact store."""

    def __init__(self, root):
        self.root = _reject_symlink_components(root)
        if self.root.is_symlink() or not self.root.is_dir():
            raise OperationalUXError(
                "state root must be an existing non-symlink directory"
            )
        self._root_fd = _open_directory(self.root)
        try:
            if os.fstat(self._root_fd).st_mode & 0o077:
                raise OperationalUXError("state root permissions are not private")
            marker, _ = _read_regular_at(self._root_fd, "store.json", MAX_JSON_BYTES)
            value = strict_json_loads(marker)
            _exact(
                value,
                (
                    "schema",
                    "created_utc",
                    "execution_authorized",
                    "hardware_access_performed",
                ),
                "store marker",
            )
            if value["schema"] != STORE_SCHEMA:
                raise OperationalUXError("store marker schema mismatch")
            _timestamp(value["created_utc"], "store created_utc")
            if (
                value["execution_authorized"] is not False
                or value["hardware_access_performed"] is not False
            ):
                raise OperationalUXError(
                    "store marker authority flags must remain false"
                )
            for name in DIRECTORIES:
                child_info = os.stat(name, dir_fd=self._root_fd, follow_symlinks=False)
                if (
                    not _directory_mode(child_info.st_mode)
                    or child_info.st_mode & 0o077
                ):
                    raise OperationalUXError(f"state subdirectory {name} is unsafe")
        except BaseException:
            os.close(self._root_fd)
            raise

    def close(self):
        if self._root_fd is not None:
            os.close(self._root_fd)
            self._root_fd = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()

    def _dirfd(self, name):
        if name not in DIRECTORIES:
            raise OperationalUXError("unknown state directory")
        descriptor = os.open(
            name,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | _no_follow_flag(),
            dir_fd=self._root_fd,
        )
        if os.fstat(descriptor).st_mode & 0o077:
            os.close(descriptor)
            raise OperationalUXError(f"state subdirectory {name} is not private")
        return descriptor

    def read_token(self):
        data, info = _read_regular_at(self._root_fd, "api-token", 4096)
        if info.st_mode & 0o077:
            raise OperationalUXError("API token permissions are not private")
        try:
            token = data.decode("ascii", errors="strict")
        except UnicodeError as exc:
            raise OperationalUXError("API token is not ASCII") from exc
        if TOKEN_RE.fullmatch(token) is None:
            raise OperationalUXError("API token has an invalid encoding or length")
        return token

    def add_history(self, event):
        validated = validate_history_event(event)
        data = canonical_json(validated)
        name = "{}.json".format(validated["event_id"])
        directory_fd = self._dirfd("history")
        try:
            try:
                os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise OperationalUXError("history event already exists")
            _atomic_write_at(directory_fd, name, data)
        finally:
            os.close(directory_fd)
        return dict(validated, sha256=sha256_hex(data))

    def history(self):
        return self._indexed_json("history", EVENT_SCHEMA, validate_history_event)

    def admit_artifact(self, admission_id, kind, source):
        admission_id = _identifier(admission_id, "admission_id")
        if kind == "candidate-plan":
            artifact = _candidate_plan_admission(source)
        elif kind == "full-report":
            artifact = _full_report_admission(source)
        else:
            raise OperationalUXError("artifact admission kind is unsupported")
        value = {
            "schema": ADMISSION_SCHEMA,
            "admission_id": admission_id,
            "admitted_utc": utc_now_text(),
            "kind": kind,
            "artifact": artifact,
            "admission_scope": (
                "offline structural/hash admission only; not semantic correctness, "
                "authorization, execution eligibility, or physical truth"
            ),
            "execution_authorized": False,
            "hardware_access_performed": False,
        }
        validate_artifact_admission(value)
        data = canonical_json(value)
        if len(data) > MAX_JSON_BYTES:
            raise OperationalUXError("artifact admission exceeds the size limit")
        name = f"{admission_id}.admission.json"
        directory_fd = self._dirfd("artifacts")
        try:
            try:
                os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise OperationalUXError("artifact admission already exists")
            _atomic_write_at(directory_fd, name, data)
        finally:
            os.close(directory_fd)
        return dict(value, sha256=sha256_hex(data))

    def artifact_admissions(self):
        directory_fd = self._dirfd("artifacts")
        try:
            result = []
            for entry in sorted(os.scandir(directory_fd), key=lambda item: item.name):
                if not entry.name.endswith(".admission.json"):
                    continue
                if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                    raise OperationalUXError("artifact admission is not a regular file")
                _safe_leaf(entry.name, "artifact admission")
                data, _ = _read_regular_at(directory_fd, entry.name, MAX_JSON_BYTES)
                value = strict_json_loads(data)
                validate_artifact_admission(value)
                expected_name = f"{value['admission_id']}.admission.json"
                if entry.name != expected_name:
                    raise OperationalUXError("artifact admission filename mismatch")
                result.append(
                    {"name": entry.name, "sha256": sha256_hex(data), "value": value}
                )
            return result
        finally:
            os.close(directory_fd)

    def _indexed_json(self, directory, schema, validator):
        directory_fd = self._dirfd(directory)
        try:
            result = []
            entries = sorted(os.scandir(directory_fd), key=lambda item: item.name)
            for entry in entries:
                if not entry.is_file(follow_symlinks=False) or entry.is_symlink():
                    continue
                _safe_leaf(entry.name)
                data, _ = _read_regular_at(directory_fd, entry.name, MAX_JSON_BYTES)
                value = strict_json_loads(data)
                if not isinstance(value, dict) or value.get("schema") != schema:
                    raise OperationalUXError(f"{entry.name} has an unexpected schema")
                validator(value)
                result.append(
                    {
                        "name": entry.name,
                        "sha256": sha256_hex(data),
                        "value": value,
                    }
                )
            return result
        finally:
            os.close(directory_fd)

    def vbios_backups(self):
        directory_fd = self._dirfd("vbios")
        try:
            result = []
            for entry in sorted(os.scandir(directory_fd), key=lambda item: item.name):
                if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                    continue
                if not entry.name.lower().endswith(".rom"):
                    continue
                _safe_leaf(entry.name)
                data, info = _read_regular_at(directory_fd, entry.name, MAX_FILE_BYTES)
                result.append(
                    {
                        "name": entry.name,
                        "size_bytes": len(data),
                        "sha256": sha256_hex(data),
                        "mtime_ns": info.st_mtime_ns,
                        "read_only_inventory": True,
                    }
                )
            return result
        finally:
            os.close(directory_fd)

    def support_bundles(self):
        directory_fd = self._dirfd("support")
        try:
            result = []
            for entry in sorted(os.scandir(directory_fd), key=lambda item: item.name):
                if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                    continue
                if not entry.name.endswith(".zip"):
                    continue
                _safe_leaf(entry.name)
                data, _ = _read_regular_at(directory_fd, entry.name, MAX_SUPPORT_BYTES)
                result.append(
                    {
                        "name": entry.name,
                        "size_bytes": len(data),
                        "sha256": sha256_hex(data),
                    }
                )
            return result
        finally:
            os.close(directory_fd)

    def _support_inputs(self):
        files: list[tuple[str, bytes]] = []
        total = 0
        for directory in ("history", "artifacts"):
            directory_fd = self._dirfd(directory)
            try:
                entries = sorted(os.scandir(directory_fd), key=lambda item: item.name)
                for entry in entries:
                    if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                        continue
                    _safe_leaf(entry.name)
                    data, _ = _read_regular_at(directory_fd, entry.name, MAX_FILE_BYTES)
                    total += len(data)
                    if total > MAX_SUPPORT_BYTES or len(files) >= MAX_SUPPORT_FILES - 2:
                        raise OperationalUXError("support input exceeds closure limits")
                    files.append((f"{directory}/{entry.name}", data))
            finally:
                os.close(directory_fd)
        vbios_index = canonical_json(
            {
                "schema": "170hx-xray-vbios-backup-index-v1",
                "backups": self.vbios_backups(),
                "rom_bytes_included": False,
                "execution_authorized": False,
            }
        )
        files.append(("vbios-index.json", vbios_index))
        return files

    def create_support_bundle(self, bundle_id):
        bundle_id = _identifier(bundle_id, "bundle_id")
        name = f"{bundle_id}.zip"
        inputs = self._support_inputs()
        manifest = {
            "schema": SUPPORT_SCHEMA,
            "bundle_id": bundle_id,
            "created_utc": utc_now_text(),
            "entries": [
                {"path": path, "size_bytes": len(data), "sha256": sha256_hex(data)}
                for path, data in inputs
            ],
            "excluded": ["api-token", "vbios/*.rom"],
            "execution_authorized": False,
            "hardware_access_performed": False,
        }
        manifest_data = canonical_json(manifest)
        support_fd = self._dirfd("support")
        temporary_name = f"tmp-{secrets.token_hex(16)}.part"
        descriptor = os.open(
            temporary_name,
            os.O_RDWR | os.O_CREAT | os.O_EXCL | _no_follow_flag(),
            0o600,
            dir_fd=support_fd,
        )
        try:
            with os.fdopen(descriptor, "w+b", closefd=True) as stream:
                with zipfile.ZipFile(
                    stream, "w", compression=zipfile.ZIP_STORED
                ) as archive:
                    for path, data in inputs:
                        archive.writestr(_safe_zip_name(path), data)
                    archive.writestr("manifest.json", manifest_data)
                stream.flush()
                os.fsync(stream.fileno())
            temporary_data, _ = _read_regular_at(
                support_fd, temporary_name, MAX_SUPPORT_BYTES
            )
            inspection = self._inspect_support_data(temporary_data, name)
            os.link(
                temporary_name,
                name,
                src_dir_fd=support_fd,
                dst_dir_fd=support_fd,
                follow_symlinks=False,
            )
            os.unlink(temporary_name, dir_fd=support_fd)
            os.fsync(support_fd)
        except BaseException:
            try:
                os.unlink(temporary_name, dir_fd=support_fd)
            except OSError:
                pass
            raise
        finally:
            os.close(support_fd)
        return inspection

    def inspect_support_bundle(self, name):
        _safe_leaf(name, "support bundle")
        if not name.endswith(".zip"):
            raise OperationalUXError("support bundle must end in .zip")
        support_fd = self._dirfd("support")
        try:
            data, _ = _read_regular_at(support_fd, name, MAX_SUPPORT_BYTES)
        finally:
            os.close(support_fd)
        return self._inspect_support_data(data, name)

    def _inspect_support_data(self, data, name):
        # BytesIO implements the complete seekable file API on every supported
        # Python, including 3.9 where SpooledTemporaryFile lacks seekable().
        # ``data`` has already passed the MAX_SUPPORT_BYTES bounded read.
        with io.BytesIO(data) as stream:
            try:
                with zipfile.ZipFile(stream, "r") as archive:
                    infos = archive.infolist()
                    if len(infos) > MAX_SUPPORT_FILES:
                        raise OperationalUXError("support bundle has too many entries")
                    if archive.comment:
                        raise OperationalUXError("support bundle comment is forbidden")
                    names = [info.filename for info in infos]
                    if len(names) != len(set(names)):
                        raise OperationalUXError("support bundle repeats an entry")
                    total = 0
                    for info in infos:
                        _safe_zip_name(info.filename)
                        if info.comment or info.extra:
                            raise OperationalUXError(
                                "support entry metadata is forbidden"
                            )
                        if (
                            info.compress_type != zipfile.ZIP_STORED
                            or info.flag_bits & 1
                        ):
                            raise OperationalUXError(
                                "support entry encoding is unsupported"
                            )
                        mode = (info.external_attr >> 16) & 0xFFFF
                        file_type = stat.S_IFMT(mode)
                        if file_type and not stat.S_ISREG(mode):
                            raise OperationalUXError(
                                "support entry is not a regular file"
                            )
                        if info.file_size > MAX_FILE_BYTES:
                            raise OperationalUXError("support entry exceeds size limit")
                        if info.compress_size != info.file_size:
                            raise OperationalUXError(
                                "stored support entry size mismatch"
                            )
                        total += info.file_size
                        if total > MAX_SUPPORT_BYTES:
                            raise OperationalUXError(
                                "support expanded content exceeds size limit"
                            )
                    if names.count("manifest.json") != 1:
                        raise OperationalUXError("support bundle lacks one manifest")
                    if archive.getinfo("manifest.json").file_size > MAX_JSON_BYTES:
                        raise OperationalUXError("support manifest exceeds size limit")
                    manifest_data = archive.read("manifest.json")
                    manifest = strict_json_loads(manifest_data)
                    validate_support_manifest(manifest)
                    declared = {entry["path"]: entry for entry in manifest["entries"]}
                    actual = set(names) - {"manifest.json"}
                    if actual != set(declared):
                        raise OperationalUXError("support manifest closure mismatch")
                    for entry_name in sorted(actual):
                        info = archive.getinfo(entry_name)
                        payload = archive.read(entry_name)
                        claim = declared[entry_name]
                        if (
                            len(payload) != claim["size_bytes"]
                            or sha256_hex(payload) != claim["sha256"]
                        ):
                            raise OperationalUXError("support entry digest mismatch")
            except (zipfile.BadZipFile, KeyError) as exc:
                raise OperationalUXError(f"invalid support bundle: {exc}") from exc
        return {
            "schema": "170hx-xray-support-bundle-inspection-v1",
            "name": name,
            "size_bytes": len(data),
            "sha256": sha256_hex(data),
            "manifest": manifest,
            "closure_verified": True,
            "execution_authorized": False,
            "hardware_access_performed": False,
        }

    def status(self):
        return {
            "schema": "170hx-xray-operational-status-v1",
            "scope": "phase-9-offline-artifact-admission",
            "planner_integration": "implemented-offline-admission",
            "report_integration": "implemented-offline-admission",
            "history_events": len(self.history()),
            "artifact_admissions": len(self.artifact_admissions()),
            "vbios_backups": len(self.vbios_backups()),
            "support_bundles": len(self.support_bundles()),
            "execution_authorized": False,
            "hardware_access_performed": False,
        }


def validate_history_event(value):
    _exact(
        value,
        (
            "schema",
            "event_id",
            "campaign_id",
            "created_utc",
            "category",
            "status",
            "artifact_sha256",
            "summary",
            "details",
            "execution_authorized",
            "hardware_access_performed",
        ),
        "history event",
    )
    if value["schema"] != EVENT_SCHEMA:
        raise OperationalUXError("history event schema mismatch")
    _identifier(value["event_id"], "event_id")
    _identifier(value["campaign_id"], "campaign_id")
    _timestamp(value["created_utc"], "created_utc")
    _identifier(value["category"], "category")
    if value["status"] not in EVENT_STATUSES:
        raise OperationalUXError("history status is unsupported")
    _digest(value["artifact_sha256"], "artifact_sha256", nullable=True)
    if (
        not isinstance(value["summary"], str)
        or not value["summary"]
        or len(value["summary"]) > 1024
    ):
        raise OperationalUXError("history summary is invalid")
    if not isinstance(value["details"], dict):
        raise OperationalUXError("history details must be an object")
    canonical_json(value["details"])
    if (
        value["execution_authorized"] is not False
        or value["hardware_access_performed"] is not False
    ):
        raise OperationalUXError("history event authority flags must remain false")
    return value


def validate_support_manifest(value):
    _exact(
        value,
        (
            "schema",
            "bundle_id",
            "created_utc",
            "entries",
            "excluded",
            "execution_authorized",
            "hardware_access_performed",
        ),
        "support manifest",
    )
    if value["schema"] != SUPPORT_SCHEMA:
        raise OperationalUXError("support manifest schema mismatch")
    _identifier(value["bundle_id"], "bundle_id")
    _timestamp(value["created_utc"], "support created_utc")
    if (
        not isinstance(value["entries"], list)
        or len(value["entries"]) > MAX_SUPPORT_FILES
    ):
        raise OperationalUXError("support entries are invalid")
    seen = set()
    for index, entry in enumerate(value["entries"]):
        _exact(entry, ("path", "size_bytes", "sha256"), f"support entry {index}")
        path = _safe_zip_name(entry["path"])
        if path == "manifest.json" or path in seen:
            raise OperationalUXError("support entry path is duplicate/reserved")
        if path != "vbios-index.json":
            parts = PurePosixPath(path).parts
            if len(parts) != 2 or parts[0] not in ("history", "artifacts"):
                raise OperationalUXError("support entry path is outside the allowlist")
            _safe_leaf(parts[1], "support entry leaf")
        seen.add(path)
        if (
            isinstance(entry["size_bytes"], bool)
            or not isinstance(entry["size_bytes"], int)
            or not 0 <= entry["size_bytes"] <= MAX_FILE_BYTES
        ):
            raise OperationalUXError("support entry size is invalid")
        _digest(entry["sha256"], "support entry sha256")
    if value["excluded"] != ["api-token", "vbios/*.rom"]:
        raise OperationalUXError("support exclusion policy mismatch")
    if "vbios-index.json" not in seen:
        raise OperationalUXError("support bundle lacks the VBIOS index")
    if (
        value["execution_authorized"] is not False
        or value["hardware_access_performed"] is not False
    ):
        raise OperationalUXError("support authority flags must remain false")
    return value


def capabilities():
    operations = {
        "headless-api": "implemented",
        "local-web-console": "implemented",
        "guided-preflight": "implemented-offline",
        "guided-recovery": "implemented-offline",
        "campaign-history": "implemented",
        "support-bundles": "implemented",
        "vbios-backup-browser": "implemented-read-only",
        "planner-integration": "implemented-offline-admission",
        "report-integration": "implemented-offline-admission",
        "hbm-preflight": "disabled-by-default",
        "system-log-summary": "disabled-by-default",
        "driver-management": "manual-only",
        "cold-power-cycle": "manual-only",
        "pico-firmware-flashing": "not-supported",
        "vbios-backup-execution": "not-supported",
        "vbios-restore": "not-supported",
        "vbios-flash": "not-supported",
        "irreversible-otp": "not-supported",
    }
    return {
        "schema": CAPABILITIES_SCHEMA,
        "operations": operations,
        "status_vocabulary": {
            "implemented": "available only within the stated offline scope",
            "implemented-offline": "guidance/data handling; no hardware action",
            "implemented-read-only": "inventory only; no capture or write",
            "implemented-offline-admission": (
                "structural/hash admission of pre-generated artifacts only; "
                "no generation, promotion, execution, or physical truth claim"
            ),
            "implemented-read-only-observation": (
                "bounded host observations; no CUDA context or workload"
            ),
            "disabled-by-default": (
                "start serve with the relevant --enable-hbm-preflight or "
                "--enable-system-log flag to permit queries"
            ),
            "manual-only": "operator coordination outside this service",
            "not-supported": "no implementation or execution surface",
        },
        "completion_claim": "operational-ux-offline-artifact-integration",
        "api_bind_policy": "loopback-only",
        "api_origin_policy": "same-loopback-origin-or-non-browser-client",
        "hardware_transport": "absent",
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def _workflow_context(value):
    _exact(
        value,
        (
            "campaign_id",
            "card_identity_sha256",
            "artifact_sha256",
        ),
        "workflow context",
    )
    _identifier(value["campaign_id"], "campaign_id")
    _digest(value["card_identity_sha256"], "card_identity_sha256", nullable=True)
    _digest(value["artifact_sha256"], "artifact_sha256", nullable=True)
    return value


def guided_workflow(kind, context):
    if kind not in WORKFLOW_KINDS:
        raise OperationalUXError("workflow kind is unsupported")
    _workflow_context(context)
    common = [
        {
            "id": "bind-card",
            "status": "review-required",
            "detail": "Verify exact card identity and current state.",
        },
        {
            "id": "preserve-evidence",
            "status": "review-required",
            "detail": "Preserve hashes and an immutable pre-action bundle.",
        },
    ]
    policies = {
        "driver-management": (
            "manual-only",
            common
            + [
                {
                    "id": "maintenance-window",
                    "status": "manual-required",
                    "detail": "Schedule workload stop and verify endpoint ownership outside this service.",
                },
                {
                    "id": "driver-transition",
                    "status": "not-supported",
                    "detail": "This service cannot bind, unbind, load, or unload a driver.",
                },
            ],
        ),
        "cold-power-cycle": (
            "manual-only",
            common
            + [
                {
                    "id": "remove-all-rails",
                    "status": "manual-required",
                    "detail": "Qualified operator removes main and auxiliary power and records a new power-cycle identity.",
                },
                {
                    "id": "fresh-capture",
                    "status": "manual-required",
                    "detail": "Acquire a separately attested complete post-cold capture.",
                },
            ],
        ),
        "pico-firmware-flash": (
            "not-supported",
            common
            + [
                {
                    "id": "firmware-flash",
                    "status": "not-supported",
                    "detail": "No USB/serial/flashing transport exists in XRAY UX.",
                },
            ],
        ),
        "vbios-backup": (
            "not-supported",
            common
            + [
                {
                    "id": "backup",
                    "status": "not-supported",
                    "detail": "The browser inventories existing ROM files; it cannot read SPI or invoke nvflash.",
                },
            ],
        ),
        "vbios-restore": (
            "not-supported",
            common
            + [
                {
                    "id": "external-programmer",
                    "status": "manual-required",
                    "detail": "Use an independently qualified external SPI recovery procedure.",
                },
                {
                    "id": "restore",
                    "status": "not-supported",
                    "detail": "This service cannot write SPI or VBIOS.",
                },
            ],
        ),
        "vbios-flash": (
            "not-supported",
            common
            + [
                {
                    "id": "board-digest",
                    "status": "review-required",
                    "detail": "Review exact board/source/target/recovery digests.",
                },
                {
                    "id": "flash",
                    "status": "not-supported",
                    "detail": "This service cannot invoke a flasher or write a ROM.",
                },
            ],
        ),
        "irreversible-otp": (
            "not-supported",
            common
            + [
                {
                    "id": "native-plan",
                    "status": "review-required",
                    "detail": "Require semantic review and independent approval outside this service.",
                },
                {
                    "id": "kernel-eligibility",
                    "status": "not-supported",
                    "detail": "No qualified kernel executor is connected to this UX.",
                },
                {
                    "id": "program",
                    "status": "not-supported",
                    "detail": "This service exposes no OTP/MMIO/program command.",
                },
            ],
        ),
    }
    overall, steps = policies[kind]
    gate_reasons = {
        "manual-only": "The workflow can coordinate evidence, but the operation must be performed and attested manually outside this service.",
        "not-supported": "No executor or hardware transport exists for this operation.",
    }
    return {
        "schema": WORKFLOW_SCHEMA,
        "kind": kind,
        "status": overall,
        "completion_state": "not-complete",
        "context": dict(context),
        "prerequisites": common,
        "steps": steps[len(common) :],
        "gate": {
            "state": overall,
            "reason": gate_reasons[overall],
            "may_execute": False,
        },
        "commands": [],
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def recovery_guidance(scenario, campaign_id):
    if scenario not in RECOVERY_SCENARIOS:
        raise OperationalUXError("recovery scenario is unsupported")
    _identifier(campaign_id, "campaign_id")
    actions = {
        "controller-uncertain": [
            "Stop all controller access; do not retry or run cleanup writes.",
            "Preserve the powered state when electrically safe, plus the durable journal, telemetry, route state, boot ID and power identity.",
            "Treat the session as poisoned; obtain independent review before a controlled cold recovery or capture.",
        ],
        "link-loss": [
            "Stop the campaign and preserve the last complete telemetry event.",
            "Do not infer absence or success from the timeout/link loss.",
            "Preserve power when electrically safe and retain any durable journal; stop controller access.",
            "Obtain independent review before a qualified cold recovery or new capture.",
        ],
        "failed-vbios": [
            "Do not attempt blind repeated flashing.",
            "Use the board-bound external SPI backup and independently tested recovery procedure.",
            "Acquire a new complete identity/VBIOS capture after recovery.",
        ],
        "ambiguous-pulse": [
            "Consume the attempt permanently and prohibit automatic retry.",
            "Stop controller access; preserve power when electrically safe, the durable journal and telemetry; mark the transaction poisoned.",
            "Obtain independent review before any controlled power removal or qualified cold capture.",
        ],
        "post-cold-mismatch": [
            "Stop route advancement and retain both expected and observed complete images.",
            "Do not edit or rebase the expected image to match the observation.",
            "Open a new investigation with same-die identity and functional validation evidence.",
        ],
    }
    return {
        "schema": RECOVERY_SCHEMA,
        "scenario": scenario,
        "campaign_id": campaign_id,
        "status": "manual-review-required",
        "completion_state": "not-complete",
        "stop_required": True,
        "actions": actions[scenario],
        "commands": [],
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def csrf_for_token(token):
    if not isinstance(token, str) or TOKEN_RE.fullmatch(token) is None:
        raise OperationalUXError("API token is invalid")
    return hmac.new(
        token.encode("utf-8"), b"170HX-XRAY\0CSRF\0V1", hashlib.sha256
    ).hexdigest()
