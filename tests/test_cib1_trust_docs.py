# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Host-only differential tests for the bounded C root/keyset parser.

No device, module, approval signature, or execution path uses this result.
The root pin, clock and SHA function are all supplied by this test harness.
"""

from __future__ import annotations

import copy
import ctypes
import hashlib
import platform
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

import xray_crypto as crypto
from tests.test_native_plan_auth import key_material, trust_documents

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"
NOW = "2026-12-02T12:00:00+00:00"
HASH = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p
)


@HASH
def _sha256(data, length, out, _context):
    ctypes.memmove(out, hashlib.sha256(ctypes.string_at(data, length)).digest(), 32)
    return 0


class Key(ctypes.Structure):
    _fields_ = [
        ("key_id", ctypes.c_char * 85),
        ("principal_id", ctypes.c_char * 97),
        ("organization_id", ctypes.c_char * 97),
        ("not_before_utc", ctypes.c_char * 26),
        ("expires_utc", ctypes.c_char * 26),
        ("revoked_effective_utc", ctypes.c_char * 26),
        ("public_key", ctypes.c_ubyte * 32),
        ("author_role", ctypes.c_ubyte),
        ("reviewer_role", ctypes.c_ubyte),
        ("active_now", ctypes.c_ubyte),
        ("revoked_now", ctypes.c_ubyte),
    ]


class Policy(ctypes.Structure):
    _fields_ = [
        ("policy_id", ctypes.c_char * 97),
        ("policy_sha256", ctypes.c_ubyte * 32),
    ]


class Snapshot(ctypes.Structure):
    _fields_ = [
        ("root_sha256", ctypes.c_ubyte * 32),
        ("keyset_sha256", ctypes.c_ubyte * 32),
        ("previous_keyset_sha256", ctypes.c_ubyte * 32),
        ("has_previous_keyset", ctypes.c_ubyte),
        ("root_fingerprint", ctypes.c_char * 65),
        ("trust_domain", ctypes.c_char * 97),
        ("root_valid_from_utc", ctypes.c_char * 26),
        ("root_expires_utc", ctypes.c_char * 26),
        ("keyset_valid_from_utc", ctypes.c_char * 26),
        ("keyset_expires_utc", ctypes.c_char * 26),
        ("root_minimum_keyset_epoch", ctypes.c_uint64),
        ("keyset_epoch", ctypes.c_uint64),
        ("key_count", ctypes.c_uint),
        ("policy_count", ctypes.c_uint),
        ("revocation_count", ctypes.c_uint),
        ("keys", Key * 16),
        ("policies", Policy * 8),
    ]


class TrustDocumentTests(unittest.TestCase):
    temporary: tempfile.TemporaryDirectory[str]
    library: ctypes.CDLL
    parse: Any  # Dynamic ctypes symbol with runtime-assigned signature.

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        suffix = ".dylib" if platform.system() == "Darwin" else ".so"
        library_path = Path(cls.temporary.name) / ("libtrustdocs" + suffix)
        shared = "-dynamiclib" if platform.system() == "Darwin" else "-shared"
        subprocess.run(
            [
                "cc",
                "-DXRAY_TRUST_DOCS_HOST_TEST",
                "-std=c11",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                "-fPIC",
                shared,
                str(KERNEL / "170hx_xray_trust_docs.c"),
                "-o",
                str(library_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        cls.library = ctypes.CDLL(str(library_path))
        cls.parse = cls.library.xray_td_parse
        cls.parse.argtypes = [
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_uint64,
            HASH,
            ctypes.c_void_p,
            ctypes.POINTER(Snapshot),
        ]
        cls.parse.restype = ctypes.c_int

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        _, self.author = key_material("alice", ("author",))
        _, self.reviewer = key_material("bob", ("independent-reviewer",))
        root_bytes, keyset_bytes = trust_documents([self.author, self.reviewer])
        self.root = crypto.load_canonical_json(root_bytes)
        self.keyset = crypto.load_canonical_json(keyset_bytes)

    def call(
        self,
        root=None,
        keyset=None,
        *,
        root_bytes=None,
        keyset_bytes=None,
        pin=None,
        now=NOW,
        seen_epoch=0,
    ):
        root_bytes = (
            root_bytes
            if root_bytes is not None
            else crypto.canonical_json_bytes(root if root is not None else self.root)
        )
        keyset_bytes = (
            keyset_bytes
            if keyset_bytes is not None
            else crypto.canonical_json_bytes(
                keyset if keyset is not None else self.keyset
            )
        )
        pin = pin if pin is not None else hashlib.sha256(root_bytes).digest()
        root_buffer = ctypes.create_string_buffer(root_bytes)
        keyset_buffer = ctypes.create_string_buffer(keyset_bytes)
        pin_buffer = ctypes.create_string_buffer(pin)
        result = Snapshot()
        rc = self.parse(
            root_buffer,
            len(root_bytes),
            keyset_buffer,
            len(keyset_bytes),
            pin_buffer,
            now.encode("ascii"),
            seen_epoch,
            _sha256,
            None,
            ctypes.byref(result),
        )
        return rc, result

    def paired(self, keyset):
        root = copy.deepcopy(self.root)
        root["trusted_keyset_sha256"] = crypto.sha256_hex(
            crypto.canonical_json_bytes(keyset)
        )
        return root

    def test_valid_document_snapshot_matches_python(self):
        crypto.validate_trust_root(self.root)
        crypto.validate_trust_keyset(self.keyset)
        rc, snapshot = self.call()
        self.assertEqual(rc, 0)
        self.assertEqual(snapshot.keyset_epoch, self.keyset["epoch"])
        self.assertEqual(snapshot.key_count, 2)
        self.assertEqual(snapshot.policy_count, 1)
        self.assertEqual(snapshot.trust_domain, b"xray-test")
        self.assertEqual(
            bytes(snapshot.root_sha256),
            bytes.fromhex(crypto.sha256_hex(crypto.canonical_json_bytes(self.root))),
        )
        self.assertEqual(
            bytes(snapshot.keyset_sha256),
            bytes.fromhex(self.root["trusted_keyset_sha256"]),
        )
        self.assertEqual(snapshot.keys[0].key_id.decode(), self.author["key_id"])
        self.assertEqual(snapshot.keys[1].key_id.decode(), self.reviewer["key_id"])
        self.assertEqual(snapshot.keys[0].author_role, 1)
        self.assertEqual(snapshot.keys[1].reviewer_role, 1)
        self.assertEqual(snapshot.keys[0].active_now, 1)
        self.assertEqual(bytes(snapshot.policies[0].policy_sha256), b"\x99" * 32)

    def test_revocation_facts_follow_effective_time(self):
        keyset = copy.deepcopy(self.keyset)
        keyset["revocations"] = [
            {
                "key_id": self.author["key_id"],
                "effective_utc": "2026-12-02T13:00:00+00:00",
                "reason": "rotation",
            }
        ]
        root = self.paired(keyset)
        crypto.validate_trust_keyset(keyset)
        rc, snapshot = self.call(root, keyset)
        self.assertEqual(rc, 0)
        self.assertEqual(snapshot.revocation_count, 1)
        self.assertEqual(snapshot.keys[0].revoked_now, 0)
        rc, snapshot = self.call(root, keyset, now="2026-12-02T13:00:00+00:00")
        self.assertEqual(rc, 0)
        self.assertEqual(snapshot.keys[0].revoked_now, 1)

    def test_invalid_python_documents_fail_closed_in_c(self):
        mutations = []
        for field, value in [
            ("schema", "wrong"),
            ("trust_domain", ""),
            ("expires_utc", "2026-11-30T00:00:00+00:00"),
        ]:
            item = copy.deepcopy(self.keyset)
            item[field] = value
            mutations.append(item)
        item = copy.deepcopy(self.keyset)
        item["keys"].append(copy.deepcopy(item["keys"][0]))
        mutations.append(item)
        item = copy.deepcopy(self.keyset)
        item["keys"][0]["key_id"] = "ed25519-spki-sha256:" + "0" * 64
        mutations.append(item)
        item = copy.deepcopy(self.keyset)
        item["keys"][0]["key_id"] = " "
        mutations.append(item)
        item = copy.deepcopy(self.keyset)
        item["policies"][0]["require_distinct_principals"] = False
        mutations.append(item)
        item = copy.deepcopy(self.keyset)
        item["policies"][0]["required_roles"] = ["independent-reviewer", "author"]
        mutations.append(item)
        item = copy.deepcopy(self.keyset)
        item["revocations"] = [
            {
                "key_id": "ed25519-spki-sha256:" + "0" * 64,
                "effective_utc": NOW,
                "reason": "unknown",
            }
        ]
        mutations.append(item)
        for keyset in mutations:
            with self.subTest(keyset=keyset):
                with self.assertRaises(crypto.NativePlanError):
                    crypto.validate_trust_keyset(keyset)
                rc, snapshot = self.call(self.paired(keyset), keyset)
                self.assertNotEqual(rc, 0)
                self.assertEqual(snapshot.key_count, 0)

    def test_relationship_pin_epoch_clock_and_canonical_bytes(self):
        rc, _ = self.call(pin=b"\0" * 32)
        self.assertNotEqual(rc, 0)
        rc, _ = self.call(seen_epoch=4)
        self.assertNotEqual(rc, 0)
        rc, _ = self.call(now="2027-12-01T00:00:00+00:00")
        self.assertNotEqual(rc, 0)
        root = copy.deepcopy(self.root)
        root["trusted_keyset_sha256"] = "0" * 64
        rc, _ = self.call(root)
        self.assertNotEqual(rc, 0)
        root_bytes = crypto.canonical_json_bytes(self.root)
        rc, _ = self.call(root_bytes=root_bytes + b" ")
        self.assertNotEqual(rc, 0)
        keyset_bytes = crypto.canonical_json_bytes(self.keyset)
        rc, _ = self.call(
            keyset_bytes=keyset_bytes.replace(b'"epoch":3', b'"epoch":03')
        )
        self.assertNotEqual(rc, 0)

    def test_explicit_unsupported_grammar_fails_closed(self):
        keyset = copy.deepcopy(self.keyset)
        keyset["trust_domain"] = "test\\domain"
        root = self.paired(keyset)
        root["trust_domain"] = keyset["trust_domain"]
        crypto.validate_trust_keyset(keyset)
        crypto.validate_trust_root(root)
        rc, _ = self.call(root, keyset)
        self.assertNotEqual(rc, 0)  # Python canonical JSON escapes the backslash.
        rc, _ = self.call(now="2026-12-02T12:00:00+01:00")
        self.assertNotEqual(rc, 0)  # Nonzero offsets remain outside this subset.

    def test_whole_second_zero_offset_spellings_match_python(self):
        for suffix in ("Z", "+00", "+0000", "+00:00", "-00", "-0000", "-00:00"):
            with self.subTest(suffix=suffix):
                keyset = copy.deepcopy(self.keyset)
                keyset["valid_from_utc"] = keyset["valid_from_utc"].replace(
                    "+00:00", suffix
                )
                keyset["expires_utc"] = keyset["expires_utc"].replace("+00:00", suffix)
                for key in keyset["keys"]:
                    key["not_before_utc"] = key["not_before_utc"].replace(
                        "+00:00", suffix
                    )
                    key["expires_utc"] = key["expires_utc"].replace("+00:00", suffix)
                root = self.paired(keyset)
                root["valid_from_utc"] = root["valid_from_utc"].replace(
                    "+00:00", suffix
                )
                root["expires_utc"] = root["expires_utc"].replace("+00:00", suffix)
                crypto.validate_trust_root(root)
                crypto.validate_trust_keyset(keyset)
                rc, snapshot = self.call(
                    root, keyset, now=NOW.replace("+00:00", suffix)
                )
                self.assertEqual(rc, 0)
                self.assertEqual(
                    snapshot.root_valid_from_utc, b"2026-12-01T00:00:00+00:00"
                )
                self.assertEqual(snapshot.keys[0].active_now, 1)

    def test_zero_offset_normalization_preserves_equal_second_boundary(self):
        keyset = copy.deepcopy(self.keyset)
        keyset["revocations"] = [
            {
                "key_id": self.author["key_id"],
                "effective_utc": "2026-12-02T12:00:00Z",
                "reason": "rotation",
            }
        ]
        root = self.paired(keyset)
        crypto.validate_trust_keyset(keyset)
        rc, snapshot = self.call(root, keyset, now=NOW)
        self.assertEqual(rc, 0)
        self.assertEqual(snapshot.keys[0].revoked_now, 1)
        self.assertEqual(
            snapshot.keys[0].revoked_effective_utc, b"2026-12-02T12:00:00+00:00"
        )

    def test_whitespace_identifiers_and_root_fingerprint_match_python_semantics(self):
        keyset = copy.deepcopy(self.keyset)
        keyset["trust_domain"] = " "
        keyset["policies"][0]["policy_id"] = " "
        keyset["keys"][0]["principal_id"] = " "
        keyset["keys"][0]["organization_id"] = " "
        root = self.paired(keyset)
        root["trust_domain"] = " "
        root["root_fingerprint"] = "0" * 64
        crypto.validate_trust_root(root)
        crypto.validate_trust_keyset(keyset)
        rc, snapshot = self.call(root, keyset)
        self.assertEqual(rc, 0)
        self.assertEqual(snapshot.trust_domain, b" ")
        self.assertEqual(snapshot.keys[0].principal_id, b" ")
        self.assertEqual(snapshot.policies[0].policy_id, b" ")
        self.assertEqual(snapshot.root_fingerprint, b"0" * 64)

    def test_duplicate_principal_is_an_explicit_conservative_subset_refusal(self):
        keyset = copy.deepcopy(self.keyset)
        keyset["keys"][1]["principal_id"] = keyset["keys"][0]["principal_id"]
        crypto.validate_trust_keyset(
            keyset
        )  # Python checks distinctness at approval-pair time.
        rc, _ = self.call(self.paired(keyset), keyset)
        self.assertNotEqual(rc, 0)

    def test_all_byte_positions_do_not_false_accept_against_python(self):
        original = crypto.canonical_json_bytes(self.keyset)
        tried = 0
        for offset in range(len(original)):
            for replacement in (0, 9, 10, 32, 34, 48, 65, 92, 127, 255):
                if original[offset] == replacement:
                    continue
                changed = bytearray(original)
                changed[offset] = replacement
                changed_bytes = bytes(changed)
                tried += 1
                root = copy.deepcopy(self.root)
                root["trusted_keyset_sha256"] = crypto.sha256_hex(changed_bytes)
                try:
                    parsed = crypto.load_canonical_json(changed_bytes)
                    crypto.validate_trust_keyset(parsed)
                except crypto.NativePlanError:
                    expected_invalid = True
                else:
                    expected_invalid = False
                rc, _ = self.call(root, keyset_bytes=changed_bytes)
                if expected_invalid:
                    self.assertNotEqual(rc, 0, (offset, replacement))
        self.assertGreaterEqual(tried, 11000)

    def test_all_root_byte_positions_do_not_false_accept_against_python(self):
        original = crypto.canonical_json_bytes(self.root)
        tried = 0
        for offset in range(len(original)):
            for replacement in (0, 9, 10, 32, 34, 48, 65, 92, 127, 255):
                if original[offset] == replacement:
                    continue
                changed = bytearray(original)
                changed[offset] = replacement
                changed_bytes = bytes(changed)
                tried += 1
                try:
                    parsed = crypto.load_canonical_json(changed_bytes)
                    crypto.validate_trust_root(parsed)
                except crypto.NativePlanError:
                    expected_invalid = True
                else:
                    expected_invalid = False
                rc, _ = self.call(
                    root_bytes=changed_bytes,
                    pin=hashlib.sha256(changed_bytes).digest(),
                )
                if expected_invalid:
                    self.assertNotEqual(rc, 0, (offset, replacement))
        self.assertGreaterEqual(tried, 3000)


if __name__ == "__main__":
    unittest.main()
