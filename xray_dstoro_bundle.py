#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Strict read-only compatibility for Danylo Storozhev GA100 backup bundles.

This module verifies a producer bundle as a directory, not merely a
producer-shaped ``backup.json``.  It never invents missing maps, identities,
passes or authority.  Re-emission is B0: every manifested file, including the
manifest itself, is copied byte-for-byte only after complete validation.
"""

from __future__ import print_function

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct


class BundleError(Exception):
    """Malformed, incomplete, ambiguous or modified backup bundle."""


MAIN_WORDS = 512
RIR_WORDS = 8
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_BACKUP_KEYS = frozenset((
    "schema", "policy", "map_hash", "utc", "bdf", "identity", "control",
    "named", "main", "rir", "complete", "shadow_matches_main", "main_hash",
    "rir_hash", "collector_sha256",
))


def _no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise BundleError("JSON object contains duplicate key %r" % key)
        result[key] = value
    return result


def _reject_constant(value):
    raise BundleError("non-finite JSON value is forbidden: %s" % value)


def _json_bytes(data, label):
    try:
        value = json.loads(
            data.decode("utf-8", errors="strict"),
            object_pairs_hook=_no_duplicates,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise BundleError("%s is not strict UTF-8 JSON: %s" % (label, exc)) from exc
    return value


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _words_hash(words):
    return _sha256(b"".join(struct.pack("<I", value) for value in words))


def _u32_vector(value, count, label):
    if not isinstance(value, list) or len(value) != count:
        raise BundleError("%s must contain exactly %d words" % (label, count))
    if any(
        isinstance(item, bool) or not isinstance(item, int)
        or not 0 <= item <= 0xFFFFFFFF for item in value
    ):
        raise BundleError("%s contains a non-u32 value" % label)
    return list(value)


def _safe_manifest_name(name):
    if not isinstance(name, str) or not name or "\\" in name:
        raise BundleError("manifest path is not a non-empty POSIX path")
    path = Path(name)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise BundleError("unsafe manifest path: %r" % name)
    if path.as_posix() != name or name == "manifest.json":
        raise BundleError("invalid manifested path: %r" % name)
    return path


def _read_regular(root, relative):
    path = root / relative
    try:
        info = path.lstat()
    except OSError as exc:
        raise BundleError("manifested file is missing: %s" % relative) from exc
    if not stat.S_ISREG(info.st_mode) or path.is_symlink():
        raise BundleError("manifested path is not a regular non-symlink file: %s" % relative)
    return path.read_bytes()


def _parse_jsonl_rows(data, count, label):
    rows = {}
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise BundleError("%s is not UTF-8" % label) from exc
    for line_number, raw_line in enumerate(text.splitlines(), 1):
        if not raw_line.strip():
            continue
        item = _json_bytes(raw_line.encode("utf-8"), "%s line %d" % (label, line_number))
        if not isinstance(item, dict) or set(item) != {"row", "value"}:
            raise BundleError("%s line %d is not an exact row/value object" % (label, line_number))
        row = item["row"]
        value = item["value"]
        if isinstance(row, bool) or not isinstance(row, int) or not 0 <= row < count:
            raise BundleError("%s line %d has an invalid row" % (label, line_number))
        if row in rows:
            raise BundleError("%s repeats row %d" % (label, row))
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFFFFFF:
            raise BundleError("%s row %d is not u32" % (label, row))
        rows[row] = value
    missing = [row for row in range(count) if row not in rows]
    if missing:
        raise BundleError("%s is incomplete; first missing row is %d" % (label, missing[0]))
    return [rows[row] for row in range(count)]


def _validate_backup(value):
    if not isinstance(value, dict):
        raise BundleError("backup.json root is not an object")
    missing = sorted(REQUIRED_BACKUP_KEYS - set(value))
    if missing:
        raise BundleError("backup.json misses required keys: %s" % ", ".join(missing))
    if isinstance(value.get("schema"), bool) or value.get("schema") != 1:
        raise BundleError("backup schema is not integer 1")
    if value.get("complete") is not True:
        raise BundleError("backup is not declared complete")
    main = _u32_vector(value.get("main"), MAIN_WORDS, "backup main")
    rir = _u32_vector(value.get("rir"), RIR_WORDS, "backup RIR")
    for key, computed in (("main_hash", _words_hash(main)), ("rir_hash", _words_hash(rir))):
        claimed = value.get(key)
        if not isinstance(claimed, str) or SHA256_RE.fullmatch(claimed) is None:
            raise BundleError("backup %s is not lowercase SHA-256" % key)
        if claimed != computed:
            raise BundleError("backup %s does not match its vector" % key)
    for key in ("map_hash", "collector_sha256"):
        claimed = value.get(key)
        if not isinstance(claimed, str) or SHA256_RE.fullmatch(claimed) is None:
            raise BundleError("backup %s is not lowercase SHA-256" % key)
    for group in ("identity", "control", "named"):
        if not isinstance(value.get(group), dict):
            raise BundleError("backup %s is not an object" % group)
    return main, rir


def inspect_bundle(directory):
    root = Path(directory)
    try:
        info = root.lstat()
    except OSError as exc:
        raise BundleError("bundle directory is unavailable: %s" % root) from exc
    if not stat.S_ISDIR(info.st_mode) or root.is_symlink():
        raise BundleError("bundle root is not a non-symlink directory")
    manifest_bytes = _read_regular(root, Path("manifest.json"))
    manifest = _json_bytes(manifest_bytes, "manifest.json")
    if not isinstance(manifest, dict) or not manifest:
        raise BundleError("manifest.json must be a non-empty object")
    files = {}
    for name, claimed in manifest.items():
        relative = _safe_manifest_name(name)
        if not isinstance(claimed, str) or SHA256_RE.fullmatch(claimed) is None:
            raise BundleError("manifest digest for %s is not lowercase SHA-256" % name)
        data = _read_regular(root, relative)
        actual = _sha256(data)
        if actual != claimed:
            raise BundleError("manifest digest mismatch for %s" % name)
        files[name] = {"sha256": actual, "size_bytes": len(data)}
    if "backup.json" not in manifest:
        raise BundleError("manifest does not cover backup.json")
    actual_files = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and not path.is_symlink()
    }
    expected_files = set(manifest) | {"manifest.json"}
    if actual_files != expected_files:
        raise BundleError(
            "bundle has unmanifested or missing files: extra=%s missing=%s"
            % (sorted(actual_files - expected_files), sorted(expected_files - actual_files))
        )
    backup = _json_bytes((root / "backup.json").read_bytes(), "backup.json")
    main, rir = _validate_backup(backup)
    pass_names = ("main-pass1.jsonl", "main-pass2.jsonl")
    if any(name in manifest for name in pass_names):
        if not all(name in manifest for name in pass_names):
            raise BundleError("bundle contains only one MAIN JSONL pass")
        passes = [
            _parse_jsonl_rows((root / name).read_bytes(), MAIN_WORDS, name)
            for name in pass_names
        ]
        if passes[0] != passes[1] or passes[0] != main:
            raise BundleError("MAIN JSONL passes disagree with each other or backup.json")
    else:
        passes = []
    return {
        "artifact": "dstoro-ga100-backup-bundle",
        "roundtrip_level": "B1/B2",
        "root": str(root),
        "manifest_sha256": _sha256(manifest_bytes),
        "files": files,
        "backup": backup,
        "main_passes_verified": len(passes),
        "main_sha256": _words_hash(main),
        "rir_sha256": _words_hash(rir),
        "complete_physical_state": True,
        "upstream_semantic_validator_executed": False,
        "planning_authority": False,
        "execution_authority": False,
    }


def reemit_bundle(source, destination):
    """Validate and copy one complete bundle without changing any byte."""
    report = inspect_bundle(source)
    source_root = Path(source)
    destination_root = Path(destination)
    if destination_root.exists():
        raise BundleError("destination already exists: %s" % destination_root)
    try:
        destination_root.mkdir(mode=0o700)
        names = sorted(report["files"]) + ["manifest.json"]
        for name in names:
            relative = Path(name)
            target = destination_root / relative
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            data = (source_root / relative).read_bytes()
            with target.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        copied = inspect_bundle(destination_root)
    except BaseException:
        # A failed new-directory copy contains no authority and must not look
        # complete.  Keep it for forensic diagnosis rather than deleting data.
        if destination_root.exists():
            marker = destination_root / "XRAY_INCOMPLETE_COPY"
            try:
                marker.write_text("bundle re-emission failed\n", encoding="ascii")
            except OSError:
                pass
        raise
    if copied["manifest_sha256"] != report["manifest_sha256"]:
        raise BundleError("copied bundle manifest differs from source")
    return {
        "roundtrip_level": "B0",
        "byte_identical_manifest": True,
        "source": str(source_root),
        "destination": str(destination_root),
        "manifest_sha256": report["manifest_sha256"],
        "authority_created": False,
    }
