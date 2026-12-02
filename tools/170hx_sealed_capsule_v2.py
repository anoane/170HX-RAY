#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compile and inspect authenticated native-plan-v2 capsules offline."""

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
import xray_sealed_capsule_v2 as bridge

TOOL_VERSION = "0.1.0"


def read_bytes(path):
    return sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()


def write_bytes(path, data):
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
        os.replace(temporary, destination)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def parse_time(value):
    if value is None:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise bridge.CapsuleV2Error("--now must carry an explicit timezone")
    return parsed.astimezone(datetime.timezone.utc)  # noqa: UP017 -- Python 3.9


def trust_args(command):
    command.add_argument("--approval", action="append", required=True)
    command.add_argument("--trust-root", required=True)
    command.add_argument("--trust-keyset", required=True)
    command.add_argument("--trusted-root-sha256", required=True)
    command.add_argument("--minimum-seen-epoch", type=int, default=None)
    command.add_argument("--now", default=None)


def trust_values(args):
    return (
        [read_bytes(path) for path in args.approval],
        read_bytes(args.trust_root),
        read_bytes(args.trust_keyset),
        args.trusted_root_sha256,
    )


def command_compile(args):
    approvals, root, keyset, pin = trust_values(args)
    result = bridge.compile_authenticated_capsule_v2(
        read_bytes(args.plan),
        approvals,
        root,
        keyset,
        pin,
        now=parse_time(args.now),
        minimum_seen_epoch=args.minimum_seen_epoch,
    )
    write_bytes(args.output, result.capsule)
    if args.report:
        write_bytes(args.report, crypto.canonical_json_bytes(result.inspection))
    return 0


def command_inspect(args):
    approvals, root, keyset, pin = trust_values(args)
    result = bridge.inspect_authenticated_capsule_v2(
        read_bytes(args.capsule),
        approvals,
        root,
        keyset,
        pin,
        now=parse_time(args.now),
        minimum_seen_epoch=args.minimum_seen_epoch,
    )
    write_bytes(args.output, crypto.canonical_json_bytes(result))
    return 0


def command_replay(args):
    result = bridge.inspect_capsule_v2(
        read_bytes(args.capsule),
        trustworthy_time_seconds=int(parse_time(args.now).timestamp()),
    )
    write_bytes(args.output, crypto.canonical_json_bytes(result))
    return 0


def parser():
    result = argparse.ArgumentParser(
        description=(
            "Offline authenticated native-plan-v2 capsule bridge; no execute, "
            "device, ioctl, MMIO, flash, signing-key, or OTP command"
        )
    )
    result.add_argument("--version", action="version", version=TOOL_VERSION)
    commands = result.add_subparsers(dest="command", required=True)
    compile_command = commands.add_parser(
        "compile", help="verify detached v2 trust, replay, and compile an inert capsule"
    )
    compile_command.add_argument("--plan", required=True)
    trust_args(compile_command)
    compile_command.add_argument("--output", required=True)
    compile_command.add_argument("--report")
    compile_command.set_defaults(handler=command_compile)

    inspect_command = commands.add_parser(
        "inspect", help="replay capsule and reverify detached v2 trust material"
    )
    inspect_command.add_argument("--capsule", required=True)
    trust_args(inspect_command)
    inspect_command.add_argument("--output", default="-")
    inspect_command.set_defaults(handler=command_inspect)

    replay_command = commands.add_parser(
        "replay-structural",
        help="strict structural replay; reports authorization NOT_REVERIFIED",
    )
    replay_command.add_argument("--capsule", required=True)
    replay_command.add_argument("--now", required=True)
    replay_command.add_argument("--output", default="-")
    replay_command.set_defaults(handler=command_replay)
    return result


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        return args.handler(args)
    except (
        bridge.CapsuleV2Error,
        crypto.NativePlanError,
        OSError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
