# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The all-in-one frontend passes live subcommands without changing authority."""

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load_frontend() -> Any:
    spec = importlib.util.spec_from_file_location("xray_live_bridge_test", ROOT / "170HX-XRAY.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("XRAY frontend is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LiveBridgeTests(unittest.TestCase):
    frontend: Any

    @classmethod
    def setUpClass(cls):
        cls.frontend = load_frontend()

    def test_exact_subcommand_tail_reaches_each_live_module(self):
        cases = (
            ("live-glitch", "xray_live_glitch", "inspect"),
            ("live-otp-import", "xray_live_otp_import", "review"),
            ("typed-otp-cold", "xray_typed_otp_cold", "verify-cold"),
            ("live-maintenance", "xray_live_maintenance", "inforom-prepare"),
        )
        for command, module_name, verb in cases:
            with self.subTest(command=command):
                seen: list[list[str]] = []
                fake = types.ModuleType(module_name)
                def fake_main(argv, target=seen):
                    target.append(argv)
                    return 7

                fake.main = fake_main  # type: ignore[attr-defined]
                with mock.patch.dict(sys.modules, {module_name: fake}):
                    args = self.frontend.build_parser().parse_args(
                        [command, "--", verb, "--manifest", "example.json"]
                    )
                    self.assertEqual(args.handler(args), 7)
                self.assertEqual(seen, [[verb, "--manifest", "example.json"]])


if __name__ == "__main__":
    unittest.main()
