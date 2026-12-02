#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Restore and independently verify a clean public 170HX-XRAY checkout."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

# The check command promises not to mutate a clean checkout.  Set this before
# importing the repository-local verifier so a normal Python invocation cannot
# create an ignored __pycache__ and then fail its own cleanliness gate.
sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from xray_public_release import (  # noqa: E402
    PublicReleaseError,
    restore_archbench,
    verify_public_release,
)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description=(
            "Fail-closed public-tree release verification. The check command "
            "does not use the network or write to the checkout."
        )
    )
    result.add_argument(
        "command",
        choices=("check", "restore-and-check"),
        help=(
            "check an already initialized checkout, or restore only the locked "
            "ArchBench submodule before checking"
        ),
    )
    result.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="public repository root (default: the package containing this tool)",
    )
    return result


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    try:
        if arguments.command == "restore-and-check":
            report = restore_archbench(arguments.root)
        else:
            report = verify_public_release(arguments.root)
    except PublicReleaseError as exc:
        print(
            json.dumps(
                {
                    "schema": "170hx-xray-public-release-check-v1",
                    "status": "FAIL",
                    "error": str(exc),
                    "authority": {
                        "hardware_access": False,
                        "glitch": False,
                        "volatile_write": False,
                        "otp_write": False,
                    },
                },
                indent=2,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
