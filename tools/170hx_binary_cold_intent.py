# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline XRAYCIB1 codec and detached approval verifier; no signing or GPU IO."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_cold_intent_binary_v1 as binary  # noqa: E402 -- repository path setup


def _read(path: str) -> bytes:
    with Path(path).open("rb") as stream:
        data = stream.read(binary.MAX_BYTES + 1)
    if len(data) > binary.MAX_BYTES:
        raise binary.BinaryColdIntentError("input exceeds bounded offline profile size")
    return data


def main(argv: Optional[list[str]] = None) -> int:  # noqa: UP045 -- Python 3.9
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    encode = sub.add_parser("encode", help="encode a canonical v3 JSON cold intent")
    encode.add_argument("intent")
    encode.add_argument("output")
    inspect = sub.add_parser("inspect", help="strictly parse an XRAYCIB1 binary")
    inspect.add_argument("binary")
    verify = sub.add_parser("verify", help="verify two detached offline approvals")
    verify.add_argument("binary")
    verify.add_argument("--approval", action="append", required=True)
    verify.add_argument("--root", required=True)
    verify.add_argument("--keyset", required=True)
    verify.add_argument("--trusted-root-sha256", required=True)
    verify.add_argument("--minimum-seen-epoch", type=int, required=True)
    verify.add_argument("--now-utc", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "encode":
            artifact = binary.encode_binary_intent(_read(args.intent))
            with Path(args.output).open("xb") as stream:
                stream.write(artifact)
            result = binary.decode_binary_intent(artifact)
        elif args.command == "inspect":
            result = binary.decode_binary_intent(_read(args.binary))
        else:
            now = datetime.datetime.fromisoformat(args.now_utc)
            result = binary.verify_approved_binary(
                _read(args.binary),
                [_read(path) for path in args.approval],
                _read(args.root),
                _read(args.keyset),
                args.trusted_root_sha256,
                now=now,
                minimum_seen_epoch=args.minimum_seen_epoch,
            )
        summary = {key: value for key, value in result.items() if key != "intent"}
        print(json.dumps(summary, sort_keys=True, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print(f"offline binary cold-intent error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
