#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline cold-intent v3 preparation and held-evidence consistency CLI.

No command accepts a private key, opens hardware, or authorizes execution.
"""

from __future__ import annotations

import argparse
import datetime
import os
import stat
import sys
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_cold_intent_v3 as cold  # noqa: E402
import xray_crypto as crypto  # noqa: E402

VERSION = "0.1.0-offline"
MAX_DOCUMENT = 16 * 1024 * 1024
MAX_EVIDENCE = 128 * 1024 * 1024


def read_regular(path: str, *, limit: int = MAX_DOCUMENT) -> bytes:
    """Read a bounded regular file without following its final symlink."""
    if path == "-":
        raise cold.ColdIntentError("input must name an explicit regular file")
    flags = (
        os.O_RDONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > limit:
            raise cold.ColdIntentError("input must be a bounded regular file: " + path)
        result = stream.read(limit + 1)
        if len(result) > limit:
            raise cold.ColdIntentError("input exceeds byte limit: " + path)
        after = os.fstat(stream.fileno())
        if (
            metadata.st_dev,
            metadata.st_ino,
            metadata.st_size,
            metadata.st_mtime_ns,
            metadata.st_ctime_ns,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise cold.ColdIntentError("input changed while it was read: " + path)
        return result


def write_new(path: str, data: bytes) -> None:
    """Write new output only; existing files and final symlinks are refused."""
    if path == "-":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        return
    flags = (
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
    )
    descriptor = os.open(path, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise


def emit(path: str, value: object) -> None:
    write_new(path, crypto.canonical_json_bytes(value))


def parse_time(value: str | None) -> datetime.datetime | None:
    if value is None:
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise cold.ColdIntentError("--now is not ISO 8601") from exc
    if parsed.tzinfo is None:
        raise cold.ColdIntentError("--now needs an explicit timezone")
    return parsed.astimezone(datetime.timezone.utc)


def evidence_bindings(paths: list[str]) -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for path in paths:
        data = read_regular(path, limit=MAX_EVIDENCE)
        if not data:
            raise cold.ColdIntentError("review evidence cannot be empty: " + path)
        result.append(
            {
                "media_type": "application/octet-stream",
                "sha256": crypto.sha256_hex(data),
                "size_bytes": len(data),
            }
        )
    return result


def command_build(args: argparse.Namespace) -> None:
    value = crypto.strict_json_loads(read_regular(args.input))
    if not isinstance(value, dict):
        raise cold.ColdIntentError("cold intent root must be an object")
    cold.validate_cold_intent(value)
    emit(args.output, value)


def command_inspect(args: argparse.Namespace) -> None:
    raw = read_regular(args.intent)
    intent = cold.load_cold_intent(raw)
    emit(
        args.output,
        {
            "schema": "170hx-xray-cold-intent-inspection-v3",
            "tool_version": VERSION,
            "intent_sha256": crypto.sha256_hex(raw),
            "intent_size_bytes": len(raw),
            "summary": cold.validate_cold_intent(intent),
            "cold_capture_bytes_verified": False,
            "execution_eligible": False,
            "physically_validated": False,
            "execution_authorized": False,
            "hardware_access_performed": False,
        },
    )


def command_request(args: argparse.Namespace) -> None:
    statement = cold.make_approval_statement(
        read_regular(args.intent),
        args.role,
        args.principal_id,
        args.key_id,
        args.signed_at_utc,
        args.approval_expires_utc,
        evidence_bindings(args.review_evidence),
    )
    emit(args.output, statement)


def command_preimage(args: argparse.Namespace) -> None:
    statement = crypto.load_canonical_json(
        read_regular(args.statement), cold.STATEMENT_SCHEMA
    )
    write_new(args.output, cold.approval_signing_preimage(statement))


def command_assemble(args: argparse.Namespace) -> None:
    statement = crypto.load_canonical_json(
        read_regular(args.statement), cold.STATEMENT_SCHEMA
    )
    signature = read_regular(args.signature, limit=64)
    emit(args.output, cold.assemble_detached_approval(statement, signature))


class TrustArguments(TypedDict):
    intent_bytes: bytes
    approval_documents: list[bytes]
    root_bytes: bytes
    keyset_bytes: bytes
    trusted_root_sha256: str
    now: datetime.datetime | None
    minimum_seen_epoch: int


def trust_arguments(args: argparse.Namespace) -> TrustArguments:
    return {
        "intent_bytes": read_regular(args.intent),
        "approval_documents": [read_regular(path) for path in args.approval],
        "root_bytes": read_regular(args.trust_root),
        "keyset_bytes": read_regular(args.trust_keyset),
        "trusted_root_sha256": args.trusted_root_sha256,
        "now": parse_time(args.now),
        "minimum_seen_epoch": args.minimum_seen_epoch,
    }


def command_verify(args: argparse.Namespace) -> None:
    emit(args.output, cold.verify_approved_intent(**trust_arguments(args)))


def command_bind(args: argparse.Namespace) -> None:
    emit(
        args.output,
        cold.bind_held_attestation(
            **trust_arguments(args),
            held_bytes=read_regular(args.held),
            waveform_bytes=read_regular(args.waveform, limit=MAX_EVIDENCE),
            previous_session_nonces=args.previous_session_nonce,
        ),
    )


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="Offline v3 cold-intent checks; no private keys or hardware"
    )
    result.add_argument("--version", action="version", version=VERSION)
    commands = result.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="validate and canonicalize cold intent")
    build.add_argument("--input", required=True)
    build.add_argument("--output", required=True)
    build.set_defaults(handler=command_build)
    inspect = commands.add_parser("inspect", help="inspect canonical cold intent")
    inspect.add_argument("--intent", required=True)
    inspect.add_argument("--output", default="-")
    inspect.set_defaults(handler=command_inspect)
    request = commands.add_parser(
        "request-approval", help="create detached statement for offline signing"
    )
    request.add_argument("--intent", required=True)
    request.add_argument(
        "--role", choices=crypto.REQUIRED_APPROVAL_ROLES, required=True
    )
    request.add_argument("--principal-id", required=True)
    request.add_argument("--key-id", required=True)
    request.add_argument("--signed-at-utc", required=True)
    request.add_argument("--approval-expires-utc", required=True)
    request.add_argument("--review-evidence", action="append", required=True)
    request.add_argument("--output", required=True)
    request.set_defaults(handler=command_request)
    preimage = commands.add_parser(
        "emit-signing-preimage",
        help="emit domain-separated bytes for an offline signer",
    )
    preimage.add_argument("--statement", required=True)
    preimage.add_argument("--output", required=True)
    preimage.set_defaults(handler=command_preimage)
    assemble = commands.add_parser(
        "assemble-approval", help="attach an externally generated raw Ed25519 signature"
    )
    assemble.add_argument("--statement", required=True)
    assemble.add_argument("--signature", required=True)
    assemble.add_argument("--output", required=True)
    assemble.set_defaults(handler=command_assemble)
    for name, help_text, handler in (
        ("verify", "verify both offline approvals", command_verify),
        ("bind-held", "bind later caller-supplied held evidence offline", command_bind),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--intent", required=True)
        command.add_argument("--approval", action="append", required=True)
        command.add_argument("--trust-root", required=True)
        command.add_argument("--trust-keyset", required=True)
        command.add_argument("--trusted-root-sha256", required=True)
        command.add_argument("--minimum-seen-epoch", type=int, required=True)
        command.add_argument("--now")
        command.add_argument("--output", default="-")
        if name == "bind-held":
            command.add_argument("--held", required=True)
            command.add_argument("--waveform", required=True)
            command.add_argument(
                "--previous-session-nonce", action="append", default=[]
            )
        command.set_defaults(handler=handler)
    return result


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
        args.handler(args)
        return 0
    except (crypto.NativePlanError, OSError, ValueError) as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
