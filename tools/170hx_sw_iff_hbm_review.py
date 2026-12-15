#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Review a captured HBM SW-IFF experiment without opening a device."""

from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto
import xray_sw_iff_hbm_review as review

MAX_INPUT_BYTES = 1024 * 1024


def _read(path: str) -> bytes:
    if path == "-":
        data = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(data) > MAX_INPUT_BYTES:
            raise review.HBMReviewError("request exceeds size limit")
        return data
    fd = os.open(
        path,
        os.O_RDONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0),
    )
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_INPUT_BYTES:
            raise review.HBMReviewError("request must be a bounded regular file")
        chunks = []
        total = 0
        while True:
            chunk = os.read(fd, min(65536, MAX_INPUT_BYTES - total + 1))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_INPUT_BYTES:
                raise review.HBMReviewError("request exceeds size limit")
        after = os.fstat(fd)
        if (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
            before.st_ctime_ns,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise review.HBMReviewError("request changed while read")
        return b"".join(chunks)
    finally:
        os.close(fd)


def _write(path: str, data: bytes) -> None:
    if path == "-":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        return
    fd = os.open(
        path,
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        os.unlink(path)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Offline HBM SW-IFF capture review; never opens GPU, driver or fuse transport"
        )
    )
    parser.add_argument("--request", required=True, help="canonical JSON request or -")
    parser.add_argument("--output", default="-", help="new report file or - for stdout")
    args = parser.parse_args(argv)
    try:
        request = crypto.load_canonical_json(_read(args.request), review.REQUEST_SCHEMA)
        report = review.review(request)
        _write(args.output, crypto.canonical_json_bytes(report))
    except (OSError, ValueError, crypto.NativePlanError) as exc:
        parser.exit(2, f"review refused: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
