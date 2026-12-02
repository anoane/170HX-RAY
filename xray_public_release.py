#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hermetic admission checks for a public 170HX-XRAY source release.

The verifier is intentionally hardware-inert.  It never opens a device, loads
a module, accesses a BAR, invokes a benchmark, or interprets an unlock plan.
"""

from __future__ import annotations

import configparser
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
from typing import Any, Iterable, Mapping, Sequence


PARENT_URL = "https://github.com/anoane/170HX-RAY.git"
LOCK_RELATIVE = "docs/ARCHBENCH_SUBMODULE_LOCK.json"
ROOT_MANIFEST = "SHA256SUMS"
ROOT_MANIFEST_EXCLUSIONS = frozenset((ROOT_MANIFEST, "RELEASE_HASHES.md"))
RD_ROOT = "R&D"
RD_MANIFEST = "R&D/SHA256SUMS"
MAX_RELEASE_FILE_BYTES = 64 * 1024 * 1024


class PublicReleaseError(RuntimeError):
    """Raised when a public-release invariant is not satisfied."""


def _open_regular_beneath(root: Path, relative: str) -> tuple[int, os.stat_result]:
    """Open one regular file without following any path-component symlink."""
    relative = _safe_relative(relative, "release file")
    directory_flags = os.O_RDONLY | os.O_CLOEXEC | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    directory_fd = -1
    try:
        directory_fd = os.open(root, directory_flags)
        parts = PurePosixPath(relative).parts
        for part in parts[:-1]:
            next_fd = os.open(part, directory_flags, dir_fd=directory_fd)
            os.close(directory_fd)
            directory_fd = next_fd
        file_fd = os.open(parts[-1], file_flags, dir_fd=directory_fd)
    except OSError as exc:
        raise PublicReleaseError(
            "cannot securely open release file %s: %s" % (relative, exc)
        ) from exc
    finally:
        if directory_fd >= 0:
            os.close(directory_fd)
    try:
        metadata = os.fstat(file_fd)
        if not stat.S_ISREG(metadata.st_mode):
            raise PublicReleaseError("release path is not a regular file: %s" % relative)
    except BaseException:
        os.close(file_fd)
        raise
    return file_fd, metadata


def _stable_metadata(metadata: os.stat_result) -> tuple[int, ...]:
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )


def _read_regular_bytes(root: Path, relative: str) -> tuple[bytes, os.stat_result]:
    file_fd, before = _open_regular_beneath(root, relative)
    chunks: list[bytes] = []
    try:
        if before.st_size > MAX_RELEASE_FILE_BYTES:
            raise PublicReleaseError(
                "release file exceeds the read limit: %s" % relative
            )
        total = 0
        while True:
            block = os.read(
                file_fd,
                min(1024 * 1024, MAX_RELEASE_FILE_BYTES - total + 1),
            )
            if not block:
                break
            chunks.append(block)
            total += len(block)
            if total > MAX_RELEASE_FILE_BYTES:
                raise PublicReleaseError(
                    "release file grew past the read limit: %s" % relative
                )
        after = os.fstat(file_fd)
    except OSError as exc:
        raise PublicReleaseError("cannot read release file %s: %s" % (relative, exc)) from exc
    finally:
        os.close(file_fd)
    if _stable_metadata(before) != _stable_metadata(after):
        raise PublicReleaseError("release file changed while read: %s" % relative)
    return b"".join(chunks), after


def _read_regular_text(root: Path, relative: str) -> str:
    raw, _metadata = _read_regular_bytes(root, relative)
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PublicReleaseError("release file is not UTF-8: %s" % relative) from exc


def _sha256_with_metadata(root: Path, relative: str) -> tuple[str, os.stat_result]:
    file_fd, before = _open_regular_beneath(root, relative)
    digest = hashlib.sha256()
    try:
        while True:
            block = os.read(file_fd, 1024 * 1024)
            if not block:
                break
            digest.update(block)
        after = os.fstat(file_fd)
    except OSError as exc:
        raise PublicReleaseError("cannot hash release file %s: %s" % (relative, exc)) from exc
    finally:
        os.close(file_fd)
    if _stable_metadata(before) != _stable_metadata(after):
        raise PublicReleaseError("release file changed while hashed: %s" % relative)
    return digest.hexdigest(), after


def _sha256(root: Path, relative: str) -> str:
    return _sha256_with_metadata(root, relative)[0]


def _run_git(root: Path, arguments: Sequence[str], *, binary: bool = False) -> Any:
    git_environment = dict(os.environ)
    # Read-only Git commands must not opportunistically refresh the index.
    # Required locks/writes used by the explicit submodule restore operation
    # remain available; this disables only Git's optional lock-taking paths.
    git_environment["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        completed = subprocess.run(
            ["git", *arguments],
            cwd=str(root),
            check=False,
            capture_output=True,
            env=git_environment,
            text=not binary,
        )
    except OSError as exc:
        raise PublicReleaseError("git is unavailable: %s" % exc) from exc
    if completed.returncode != 0:
        stderr = completed.stderr
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        raise PublicReleaseError(
            "git %s failed: %s" % (" ".join(arguments), str(stderr).strip())
        )
    return completed.stdout


def _strict_json(root: Path, relative: str) -> Mapping[str, Any]:
    def reject_constant(value: str) -> None:
        raise ValueError("non-finite JSON constant %s" % value)

    def reject_duplicates(pairs: Iterable[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key %s" % key)
            result[key] = value
        return result

    try:
        value = json.loads(
            _read_regular_text(root, relative),
            parse_constant=reject_constant,
            object_pairs_hook=reject_duplicates,
        )
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        raise PublicReleaseError("invalid JSON %s: %s" % (relative, exc)) from exc
    if not isinstance(value, dict):
        raise PublicReleaseError("%s must contain one JSON object" % relative)
    return value


def _safe_relative(value: str, label: str) -> str:
    if not value or "\x00" in value or "\n" in value or "\r" in value:
        raise PublicReleaseError("%s contains an invalid path" % label)
    pure = PurePosixPath(value)
    if pure.is_absolute() or any(part in ("", ".", "..") for part in pure.parts):
        raise PublicReleaseError("%s is not a canonical relative path: %s" % (label, value))
    if "\\" in value:
        raise PublicReleaseError("%s uses a non-portable path separator" % label)
    return value


def _parse_sha_manifest(
    root: Path, manifest_relative: str, *, with_mode: bool
) -> list[tuple[str | None, str, str]]:
    lines = _read_regular_text(root, manifest_relative).splitlines()
    if not lines:
        raise PublicReleaseError("%s is empty" % manifest_relative)
    expression = (
        re.compile(r"^(100644|100755) ([0-9a-f]{64})  (.+)$")
        if with_mode
        else re.compile(r"^([0-9a-f]{64})  (.+)$")
    )
    parsed: list[tuple[str | None, str, str]] = []
    seen: set[str] = set()
    for number, line in enumerate(lines, 1):
        match = expression.fullmatch(line)
        if match is None:
            raise PublicReleaseError(
                "malformed manifest line %s:%d" % (manifest_relative, number)
            )
        if with_mode:
            mode, digest, entry_relative = match.groups()
        else:
            digest, entry_relative = match.groups()
            mode = None
        entry_path = _safe_relative(
            entry_relative, "%s:%d" % (manifest_relative, number)
        )
        if entry_path in seen:
            raise PublicReleaseError("duplicate manifest path %s" % entry_path)
        seen.add(entry_path)
        parsed.append((mode, digest, entry_path))
    paths = [item[2] for item in parsed]
    if paths != sorted(paths):
        raise PublicReleaseError("%s paths are not byte-order sorted" % manifest_relative)
    return parsed


def _parse_index(root: Path) -> dict[str, tuple[str, str]]:
    raw = _run_git(root, ("ls-files", "--stage", "-z"), binary=True)
    result: dict[str, tuple[str, str]] = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        try:
            metadata, encoded = record.split(b"\t", 1)
            mode, object_id, stage = metadata.decode("ascii").split(" ")
            relative = encoded.decode("utf-8")
        except (ValueError, UnicodeError) as exc:
            raise PublicReleaseError("git index contains an unparseable entry") from exc
        relative = _safe_relative(relative, "git index")
        if stage != "0":
            raise PublicReleaseError("git index contains an unmerged entry: %s" % relative)
        if relative in result:
            raise PublicReleaseError("git index contains a duplicate entry: %s" % relative)
        result[relative] = (mode, object_id)
    if not result:
        raise PublicReleaseError("git index is empty")
    return result


def _require_clean_git_tree(root: Path, label: str) -> None:
    status = _run_git(
        root,
        (
            "status",
            "--ignored",
            "--porcelain=v1",
            "--untracked-files=all",
            "--ignore-submodules=all",
        ),
    )
    if status:
        first = status.splitlines()[0]
        raise PublicReleaseError("%s is not clean: %s" % (label, first))


def _load_lock(root: Path) -> Mapping[str, Any]:
    lock = _strict_json(root, LOCK_RELATIVE)
    required = {
        "schema",
        "name",
        "version",
        "path",
        "url",
        "commit",
        "tree",
        "license_expression",
        "expected_tracked_files",
        "tracked_manifest",
        "tracked_manifest_sha256",
        "validation",
    }
    if set(lock) != required:
        raise PublicReleaseError("ArchBench lock has missing or unknown members")
    if lock["schema"] != "170hx-xray-archbench-source-lock-v2":
        raise PublicReleaseError("unsupported ArchBench lock schema")
    if lock["name"] != "ArchBench" or lock["version"] != "0.2.0":
        raise PublicReleaseError("ArchBench identity/version differs from the release lock")
    if lock["url"] != "https://github.com/anoane/archbench.git":
        raise PublicReleaseError("ArchBench lock URL is not the public repository")
    if lock["license_expression"] != "AGPL-3.0-or-later":
        raise PublicReleaseError("ArchBench license expression differs from the release lock")
    validation = lock["validation"]
    if not isinstance(validation, dict) or set(validation) != {
        "host_tests",
        "independent_alu_transitions",
        "cuda_disabled_ctest",
    }:
        raise PublicReleaseError("ArchBench validation metadata is incomplete")
    for key in ("path", "tracked_manifest"):
        if not isinstance(lock[key], str):
            raise PublicReleaseError("ArchBench lock %s is not a string" % key)
        _safe_relative(lock[key], "ArchBench lock %s" % key)
    for key in ("url", "commit", "tree", "tracked_manifest_sha256"):
        if not isinstance(lock[key], str) or not lock[key]:
            raise PublicReleaseError("ArchBench lock %s is invalid" % key)
    if re.fullmatch(r"[0-9a-f]{40}", str(lock["commit"])) is None:
        raise PublicReleaseError("ArchBench commit is not a full Git object ID")
    if re.fullmatch(r"[0-9a-f]{40}", str(lock["tree"])) is None:
        raise PublicReleaseError("ArchBench tree is not a full Git object ID")
    if re.fullmatch(r"[0-9a-f]{64}", str(lock["tracked_manifest_sha256"])) is None:
        raise PublicReleaseError("ArchBench manifest digest is invalid")
    count = lock["expected_tracked_files"]
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        raise PublicReleaseError("ArchBench tracked-file count is invalid")
    return lock


def _validate_parent_metadata(root: Path, lock: Mapping[str, Any]) -> dict[str, Any]:
    top = Path(_run_git(root, ("rev-parse", "--show-toplevel")).strip()).resolve()
    if top != root.resolve():
        raise PublicReleaseError("selected root is not the public repository top level")
    remote = _run_git(root, ("config", "--get", "remote.origin.url")).strip()
    if remote != PARENT_URL:
        raise PublicReleaseError("parent origin URL does not match the public repository")

    parser = configparser.ConfigParser(interpolation=None, strict=True)
    try:
        parser.read_file(io.StringIO(_read_regular_text(root, ".gitmodules")))
    except (PublicReleaseError, configparser.Error) as exc:
        raise PublicReleaseError("invalid .gitmodules: %s" % exc) from exc
    section = 'submodule "%s"' % lock["path"]
    if parser.sections() != [section]:
        raise PublicReleaseError(".gitmodules must contain only the locked ArchBench section")
    if set(parser.options(section)) != {"path", "url"}:
        raise PublicReleaseError("ArchBench .gitmodules section has unknown or missing options")
    if parser.get(section, "path") != lock["path"]:
        raise PublicReleaseError("ArchBench submodule path differs from the lock")
    if parser.get(section, "url") != lock["url"]:
        raise PublicReleaseError("ArchBench submodule URL differs from the lock")

    index = _parse_index(root)
    entry = index.get(str(lock["path"]))
    if entry is None:
        raise PublicReleaseError("ArchBench gitlink is absent")
    if entry[0] != "160000":
        raise PublicReleaseError("ArchBench path is not a mode-160000 gitlink")
    if entry[1] != lock["commit"]:
        raise PublicReleaseError("ArchBench gitlink commit differs from the lock")
    return {"index": index, "remote": remote}


def restore_archbench(root: Path) -> Mapping[str, Any]:
    """Restore only the metadata-locked ArchBench submodule, then verify all."""
    root = root.resolve()
    lock = _load_lock(root)
    _validate_parent_metadata(root, lock)
    _require_clean_git_tree(root, "parent public tree")
    relative = str(lock["path"])
    _run_git(root, ("submodule", "sync", "--", relative))
    _run_git(
        root,
        (
            "-c",
            "protocol.version=2",
            "submodule",
            "update",
            "--init",
            "--recursive",
            "--checkout",
            "--",
            relative,
        ),
    )
    return verify_public_release(root)


def _verify_file_manifest(
    root: Path,
    manifest_relative: str,
    expected_paths: set[str],
    *,
    with_mode: bool,
) -> int:
    entries = _parse_sha_manifest(root, manifest_relative, with_mode=with_mode)
    actual_paths = {entry[2] for entry in entries}
    if actual_paths != expected_paths:
        missing = sorted(expected_paths - actual_paths)
        extra = sorted(actual_paths - expected_paths)
        raise PublicReleaseError(
            "%s coverage mismatch; missing=%s extra=%s"
            % (manifest_relative, missing[:3], extra[:3])
        )
    for mode, expected, relative in entries:
        actual, metadata = _sha256_with_metadata(root, relative)
        if actual != expected:
            raise PublicReleaseError("manifest digest mismatch: %s" % relative)
        if mode is not None:
            executable = bool(metadata.st_mode & 0o111)
            if executable != (mode == "100755"):
                raise PublicReleaseError("manifest executable mode mismatch: %s" % relative)
    return len(entries)


def _verify_archbench_content(root: Path, lock: Mapping[str, Any]) -> dict[str, Any]:
    """Verify ArchBench bytes against the parent-owned lock manifest."""
    relative = str(lock["path"])
    submodule = root / relative
    if not submodule.is_dir() or not (submodule / ".git").exists():
        raise PublicReleaseError(
            "ArchBench submodule is not initialized; run the restore command first"
        )
    top = Path(_run_git(submodule, ("rev-parse", "--show-toplevel")).strip()).resolve()
    if top != submodule.resolve():
        raise PublicReleaseError("ArchBench checkout is not the expected Git worktree")
    remote = _run_git(submodule, ("config", "--get", "remote.origin.url")).strip()
    head = _run_git(submodule, ("rev-parse", "HEAD")).strip()
    tree = _run_git(submodule, ("rev-parse", "HEAD^{tree}")).strip()
    if remote != lock["url"]:
        raise PublicReleaseError("ArchBench origin URL differs from the lock")
    if head != lock["commit"]:
        raise PublicReleaseError("ArchBench HEAD differs from the lock")
    if tree != lock["tree"]:
        raise PublicReleaseError("ArchBench tree differs from the lock")
    _require_clean_git_tree(submodule, "ArchBench submodule")
    index = _parse_index(submodule)
    if any(mode not in ("100644", "100755") for mode, _object_id in index.values()):
        raise PublicReleaseError("ArchBench index contains a non-regular entry")
    if len(index) != lock["expected_tracked_files"]:
        raise PublicReleaseError("ArchBench tracked-file count differs from the lock")

    manifest_relative = str(lock["tracked_manifest"])
    if _sha256(root, manifest_relative) != lock["tracked_manifest_sha256"]:
        raise PublicReleaseError("ArchBench tracked manifest digest differs from the lock")
    entries = _parse_sha_manifest(root, manifest_relative, with_mode=True)
    if {item[2] for item in entries} != set(index):
        raise PublicReleaseError("ArchBench tracked manifest coverage differs from its index")
    for mode, expected, path in entries:
        index_mode, _object_id = index[path]
        if index_mode != mode:
            raise PublicReleaseError("ArchBench index mode mismatch: %s" % path)
        actual, metadata = _sha256_with_metadata(submodule, path)
        if actual != expected:
            raise PublicReleaseError("ArchBench content hash mismatch: %s" % path)
        executable = bool(metadata.st_mode & 0o111)
        if executable != (mode == "100755"):
            raise PublicReleaseError("ArchBench executable mode mismatch: %s" % path)
    _require_clean_git_tree(submodule, "ArchBench submodule")
    final_remote = _run_git(submodule, ("config", "--get", "remote.origin.url")).strip()
    final_head = _run_git(submodule, ("rev-parse", "HEAD")).strip()
    final_tree = _run_git(submodule, ("rev-parse", "HEAD^{tree}")).strip()
    if (final_remote, final_head, final_tree) != (remote, head, tree):
        raise PublicReleaseError("ArchBench identity changed during verification")
    return {"commit": head, "tree": tree, "url": remote, "tracked_files": len(index)}


def _forbidden_patterns() -> tuple[re.Pattern[str], ...]:
    def joined(*parts: str) -> str:
        return "".join(parts)

    tokens = (
        joined("integ", "dev", "_", "gpu", "_drv"),
        joined("integ", "dev", "-selected"),
        joined("stage", "_rel"),
        joined("gpu", "fuseaccessor"),
        joined("ampere", "fuseaccessor"),
        joined("fpf", "accessor"),
        joined("rir", "accessor"),
        joined("new", "fuse.cpp"),
        joined("fuse", "factory"),
        joined("iff", "encoder"),
        joined("iff", "record"),
        joined("maxwell", "ff"),
    )
    patterns = [re.compile(re.escape(token), re.IGNORECASE) for token in tokens]
    patterns.append(re.compile(r"dev_[a-z0-9_]+\.(?:h|cpp)(?::\d+)?", re.IGNORECASE))
    user_roots = (
        "/" + "Users" + "/",
        "/" + "home" + "/",
        "/" + "root" + "/",
        "/" + "opt" + "/" + "data" + "/",
    )
    patterns.extend(re.compile(re.escape(value)) for value in user_roots)
    patterns.extend(
        (
            re.compile(r"ghp_[A-Za-z0-9]{20,}"),
            re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
            re.compile(r"AKIA[0-9A-Z]{16}"),
            re.compile(re.escape("-----" + "BEGIN " + "PRIVATE KEY-----")),
            re.compile(re.escape("-----" + "BEGIN " + "RSA PRIVATE KEY-----")),
            re.compile(re.escape("-----" + "BEGIN " + "EC PRIVATE KEY-----")),
            re.compile(re.escape("-----" + "BEGIN " + "OPENSSH PRIVATE KEY-----")),
            re.compile(r"[A-Za-z]:" + re.escape("\\" + "Users" + "\\")),
        )
    )
    return tuple(patterns)


def _verify_public_boundary(root: Path, parent_paths: set[str]) -> int:
    patterns = _forbidden_patterns()
    findings: list[str] = []
    scanned = 0
    for relative in sorted(parent_paths):
        raw, _metadata = _read_regular_bytes(root, relative)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        if any(pattern.search(text) for pattern in patterns):
            findings.append(relative)
    if findings:
        raise PublicReleaseError("public provenance/secret boundary failed: %s" % findings[:3])
    return scanned


def _verify_rd_manifest(root: Path) -> int:
    rd = root / RD_ROOT
    if not rd.is_dir():
        raise PublicReleaseError("public R&D directory is absent")
    files = [path for path in rd.rglob("*") if path.is_file()]
    unexpected = [
        path.relative_to(root).as_posix()
        for path in files
        if path.name != "SHA256SUMS" and path.suffix != ".md"
    ]
    if unexpected:
        raise PublicReleaseError("R&D contains a non-Markdown payload: %s" % unexpected[:3])
    markdown = {
        path.relative_to(rd).as_posix()
        for path in files
        if path.suffix == ".md"
    }
    entries = _parse_sha_manifest(root, RD_MANIFEST, with_mode=False)
    if {item[2] for item in entries} != markdown:
        raise PublicReleaseError("R&D checksum manifest coverage is incomplete")
    for _mode, digest, relative in entries:
        if _sha256(root, "%s/%s" % (RD_ROOT, relative)) != digest:
            raise PublicReleaseError("R&D checksum mismatch: %s" % relative)
    return len(entries)


def verify_public_release(root: Path) -> Mapping[str, Any]:
    """Verify a clean public clone without network access or filesystem writes."""
    root = root.resolve()
    lock = _load_lock(root)
    parent = _validate_parent_metadata(root, lock)
    _require_clean_git_tree(root, "parent public tree")
    head = _run_git(root, ("rev-parse", "HEAD")).strip()
    tree = _run_git(root, ("rev-parse", "HEAD^{tree}")).strip()
    index: dict[str, tuple[str, str]] = parent["index"]
    regular = {
        path for path, (mode, _object_id) in index.items() if mode in ("100644", "100755")
    }
    unexpected_modes = {
        path: mode
        for path, (mode, _object_id) in index.items()
        if mode not in ("100644", "100755") and path != lock["path"]
    }
    if unexpected_modes:
        raise PublicReleaseError("parent index contains unexpected modes: %s" % unexpected_modes)
    for path in sorted(regular):
        file_fd, metadata = _open_regular_beneath(root, path)
        os.close(file_fd)
        executable = bool(metadata.st_mode & 0o111)
        if executable != (index[path][0] == "100755"):
            raise PublicReleaseError("parent executable mode mismatch: %s" % path)
    expected_root_manifest = regular - ROOT_MANIFEST_EXCLUSIONS
    root_count = _verify_file_manifest(
        root, ROOT_MANIFEST, expected_root_manifest, with_mode=False
    )
    rd_count = _verify_rd_manifest(root)
    archbench = _verify_archbench_content(root, lock)
    scanned = _verify_public_boundary(root, regular)
    arch_index = _parse_index(root / str(lock["path"]))
    scanned += _verify_public_boundary(root / str(lock["path"]), set(arch_index))
    _require_clean_git_tree(root, "parent public tree")
    final_head = _run_git(root, ("rev-parse", "HEAD")).strip()
    final_tree = _run_git(root, ("rev-parse", "HEAD^{tree}")).strip()
    final_remote = _run_git(root, ("config", "--get", "remote.origin.url")).strip()
    if (final_head, final_tree, final_remote) != (head, tree, parent["remote"]):
        raise PublicReleaseError("parent identity changed during verification")
    return {
        "schema": "170hx-xray-public-release-check-v1",
        "status": "PASS",
        "authority": {
            "hardware_access": False,
            "glitch": False,
            "volatile_write": False,
            "otp_write": False,
            "release_check_only": True,
        },
        "parent": {
            "commit": head,
            "tree": tree,
            "origin": parent["remote"],
            "indexed_regular_files": len(regular),
            "root_manifest_entries": root_count,
        },
        "archbench": archbench,
        "rd_markdown_entries": rd_count,
        "public_text_files_scanned": scanned,
    }
