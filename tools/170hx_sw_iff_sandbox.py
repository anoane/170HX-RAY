#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compile or replay a hardware-inert SW-IFF sandbox transcript."""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto
import xray_storage_planes as storage
import xray_sw_iff_sandbox as sandbox

MAX_INPUT_BYTES = 64 * 1024 * 1024


def _read(path):
    if path == "-":
        data = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(data) > MAX_INPUT_BYTES:
            raise sandbox.SWIFFSandboxError("input exceeds the size limit")
        return data
    descriptor = os.open(
        os.fspath(path),
        os.O_RDONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0),
    )
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_INPUT_BYTES:
            raise sandbox.SWIFFSandboxError(
                "input must be a bounded regular file"
            )
        chunks = []
        total = 0
        while True:
            chunk = os.read(
                descriptor, min(1024 * 1024, MAX_INPUT_BYTES - total + 1)
            )
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_INPUT_BYTES:
                raise sandbox.SWIFFSandboxError("input grew past the size limit")
        after = os.fstat(descriptor)
        def identity(value):
            return (
                value.st_dev,
                value.st_ino,
                value.st_mode,
                value.st_size,
                value.st_mtime_ns,
                value.st_ctime_ns,
            )
        if identity(before) != identity(after):
            raise sandbox.SWIFFSandboxError("input changed while read")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _write(path, data):
    if path == "-":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        return
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=destination.name + ".", suffix=".tmp", dir=str(destination.parent)
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.link(temporary, destination, follow_symlinks=False)
        os.unlink(temporary)
        directory_fd = os.open(
            destination.parent,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0),
        )
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _compile(args):
    request = crypto.load_canonical_json(_read(args.request), sandbox.REQUEST_SCHEMA)
    transcript = sandbox.compile_transcript(request, fault_at=args.fault_at)
    _write(args.output, crypto.canonical_json_bytes(transcript))
    return 0


def _replay(args):
    transcript = crypto.load_canonical_json(
        _read(args.transcript), sandbox.TRANSCRIPT_SCHEMA
    )
    report = sandbox.replay_transcript(transcript)
    _write(args.output, crypto.canonical_json_bytes(report))
    return 0


def parser():
    result = argparse.ArgumentParser(
        description=(
            "Offline typed SW-IFF save/apply-model/readback/restore replay; "
            "no device, driver, ioctl, register, glitch, or fuse operation"
        )
    )
    result.add_argument("--version", action="version", version=sandbox.TOOL_VERSION)
    commands = result.add_subparsers(dest="command", required=True)

    compile_command = commands.add_parser(
        "compile", help="compile a deterministic hardware-inert transcript"
    )
    compile_command.add_argument("--request", required=True)
    compile_command.add_argument("--output", required=True)
    compile_command.add_argument("--fault-at", choices=sandbox.FAULT_BOUNDARIES)
    compile_command.set_defaults(handler=_compile)

    replay_command = commands.add_parser(
        "replay", help="recompute and compare the complete transcript"
    )
    replay_command.add_argument("--transcript", required=True)
    replay_command.add_argument("--output", default="-")
    replay_command.set_defaults(handler=_replay)
    return result


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        return args.handler(args)
    except (
        OSError,
        RecursionError,
        ValueError,
        json.JSONDecodeError,
        crypto.NativePlanError,
        sandbox.SWIFFSandboxError,
        storage.StoragePlaneError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
