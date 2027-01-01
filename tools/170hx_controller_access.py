#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Explicit, typed volatile fuse-controller access probe; no fuse commands.

Default inspection uses allowlisted READ32 only. Opening requires an unbound
card, helper module loaded with allow_ctrl_access=1, exact expected mask,
interactive confirmation, and a durable intent written before the ioctl.
"""

from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE_COMMIT = "f0b199bdb0c44999f9668da016d5604b67c6fa0f"
OFFSETS = {
    "fusectrl": 0x820000,
    "fuseaddr": 0x820004,
    "en_sw_override": 0x820040,
    "debugctrl": 0x820060,
    "crc_status": 0x820070,
    "iff_sw_fusing": 0x820088,
    "ctrl_plm": 0x8200F8,
}
BDF_RE = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[01][0-9a-f]\.[0-7]\Z")


def load_xray() -> Any:
    spec = importlib.util.spec_from_file_location("xray_ctrl_access_target", ROOT / "170HX-XRAY.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("XRAY Python frontend is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parse_u32(raw: str) -> int:
    try:
        value = int(raw, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("mask must be an unsigned 32-bit value") from exc
    if not 0 <= value <= 0xFFFFFFFF:
        raise argparse.ArgumentTypeError("mask must be an unsigned 32-bit value")
    return value


def write_new(path: Path, payload: str) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", closefd=False) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    directory = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def append_journal(path: Path, value: dict[str, Any]) -> None:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
    flags = os.O_WRONLY | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        pending = memoryview(encoded.encode("utf-8"))
        while pending:
            written = os.write(fd, pending)
            if written <= 0:
                raise OSError("journal append made no progress")
            pending = pending[written:]
        os.fsync(fd)
    finally:
        os.close(fd)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def inspect(helper: Any, bdf: str) -> dict[str, Any]:
    values = {name: helper.read32(bdf, offset) for name, offset in OFFSETS.items()}
    return {
        "schema": "170hx-xray-controller-access-inspection-v1",
        "source_commit": SOURCE_COMMIT,
        "bdf": bdf,
        "registers": {name: "0x%08x" % value for name, value in values.items()},
        "fully_open": values["ctrl_plm"] == 0xFFFFFFFF,
        "write_permission_bit4": bool(values["ctrl_plm"] & 0x10),
        "controller_exact_idle": values["fusectrl"] == 0xE0040000,
        "no_write_performed": True,
        "read_commands_issued": 0,
        "fuse_write_eligible": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helper", default="/dev/170hx_xray")
    parser.add_argument("--bdf", required=True)
    parser.add_argument("--open", action="store_true", help="make the typed volatile mask/address probe")
    parser.add_argument("--expected-mask", type=parse_u32)
    parser.add_argument("--output", type=Path, help="new receipt path; required with --open")
    args = parser.parse_args(argv)
    bdf = args.bdf.lower()
    if BDF_RE.fullmatch(bdf) is None:
        parser.error("--bdf requires a canonical full-domain address")
    if args.open and (args.expected_mask is None or args.output is None):
        parser.error("--open requires --expected-mask and --output")
    if not args.open and (args.expected_mask is not None or args.output is not None):
        parser.error("--expected-mask and --output require --open")
    if args.open and not sys.stdin.isatty():
        parser.error("--open requires an interactive terminal")
    xray = load_xray()
    helper = xray.XrayHelperDevice(args.helper)
    try:
        if not args.open:
            print(json.dumps(inspect(helper, bdf), sort_keys=True, indent=2))
            return 0
        if not helper.capabilities & xray.XRAY_CAP_CTRL_ACCESS:
            parser.error("helper was not loaded with allow_ctrl_access=1")
        # Resolve the parent only: resolving a preexisting symlink leaf would
        # silently change the requested receipt name before O_EXCL checks it.
        output = args.output.parent.resolve() / args.output.name
        journal = Path(str(output) + ".journal.jsonl")
        if output.exists() or journal.exists():
            parser.error("receipt or journal already exists")
        before = inspect(helper, bdf)
        if int(before["registers"]["ctrl_plm"], 16) != args.expected_mask:
            parser.error("current CTRL_PLM differs from --expected-mask")
        phrase = "OPEN %s 0x%08x" % (bdf, args.expected_mask)
        if input("Type %s to authorize the volatile probe: " % phrase).strip() != phrase:
            parser.error("confirmation did not match")
        intent = {
            "event": "INTENT", "utc": utc_now(), "bdf": bdf,
            "expected_mask": "0x%08x" % args.expected_mask,
            "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip(),
            "helper_abi": helper.abi_version,
            "helper_module_generation": "0x%016x" % helper.module_generation,
            "inspection": before,
        }
        write_new(journal, json.dumps(intent, sort_keys=True) + "\n")
        try:
            receipt = helper.open_ctrl_access(bdf, args.expected_mask)
        except Exception as exc:
            append_journal(journal, {"event": "TRANSPORT_UNCERTAIN", "utc": utc_now(),
                                     "error": "%s: %s" % (type(exc).__name__, exc)})
            raise
        receipt["journal_path"] = str(journal)
        receipt["source_commit"] = SOURCE_COMMIT
        receipt["mask_change_is_volatile"] = True
        receipt["mask_left_at_after_mask_until_power_cycle_or_other_owner_write"] = True
        append_journal(journal, {"event": "RESPONSE", "utc": utc_now(),
                                 "status": receipt["status"],
                                 "protocol_valid": receipt["protocol_valid"],
                                 "writes_issued": receipt["writes_issued"]})
        write_new(output, json.dumps(receipt, sort_keys=True, indent=2) + "\n")
        print(str(output))
        return 0 if receipt["access_probe_succeeded"] else 2
    finally:
        helper.close()


if __name__ == "__main__":
    raise SystemExit(main())
