# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fully rehashed C/Python outer-scalar parity for all five typed CIB1 kinds.

This compiles only the hardware-inert host parser. Equal acceptance verdicts
over a finite corpus do not establish production trust or execution authority.
"""

from __future__ import annotations

import copy
import hashlib
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import xray_cold_intent_binary_core as core
import xray_cold_intent_binary_v1 as binary
from tests.test_cib1_outer_adversarial import _at, _canonical_bytes, _leaves
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_v2 import (
    ff_plan,
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
)

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"
BOUNDARIES = (
    0,
    1,
    2,
    255,
    256,
    299,
    300,
    301,
    512,
    1024,
    (1 << 31) - 1,
    1 << 31,
    (1 << 32) - 1,
    1 << 32,
    (1 << 63) - 1,
)
TEXT_PATHS = (
    ("target", "physical_path"),
    ("target", "helper", "build_id"),
    ("target", "card", "serial"),
    ("cold_context", "boot_id"),
    ("cold_capture_binding", "media_type"),
    ("authorization_policy", "policy_id"),
)
TEXT_EDGES = (
    "A\x01B",
    "A\x1fB",
    "A\x7fB",
    "A\x80B",
    "AéB",
    "A☃B",
    "A😀B",
    "A\u2028B",
    "A\u0301B",
    'A"B',
    "A\\B",
    "A\tB",
    "A\nB",
)
FACTORIES = (ff_plan, fpf_plan, iff_prefix_plan, iff_retarget_plan, iff_empty_plan)


def _forge(value: dict, original: bytes) -> bytes:
    """Rehash document source, fixed core and outer header after every edit."""
    record = binary._encode_value(value, 0, [0])
    core_start = binary.HEADER.size
    fixed = bytearray(original[core_start : core_start + core.TOTAL_BYTES])
    fixed[48:80] = hashlib.sha256(_canonical_bytes(value)).digest()
    fixed[16:48] = hashlib.sha256(fixed[48:]).digest()
    payload = bytes(fixed) + record
    header = binary.HEADER.pack(
        binary.MAGIC,
        binary.VERSION,
        0,
        binary.HEADER.size + len(payload),
        len(fixed),
        len(record),
        hashlib.sha256(payload).digest(),
    )
    return header + payload


class Cib1OuterScalarEdgeTests(unittest.TestCase):
    temporary: tempfile.TemporaryDirectory[str]
    checker: Path
    artifact: Path
    source_sha256: str

    @classmethod
    def setUpClass(cls):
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
        cls.checker = Path(cls.temporary.name) / "cib1-scalar-check"
        cls.artifact = Path(cls.temporary.name) / "candidate.xraycib1"
        cls.source_sha256 = hashlib.sha256(
            (KERNEL / "170hx_xray_cib1.c").read_bytes()
        ).hexdigest()
        subprocess.run(
            [
                "cc",
                "-DXRAY_CIB1_HOST_TEST",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                f"-I{KERNEL}",
                str(KERNEL / "170hx_xray_cib1.c"),
                str(KERNEL / "170hx_xray_cib1_host_test.c"),
                "-o",
                str(cls.checker),
                *flags.stdout.split(),
            ],
            capture_output=True,
            text=True,
            check=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def _verdicts(self, artifact: bytes) -> tuple[bool, bool]:
        self.artifact.write_bytes(artifact)
        checked = subprocess.run(
            [str(self.checker), str(self.artifact)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertIn(checked.returncode, (0, 1), checked.stderr)
        c_accepts = checked.returncode == 0
        if c_accepts:
            self.assertIn("storage-result-digest=1", checked.stdout)
        try:
            parsed = binary.decode_binary_intent(artifact)
            self.assertFalse(parsed["execution_authorized"])
            python_accepts = True
        except binary.BinaryColdIntentError:
            python_accepts = False
        return c_accepts, python_accepts

    def test_numeric_boundaries_and_utf8_strings_match_all_five_kinds(self):
        counts: Counter[tuple[str, bool, bool]] = Counter()
        mismatches: list[tuple[str, tuple[object, ...], object]] = []
        for factory in FACTORIES:
            base = intent_fixture(factory())
            original = binary.encode_binary_intent(_canonical_bytes(base))
            for path, old in _leaves(base):
                if path[0] in ("planes", "transaction") or type(old) is not int:
                    continue
                for replacement in BOUNDARIES:
                    if replacement == old:
                        continue
                    value = copy.deepcopy(base)
                    parent, key = _at(value, path)
                    parent[key] = replacement
                    verdict = self._verdicts(_forge(value, original))
                    counts[("numeric", *verdict)] += 1
                    if verdict[0] != verdict[1]:
                        mismatches.append((factory.__name__, path, replacement))
            for path in TEXT_PATHS:
                for text_replacement in TEXT_EDGES:
                    value = copy.deepcopy(base)
                    parent, key = _at(value, path)
                    parent[key] = text_replacement
                    verdict = self._verdicts(_forge(value, original))
                    counts[("utf8", *verdict)] += 1
                    if verdict[0] != verdict[1]:
                        mismatches.append((factory.__name__, path, repr(text_replacement)))
        self.assertFalse(mismatches, mismatches[:10])
        self.assertEqual(
            counts,
            Counter(
                {
                    ("numeric", False, False): 805,
                    ("numeric", True, True): 800,
                    ("utf8", True, True): 390,
                }
            ),
        )
        self.assertEqual(
            hashlib.sha256((KERNEL / "170hx_xray_cib1.c").read_bytes()).hexdigest(),
            self.source_sha256,
            "C source changed during this differential run",
        )


if __name__ == "__main__":
    unittest.main()
