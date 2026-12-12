# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned CIB1-subset timestamp outcomes across real Python runtimes.

This compares Python plan validation, not a live kernel trust verdict.
"""

import itertools
import json
import os
from pathlib import Path
import subprocess
import unittest

import xray_crypto as crypto


ROOT = Path(__file__).resolve().parents[1]
_CHILD_SCRIPT = """\
import json
import sys
import xray_crypto as crypto

result = []
for stamp in json.load(sys.stdin):
    try:
        result.append(crypto._timestamp(stamp, "stamp").isoformat())
    except crypto.NativePlanError:
        result.append(None)
print(json.dumps(result))
"""


def _corpus():
    cores = ["09", "09:00", "09:00:00"]
    cores.extend(
        base + marker + digits
        for base, marker, digits in itertools.product(
            ("09", "09:00", "09:00:00"),
            (".", ","),
            ("5", "123456", "123456789"),
        )
    )
    return [
        date + separator + core + zone
        for date, separator, core, zone in itertools.product(
            ("2026-12-02", "20261202", "2026-W49-3"),
            ("T", " ", "_"),
            cores,
            ("Z", "+00", "+0000", "+00:00", "+00:00:00", "+00:00:00.5"),
        )
    ]


def _results(cases):
    result = []
    for case in cases:
        try:
            result.append(crypto._timestamp(case, "stamp").isoformat())
        except crypto.NativePlanError:
            result.append(None)
    return result


def _basic_time_corpus():
    return [
        date + "T" + time + zone
        for date, time, zone in itertools.product(
            ("2026-12-02", "20261202", "2026-W49-3"),
            (
                "09",
                "0900",
                "090000",
                "090000.5",
                "090000,123456",
                "09:00",
                "09:00:00",
                "09:0000",
                "0900:00",
                "0900.5",
            ),
            ("Z", "+00:00", "+0100"),
        )
    ]


class TimestampCrossVersionTests(unittest.TestCase):
    def test_explicit_cib1_subset_and_unsupported_partial_fractions(self):
        examples = {
            "20261202T09:00:00+00:00": "2026-12-02T09:00:00+00:00",
            "2026-W49-3_09:00:00+00:00:00.5": (
                "2026-12-02T08:59:59.500000+00:00"
            ),
            "2026-12-02T09:00:00.123456789Z": (
                "2026-12-02T09:00:00.123456+00:00"
            ),
            "2026-12-02T09:00:00+00:00": "2026-12-02T09:00:00+00:00",
        }
        for source, expected in examples.items():
            with self.subTest(source=source):
                self.assertEqual(crypto._timestamp(source, "stamp").isoformat(), expected)
        for source in (
            "2026-12-02T09.123456+00:00",
            "2026-12-02T09:00.123456+00:00",
            "2026-12-02T09.5+00:00",
            "2026-12-02T09:00.5+00:00",
            "2025-W53-7T09:00:00Z",
            "2026-12-02T09:00:00+24:00",
            "0001-01-01T00:00:00+00:00:01",
            "9999-12-31T23:59:59-23:59:59",
        ):
            with self.subTest(source=source):
                with self.assertRaises(crypto.NativePlanError):
                    crypto._timestamp(source, "stamp")

    def test_standing_1134_case_corpus_has_pinned_local_outcomes(self):
        cases = _corpus()
        self.assertEqual(len(cases), 1134)
        current = _results(cases)
        self.assertEqual(sum(value is not None for value in current), 486)
        self.assertEqual(sum(value is None for value in current), 648)
        # A real 3.9 interpreter is optional in CI. When present, compare
        # every normalized UTC value, not just the count of accepted forms.
        candidate = os.environ.get("XRAY_PYTHON39", "/usr/bin/python3")
        version = subprocess.run(
            [candidate, "-c", "import sys; print(sys.version_info[:2])"],
            capture_output=True,
            text=True,
            check=False,
        ) if Path(candidate).is_file() else None
        if version is None or version.returncode or version.stdout.strip() != "(3, 9)":
            self.skipTest("real Python 3.9 runtime is unavailable")
        child = subprocess.run(
            [candidate, "-B", "-c", _CHILD_SCRIPT],
            input=json.dumps(cases),
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=False,
        )
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertEqual(json.loads(child.stdout), current)

    def test_basic_time_corpus_matches_real_python39_when_available(self):
        cases = _basic_time_corpus()
        self.assertEqual(len(cases), 90)
        current = _results(cases)
        self.assertEqual(sum(value is not None for value in current), 63)
        candidate = os.environ.get("XRAY_PYTHON39", "/usr/bin/python3")
        version = (
            subprocess.run(
                [candidate, "-c", "import sys; print(sys.version_info[:2])"],
                capture_output=True,
                text=True,
                check=False,
            )
            if Path(candidate).is_file()
            else None
        )
        if version is None or version.returncode or version.stdout.strip() != "(3, 9)":
            self.skipTest("real Python 3.9 runtime is unavailable")
        child = subprocess.run(
            [candidate, "-B", "-c", _CHILD_SCRIPT],
            input=json.dumps(cases),
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=False,
        )
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertEqual(json.loads(child.stdout), current)


if __name__ == "__main__":
    unittest.main()
