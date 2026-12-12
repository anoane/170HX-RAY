# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Direct host-only timestamp differential for the unlinked CIB1 parser."""

import datetime
import itertools
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import xray_crypto


KERNEL = Path(__file__).resolve().parents[1] / "kernel"
HARNESS = r"""
#include <stdio.h>
#include <string.h>
#include "170hx_xray_cib1.c"

int main(int argc, char **argv)
{
	unsigned char encoded[4101];
	struct cib1_span field;
	unsigned long long epoch;
	unsigned int micros;
	size_t length;

	if (argc != 2)
		return 2;
	length = strlen(argv[1]);
	if (length > 4096)
		return 2;
	encoded[0] = 4;
	encoded[1] = length & 255;
	encoded[2] = (length >> 8) & 255;
	encoded[3] = (length >> 16) & 255;
	encoded[4] = (length >> 24) & 255;
	memcpy(encoded + 5, argv[1], length);
	field.data = encoded;
	field.length = length + 5;
	if (cib1_utc_instant_parse(field, &epoch, &micros))
		return 1;
	printf("%llu %u\n", epoch, micros);
	return 0;
}
"""


class Cib1TimestampParserTests(unittest.TestCase):
    temporary: "tempfile.TemporaryDirectory[str]"
    checker: Path

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if shutil.which("cc") is None:
            raise unittest.SkipTest("C compiler unavailable")
        cls.temporary = tempfile.TemporaryDirectory()
        source = Path(cls.temporary.name) / "timestamp.c"
        source.write_text(HARNESS, encoding="ascii")
        cls.checker = Path(cls.temporary.name) / "timestamp-check"
        built = subprocess.run(
            [
                "cc", "-DXRAY_CIB1_HOST_TEST", "-std=c11", "-Wall", "-Wextra",
                "-Werror", "-pedantic", f"-I{KERNEL}", str(source), "-o",
                str(cls.checker),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if built.returncode:
            raise AssertionError("C timestamp harness build failed:\n" + built.stderr)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "temporary"):
            cls.temporary.cleanup()
        super().tearDownClass()

    def _parse_c(self, value):
        result = subprocess.run(
            [str(self.checker), value], capture_output=True, text=True, check=False
        )
        self.assertIn(result.returncode, (0, 1), result.stderr)
        if result.returncode:
            return None
        epoch, micros = map(int, result.stdout.split())
        return epoch, micros

    @staticmethod
    def _parse_python(value):
        try:
            result = xray_crypto._cib1_timestamp(value, "timestamp")
        except xray_crypto.NativePlanError:
            return None
        if result < datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc):
            return None  # The C image core stores unsigned epoch seconds.
        delta = result - datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
        return delta.days * 86400 + delta.seconds, delta.microseconds

    def test_1134_forms_have_equal_instant_and_acceptance(self):
        cores = ["09", "09:00", "09:00:00"]
        cores.extend(
            base + mark + digits
            for base, mark, digits in itertools.product(
                ("09", "09:00", "09:00:00"),
                (".", ","),
                ("5", "123456", "123456789"),
            )
        )
        zones = (
            "Z", "+00", "+0000", "+00:00", "+00:00:00", "+00:00:00.5"
        )
        counts: Counter[bool] = Counter()
        for date, separator, core, zone in itertools.product(
            ("2026-12-02", "20261202", "2026-W49-3"),
            ("T", " ", "_"), cores, zones,
        ):
            stamp = date + separator + core + zone
            c_value = self._parse_c(stamp)
            python_value = self._parse_python(stamp)
            self.assertEqual(c_value, python_value, stamp)
            counts[c_value is not None] += 1
        self.assertEqual(counts, Counter({False: 648, True: 486}))

    def test_week_bounds_and_offset_fraction(self):
        cases = (
            "2026-W53-1T00:00:00Z",
            "2026-W54-1T00:00:00Z",
            "2025-W53-1T00:00:00Z",
            "2026-W49-0T09:00:00Z",
            "2026-W49-8T09:00:00Z",
            "2026W493T09:00:00Z",
            "9999-W52-5T00:00:00Z",
            "9999-W52-6T00:00:00Z",
            "9999-W52-7T00:00:00Z",
            "9999-W52-5T23:59:59.999999Z",
            "9999-12-31T23:59:59-00:00:00.5",
            "9999-12-31T23:59:59.999999-00:00:00.000001",
            "9999-12-31T23:59:59.999999+00:00:00.000001",
            "0001-W01-1T00:00:00Z",
            "1969-12-31T23:59:59Z",
            "1970-01-01T00:00:00+00:00:00.000001",
            "2026-12-02T09:00:00.5+00:00:00.5",
            "2026-12-02T09:00:00.5-00:00:00.5",
            "2026-12-02T09:00:00+23:59:59.999999",
            "2026-12-02T09:00:00+24:00",
            "2026-12-02T09:00:00+23:60",
            "2026-12-02T09:00:00+23:59:60",
            "2026-12-02T09:00:00+00:00:00.",
            "2026-12-02T09:00:00+00:00.5",
            "2026-12-02T09.5Z",
            "2026-12-02T09:00.5Z",
        )
        for stamp in cases:
            with self.subTest(stamp=stamp):
                self.assertEqual(self._parse_c(stamp), self._parse_python(stamp))

    def test_basic_time_forms_match_python_without_mixed_separators(self):
        cases = []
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
        ):
            cases.append(date + "T" + time + zone)
        accepted = 0
        for stamp in cases:
            with self.subTest(stamp=stamp):
                c_value = self._parse_c(stamp)
                python_value = self._parse_python(stamp)
                self.assertEqual(c_value, python_value)
                accepted += c_value is not None
        self.assertEqual(len(cases), 90)
        self.assertEqual(accepted, 63)

    def test_python_fallback_timezone_seconds_are_not_cib1_wire_values(self):
        for stamp in (
            "2026-12-02T09:00+010000",
            "2026-12-02T24:00+010000",
        ):
            with self.subTest(stamp=stamp):
                self.assertIsNone(self._parse_c(stamp))
                self.assertIsNone(self._parse_python(stamp))

    def test_week_and_leap_calendar_arithmetic(self):
        cases = []
        for year in range(1970, 2101):
            for week, weekday in itertools.product((1, 52, 53), (1, 4, 7)):
                cases.append(f"{year:04d}-W{week:02d}-{weekday}T12:34:56Z")
            for month, day in itertools.product((1, 2, 12), (28, 29, 30, 31)):
                cases.append(f"{year:04d}{month:02d}{day:02d}T12:34:56Z")
        for stamp in cases:
            with self.subTest(stamp=stamp):
                self.assertEqual(self._parse_c(stamp), self._parse_python(stamp))


if __name__ == "__main__":
    unittest.main()
