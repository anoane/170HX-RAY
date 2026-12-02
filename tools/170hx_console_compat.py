#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inspect current pico-console artifacts without device access or execution."""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_console_compat as compat  # noqa: E402


def _read(path):
    return Path(path).read_bytes()


def _json_payload(path, label):
    document = compat.strict_json_loads(_read(path))
    if isinstance(document, list):
        return document
    if isinstance(document, dict):
        if "rows" in document:
            return document["rows"]
        if "rir_rows" in document:
            return document["rir_rows"]
    raise compat.ConsoleCompatError(
        "%s must be a JSON word array or an object containing rows/rir_rows" % label
    )


def _write_new(path, data):
    target = Path(path)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(target, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        raise


def _emit_report(report, output):
    payload = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    if output:
        _write_new(output, payload)
    else:
        sys.stdout.buffer.write(payload)


def _common(report, kind, levels):
    report.update(
        {
            "artifact_kind": kind,
            "roundtrip_levels": list(levels),
            "authority": {
                "correct": False,
                "reviewed": False,
                "authorized": False,
                "execution_eligible": False,
                "device_access_performed": False,
            },
        }
    )
    return report


def _snapshot_report(snapshot):
    return _common(
        {
            "bdf": snapshot.bdf,
            "pci_device": "0x%04x" % snapshot.pci_device,
            "boot_id": snapshot.boot_id,
            "main_sha256": snapshot.source_sha256,
            "physical_iff_start": snapshot.physical_iff_start,
            "live_iff_start": snapshot.live_iff_start,
            "live_iff_last": snapshot.live_iff_last,
            "ff_locations": len(snapshot.ff_state),
            "iff_commands": [asdict(command) for command in snapshot.iff_commands],
            "rir_serialized": snapshot.rir_rows is not None,
        },
        "snapshot",
        snapshot.roundtrip_levels,
    )


def _plan_report(plan):
    return _common(
        {
            "bdf": plan.snapshot.bdf,
            "source_main_sha256": plan.snapshot.source_sha256,
            "post_main_sha256": compat.digest_rows(plan.post_rows),
            "operations": [asdict(operation) for operation in plan.operations],
            "required_rchk_columns": list(plan.required_rchk_columns),
            "validation": dict(plan.validation),
            "projection_losses": list(plan.projection_losses),
        },
        "plan",
        plan.roundtrip_levels,
    )


def _queue_report(queue):
    return _common(
        {
            "variant": queue.variant,
            "records": list(queue.records),
            "fingerprint": queue.fingerprint,
            "post_main_sha256": (
                compat.digest_rows(queue.post_rows)
                if queue.post_rows is not None
                else None
            ),
            "required_rchk_columns": list(queue.required_rchk_columns),
            "validation": dict(queue.validation),
            "projection_losses": list(queue.projection_losses),
        },
        "queue",
        queue.roundtrip_levels,
    )


def _journal_report(journal):
    return _common(
        {
            "status": journal.status,
            "event_count": len(journal.events),
            "has_typed_plan": journal.plan is not None,
            "completed_main_sha256": (
                compat.digest_rows(journal.completed_rows)
                if journal.completed_rows is not None
                else None
            ),
        },
        "journal",
        journal.roundtrip_levels,
    )


def _finish(artifact, report, args):
    if args.reemit:
        _write_new(args.reemit, artifact.to_source_bytes())
        report["b0_reemitted_to"] = str(Path(args.reemit))
    _emit_report(report, args.output)


def _schema(args):
    _emit_report(compat.compatibility_schema(), args.output)


def _snapshot(args):
    artifact = compat.parse_console_snapshot(_read(args.artifact))
    _finish(artifact, _snapshot_report(artifact), args)


def _plan(args):
    snapshot = compat.parse_console_snapshot(_read(args.snapshot))
    expected = (
        _json_payload(args.expected_post, "expected post")
        if args.expected_post
        else None
    )
    rir = _json_payload(args.rir, "RIR") if args.rir else None
    artifact = compat.parse_console_plan(
        _read(args.artifact), snapshot, expected_post=expected, rir_rows=rir
    )
    _finish(artifact, _plan_report(artifact), args)


def _queue(args):
    snapshot = (
        compat.parse_console_snapshot(_read(args.snapshot)) if args.snapshot else None
    )
    expected = (
        _json_payload(args.expected_post, "expected post")
        if args.expected_post
        else None
    )
    artifact = compat.parse_console_queue(
        _read(args.artifact),
        args.variant,
        snapshot=snapshot,
        expected_post=expected,
        bdf=args.bdf,
    )
    _finish(artifact, _queue_report(artifact), args)


def _journal(args):
    artifact = compat.parse_console_journal(_read(args.artifact))
    _finish(artifact, _journal_report(artifact), args)


def _artifact_arguments(parser):
    parser.add_argument("artifact", help="artifact to validate (read only)")
    parser.add_argument(
        "--reemit", help="create a new byte-identical B0 copy; refuses overwrite"
    )
    parser.add_argument(
        "--output", help="create a new JSON inspection report; default stdout"
    )


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    root.epilog = (
        "This tool never opens a GPU and has no programming/execution command. "
        "Validation and B0 preservation do not authorize an irreversible action."
    )
    commands = root.add_subparsers(dest="command", required=True)

    schema = commands.add_parser("schema", help="print the compatibility schema")
    schema.add_argument("--output", help="create a new JSON report; default stdout")
    schema.set_defaults(handler=_schema)

    snapshot = commands.add_parser("snapshot", help="inspect a typed Snapshot JSON")
    _artifact_arguments(snapshot)
    snapshot.set_defaults(handler=_snapshot)

    plan = commands.add_parser("plan", help="inspect a typed Plan against a Snapshot")
    _artifact_arguments(plan)
    plan.add_argument("--snapshot", required=True, help="complete typed Snapshot JSON")
    plan.add_argument(
        "--expected-post", help="complete 512-word JSON post image for B4"
    )
    plan.add_argument("--rir", help="eight-word JSON RIR image when not in Snapshot")
    plan.set_defaults(handler=_plan)

    queue = commands.add_parser("queue", help="inspect localStorage or API queue JSON")
    _artifact_arguments(queue)
    queue.add_argument("--variant", choices=("localstorage", "api"), required=True)
    queue.add_argument("--snapshot", help="complete typed Snapshot for physical replay")
    queue.add_argument(
        "--expected-post", help="complete 512-word JSON post image for B4"
    )
    queue.add_argument("--bdf", help="canonical BDF for a root-array API queue")
    queue.set_defaults(handler=_queue)

    journal = commands.add_parser(
        "journal", help="inspect a typed planner JSONL journal"
    )
    _artifact_arguments(journal)
    journal.set_defaults(handler=_journal)
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        args.handler(args)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print("REFUSED: %s" % error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
