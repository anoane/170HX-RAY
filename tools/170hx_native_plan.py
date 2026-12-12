#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build and verify authenticated XRAY native plans without private keys.

The GPU/glitch host emits signing preimages and verifies detached approvals.
It never accepts a private key, seed, PIN, signing-provider URI, or hardware
execution request.
"""

from __future__ import print_function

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


def emit_json(path, value):
    write_bytes(path, crypto.canonical_json_bytes(value))


def parse_time(value):
    if value is None:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise crypto.NativePlanError("--now must carry an explicit timezone")
    return parsed.astimezone(datetime.timezone.utc)


def command_build(args):
    draft_bytes = read_bytes(args.input)
    draft = crypto.strict_json_loads(draft_bytes)
    crypto.validate_native_plan(draft)
    canonical = crypto.canonical_json_bytes(draft)
    # The build command is a canonicalizer. It never imports an embedded
    # signature or changes execution_authorized from false.
    write_bytes(args.output, canonical)
    return 0


def command_inspect(args):
    data = read_bytes(args.plan)
    plan = crypto.load_canonical_json(data, crypto.NATIVE_PLAN_SCHEMA)
    summary = crypto.validate_native_plan(plan)
    emit_json(args.output, {
        "schema": "170hx-xray-native-plan-inspection-v1",
        "tool_version": TOOL_VERSION,
        "plan_sha256": crypto.sha256_hex(data),
        "plan_size_bytes": len(data),
        "summary": summary,
        "verdicts": {
            "semantic_correctness": {"status": "PASS", "reasons": []},
            "cryptographic_validity": {
                "status": "NOT_EVALUATED",
                "reasons": ["inspect does not accept approvals"],
            },
            "independent_approval": {
                "status": "NOT_EVALUATED",
                "reasons": ["inspect does not accept approvals"],
            },
            "authorization": {
                "status": "FAIL",
                "reasons": ["no trust/approval evaluation was requested"],
            },
            "execution_eligibility": {
                "status": "FAIL",
                "reasons": ["offline inspection cannot establish live eligibility"],
            },
        },
        "execution_authorized": False,
        "hardware_access_performed": False,
    })
    return 0


def review_evidence(paths):
    result = []
    for path in paths:
        data = Path(path).read_bytes()
        result.append({
            "media_type": "application/octet-stream",
            "sha256": crypto.sha256_hex(data),
            "size_bytes": len(data),
        })
    return result


def command_request_approval(args):
    plan_bytes = read_bytes(args.plan)
    evidence = review_evidence(args.review_evidence)
    statement = crypto.make_approval_statement(
        plan_bytes,
        role=args.role,
        principal_id=args.principal_id,
        key_id=args.key_id,
        signed_at_utc=args.signed_at_utc,
        approval_expires_utc=args.approval_expires_utc,
        review_evidence=evidence,
    )
    emit_json(args.output, statement)
    return 0


def command_emit_preimage(args):
    statement_bytes = read_bytes(args.statement)
    statement = crypto.load_canonical_json(
        statement_bytes, crypto.APPROVAL_STATEMENT_SCHEMA
    )
    write_bytes(args.output, crypto.approval_signing_preimage(statement))
    return 0


def command_assemble_approval(args):
    statement = crypto.load_canonical_json(
        read_bytes(args.statement), crypto.APPROVAL_STATEMENT_SCHEMA
    )
    signature = read_bytes(args.signature)
    approval = crypto.assemble_detached_approval(statement, signature)
    emit_json(args.output, approval)
    return 0


def command_verify(args):
    plan = read_bytes(args.plan)
    approvals = [Path(path).read_bytes() for path in args.approval]
    root = read_bytes(args.trust_root)
    keyset = read_bytes(args.trust_keyset)
    result = crypto.verify_native_authorization(
        plan, approvals, root, keyset,
        trusted_root_sha256=args.trusted_root_sha256,
        now=parse_time(args.now),
        minimum_seen_epoch=args.minimum_seen_epoch,
        retained_epoch=args.retained_keyset_epoch,
        retained_keyset_sha256=args.retained_keyset_sha256,
        retained_trust_domain=args.retained_trust_domain,
    )
    emit_json(args.output, result)
    return 0 if result["verdicts"]["authorization"]["status"] == "PASS" else 2


def command_trust_status(args):
    result = crypto.trust_status(
        read_bytes(args.trust_root),
        read_bytes(args.trust_keyset),
        trusted_root_sha256=args.trusted_root_sha256,
        now=parse_time(args.now),
        minimum_seen_epoch=args.minimum_seen_epoch,
        retained_epoch=args.retained_keyset_epoch,
        retained_keyset_sha256=args.retained_keyset_sha256,
        retained_trust_domain=args.retained_trust_domain,
    )
    emit_json(args.output, result)
    return 0 if result["status"] == "PASS" else 2


def parser():
    ap = argparse.ArgumentParser(
        description=(
            "Authenticated native-plan preparation and verification; no private "
            "keys, hardware access, or irreversible execution"
        )
    )
    ap.add_argument("--version", action="version", version=TOOL_VERSION)
    commands = ap.add_subparsers(dest="command", required=True)

    build = commands.add_parser(
        "build", help="validate a draft and emit canonical native-plan bytes"
    )
    build.add_argument("--input", required=True)
    build.add_argument("--output", required=True)
    build.set_defaults(handler=command_build)

    inspect = commands.add_parser(
        "inspect", help="validate plan semantics without evaluating approvals"
    )
    inspect.add_argument("--plan", required=True)
    inspect.add_argument("--output", default="-")
    inspect.set_defaults(handler=command_inspect)

    request = commands.add_parser(
        "request-approval", help="emit a canonical author/reviewer statement"
    )
    request.add_argument("--plan", required=True)
    request.add_argument("--role", choices=crypto.REQUIRED_APPROVAL_ROLES, required=True)
    request.add_argument("--principal-id", required=True)
    request.add_argument("--key-id", required=True)
    request.add_argument("--signed-at-utc", required=True)
    request.add_argument("--approval-expires-utc", required=True)
    request.add_argument("--review-evidence", action="append", required=True)
    request.add_argument("--output", required=True)
    request.set_defaults(handler=command_request_approval)

    preimage = commands.add_parser(
        "emit-signing-preimage",
        help="emit domain-separated bytes for an offline/HSM signer",
    )
    preimage.add_argument("--statement", required=True)
    preimage.add_argument("--output", required=True)
    preimage.set_defaults(handler=command_emit_preimage)

    assemble = commands.add_parser(
        "assemble-approval", help="combine a statement with a detached 64-byte signature"
    )
    assemble.add_argument("--statement", required=True)
    assemble.add_argument("--signature", required=True)
    assemble.add_argument("--output", required=True)
    assemble.set_defaults(handler=command_assemble_approval)

    verify = commands.add_parser(
        "verify", help="evaluate five orthogonal plan/approval/trust verdicts"
    )
    verify.add_argument("--plan", required=True)
    verify.add_argument("--approval", action="append", required=True)
    verify.add_argument("--trust-root", required=True)
    verify.add_argument(
        "--trusted-root-sha256", required=True,
        help="independently distributed SHA-256 of the exact trust-root bytes",
    )
    verify.add_argument("--trust-keyset", required=True)
    verify.add_argument("--minimum-seen-epoch", type=int, default=None)
    verify.add_argument("--retained-keyset-epoch", type=int, default=None)
    verify.add_argument("--retained-keyset-sha256", default=None)
    verify.add_argument("--retained-trust-domain", default=None)
    verify.add_argument("--now", default=None)
    verify.add_argument("--output", default="-")
    verify.set_defaults(handler=command_verify)

    trust = commands.add_parser(
        "trust-status", help="validate the pinned public trust/keyset state"
    )
    trust.add_argument("--trust-root", required=True)
    trust.add_argument(
        "--trusted-root-sha256", required=True,
        help="independently distributed SHA-256 of the exact trust-root bytes",
    )
    trust.add_argument("--trust-keyset", required=True)
    trust.add_argument("--minimum-seen-epoch", type=int, default=None)
    trust.add_argument("--retained-keyset-epoch", type=int, default=None)
    trust.add_argument("--retained-keyset-sha256", default=None)
    trust.add_argument("--retained-trust-domain", default=None)
    trust.add_argument("--now", default=None)
    trust.add_argument("--output", default="-")
    trust.set_defaults(handler=command_trust_status)
    return ap


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        return args.handler(args)
    except (crypto.NativePlanError, OSError, ValueError, json.JSONDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
