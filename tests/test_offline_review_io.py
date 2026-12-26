# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Special files, oversized evidence and duplicate-key CLI refusal."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class OfflineReviewIOTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "170HX-XRAY.py"), *args],
                              capture_output=True, timeout=10, check=False)

    def test_fifo_and_symlink_refused_without_waiting(self):
        with tempfile.TemporaryDirectory() as directory:
            fifo = Path(directory) / "fifo"
            os.mkfifo(fifo)
            link = Path(directory) / "link"
            link.symlink_to(fifo)
            for path in (fifo, link):
                for command in (("cimp-10g-review", "--input", str(path)),
                                ("pcie-p2p-review", "--input", str(path)),
                                ("inspect-public-format", str(path), "--kind", "dump",
                                 "--variant", "cimp-10g-intake-json-5ae5a44")):
                    with self.subTest(path=path.name, command=command[0]):
                        self.assertEqual(self.invoke(*command).returncode, 2)

    def test_oversized_input_and_duplicate_keys_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            with path.open("wb") as handle:
                handle.truncate(128 * 1024 * 1024 + 1)
            self.assertEqual(self.invoke("cimp-10g-review", "--input", str(path)).returncode, 2)
            path.write_text('{"schema":"first","schema":"second"}')
            result = self.invoke("pcie-p2p-review", "--input", str(path))
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"duplicate", result.stderr)

    def test_pcie_cli_output_is_exclusive_and_private(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text(json.dumps({"schema": "170hx-xray-pcie-p2p-observation-v1"}))
            output = Path(directory) / "result.json"
            args = ("pcie-p2p-review", "--input", str(path), "--output", str(output))
            self.assertEqual(self.invoke(*args).returncode, 0)
            before = output.read_bytes()
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            self.assertEqual(self.invoke(*args).returncode, 2)
            self.assertEqual(before, output.read_bytes())
            self.assertFalse(json.loads(before)["write_authorized"])


if __name__ == "__main__":
    unittest.main()
