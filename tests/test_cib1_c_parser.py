# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Python/C differential vectors for inert XRAYCIB1 structural parsing."""

import copy
import hashlib
import os
import random
import subprocess
import tempfile
import unittest
from pathlib import Path

import xray_cold_intent_binary_v1 as binary
import xray_crypto as crypto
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


class Cib1CParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        configured = os.environ.get("XRAY_CIB1_CHECKER")
        if configured:
            cls.checker = Path(configured)
            return
        cls.checker = Path(cls.temporary.name) / "cib1-check"
        flags = subprocess.run(
            ["pkg-config", "--cflags", "--libs", "openssl"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout.split()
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
                *flags,
            ],
            capture_output=True,
            text=True,
            check=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def artifact(self, source=None):
        return binary.encode_binary_intent(
            crypto.canonical_json_bytes(
                intent_fixture(ff_plan() if source is None else source)
            )
        )

    def check(self, data, *extra):
        with tempfile.NamedTemporaryFile(dir=self.temporary.name) as artifact:
            artifact.write(data)
            artifact.flush()
            return subprocess.run(
                [str(self.checker), *extra, artifact.name],
                capture_output=True,
                text=True,
                check=False,
            )

    @staticmethod
    def rehash_outer(data):
        value = bytearray(data)
        value[24:56] = hashlib.sha256(value[56:]).digest()
        return bytes(value)

    @staticmethod
    def forge_with_matching_source_hash(value, original, core_replacements=()):
        """Adversarial bytes: C structural checks cannot assume Python validity."""
        record = binary._encode_value(value, 0, [0])
        core = bytearray(original[56:4664])
        core[48:80] = hashlib.sha256(crypto.canonical_json_bytes(value)).digest()
        for offset, replacement in core_replacements:
            core[offset : offset + len(replacement)] = replacement
        core[16:48] = hashlib.sha256(core[48:]).digest()
        payload = bytes(core) + record
        header = binary.HEADER.pack(
            binary.MAGIC,
            binary.VERSION,
            0,
            binary.HEADER.size + len(payload),
            len(core),
            len(record),
            hashlib.sha256(payload).digest(),
        )
        return header + payload

    def test_all_typed_python_vectors_have_matching_c_dispatch(self):
        for expected, factory in (
            (1, ff_plan),
            (2, fpf_plan),
            (3, iff_prefix_plan),
            (4, iff_retarget_plan),
            (5, iff_empty_plan),
        ):
            with self.subTest(factory=factory.__name__):
                data = self.artifact(factory())
                self.assertEqual(self.check(data).returncode, 0)
                self.assertIn(
                    f"structural-only kind={expected} ", self.check(data).stdout
                )
                self.assertEqual(
                    binary.decode_binary_intent(data)["transaction_kind"],
                    intent_fixture(factory())["transaction"]["kind"],
                )

    def test_every_one_bit_mutation_is_rejected(self):
        data = self.artifact()
        result = self.check(data, "--mutate-all")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"rejected {len(data)} one-bit mutations", result.stdout)

    def test_failed_parse_clears_previous_summary(self):
        result = self.check(self.artifact(), "--summary-zero")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("failed parse cleared summary", result.stdout)

    def test_rehashed_malformed_grammar_and_selected_bindings_are_rejected(self):
        original = self.artifact()
        document_offset = binary.HEADER.size + 4608
        mutations = {}
        data = bytearray(original)
        data[document_offset] = 9  # Unknown root type.
        mutations["unknown root tag"] = data
        data = bytearray(original)
        self.assertEqual(data[document_offset], 6)
        data[document_offset + 4] = ord("z")  # First sorted map key now last.
        mutations["unsorted map key"] = data
        data = bytearray(original)
        offset = data.index(b"PICO-TEST")
        data[offset] = 0xFF
        mutations["invalid UTF-8"] = data
        data = bytearray(original)
        data[offset] = 0
        mutations["embedded NUL"] = data
        data = bytearray(original)
        offset = data.index(b"\x0bepoch_index\x03") + len(b"\x0bepoch_index\x03")
        data[offset + 7] = 0x80
        mutations["oversized integer"] = data
        data = bytearray(original)
        offset = data.index(b"ff-append")
        data[offset] = ord("z")
        mutations["unknown typed transaction"] = data
        data = bytearray(original)
        offset = data.index(b"0x00000000", document_offset)
        data[offset + 9] = ord("1")
        mutations["document image differs from core"] = data
        for label, changed in mutations.items():
            with self.subTest(label=label):
                result = self.check(self.rehash_outer(changed))
                self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_core_image_mutation_with_recomputed_envelope_is_rejected(self):
        data = bytearray(self.artifact())
        data[56 + 448] ^= 1
        data[56 + 16 : 56 + 48] = hashlib.sha256(data[56 + 48 : 56 + 4608]).digest()
        result = self.check(self.rehash_outer(data))
        self.assertNotEqual(result.returncode, 0)

    def test_rehashed_unselected_field_is_now_bound_to_canonical_source(self):
        data = bytearray(self.artifact())
        offset = data.index(b"PICO-TEST")
        data[offset] = ord("Q")
        changed = self.rehash_outer(data)
        self.assertNotEqual(self.check(changed).returncode, 0)
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "fixed core differs"):
            binary.decode_binary_intent(changed)

    def test_bad_adapter_type_rejected_even_with_matching_source_hash(self):
        value = copy.deepcopy(intent_fixture())
        value["glitch_constraints"]["adapter_type"] = "badxx"
        forged = self.forge_with_matching_source_hash(value, self.artifact())
        self.assertNotEqual(self.check(forged).returncode, 0)
        with self.assertRaises(binary.BinaryColdIntentError):
            binary.decode_binary_intent(forged)

    def test_rehashed_fixed_core_projection_mismatches_are_rejected(self):
        original = self.artifact()
        changes = {
            "BDF": (("target", "pci", "domain_bdf"), "0000:02:00.0"),
            "revision": (("target", "pci", "revision"), "0xa2"),
            "vendor": (("target", "pci", "vendor"), "0x10df"),
            "cold device": (("target", "pci", "device"), "0x20b5"),
            "held device": (
                ("runtime_requirements", "expected_held_pci", "device"),
                "0x2081",
            ),
            "subsystem vendor": (
                ("target", "pci", "subsystem_vendor"),
                "0x10df",
            ),
            "subsystem device": (
                ("target", "pci", "subsystem_device"),
                "0x1586",
            ),
            "PCI class": (("target", "pci", "pci_class"), "0x030201"),
            "cold capture digest": (
                ("target", "state", "capture_sha256"),
                "c" * 64,
            ),
            "post MAIN digest": (
                ("expected_post_state", "main_sha256"),
                "c" * 64,
            ),
            "post RIR digest": (
                ("expected_post_state", "rir_sha256"),
                "c" * 64,
            ),
            "post IDV2": (
                ("expected_post_state", "main_idv2"),
                "c" * 64,
            ),
            "not-before UTC": (
                ("validity", "not_before_utc"),
                "2026-12-02T10:00:00+00:00",
            ),
            "expiry UTC": (
                ("validity", "expires_utc"),
                "2026-12-03T10:00:00+00:00",
            ),
        }
        for label, (path, replacement) in changes.items():
            with self.subTest(label=label):
                value = copy.deepcopy(intent_fixture())
                entry = value
                for key in path[:-1]:
                    entry = entry[key]
                entry[path[-1]] = replacement
                # Preserve the Python held/cold PCI equality in the BDF case;
                # the remaining mismatch is strictly fixed-core projection.
                if label == "BDF":
                    value["runtime_requirements"]["expected_held_pci"]["domain_bdf"] = (
                        replacement
                    )
                forged = self.forge_with_matching_source_hash(value, original)
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_rehashed_matching_capture_size_above_python_limit_is_rejected(self):
        value = copy.deepcopy(intent_fixture())
        value["cold_capture_binding"]["size_bytes"] = 1 << 31
        forged = self.forge_with_matching_source_hash(
            value,
            self.artifact(),
            core_replacements=((112, (1 << 31).to_bytes(8, "little")),),
        )
        self.assertNotEqual(self.check(forged).returncode, 0)
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "size_bytes"):
            binary.decode_binary_intent(forged)

    def test_capture_size_upper_boundary_matches_python(self):
        value = copy.deepcopy(intent_fixture())
        value["cold_capture_binding"]["size_bytes"] = 1 << 30
        data = binary.encode_binary_intent(crypto.canonical_json_bytes(value))
        self.assertEqual(self.check(data).returncode, 0)
        self.assertEqual(
            binary.decode_binary_intent(data)["intent"]["cold_capture_binding"][
                "size_bytes"
            ],
            1 << 30,
        )

    def test_equivalent_whole_second_utc_spellings_still_match_core(self):
        for spelling in (
            "2026-12-02T09:00:00Z",
            "2026-12-02T10:00:00+01:00",
            "2026-12-02T10:00:00+01:00:00",
            "2026-12-02 09:00:00.000000+00:00",
            "2026-12-02T09:00:00+0000",
        ):
            with self.subTest(spelling=spelling):
                value = copy.deepcopy(intent_fixture())
                value["validity"]["not_before_utc"] = spelling
                data = binary.encode_binary_intent(crypto.canonical_json_bytes(value))
                self.assertEqual(self.check(data).returncode, 0)
                self.assertEqual(
                    binary.decode_binary_intent(data)["intent"]["validity"][
                        "not_before_utc"
                    ],
                    spelling,
                )

    def test_held_identity_fields_are_individually_core_bound(self):
        replacements = {
            "domain_bdf": "0000:02:00.0",
            "revision": "0xa2",
            "vendor": "0x10df",
            "subsystem_vendor": "0x10df",
            "subsystem_device": "0x1586",
            "pci_class": "0x030201",
        }
        original = self.artifact()
        for key, replacement in replacements.items():
            with self.subTest(key=key):
                value = copy.deepcopy(intent_fixture())
                value["runtime_requirements"]["expected_held_pci"][key] = replacement
                forged = self.forge_with_matching_source_hash(value, original)
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_full_typed_replay_remains_unimplemented_in_c(self):
        value = copy.deepcopy(intent_fixture())
        value["transaction"]["intents"][0]["data"] += 1
        forged = self.forge_with_matching_source_hash(value, self.artifact())
        self.assertEqual(self.check(forged).returncode, 0)
        with self.assertRaisesRegex(
            binary.BinaryColdIntentError, "typed cold intent replay"
        ):
            binary.decode_binary_intent(forged)

    def test_python_ensure_ascii_json_escape_parity(self):
        for serial in (
            "serial\x7fdel",
            "serial-é-😀",
            'serial-"-\\-\n-\t-\b-\f-\r-\x1f',
        ):
            with self.subTest(serial=repr(serial)):
                value = copy.deepcopy(intent_fixture())
                value["target"]["card"]["serial"] = serial
                data = binary.encode_binary_intent(crypto.canonical_json_bytes(value))
                result = self.check(data)
                self.assertEqual(result.returncode, 0, result.stderr)

        rng = random.Random(170)
        alphabet = (
            "A",
            "0",
            "-",
            "/",
            "\\",
            '"',
            "\n",
            "\t",
            "\x1f",
            "\x7f",
            "\x80",
            "é",
            "\u2028",
            "\uffff",
            "😀",
            "\U0010ffff",
        )
        for index in range(32):
            with self.subTest(random_case=index):
                serial = "S" + "".join(rng.choice(alphabet) for _ in range(14))
                value = copy.deepcopy(intent_fixture())
                value["target"]["card"]["serial"] = serial
                data = binary.encode_binary_intent(crypto.canonical_json_bytes(value))
                result = self.check(data)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_truncation_and_oversize_are_rejected(self):
        data = self.artifact()
        for changed in (
            data[:-1],
            data + b"\x00",
            b"",
            b"\x00" * (binary.MAX_BYTES + 1),
        ):
            with self.subTest(size=len(changed)):
                self.assertNotEqual(self.check(changed).returncode, 0)


if __name__ == "__main__":
    unittest.main()
