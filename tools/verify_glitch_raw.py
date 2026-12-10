#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check retained glitch reply and normalized ADC bytes without hardware I/O."""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_glitch_adapters as adapters  # noqa: E402
import xray_glitch_bench as bench  # noqa: E402
import xray_glitch_raw_evidence as raw_evidence  # noqa: E402


def read_regular(path: Path, limit: int) -> bytes:
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise raw_evidence.RawEvidenceError("input is not a bounded regular file")
    flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_size > limit
            or (info.st_dev, info.st_ino) != (before.st_dev, before.st_ino)
        ):
            raise raw_evidence.RawEvidenceError("input is not a bounded regular file")
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            data = stream.read(limit + 1)
    finally:
        if fd >= 0:
            os.close(fd)
    if len(data) > limit:
        raise raw_evidence.RawEvidenceError("input exceeds its byte limit")
    return data


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--response", type=Path, required=True)
    parser.add_argument("--raw-reply", type=Path, required=True)
    parser.add_argument("--adc-csv", type=Path)
    args = parser.parse_args(argv)
    try:
        campaign = bench.strict_json_loads(
            read_regular(args.campaign, bench.MAX_JSON_BYTES)
        )
        profile = bench.strict_json_loads(
            read_regular(args.profile, bench.MAX_JSON_BYTES)
        )
        response = bench.strict_json_loads(
            read_regular(args.response, bench.MAX_JSON_BYTES)
        )
        raw_reply = read_regular(args.raw_reply, raw_evidence.MAX_REPLY_BYTES)
        trace = (
            read_regular(args.adc_csv, raw_evidence.MAX_TRACE_BYTES)
            if args.adc_csv is not None
            else None
        )
        result = raw_evidence.verify_retained_response(
            response, campaign, profile, raw_reply, trace
        )
    except (
        OSError,
        ValueError,
        bench.GlitchBenchError,
        adapters.GlitchAdapterError,
    ) as exc:
        print(
            json.dumps(
                {
                    "schema": raw_evidence.SCHEMA,
                    "decision": "REFUSED",
                    "error": f"{type(exc).__name__}: {str(exc)[:240]}",
                    "eligible_to_burn": False,
                    "execution_authorized": False,
                },
                sort_keys=True,
                indent=2,
            ),
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
