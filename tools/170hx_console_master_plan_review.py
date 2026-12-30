#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline review of a console 2.0 master plan and explicit MAIN row trust."""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from xray_console_compat import strict_json_loads  # noqa: E402
from xray_console_master_plan import (  # noqa: E402
    MasterPlanError,
    review_master_plan,
)


def _read_json(path: Path) -> Any:
    return strict_json_loads(path.read_bytes())


def _word(value: Any) -> int:
    if type(value) is int:
        return value
    if isinstance(value, str):
        try:
            return int(value, 0)
        except ValueError as exc:
            raise MasterPlanError("MAIN row value is not an integer") from exc
    raise MasterPlanError("MAIN row value is not an integer")


def _load_main(path: Path) -> list[int]:
    if path.suffix.lower() == ".bin":
        data = path.read_bytes()
        if len(data) != 2048:
            raise MasterPlanError("MAIN .bin must contain exactly 512 little-endian u32 words")
        return list(struct.unpack("<512I", data))
    document = _read_json(path)
    if isinstance(document, dict):
        document = document.get("rows")
    if isinstance(document, list):
        if len(document) != 512:
            raise MasterPlanError("MAIN JSON array must contain exactly 512 rows")
        return [_word(value) for value in document]
    if isinstance(document, dict):
        rows: dict[int, int] = {}
        for key, value in document.items():
            if not isinstance(key, str) or not key.isdecimal():
                raise MasterPlanError("MAIN JSON row keys must be decimal integers")
            index = int(key, 10)
            if index in rows or not 0 <= index < 512:
                raise MasterPlanError("MAIN JSON repeats or exceeds a row index")
            rows[index] = _word(value)
        if set(rows) != set(range(512)):
            raise MasterPlanError("MAIN JSON has missing row indices")
        return [rows[index] for index in range(512)]
    raise MasterPlanError("MAIN input must be a complete row array/map or 2048-byte .bin")


def _load_trust(path: Path) -> list[bool]:
    if path.suffix.lower() == ".bin":
        data = path.read_bytes()
        if len(data) != 512 or any(value not in (0, 1) for value in data):
            raise MasterPlanError("trust .bin must contain 512 bytes, each 0 or 1")
        return [bool(value) for value in data]
    document = _read_json(path)
    if isinstance(document, dict):
        document = document.get("trusted_rows")
    if not isinstance(document, list) or len(document) != 512:
        raise MasterPlanError("trust JSON must contain a 512-boolean array")
    if any(type(value) is not bool for value in document):
        raise MasterPlanError("trust JSON may contain only booleans")
    return document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path,
                        help="saved console /api/master_plan JSON")
    parser.add_argument("--main", required=True, type=Path,
                        help="complete 512-row JSON or 2048-byte little-endian .bin")
    parser.add_argument("--trusted-rows", required=True, type=Path,
                        help="explicit 512-boolean JSON or 512-byte 0/1 .bin")
    parser.add_argument("--output", default="-", help="new review JSON path, or -")
    args = parser.parse_args(argv)
    inputs = {path.resolve() for path in (args.plan, args.main, args.trusted_rows)}
    if args.output != "-" and Path(args.output).resolve() in inputs:
        parser.error("output must not replace an input")
    try:
        plan = _read_json(args.plan)
        rows = _load_main(args.main)
        trust = _load_trust(args.trusted_rows)
        review = review_master_plan(plan, rows, trusted_rows=trust)
        encoded = json.dumps(review, indent=2, sort_keys=True) + "\n"
        if args.output == "-":
            sys.stdout.write(encoded)
        else:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            flags |= getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(args.output, flags, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(encoded)
    except (OSError, UnicodeError, ValueError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
