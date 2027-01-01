# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert tests for the explicit controller-access wrapper."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


PATH = Path(__file__).resolve().parents[1] / "tools" / "170hx_controller_access.py"
SPEC = importlib.util.spec_from_file_location("xray_ctrl_access_tool_test", PATH)
assert SPEC is not None and SPEC.loader is not None
TOOL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TOOL)


class FakeHelper:
    def __init__(self) -> None:
        self.reads: list[int] = []

    def read32(self, bdf: str, offset: int) -> int:
        assert bdf == "0000:01:00.0"
        self.reads.append(offset)
        return {0x820000: 0xE0040000, 0x820004: 7,
                0x820070: 0x55, 0x8200F8: 0xFFFFFFFE}.get(offset, 0)


class ControllerAccessToolTest(unittest.TestCase):
    def test_default_inspection_uses_only_read32(self) -> None:
        helper = FakeHelper()
        result = TOOL.inspect(helper, "0000:01:00.0")
        self.assertEqual(len(helper.reads), len(TOOL.OFFSETS))
        self.assertEqual(result["registers"]["ctrl_plm"], "0xfffffffe")
        self.assertTrue(result["controller_exact_idle"])
        self.assertTrue(result["no_write_performed"])
        self.assertFalse(result["fuse_write_eligible"])

    def test_exclusive_intent_and_append_journal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "access.jsonl"
            TOOL.write_new(path, json.dumps({"event": "INTENT"}) + "\n")
            TOOL.append_journal(path, {"event": "RESPONSE", "status": 0})
            lines = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([line["event"] for line in lines], ["INTENT", "RESPONSE"])
            with self.assertRaises(FileExistsError):
                TOOL.write_new(path, "duplicate\n")

    def test_bad_mask_is_argparse_error(self) -> None:
        with self.assertRaises(TOOL.argparse.ArgumentTypeError):
            TOOL.parse_u32("not-a-mask")

    def test_journal_retries_partial_os_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "access.jsonl"
            TOOL.write_new(path, '{"event":"INTENT"}\n')
            original_write = TOOL.os.write

            def partial(fd: int, data: memoryview) -> int:
                return original_write(fd, data[:3])

            with mock.patch.object(TOOL.os, "write", side_effect=partial):
                TOOL.append_journal(path, {"event": "RESPONSE", "status": 0})
            lines = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual(lines[-1], {"event": "RESPONSE", "status": 0})

    def test_exclusive_receipt_refuses_symlink_leaf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target.json"
            target.write_text("untouched", encoding="utf-8")
            link = root / "access.json"
            link.symlink_to(target)
            with self.assertRaises(FileExistsError):
                TOOL.write_new(link, "changed")
            self.assertEqual(target.read_text(encoding="utf-8"), "untouched")


if __name__ == "__main__":
    unittest.main()
