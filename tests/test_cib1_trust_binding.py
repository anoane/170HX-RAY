# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Host-only C/Python differential checks for exact binary approval binding.

The C model receives caller-supplied policy/key/time facts. This test proves
the bounded approval-byte intersection, not a trusted kernel root or an
execution-eligibility decision.
"""

from __future__ import annotations

import base64
import ctypes
import datetime
import hashlib
import json
import platform
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

import xray_cold_intent_binary_v1 as binary
import xray_crypto as crypto
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_auth import key_material, trust_documents
from tests.test_native_plan_v2 import (
    ff_plan,
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
)

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"
NOW = datetime.datetime(2026, 12, 2, 12, 2, tzinfo=datetime.timezone.utc)  # noqa: UP017 -- Python 3.9
EVIDENCE = [{"media_type": "application/json", "sha256": "a" * 64, "size_bytes": 10}]


class Signer(ctypes.Structure):
    _fields_ = [
        ("role", ctypes.c_char_p),
        ("principal_id", ctypes.c_char_p),
        ("key_id", ctypes.c_char_p),
        ("ed25519_public_key", ctypes.c_ubyte * 32),
        ("valid_from_utc", ctypes.c_char_p),
        ("expires_utc", ctypes.c_char_p),
        ("revoked_effective_utc", ctypes.c_char_p),
    ]


class Expectation(ctypes.Structure):
    _fields_ = [
        ("binary", ctypes.c_void_p),
        ("binary_bytes", ctypes.c_size_t),
        ("source_intent_sha256", ctypes.c_ubyte * 32),
        ("policy_sha256", ctypes.c_ubyte * 32),
        ("trust_domain", ctypes.c_char_p),
        ("policy_id", ctypes.c_char_p),
        ("campaign_id", ctypes.c_char_p),
        ("transaction_kind", ctypes.c_char_p),
        ("intent_created_utc", ctypes.c_char_p),
        ("intent_not_before_utc", ctypes.c_char_p),
        ("intent_expires_utc", ctypes.c_char_p),
        ("root_valid_from_utc", ctypes.c_char_p),
        ("root_expires_utc", ctypes.c_char_p),
        ("keyset_valid_from_utc", ctypes.c_char_p),
        ("keyset_expires_utc", ctypes.c_char_p),
        ("now_utc", ctypes.c_char_p),
        ("minimum_trust_epoch", ctypes.c_uint64),
        ("root_minimum_keyset_epoch", ctypes.c_uint64),
        ("previously_seen_epoch", ctypes.c_uint64),
        ("keyset_epoch", ctypes.c_uint64),
        ("epoch_index", ctypes.c_uint32),
        ("signer", Signer * 2),
    ]


class Verdict(ctypes.Structure):
    _fields_ = [
        ("exact_statement_binding_verified", ctypes.c_ubyte),
        ("cryptographic_validity", ctypes.c_ubyte),
        ("independent_approval", ctypes.c_ubyte),
        ("caller_supplied_trust_inputs", ctypes.c_ubyte),
        ("execution_authorized", ctypes.c_ubyte),
    ]


HASH = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p
)
VERIFY = ctypes.CFUNCTYPE(
    ctypes.c_int,
    ctypes.c_void_p,
    ctypes.c_size_t,
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_size_t,
    ctypes.c_void_p,
)


@HASH
def _sha256(data, length, out, _context):
    ctypes.memmove(out, hashlib.sha256(ctypes.string_at(data, length)).digest(), 32)
    return 0


@VERIFY
def _ed25519(public_key, length, signature, preimage, size, _context):
    if length != 32:
        return -1
    key = Ed25519PublicKey.from_public_bytes(ctypes.string_at(public_key, length))
    try:
        key.verify(ctypes.string_at(signature, 64), ctypes.string_at(preimage, size))
    except InvalidSignature:
        return -1
    return 0


class Cib1TrustBindingTests(unittest.TestCase):
    temporary: tempfile.TemporaryDirectory[str]
    library_path: Path
    library: ctypes.CDLL
    check: Any  # Dynamic ctypes symbol with runtime-assigned signature.

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        suffix = ".dylib" if platform.system() == "Darwin" else ".so"
        cls.library_path = Path(cls.temporary.name) / ("libcib1trust" + suffix)
        shared = "-dynamiclib" if platform.system() == "Darwin" else "-shared"
        subprocess.run(
            [
                "cc", "-DXRAY_CIB1_TRUST_HOST_TEST", "-std=c11", "-O2",
                "-Wall", "-Wextra", "-Werror", "-pedantic", "-fPIC", shared,
                str(KERNEL / "170hx_xray_cib1_trust.c"),
                "-o", str(cls.library_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        cls.library = ctypes.CDLL(str(cls.library_path))
        cls.check = cls.library.xray_cib1_trust_check_pair
        cls.check.argtypes = [
            ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
            ctypes.POINTER(Expectation), HASH, VERIFY, ctypes.c_void_p,
            ctypes.POINTER(Verdict),
        ]
        cls.check.restype = ctypes.c_int

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.source = intent_fixture()
        self.binary_bytes = binary.encode_binary_intent(
            crypto.canonical_json_bytes(self.source)
        )
        self.author_private, self.author = key_material(
            "alice-cib1-trust", ("author",)
        )
        self.reviewer_private, self.reviewer = key_material(
            "bob-cib1-trust", ("independent-reviewer",)
        )
        self.root_bytes, self.keyset_bytes = trust_documents(
            [self.author, self.reviewer]
        )
        self.root = json.loads(self.root_bytes)
        self.keyset = json.loads(self.keyset_bytes)
        self.pin = hashlib.sha256(self.root_bytes).hexdigest()
        self.approvals = [
            self.approval(self.author_private, self.author, "author"),
            self.approval(
                self.reviewer_private, self.reviewer, "independent-reviewer"
            ),
        ]
        self.keepalive = []

    def approval(
        self,
        private,
        key,
        role,
        *,
        statement_change=None,
        signed_at="2026-12-02T10:00:00+00:00",
        expires_at="2026-12-03T08:00:00+00:00",
    ):
        statement = binary.make_approval_statement(
            self.binary_bytes,
            role,
            key["principal_id"],
            key["key_id"],
            signed_at,
            expires_at,
            EVIDENCE,
        )
        if statement_change is not None:
            statement_change(statement)
        signature = private.sign(binary.approval_signing_preimage(statement))
        return crypto.canonical_json_bytes(
            binary.assemble_detached_approval(statement, signature)
        )

    def expectation(self):
        decoded = binary.decode_binary_intent(self.binary_bytes)
        policy = self.source["authorization_policy"]
        signer_by_id = {key["key_id"]: key for key in self.keyset["keys"]}
        values = [self.author, self.reviewer]
        signers = []
        for index, role in enumerate(("author", "independent-reviewer")):
            value = values[index]
            key = signer_by_id[value["key_id"]]
            der = base64.b64decode(key["spki_der_base64"], validate=True)
            public = serialization.load_der_public_key(der).public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw
            )
            signers.append(
                Signer(
                    role.encode(), key["principal_id"].encode(),
                    key["key_id"].encode(),
                    (ctypes.c_ubyte * 32).from_buffer_copy(public),
                    key["not_before_utc"].encode(),
                    key["expires_utc"].encode(), None,
                )
            )
        binary_buffer = ctypes.create_string_buffer(self.binary_bytes)
        source_digest = (ctypes.c_ubyte * 32).from_buffer_copy(
            bytes.fromhex(decoded["source_intent_sha256"])
        )
        policy_digest = (ctypes.c_ubyte * 32).from_buffer_copy(
            bytes.fromhex(policy["policy_sha256"])
        )
        self.keepalive.append(binary_buffer)
        return Expectation(
            ctypes.cast(binary_buffer, ctypes.c_void_p), len(self.binary_bytes),
            source_digest, policy_digest,
            policy["trust_domain"].encode(), policy["policy_id"].encode(),
            self.source["campaign"]["campaign_id"].encode(),
            decoded["transaction_kind"].encode(),
            self.source["created_utc"].encode(),
            self.source["validity"]["not_before_utc"].encode(),
            self.source["validity"]["expires_utc"].encode(),
            self.root["valid_from_utc"].encode(),
            self.root["expires_utc"].encode(),
            self.keyset["valid_from_utc"].encode(),
            self.keyset["expires_utc"].encode(),
            NOW.isoformat().encode(), policy["minimum_trust_epoch"],
            self.root["minimum_keyset_epoch"], 3, self.keyset["epoch"],
            self.source["campaign"]["epoch_index"],
            (Signer * 2)(*signers),
        )

    def c_check(self, approvals=None, expectation=None):
        first, second = self.approvals if approvals is None else approvals
        first_buffer = ctypes.create_string_buffer(first)
        second_buffer = ctypes.create_string_buffer(second)
        self.keepalive.extend((first_buffer, second_buffer))
        expected = self.expectation() if expectation is None else expectation
        result = Verdict()
        status = self.check(
            ctypes.cast(first_buffer, ctypes.c_void_p), len(first),
            ctypes.cast(second_buffer, ctypes.c_void_p), len(second),
            ctypes.byref(expected), _sha256, _ed25519, None,
            ctypes.byref(result),
        )
        return status, result

    def python_check(self, approvals=None):
        return binary.verify_approved_binary(
            self.binary_bytes,
            self.approvals if approvals is None else approvals,
            self.root_bytes,
            self.keyset_bytes,
            self.pin,
            now=NOW,
            minimum_seen_epoch=3,
        )

    def test_exact_two_role_signature_binding_is_offline_only(self):
        self.assertTrue(self.python_check()["cryptographic_validity"])
        status, result = self.c_check()
        self.assertEqual(status, 0)
        self.assertEqual(
            (
                result.exact_statement_binding_verified,
                result.cryptographic_validity,
                result.independent_approval,
                result.caller_supplied_trust_inputs,
                result.execution_authorized,
            ),
            (1, 1, 1, 1, 0),
        )

    def test_signed_whole_second_zero_offset_spellings_match_python(self):
        for suffix in ("Z", "+00", "+0000", "+00:00", "-00", "-0000", "-00:00"):
            with self.subTest(suffix=suffix):
                signed_at = "2026-12-02T10:00:00" + suffix
                expires_at = "2026-12-03T08:00:00" + suffix
                approvals = [
                    self.approval(
                        private,
                        key,
                        role,
                        signed_at=signed_at,
                        expires_at=expires_at,
                    )
                    for private, key, role in (
                        (self.author_private, self.author, "author"),
                        (
                            self.reviewer_private,
                            self.reviewer,
                            "independent-reviewer",
                        ),
                    )
                ]
                self.assertTrue(self.python_check(approvals)["cryptographic_validity"])
                status, result = self.c_check(approvals)
                self.assertEqual(status, 0)
                self.assertEqual(result.execution_authorized, 0)

    def test_exact_binding_across_five_typed_storage_grammars(self):
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            with self.subTest(factory=factory.__name__):
                self.source = intent_fixture(factory())
                self.binary_bytes = binary.encode_binary_intent(
                    crypto.canonical_json_bytes(self.source)
                )
                self.approvals = [
                    self.approval(self.author_private, self.author, "author"),
                    self.approval(
                        self.reviewer_private,
                        self.reviewer,
                        "independent-reviewer",
                    ),
                ]
                self.assertTrue(self.python_check()["cryptographic_validity"])
                status, result = self.c_check()
                self.assertEqual(status, 0)
                self.assertEqual(result.execution_authorized, 0)

    def test_wrong_signature_role_policy_and_binary_all_refuse(self):
        bad = json.loads(self.approvals[0])
        bad["signature_base64"] = base64.b64encode(bytes(64)).decode()
        forged = crypto.canonical_json_bytes(bad)
        reversed_approvals = [self.approvals[1], self.approvals[0]]
        self.assertTrue(self.python_check(reversed_approvals)["cryptographic_validity"])
        self.assertEqual(self.c_check(reversed_approvals)[0], 0)
        for approvals in (
            [forged, self.approvals[1]],
            [self.approvals[0], self.approvals[0]],
        ):
            with self.subTest(case=approvals[0][:40]):
                with self.assertRaises(binary.BinaryColdIntentError):
                    self.python_check(approvals)
                status, result = self.c_check(approvals)
                self.assertNotEqual(status, 0)
                self.assertEqual(result.execution_authorized, 0)
        expected = self.expectation()
        expected.policy_id = b"other-policy"
        self.assertNotEqual(self.c_check(expectation=expected)[0], 0)
        expected = self.expectation()
        expected.binary_bytes = len(self.binary_bytes) - 1  # pylint: disable=no-member
        self.assertNotEqual(self.c_check(expectation=expected)[0], 0)

    def test_revocation_epoch_and_missing_trust_refuse(self):
        expected = self.expectation()
        expected.signer[0].revoked_effective_utc = b"2026-12-02T11:00:00+00:00"
        self.assertNotEqual(self.c_check(expectation=expected)[0], 0)
        expected = self.expectation()
        expected.previously_seen_epoch = expected.keyset_epoch + 1
        self.assertNotEqual(self.c_check(expectation=expected)[0], 0)
        expected = self.expectation()
        expected.signer[1].ed25519_public_key = (ctypes.c_ubyte * 32)()
        self.assertNotEqual(self.c_check(expectation=expected)[0], 0)
        with self.assertRaises(ValueError):
            (ctypes.c_ubyte * 32).from_buffer_copy(bytes(31))

    def test_signed_intent_not_before_future_refuses_in_both_models(self):
        self.source["validity"]["not_before_utc"] = "2026-12-02T13:00:00+00:00"
        self.binary_bytes = binary.encode_binary_intent(
            crypto.canonical_json_bytes(self.source)
        )
        self.approvals = [
            self.approval(self.author_private, self.author, "author"),
            self.approval(
                self.reviewer_private, self.reviewer, "independent-reviewer"
            ),
        ]
        with self.assertRaisesRegex(
            binary.BinaryColdIntentError, "binary intent is outside validity"
        ):
            self.python_check()
        status, result = self.c_check()
        self.assertNotEqual(status, 0)
        self.assertEqual(result.execution_authorized, 0)
        expected = self.expectation()
        expected.now_utc = b"2026-02-29T12:02:00+00:00"
        self.assertNotEqual(self.c_check(expectation=expected)[0], 0)

    def test_signed_revocation_boundary_in_both_models(self):
        for revoked_at, still_valid in (
            ("2026-12-02T11:00:00+00:00", False),
            (NOW.isoformat(), False),
            ("2026-12-02T13:00:00+00:00", True),
        ):
            with self.subTest(revoked_at=revoked_at):
                self.root_bytes, self.keyset_bytes = trust_documents(
                    [self.author, self.reviewer],
                    revocations=[{
                        "key_id": self.author["key_id"],
                        "effective_utc": revoked_at,
                        "reason": "test revocation",
                    }],
                )
                self.root = json.loads(self.root_bytes)
                self.keyset = json.loads(self.keyset_bytes)
                self.pin = hashlib.sha256(self.root_bytes).hexdigest()
                if still_valid:
                    self.assertTrue(self.python_check()["cryptographic_validity"])
                else:
                    with self.assertRaisesRegex(
                        binary.BinaryColdIntentError, "revoked"
                    ):
                        self.python_check()
                expected = self.expectation()
                expected.signer[0].revoked_effective_utc = revoked_at.encode()
                status, result = self.c_check(expectation=expected)
                self.assertEqual(status == 0, still_valid)
                self.assertEqual(result.execution_authorized, 0)

    def test_resigned_but_misbound_statements_refuse_in_both_models(self):
        changes = {
            "binary_sha256": "0" * 64,
            "binary_size_bytes": 9999,
            "source_intent_sha256": "0" * 64,
            "policy_id": "other-policy",
            "policy_sha256": "0" * 64,
            "trust_domain": "other-domain",
            "campaign_id": "other-campaign",
            "epoch_index": 123,
            "minimum_trust_epoch": 123,
            "transaction_kind": "other-kind",
        }
        for field, altered in changes.items():
            with self.subTest(field=field):
                changed = self.approval(
                    self.author_private,
                    self.author,
                    "author",
                    statement_change=lambda statement, field=field, altered=altered: (
                        statement.__setitem__(field, altered)
                    ),
                )
                approvals = [changed, self.approvals[1]]
                with self.assertRaises(binary.BinaryColdIntentError):
                    self.python_check(approvals)
                status, result = self.c_check(approvals)
                self.assertNotEqual(status, 0)
                self.assertEqual(result.execution_authorized, 0)

    def test_signed_review_evidence_size_inclusive_one_tib_boundary(self):
        # A valid signature authenticates the metadata, but the schema must
        # still apply the same inclusive 1 TiB evidence-size ceiling in both
        # host-only readers. The bytes are metadata; no evidence file is read.
        for size in (0, 1, (1 << 40) - 1, 1 << 40, (1 << 40) + 1):
            with self.subTest(size=size):
                document = json.loads(self.approvals[0])
                statement = document["statement"]
                statement["review_evidence"][0]["size_bytes"] = size
                canonical = crypto.canonical_json_bytes(statement)
                preimage = (
                    binary.APPROVAL_DOMAIN
                    + len(canonical).to_bytes(8, "big")
                    + canonical
                )
                document["signature_base64"] = base64.b64encode(
                    self.author_private.sign(preimage)
                ).decode("ascii")
                approvals = [
                    crypto.canonical_json_bytes(document), self.approvals[1]
                ]
                allowed = 1 <= size <= 1 << 40
                if allowed:
                    self.assertTrue(
                        self.python_check(approvals)["cryptographic_validity"]
                    )
                else:
                    with self.assertRaises(binary.BinaryColdIntentError):
                        self.python_check(approvals)
                status, result = self.c_check(approvals)
                self.assertEqual(status == 0, allowed)
                self.assertEqual(result.execution_authorized, 0)

    def test_sliced_byte_corruption_never_accepts(self):
        original = self.approvals[0]
        for offset in range(0, len(original), max(1, len(original) // 120)):
            with self.subTest(offset=offset):
                changed = bytearray(original)
                changed[offset] ^= 1
                approvals = [bytes(changed), self.approvals[1]]
                with self.assertRaises(binary.BinaryColdIntentError):
                    self.python_check(approvals)
                self.assertNotEqual(self.c_check(approvals)[0], 0)

    def test_noncanonical_envelope_and_unhandled_unicode_fail_closed(self):
        pretty = json.dumps(json.loads(self.approvals[0]), indent=2).encode()
        escaped = self.approvals[0].replace(
            b"alice-cib1-trust", b"alice\\u002dcib1-trust"
        )
        for altered in (pretty, escaped, self.approvals[0] + b" "):
            with self.subTest(altered=altered[:60]):
                with self.assertRaises(binary.BinaryColdIntentError):
                    self.python_check([altered, self.approvals[1]])
                self.assertNotEqual(self.c_check([altered, self.approvals[1]])[0], 0)


if __name__ == "__main__":
    unittest.main()
