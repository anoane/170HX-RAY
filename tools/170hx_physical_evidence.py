#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inspect and verify XRAY physical-evidence packages without hardware access."""

from __future__ import annotations

import argparse
import importlib.util
import os
import secrets
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_physical_evidence_cli", ROOT / "xray_physical_evidence.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load the XRAY physical-evidence module")
EVIDENCE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = EVIDENCE
SPEC.loader.exec_module(EVIDENCE)


def _directory_fd(path):
    """Open a resolved directory component-by-component without symlinks."""
    resolved = Path(path).resolve(strict=True)
    flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) |
        getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    )
    descriptor = os.open(resolved.anchor, flags)
    try:
        for component in resolved.parts[1:]:
            next_descriptor = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = next_descriptor
        if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
            raise OSError("path is not a directory")
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def read_bytes(path):
    if path == "-":
        data = sys.stdin.buffer.read(EVIDENCE.MAX_MANIFEST_BYTES + 1)
        if len(data) > EVIDENCE.MAX_MANIFEST_BYTES:
            raise EVIDENCE.PhysicalEvidenceError("manifest exceeds the size limit")
        return data
    source = Path(path)
    directory_fd = _directory_fd(source.parent)
    descriptor = -1
    try:
        descriptor = os.open(
            source.name,
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) |
            getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0),
            dir_fd=directory_fd,
        )
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode):
            raise EVIDENCE.PhysicalEvidenceError(
                "manifest input must be a regular file"
            )
        if before.st_size > EVIDENCE.MAX_MANIFEST_BYTES:
            raise EVIDENCE.PhysicalEvidenceError("manifest exceeds the size limit")
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(remaining, 1024 * 1024))
            if not chunk:
                raise EVIDENCE.PhysicalEvidenceError("manifest ended while read")
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(descriptor, 1):
            raise EVIDENCE.PhysicalEvidenceError("manifest grew while read")
        after = os.fstat(descriptor)
        if (
            before.st_dev, before.st_ino, before.st_mode, before.st_size,
            before.st_mtime_ns, before.st_ctime_ns,
        ) != (
            after.st_dev, after.st_ino, after.st_mode, after.st_size,
            after.st_mtime_ns, after.st_ctime_ns,
        ):
            raise EVIDENCE.PhysicalEvidenceError("manifest changed while read")
        return b"".join(chunks)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        os.close(directory_fd)


def write_bytes(path, data):
    if path == "-":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        return
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.name in ("", ".", ".."):
        raise EVIDENCE.PhysicalEvidenceError("output must name one regular file")
    directory_fd = _directory_fd(destination.parent)
    temporary = ".%s.%s.tmp" % (destination.name, secrets.token_hex(16))
    descriptor = -1
    try:
        descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL |
            getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=directory_fd,
        )
        with os.fdopen(descriptor, "wb", closefd=True) as stream:
            descriptor = -1
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(
            temporary,
            destination.name,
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
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        os.close(directory_fd)


def emit(path, value):
    write_bytes(path, EVIDENCE.canonical_json(value))


def command_schema(args):
    emit(args.output, EVIDENCE.schema_document())
    return 0


def command_template(args):
    emit(args.output, EVIDENCE.template_document(args.campaign_type))
    return 0


def command_canonicalize(args):
    value = EVIDENCE.load_manifest(read_bytes(args.manifest))
    write_bytes(args.output, EVIDENCE.canonical_json(value))
    return 0


def command_inspect(args):
    raw = read_bytes(args.manifest)
    report = EVIDENCE.assess_manifest(EVIDENCE.load_manifest(raw), raw_bytes=raw)
    emit(args.output, report)
    return 0


def command_verify(args):
    raw = read_bytes(args.manifest)
    report = EVIDENCE.assess_manifest(
        EVIDENCE.load_manifest(raw), raw_bytes=raw,
        evidence_root=args.evidence_root,
    )
    emit(args.output, report)
    return 0 if report["overall_status"] == "REVIEW_READY" else 2


def parser():
    result = argparse.ArgumentParser(
        description=(
            "Validate content-addressed physical-evidence packages; performs "
            "no GPU, power, controller, glitch, or fuse operation"
        )
    )
    commands = result.add_subparsers(dest="command", required=True)

    schema = commands.add_parser("schema", help="emit the supported campaign catalog")
    schema.add_argument("--output", default="-")
    schema.set_defaults(handler=command_schema)

    template = commands.add_parser("template", help="emit a non-executable intake template")
    template.add_argument(
        "--campaign-type", required=True,
        choices=sorted(EVIDENCE.CAMPAIGN_REQUIRED_ROLES),
    )
    template.add_argument("--output", default="-")
    template.set_defaults(handler=command_template)

    canonicalize = commands.add_parser(
        "canonicalize", help="validate and emit canonical manifest bytes"
    )
    canonicalize.add_argument("manifest")
    canonicalize.add_argument("--output", required=True)
    canonicalize.set_defaults(handler=command_canonicalize)

    inspect = commands.add_parser(
        "inspect", help="validate declarations without claiming artifact-byte proof"
    )
    inspect.add_argument("manifest")
    inspect.add_argument("--output", default="-")
    inspect.set_defaults(handler=command_inspect)

    verify = commands.add_parser(
        "verify", help="verify canonical manifest closure and every retained byte"
    )
    verify.add_argument("manifest")
    verify.add_argument("--evidence-root", required=True)
    verify.add_argument("--output", default="-")
    verify.set_defaults(handler=command_verify)
    return result


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        return args.handler(args)
    except (EVIDENCE.PhysicalEvidenceError, OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
