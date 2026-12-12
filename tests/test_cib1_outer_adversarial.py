# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Deterministic, hardware-inert outer-v3 Python/C acceptance differential.

This is a finite synthetic corpus over all five typed MAIN cold-intent kinds.
A matching verdict is not a full-v3 trust decision or hardware authorization.
"""

import copy
import hashlib
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from typing import Any

import xray_cold_intent_binary_v1 as binary
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_v2 import (
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
)

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"
EXCLUDED_PLANES = ("planes", "transaction")


def _canonical_bytes(value):
    # Keep the source-hash computation independent from the plan validator.
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")


def _leaves(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _leaves(child, path + (key,))
    elif isinstance(value, list):
        if len(value) <= 8:
            for index, child in enumerate(value):
                yield from _leaves(child, path + (index,))
    else:
        yield path, value


def _dict_key_paths(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = path + (key,)
            yield child_path
            yield from _dict_key_paths(child, child_path)
    elif isinstance(value, list):
        if len(value) <= 8:
            for index, child in enumerate(value):
                yield from _dict_key_paths(child, path + (index,))


def _at(value, path):
    node = value
    for key in path[:-1]:
        node = node[key]
    return node, path[-1]


def _leaf_and_immediate_drop_cases(base):
    for path, old in _leaves(base):
        if path[0] in EXCLUDED_PLANES:
            continue
        if isinstance(old, bool):
            alternatives: tuple[object, ...] = (not old,)
        elif old is None:
            alternatives = ("x", 0)
        elif isinstance(old, int):
            alternatives = (0, 1, 2**32)
        elif isinstance(old, str):
            alternatives = ("", "x", " ", "g" * 64, old + "x")
        else:
            continue
        for alternative in alternatives:
            if alternative != old:
                yield "set", path, alternative
    for section, value in base.items():
        if section not in EXCLUDED_PLANES and isinstance(value, dict):
            for key in value:
                yield "drop", (section, key), None


def _nested_drop_cases(base):
    for path in _dict_key_paths(base):
        if path[0] not in EXCLUDED_PLANES:
            yield "drop", path, None


def _list_cases(base):
    paths = (
        ("target", "allowed_identity_changes"),
        ("toolchain",),
        ("expected_post_state", "masked_runtime_conditions"),
        ("authorization_policy", "required_roles"),
        ("glitch_constraints", "parameter_bounds"),
    )
    for path in paths:
        item = base
        for key in path:
            item = item[key]
        alternatives = [
            ("empty", []),
            ("null-single", [None]),
            ("empty-string", [""]),
        ]
        if item:
            alternatives.extend(
                (
                    ("drop-first", item[1:]),
                    (
                        "dup-first",
                        [copy.deepcopy(item[0]), copy.deepcopy(item[0]), *item[1:]],
                    ),
                    ("reverse", list(reversed(item))),
                    ("append-first", [*item, copy.deepcopy(item[0])]),
                )
            )
        elif path[-1] == "allowed_identity_changes":
            alternatives.extend(
                (("valid-single", ["device"]), ("duplicate", ["device", "device"]))
            )
        else:
            valid = {
                "address": "0x00001000",
                "expected": "0x00000001",
                "mask": "0x00000001",
            }
            alternatives.extend(
                (
                    ("valid-single", [valid]),
                    (
                        "zero-mask",
                        [
                            {
                                "address": "0x00001000",
                                "expected": "0x00000000",
                                "mask": "0x00000000",
                            }
                        ],
                    ),
                    (
                        "unaligned-address",
                        [
                            {
                                "address": "0x00001001",
                                "expected": "0x00000001",
                                "mask": "0x00000001",
                            }
                        ],
                    ),
                    ("duplicate-address", [valid, copy.deepcopy(valid)]),
                )
            )
        for _label, alternative in alternatives:
            if alternative != item:
                yield "set", path, alternative


class Cib1OuterAdversarialTests(unittest.TestCase):
    """Compare binary-decoder and unlinked C acceptance for fixed mutations."""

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
        cls.source_sha256 = hashlib.sha256(
            (KERNEL / "170hx_xray_cib1.c").read_bytes()
        ).hexdigest()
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
        cls.checker = Path(cls.temporary.name) / "cib1-outer-check"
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
                str(KERNEL / "170hx_xray_cib1.c"),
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
            raise AssertionError("CIB1 host checker build failed:\n" + build.stderr)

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
        # Rebuild all three enclosing hashes. These offsets are XRAYCIF0 v0.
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

    def _check_c(self, data):
        artifact = Path(self.temporary.name) / "mutated.xraycib1"
        artifact.write_bytes(data)
        checked = subprocess.run(
            [str(self.checker), str(artifact)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertIn(checked.returncode, (0, 1), checked.stderr)
        if checked.returncode == 0:
            self.assertIn("storage-result-digest=1", checked.stdout)
        return checked.returncode == 0

    def _check_cases(self, label, cases, expected_total, expected_counts):
        cases = list(cases)
        self.assertEqual(len(cases), expected_total)
        counts: Counter[tuple[bool, bool]] = Counter()
        mismatches = []
        for operation, path, replacement in cases:
            value = copy.deepcopy(self.base)
            parent, key = _at(value, path)
            if operation == "drop":
                del parent[key]
            else:
                parent[key] = replacement
            forged = self._forge(value)
            c_accepts = self._check_c(forged)
            try:
                binary.decode_binary_intent(forged)
                python_accepts = True
            except binary.BinaryColdIntentError:
                python_accepts = False
            counts[(c_accepts, python_accepts)] += 1
            if c_accepts != python_accepts:
                mismatches.append((operation, path, repr(replacement)[:80]))
        self.assertFalse(
            mismatches, f"{label} C/Python disagreements: {mismatches[:10]}"
        )
        self.assertEqual(counts, expected_counts)
        self.assertEqual(
            hashlib.sha256((KERNEL / "170hx_xray_cib1.c").read_bytes()).hexdigest(),
            self.source_sha256,
            "C source changed during this differential run",
        )
        print(
            f"CIB1 outer differential {label}: {expected_total} cases, "
            f"{dict(counts)}, C SHA-256 {self.source_sha256}"
        )

    def test_baseline_accepts_without_hardware(self):
        self.assertTrue(self._check_c(self.original))
        self.assertFalse(binary.decode_binary_intent(self.original)["execution_authorized"])

    def test_737_single_leaf_and_immediate_key_cases(self):
        self._check_cases(
            "single-leaf/immediate-key",
            _leaf_and_immediate_drop_cases(self.base),
            737,
            Counter({(False, False): 519, (True, True): 218}),
        )

    def test_179_nested_key_deletions(self):
        self._check_cases(
            "nested-key-deletion",
            _nested_drop_cases(self.base),
            179,
            Counter({(False, False): 179}),
        )

    def test_31_list_mutations(self):
        self._check_cases(
            "list-mutation",
            _list_cases(self.base),
            31,
            Counter({(False, False): 27, (True, True): 4}),
        )

    def test_other_four_typed_kinds_share_outer_verdicts(self):
        original_base = self.base
        original_artifact = type(self).original
        try:
            for factory in (
                fpf_plan,
                iff_prefix_plan,
                iff_retarget_plan,
                iff_empty_plan,
            ):
                with self.subTest(kind=factory.__name__):
                    self.base = intent_fixture(factory())
                    type(self).original = binary.encode_binary_intent(
                        _canonical_bytes(self.base)
                    )
                    self.assertTrue(self._check_c(type(self).original))
                    self._check_cases(
                        factory.__name__ + "/single-leaf-immediate-key",
                        _leaf_and_immediate_drop_cases(self.base),
                        737,
                        Counter({(False, False): 519, (True, True): 218}),
                    )
                    self._check_cases(
                        factory.__name__ + "/nested-key-deletion",
                        _nested_drop_cases(self.base),
                        179,
                        Counter({(False, False): 179}),
                    )
                    self._check_cases(
                        factory.__name__ + "/list-mutation",
                        _list_cases(self.base),
                        31,
                        Counter({(False, False): 27, (True, True): 4}),
                    )
        finally:
            self.base = original_base
            type(self).original = original_artifact

    def test_1134_created_timestamp_grammar_matches_python(self):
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
            "Z",
            "+00",
            "+0000",
            "+00:00",
            "+00:00:00",
            "+00:00:00.5",
        )
        counts: Counter[tuple[bool, bool]] = Counter()
        false_accepts = []
        for date, separator, core, zone in itertools.product(
            ("2026-12-02", "20261202", "2026-W49-3"),
            ("T", " ", "_"),
            cores,
            zones,
        ):
            stamp = date + separator + core + zone
            value = copy.deepcopy(self.base)
            value["created_utc"] = stamp
            data = self._forge(value)
            c_accepts = self._check_c(data)
            try:
                binary.decode_binary_intent(data)
                python_accepts = True
            except binary.BinaryColdIntentError:
                python_accepts = False
            counts[(c_accepts, python_accepts)] += 1
            if c_accepts and not python_accepts:
                false_accepts.append(stamp)
        self.assertEqual(sum(counts.values()), 1134)
        self.assertFalse(false_accepts, false_accepts[:10])
        self.assertGreaterEqual(counts[(True, True)], 486)
        if sys.version_info[:2] == (3, 15):
            self.assertEqual(
                counts,
                Counter({
                    (True, True): 486,
                    (False, False): 648,
                }),
            )
        self.assertEqual(
            hashlib.sha256((KERNEL / "170hx_xray_cib1.c").read_bytes()).hexdigest(),
            self.source_sha256,
            "C source changed during this differential run",
        )
        print(f"CIB1 timestamp grammar: 1134 cases, {dict(counts)}")
