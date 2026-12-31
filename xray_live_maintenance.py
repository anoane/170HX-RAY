#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Opt-in native maintenance CLI, separate from read and plan levels."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from xray_bar_maintenance import main as bar_main
from xray_clock_pcie_review import main as clock_pcie_review_main
from xray_core_power import main as core_power_main
from xray_inforom_apply import main as inforom_main
from xray_oc_override_install import main as oc_override_install_main
from xray_oc_override_review import main as oc_override_review_main
from xray_vbios_apply import main as vbios_main


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    inforom_routes = {
        "inforom-prepare": "prepare",
        "inforom-flash": "flash",
    }
    bar_routes = {"bar-review": "review", "bar-resize": "resize"}
    volatile_review_routes = {
        "memory-pll-review": "memory-pll",
        "pcie-e1-review": "cimp-e1",
        "pcie-retrain-review": "cimp-retrain",
    }
    if args and args[0] in inforom_routes:
        return inforom_main([inforom_routes[args[0]], *args[1:]])
    if args and args[0] in bar_routes:
        return bar_main([bar_routes[args[0]], *args[1:]])
    if args and args[0] in volatile_review_routes:
        return clock_pcie_review_main([volatile_review_routes[args[0]], *args[1:]])
    if args and args[0] == "core-power-apply":
        return core_power_main(args[1:])
    if args and args[0] == "oc-override-review":
        return oc_override_review_main(args[1:])
    if args and args[0] in ("oc-override-stage-review", "oc-override-stage",
                           "oc-override-verify"):
        action = {"oc-override-stage-review": "review",
                  "oc-override-stage": "stage",
                  "oc-override-verify": "verify"}[args[0]]
        return oc_override_install_main([action, *args[1:]])
    if args and args[0] == "vbios-flash":
        return vbios_main(args[1:])
    parser = argparse.ArgumentParser(description="XRAY live maintenance controls")
    parser.add_argument("action", choices=tuple(inforom_routes) + tuple(bar_routes) +
                        tuple(volatile_review_routes) +
                        ("core-power-apply", "oc-override-review",
                         "oc-override-stage-review", "oc-override-stage",
                         "oc-override-verify", "vbios-flash"))
    parser.parse_args(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
