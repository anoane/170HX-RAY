#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline multi-epoch route state machine; never accesses hardware."""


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

import xray_epoch_routes as routes

VERSION = "0.2.0"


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


def emit(path, value):
    write_bytes(path, routes.canonical_bytes(value))


def load_json(path, schema=None):
    return routes.load_canonical(read_bytes(path), schema)


def parse_time(value):
    if value is None:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise routes.EpochRouteError("--now must carry an explicit timezone")
    return parsed.astimezone(datetime.timezone.utc)  # noqa: UP017 -- Python 3.9


def command_prepare(args):
    payload = load_json(args.payload)
    statement = routes.make_statement(
        payload, args.artifact_type, args.trust_domain, args.key_id,
        args.signed_at_utc,
    )
    emit(args.output, statement)
    return 0


def command_preimage(args):
    statement = load_json(args.statement, routes.STATEMENT_SCHEMA)
    write_bytes(args.output, routes.signing_preimage(statement))
    return 0


def command_assemble(args):
    statement = load_json(args.statement, routes.STATEMENT_SCHEMA)
    signed = routes.assemble_signed(statement, read_bytes(args.signature))
    emit(args.output, signed)
    return 0


def command_verify_artifact(args):
    payload, provenance = routes.verify_signed(
        read_bytes(args.artifact), read_bytes(args.trust_keyset),
        args.trusted_keyset_sha256, args.artifact_type, parse_time(args.now),
    )
    emit(args.output, {
        "schema": "170hx-xray-epoch-artifact-verification-v1",
        "artifact_type": args.artifact_type,
        "payload_schema": payload["schema"],
        "provenance": provenance,
        "signature_valid": True,
        "semantic_authority_inferred": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    })
    return 0


def command_init(args):
    target = load_json(args.target, routes.TARGET_SCHEMA)
    recovery = load_json(args.recovery, routes.RECOVERY_SCHEMA)
    state = routes.initialize_route(
        args.route, args.campaign_id, target, recovery,
        read_bytes(args.baseline_capture), read_bytes(args.trust_keyset),
        args.trusted_keyset_sha256, parse_time(args.now),
    )
    emit(args.output, state)
    return 0


def command_inspect(args):
    emit(args.output, routes.inspect_state(read_bytes(args.state)))
    return 0


def command_next(args):
    state = load_json(args.state, routes.ROUTE_STATE_SCHEMA)
    emit(args.output, routes.next_plan_request(state, parse_time(args.now)))
    return 0


def command_refresh(args):
    state = routes.refresh_baseline(
        read_bytes(args.state), read_bytes(args.capture),
        read_bytes(args.trust_keyset), args.trusted_keyset_sha256,
        parse_time(args.now),
    )
    emit(args.output, state)
    return 0


def command_advance(args):
    state = routes.advance_route(
        read_bytes(args.state), read_bytes(args.receipt), read_bytes(args.capture),
        read_bytes(args.trust_keyset), args.trusted_keyset_sha256,
        parse_time(args.now),
    )
    emit(args.output, state)
    return 0


def command_accept_validation(args):
    state, report = routes.accept_epoch_validation(
        read_bytes(args.state), read_bytes(args.manifest), args.evidence_root
    )
    emit(args.output, state)
    if args.report is not None:
        emit(args.report, report)
    return 0


