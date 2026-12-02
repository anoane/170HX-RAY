#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compile and inspect hardware-inert XRAY sealed capsules offline."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto
import xray_sealed_capsule as capsule

TOOL_VERSION = capsule.COMPILER_VERSION


def _read_bytes(path: str) -> bytes:
    return sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()


def _write_bytes(path: str, data: bytes) -> None:
    if path == "-":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        return
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=destination.name + ".", suffix=".tmp", dir=str(destination.parent)
    )
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, destination)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _parse_time(value: str | None) -> datetime.datetime | None:
    if value is None:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise capsule.CapsuleError("--now must carry an explicit timezone")
    if parsed.microsecond:
        raise capsule.CapsuleError("--now must have whole-second precision")
    return parsed.astimezone(datetime.timezone.utc)  # noqa: UP017 -- Python 3.9


def _emit_json(path: str, value: object) -> None:
    _write_bytes(path, crypto.canonical_json_bytes(value))


def command_compile(args: argparse.Namespace) -> int:
    now = _parse_time(args.now)
    build = capsule.compile_authenticated_capsule(
        _read_bytes(args.plan),
        [_read_bytes(path) for path in args.approval],
        _read_bytes(args.trust_root),
        _read_bytes(args.trust_keyset),
        args.trusted_root_sha256,
        now=now,
        minimum_seen_epoch=args.minimum_seen_epoch,
    )
    _write_bytes(args.output, build.capsule)
    report = {
        "schema": "170hx-xray-sealed-capsule-build-report-v1",
        "tool_version": TOOL_VERSION,
        "capsule_sha256": crypto.sha256_hex(build.capsule),
        "capsule_size_bytes": len(build.capsule),
        "inspection": build.inspection,
        "authorization_verification": build.authorization_verification,
        "hardware_access_performed": False,
        "ioctl_performed": False,
        "execution_authorized": False,
    }
    _emit_json(args.report, report)
    return 0


def command_inspect(args: argparse.Namespace) -> int:
    now = _parse_time(args.now) or datetime.datetime.now(
        datetime.timezone.utc  # noqa: UP017 -- Python 3.9
    )
    report = capsule.inspect_capsule(
        _read_bytes(args.capsule),
        trustworthy_time_seconds=int(now.timestamp()),
    )
    _emit_json(args.output, report)
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=(
            "Offline authenticated native-plan to sealed-capsule bridge; "
            "contains no device, ioctl, MMIO, or execution operation"
        )
    )
    ap.add_argument("--version", action="version", version=TOOL_VERSION)
    commands = ap.add_subparsers(dest="command", required=True)

    compile_cmd = commands.add_parser(
        "compile",
        help="authenticate a native plan and emit a deterministic inert capsule",
    )
    compile_cmd.add_argument("--plan", required=True)
    compile_cmd.add_argument(
        "--approval",
        action="append",
        required=True,
        help="detached approval (exactly two occurrences)",
    )
    compile_cmd.add_argument("--trust-root", required=True)
    compile_cmd.add_argument("--trust-keyset", required=True)
    compile_cmd.add_argument(
        "--trusted-root-sha256",
        required=True,
        help="independently distributed digest of the exact trust-root bytes",
    )
    compile_cmd.add_argument("--minimum-seen-epoch", type=int, default=None)
    compile_cmd.add_argument(
        "--now",
        default=None,
        help="whole-second ISO-8601 authorization time (default: current UTC)",
    )
    compile_cmd.add_argument("--output", required=True)
    compile_cmd.add_argument("--report", required=True)
    compile_cmd.set_defaults(handler=command_compile)

    inspect_cmd = commands.add_parser(
        "inspect",
        help="validate a capsule's bounds, hashes, replay, and cross-links",
    )
    inspect_cmd.add_argument("--capsule", required=True)
    inspect_cmd.add_argument(
        "--now",
        default=None,
        help="whole-second ISO-8601 validity time (default: current UTC)",
    )
    inspect_cmd.add_argument("--output", default="-")
    inspect_cmd.set_defaults(handler=command_inspect)
    return ap


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
        result = args.handler(args)
        if not isinstance(result, int):
            raise capsule.CapsuleError(
                "internal command handler returned a non-integer"
            )
        return result
    except (
        capsule.CapsuleError,
        crypto.NativePlanError,
        OSError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
