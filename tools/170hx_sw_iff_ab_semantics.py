#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check retained SW-IFF A/B bytes offline; never access hardware."""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto  # noqa: E402
import xray_sw_iff_ab_semantics as semantics  # noqa: E402

SPEC = importlib.util.spec_from_file_location(
    "xray_physical_evidence_cli_for_ab", ROOT / "tools/170hx_physical_evidence.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("physical evidence IO helper unavailable")
EVIDENCE_IO = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = EVIDENCE_IO
SPEC.loader.exec_module(EVIDENCE_IO)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Offline normalized volatile SW-IFF A/B byte-semantic check"
    )
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--evidence-root", required=True)
    parser.add_argument("--output", default="-")
    args = parser.parse_args(argv)
    try:
        if args.manifest == "-":
            raise ValueError("manifest must name a bounded regular file")
        raw = EVIDENCE_IO.read_bytes(args.manifest)
        report = semantics.verify_package(raw, Path(args.evidence_root))
        EVIDENCE_IO.write_bytes(args.output, crypto.canonical_json_bytes(report))
        return 0 if report["status"] == "OFFLINE_SEMANTIC_MATCH" else 1
    except (OSError, ValueError) as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