def parser():
    ap = argparse.ArgumentParser(
        description=(
            "Offline, signed, exact-baseline multi-epoch route tracker; "
            "contains no hardware transport or execute command"
        )
    )
    ap.add_argument("--version", action="version", version=VERSION)
    commands = ap.add_subparsers(dest="command", required=True)

    prepare = commands.add_parser(
        "prepare-signing-statement",
        help="create a canonical receipt/capture statement for an offline signer",
    )
    prepare.add_argument("--payload", required=True)
    prepare.add_argument("--artifact-type", choices=tuple(routes.ARTIFACT_ROLES), required=True)
    prepare.add_argument("--trust-domain", required=True)
    prepare.add_argument("--key-id", required=True)
    prepare.add_argument("--signed-at-utc", required=True)
    prepare.add_argument("--output", required=True)
    prepare.set_defaults(handler=command_prepare)

    preimage = commands.add_parser(
        "emit-signing-preimage", help="emit domain-separated bytes for an offline/HSM signer"
    )
    preimage.add_argument("--statement", required=True)
    preimage.add_argument("--output", required=True)
    preimage.set_defaults(handler=command_preimage)

    assemble = commands.add_parser(
        "assemble-signed-artifact", help="combine a statement with a raw 64-byte signature"
    )
    assemble.add_argument("--statement", required=True)
    assemble.add_argument("--signature", required=True)
    assemble.add_argument("--output", required=True)
    assemble.set_defaults(handler=command_assemble)

    verify = commands.add_parser(
        "verify-artifact", help="verify one pinned receipt or capture signature"
    )
    verify.add_argument("--artifact", required=True)
    verify.add_argument("--artifact-type", choices=tuple(routes.ARTIFACT_ROLES), required=True)
    verify.add_argument("--trust-keyset", required=True)
    verify.add_argument("--trusted-keyset-sha256", required=True)
    verify.add_argument("--now")
    verify.add_argument("--output", default="-")
    verify.set_defaults(handler=command_verify_artifact)

    init = commands.add_parser(
        "init", help="initialize one route from a signed fresh complete baseline"
    )
    init.add_argument("--route", choices=routes.ROUTES, required=True)
    init.add_argument("--campaign-id", required=True)
    init.add_argument("--target", required=True)
    init.add_argument("--recovery", required=True)
    init.add_argument("--baseline-capture", required=True)
    init.add_argument("--trust-keyset", required=True)
    init.add_argument("--trusted-keyset-sha256", required=True)
    init.add_argument("--now")
    init.add_argument("--output", required=True)
    init.set_defaults(handler=command_init)

    inspect = commands.add_parser("inspect", help="validate and summarize a route state")
    inspect.add_argument("--state", required=True)
    inspect.add_argument("--output", default="-")
    inspect.set_defaults(handler=command_inspect)

    next_plan = commands.add_parser(
        "next-plan-request", help="emit the next exact-baseline planning request"
    )
    next_plan.add_argument("--state", required=True)
    next_plan.add_argument("--now", help="verification time (UTC or offset); defaults to current UTC")
    next_plan.add_argument("--output", required=True)
    next_plan.set_defaults(handler=command_next)

    refresh = commands.add_parser(
        "refresh-baseline",
        help="rebase an unchanged open route on a fresh signed live capture",
    )
    refresh.add_argument("--state", required=True)
    refresh.add_argument("--capture", required=True)
    refresh.add_argument("--trust-keyset", required=True)
    refresh.add_argument("--trusted-keyset-sha256", required=True)
    refresh.add_argument("--now")
    refresh.add_argument("--output", required=True)
    refresh.set_defaults(handler=command_refresh)

    advance = commands.add_parser(
        "advance", help="advance one stage from a signed receipt and fresh signed capture"
    )
    advance.add_argument("--state", required=True)
    advance.add_argument("--receipt", required=True)
    advance.add_argument("--capture", required=True)
    advance.add_argument("--trust-keyset", required=True)
    advance.add_argument("--trusted-keyset-sha256", required=True)
    advance.add_argument("--now")
    advance.add_argument("--output", required=True)
    advance.set_defaults(handler=command_advance)

    validation = commands.add_parser(
        "accept-validation",
        help="close the latest epoch gate from a canonical all-pass evidence bundle",
    )
    validation.add_argument("--state", required=True)
    validation.add_argument("--manifest", required=True)
    validation.add_argument("--evidence-root", required=True)
    validation.add_argument("--output", required=True)
    validation.add_argument("--report")
    validation.set_defaults(handler=command_accept_validation)
    return ap


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        return args.handler(args)
    except (routes.EpochRouteError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
