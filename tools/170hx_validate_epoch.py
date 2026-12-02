#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inspect or verify a hardware-inert XRAY post-epoch evidence manifest."""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_epoch_validation_cli", ROOT / "xray_epoch_validation.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load the XRAY epoch-validation module")
VALIDATION = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = VALIDATION
SPEC.loader.exec_module(VALIDATION)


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
    write_bytes(path, VALIDATION.canonical_json(value))


def command_schema(args):
    emit(args.output, VALIDATION.schema_document())
    return 0


def command_canonicalize(args):
    raw = read_bytes(args.manifest)
    value = VALIDATION.load_manifest(raw)
    write_bytes(args.output, VALIDATION.canonical_json(value))
    return 0


def command_inspect(args):
    raw = read_bytes(args.manifest)
    value = VALIDATION.load_manifest(raw)
    report = VALIDATION.aggregate_manifest(value, raw_bytes=raw)
    emit(args.output, report)
    return 0


def command_verify(args):
    raw = read_bytes(args.manifest)
    value = VALIDATION.load_manifest(raw)
    report = VALIDATION.aggregate_manifest(
        value, raw_bytes=raw, evidence_root=args.evidence_root
    )
    emit(args.output, report)
    return 0 if report["overall_status"] == "PASS" else 2


def parser():
    result = argparse.ArgumentParser(
        description=(
            "Validate content-addressed post-epoch evidence; never runs a GPU "
            "workload or performs hardware access"
        )
    )
    commands = result.add_subparsers(dest="command", required=True)

    schema = commands.add_parser("schema", help="emit the supported test/assertion catalog")
    schema.add_argument("--output", default="-")
    schema.set_defaults(handler=command_schema)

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
        "verify", help="verify canonical manifest closure and every evidence byte"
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
    except (VALIDATION.EpochValidationError, OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
