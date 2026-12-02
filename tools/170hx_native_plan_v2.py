#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepare and verify typed native-plan v2 artifacts without private keys."""

from __future__ import annotations

import argparse
import datetime
import json
import os
from pathlib import Path
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto  # noqa: E402
import xray_native_plan_v2 as native  # noqa: E402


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


def emit(path, value):
    write_bytes(path, crypto.canonical_json_bytes(value))


def parse_time(value):
    if value is None:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise native.NativePlanV2Error("--now must carry an explicit timezone")
    return parsed.astimezone(datetime.timezone.utc)


def review_evidence(paths):
    result = []
    for path in paths:
        data = Path(path).read_bytes()
        result.append(
            {
                "media_type": "application/octet-stream",
                "sha256": crypto.sha256_hex(data),
                "size_bytes": len(data),
            }
        )
    return result


def command_build(args):
    value = crypto.strict_json_loads(read_bytes(args.input))
    if not isinstance(value, dict):
        raise native.NativePlanV2Error("plan root must be an object")
    native.validate_plan(value)
    write_bytes(args.output, crypto.canonical_json_bytes(value))
    return 0


def command_inspect(args):
    plan_bytes = read_bytes(args.plan)
    plan = native.load_plan(plan_bytes)
    summary = native.validate_plan(plan)
    emit(
        args.output,
        {
            "schema": "170hx-xray-native-plan-inspection-v2",
            "tool_version": TOOL_VERSION,
            "plan_sha256": crypto.sha256_hex(plan_bytes),
            "plan_size_bytes": len(plan_bytes),
            "summary": summary,
            "verdicts": {
                "semantic_correctness": {"status": "PASS", "reasons": []},
                "cryptographic_validity": {
                    "status": "NOT_EVALUATED",
                    "reasons": ["no approvals supplied"],
                },
                "independent_approval": {
                    "status": "NOT_EVALUATED",
                    "reasons": ["no approvals supplied"],
                },
                "policy_authorization": {
                    "status": "FAIL",
                    "reasons": ["trust evaluation was not requested"],
                },
                "execution_eligibility": {
                    "status": "FAIL",
                    "reasons": ["offline inspection is not live eligibility"],
                },
                "physical_validation": {
                    "status": "FAIL",
                    "reasons": ["physical evidence was not evaluated"],
                },
            },
            "execution_authorized": False,
            "hardware_access_performed": False,
        },
    )
    return 0


def command_request(args):
    statement = native.make_approval_statement(
        read_bytes(args.plan),
        args.role,
        args.principal_id,
        args.key_id,
        args.signed_at_utc,
        args.approval_expires_utc,
        review_evidence(args.review_evidence),
    )
    emit(args.output, statement)
    return 0


def command_preimage(args):
    statement = crypto.load_canonical_json(
        read_bytes(args.statement), native.APPROVAL_STATEMENT_V2_SCHEMA
    )
    write_bytes(args.output, native.approval_signing_preimage(statement))
    return 0


def command_assemble(args):
    statement = crypto.load_canonical_json(
        read_bytes(args.statement), native.APPROVAL_STATEMENT_V2_SCHEMA
    )
    emit(
        args.output,
        native.assemble_detached_approval(statement, read_bytes(args.signature)),
    )
    return 0


def command_verify(args):
    result = native.verify_authorization(
        read_bytes(args.plan),
        [read_bytes(path) for path in args.approval],
        read_bytes(args.trust_root),
        read_bytes(args.trust_keyset),
        args.trusted_root_sha256,
        now=parse_time(args.now),
        minimum_seen_epoch=args.minimum_seen_epoch,
    )
    emit(args.output, result)
    return 0 if result["verdicts"]["policy_authorization"]["status"] == "PASS" else 2


def parser():
    result = argparse.ArgumentParser(
        description=(
            "Typed native-plan v2 preparation and verification; no private keys, "
            "hardware access, or execution command"
        )
    )
    result.add_argument("--version", action="version", version=TOOL_VERSION)
    commands = result.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="validate and canonicalize a v2 plan")
    build.add_argument("--input", required=True)
    build.add_argument("--output", required=True)
    build.set_defaults(handler=command_build)
    inspect = commands.add_parser("inspect", help="replay one canonical v2 plan")
    inspect.add_argument("--plan", required=True)
    inspect.add_argument("--output", default="-")
    inspect.set_defaults(handler=command_inspect)
    request = commands.add_parser(
        "request-approval", help="emit a domain-separated offline-signing statement"
    )
    request.add_argument("--plan", required=True)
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
        "emit-signing-preimage", help="emit bytes for an offline/HSM signer"
    )
    preimage.add_argument("--statement", required=True)
    preimage.add_argument("--output", required=True)
    preimage.set_defaults(handler=command_preimage)
    assemble = commands.add_parser(
        "assemble-approval", help="attach a raw 64-byte Ed25519 signature"
    )
    assemble.add_argument("--statement", required=True)
    assemble.add_argument("--signature", required=True)
    assemble.add_argument("--output", required=True)
    assemble.set_defaults(handler=command_assemble)
    verify = commands.add_parser(
        "verify", help="evaluate six orthogonal intent/trust/evidence verdicts"
    )
    verify.add_argument("--plan", required=True)
    verify.add_argument("--approval", action="append", required=True)
    verify.add_argument("--trust-root", required=True)
    verify.add_argument("--trusted-root-sha256", required=True)
    verify.add_argument("--trust-keyset", required=True)
    verify.add_argument("--minimum-seen-epoch", type=int, default=None)
    verify.add_argument("--now", default=None)
    verify.add_argument("--output", default="-")
    verify.set_defaults(handler=command_verify)
    return result


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        return args.handler(args)
    except (crypto.NativePlanError, OSError, ValueError, json.JSONDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
