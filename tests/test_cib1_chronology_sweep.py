#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Deterministic, hardware-inert C/Python cold-intent chronology differential.

This compares acceptance on one synthetic FF kind. Matching results do not
establish complete v3 parity, trusted time, physical evidence or authority.
"""

import copy
import datetime
import hashlib
import os
import random
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from typing import Any

import xray_cold_intent_binary_v1 as binary
from tests.test_cib1_outer_adversarial import _canonical_bytes
from tests.test_cold_intent_v3 import intent_fixture


ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"
SOURCE = KERNEL / "170hx_xray_cib1.c"
EXPECTED = Counter({(False, False): 221, (True, True): 479})
OFFSETS_MINUTES = (0, 30, -30, 60, -60, 330, -210)


class Cib1ChronologySweepTests(unittest.TestCase):
    base: dict[str, Any]
    original: bytes
    source_sha256: str
    checker: Path
    temporary: "tempfile.TemporaryDirectory[str]"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.base = intent_fixture()
        cls.original = binary.encode_binary_intent(_canonical_bytes(cls.base))
        cls.source_sha256 = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        configured = os.environ.get("XRAY_CIB1_CHECKER")
        if configured:
            cls.checker = Path(configured)
            if not cls.checker.is_file():
                raise AssertionError("XRAY_CIB1_CHECKER is not a file")
            cls.temporary = tempfile.TemporaryDirectory()
            return
        if shutil.which("cc") is None or shutil.which("pkg-config") is None:
            raise unittest.SkipTest("C compiler or pkg-config is unavailable")
        flags = subprocess.run(
            ["pkg-config", "--cflags", "--libs", "openssl"],
            capture_output=True,
            text=True,
            check=False,
        )
        if flags.returncode:
            raise unittest.SkipTest("OpenSSL development package is unavailable")
        cls.temporary = tempfile.TemporaryDirectory()
        cls.checker = Path(cls.temporary.name) / "cib1-chronology-check"
        build = subprocess.run(
            [
                "cc",
                "-DXRAY_CIB1_HOST_TEST",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                f"-I{KERNEL}",
                str(SOURCE),
                str(KERNEL / "170hx_xray_cib1_host_test.c"),
                "-o",
                str(cls.checker),
                *flags.stdout.split(),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if build.returncode:
            raise AssertionError("CIB1 checker build failed:\n" + build.stderr)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "temporary"):
            cls.temporary.cleanup()
        super().tearDownClass()

    @classmethod
    def _forge(cls, value):
        record = binary._encode_value(value, 0, [0])
        header_bytes = binary.HEADER.size
        core_bytes = binary.core.TOTAL_BYTES
        core = bytearray(cls.original[header_bytes : header_bytes + core_bytes])
        core[48:80] = hashlib.sha256(_canonical_bytes(value)).digest()
        core[16:48] = hashlib.sha256(core[48:]).digest()
        payload = bytes(core) + record
        header = binary.HEADER.pack(
            binary.MAGIC,
            binary.VERSION,
            0,
            header_bytes + len(payload),
            len(core),
            len(record),
            hashlib.sha256(payload).digest(),
        )
        return header + payload

    def _c_accepts(self, artifact):
        path = Path(self.temporary.name) / "chronology.xraycib1"
        path.write_bytes(artifact)
        result = subprocess.run(
            [str(self.checker), str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertIn(result.returncode, (0, 1), result.stderr)
        if result.returncode == 0:
            self.assertIn("storage-result-digest=1", result.stdout)
        return result.returncode == 0

    @staticmethod
    def _stamp(instant, rng):
        offset_minutes = rng.choice(OFFSETS_MINUTES)
        zone = datetime.timezone(datetime.timedelta(minutes=offset_minutes))
        local = instant.astimezone(zone)
        mark = rng.choice((".", ","))
        fraction = f"{local.microsecond:06d}"
        if rng.randrange(3) == 0:
            fraction += "123"
        sign = "+" if offset_minutes >= 0 else "-"
        hours, minutes = divmod(abs(offset_minutes), 60)
        suffix = (
            "Z"
            if offset_minutes == 0 and rng.randrange(2)
            else f"{sign}{hours:02d}:{minutes:02d}"
        )
        return local.strftime("%Y-%m-%dT%H:%M:%S") + mark + fraction + suffix

    def test_700_exact_microsecond_chronology_cases(self):
        rng = random.Random(170100)
        utc = datetime.timezone.utc  # noqa: UP017 -- Python 3.9
        baseline = datetime.datetime(2026, 12, 2, 9, tzinfo=utc)
        counts: Counter[tuple[bool, bool]] = Counter()
        mismatches = []
        for case in range(700):
            created = baseline + datetime.timedelta(
                seconds=rng.randrange(-40, 50),
                microseconds=rng.randrange(0, 1_000_000),
            )
            captured = created - datetime.timedelta(
                seconds=rng.randrange(-20, 410),
                microseconds=rng.randrange(0, 1_000_000),
            )
            created_stamp = self._stamp(created, rng)
            captured_stamp = self._stamp(captured, rng)
            value = copy.deepcopy(self.base)
            value["created_utc"] = created_stamp
            value["target"]["state"]["captured_utc"] = captured_stamp
            artifact = self._forge(value)
            c_accepts = self._c_accepts(artifact)
            try:
                binary.decode_binary_intent(artifact)
                python_accepts = True
            except binary.BinaryColdIntentError:
                python_accepts = False
            counts[(c_accepts, python_accepts)] += 1
            if c_accepts != python_accepts:
                mismatches.append((case, created_stamp, captured_stamp))
        self.assertFalse(mismatches, mismatches[:10])
        self.assertEqual(counts, EXPECTED)
        self.assertEqual(
            hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
            self.source_sha256,
            "C source changed during this differential run",
        )
        print(
            "CIB1 chronology sweep: 700 cases, "
            f"{dict(counts)}, C SHA-256 {self.source_sha256}"
        )


if __name__ == "__main__":
    unittest.main()
