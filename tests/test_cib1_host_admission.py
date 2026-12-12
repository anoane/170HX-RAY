# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Five-kind host-only composition of binary, root/keyset, and approvals.

Every root pin, clock, rollback floor, hash callback, and byte buffer is
caller-supplied. Neither this test nor the composed C model opens a device.
"""

from __future__ import annotations

import base64
import copy
import ctypes
import datetime
import hashlib
import json
import os
import platform
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

import xray_cold_intent_binary_v1 as binary
import xray_crypto as crypto
from tests.test_cib1_trust_binding import EVIDENCE, HASH, VERIFY, _ed25519, _sha256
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
NOW_TEXT = "2026-12-02T12:02:00+00:00"
NOW = datetime.datetime(2026, 12, 2, 12, 2, tzinfo=datetime.timezone.utc)


SHA2 = ctypes.CFUNCTYPE(
    ctypes.c_int,
    ctypes.c_void_p,
    ctypes.c_size_t,
    ctypes.c_void_p,
    ctypes.c_size_t,
    ctypes.c_void_p,
    ctypes.c_void_p,
)
BEGIN = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)
UPDATE = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t
)
FINISH = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
_active_stream = None


@SHA2
def _sha256_two(a, a_len, b, b_len, out, _context):
    first = ctypes.string_at(a, a_len) if a_len else b""
    second = ctypes.string_at(b, b_len) if b_len else b""
    ctypes.memmove(out, hashlib.sha256(first + second).digest(), 32)
    return 0


@BEGIN
def _stream_begin(_context):
    global _active_stream
    _active_stream = hashlib.sha256()
    return 0


@UPDATE
def _stream_update(_context, data, length):
    stream = _active_stream
    if stream is None:
        return -1
    stream.update(ctypes.string_at(data, length))
    return 0


@FINISH
def _stream_finish(_context, out):
    stream = _active_stream
    if stream is None:
        return -1
    ctypes.memmove(out, stream.digest(), 32)
    return 0


class Stream(ctypes.Structure):
    _fields_ = [("begin", BEGIN), ("update", UPDATE), ("finish", FINISH)]


STREAM = Stream(_stream_begin, _stream_update, _stream_finish)


class Input(ctypes.Structure):
    _fields_ = [
        ("binary", ctypes.c_void_p),
        ("binary_bytes", ctypes.c_size_t),
        ("root", ctypes.c_void_p),
        ("root_bytes", ctypes.c_size_t),
        ("keyset", ctypes.c_void_p),
        ("keyset_bytes", ctypes.c_size_t),
        ("approval_first", ctypes.c_void_p),
        ("approval_first_bytes", ctypes.c_size_t),
        ("approval_second", ctypes.c_void_p),
        ("approval_second_bytes", ctypes.c_size_t),
        ("pinned_root_sha256", ctypes.c_void_p),
        ("now_utc", ctypes.c_char_p),
        ("previously_seen_epoch", ctypes.c_uint64),
    ]


class Result(ctypes.Structure):
    _fields_ = [
        ("structural_valid", ctypes.c_ubyte),
        ("trust_documents_valid", ctypes.c_ubyte),
        ("policy_document_match", ctypes.c_ubyte),
        ("two_person_approvals_valid", ctypes.c_ubyte),
        ("caller_supplied_trust_inputs", ctypes.c_ubyte),
        ("execution_authorized", ctypes.c_ubyte),
        ("eligible_author_pairs_checked", ctypes.c_uint),
    ]


def _approval(private, key, role, binary_bytes):
    statement = binary.make_approval_statement(
        binary_bytes,
        role,
        key["principal_id"],
        key["key_id"],
        "2026-12-02T10:00:00+00:00",
        "2026-12-03T08:00:00+00:00",
        EVIDENCE,
    )
    signature = private.sign(binary.approval_signing_preimage(statement))
    return crypto.canonical_json_bytes(
        binary.assemble_detached_approval(statement, signature)
    )


class Cib1HostAdmissionTests(unittest.TestCase):
    temporary: tempfile.TemporaryDirectory[str]
    library: ctypes.CDLL
    admit: Any  # Dynamic ctypes symbol with runtime-assigned signature.

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        suffix = ".dylib" if platform.system() == "Darwin" else ".so"
        shared = "-dynamiclib" if platform.system() == "Darwin" else "-shared"
        library_path = Path(cls.temporary.name) / ("libadmit" + suffix)
        sanitizer = os.environ.get("XRAY_ADMISSION_SANITIZERS", "")
        if sanitizer and sanitizer not in {"address", "undefined", "address,undefined"}:
            raise ValueError("unsupported host admission sanitizer selection")
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                "-fPIC",
                shared,
                *(
                    ["-fsanitize=" + sanitizer, "-fno-sanitize-recover=all"]
                    if sanitizer
                    else []
                ),
                "-DXRAY_CIB1_HOST_TEST",
                "-DXRAY_CIB1_TRUST_HOST_TEST",
                "-DXRAY_TRUST_DOCS_HOST_TEST",
                *(
                    str(KERNEL / name)
                    for name in (
                        "170hx_xray_cib1.c",
                        "170hx_xray_trust_docs.c",
                        "170hx_xray_cib1_trust.c",
                        "170hx_xray_trust_rotation_host.c",
                        "170hx_xray_cib1_host_admission.c",
                    )
                ),
                "-o",
                str(library_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        cls.library = ctypes.CDLL(str(library_path))
        cls.admit = cls.library.xray_cib1_host_admit
        cls.admit.argtypes = [
            ctypes.POINTER(Input),
            SHA2,
            ctypes.POINTER(Stream),
            HASH,
            VERIFY,
            ctypes.c_void_p,
            ctypes.POINTER(Result),
        ]
        cls.admit.restype = ctypes.c_int

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.source = intent_fixture(ff_plan())
        self.author_private, self.author = key_material("admit-alice", ("author",))
        self.reviewer_private, self.reviewer = key_material(
            "admit-bob", ("independent-reviewer",)
        )
        self.root_bytes, self.keyset_bytes = trust_documents(
            [self.author, self.reviewer]
        )

    def fixture(self, *, source=None, root_bytes=None, keyset_bytes=None):
        source = self.source if source is None else source
        artifact = binary.encode_binary_intent(crypto.canonical_json_bytes(source))
        approvals = (
            _approval(self.author_private, self.author, "author", artifact),
            _approval(
                self.reviewer_private,
                self.reviewer,
                "independent-reviewer",
                artifact,
            ),
        )
        return (
            artifact,
            self.root_bytes if root_bytes is None else root_bytes,
            self.keyset_bytes if keyset_bytes is None else keyset_bytes,
            approvals,
        )

    def check(
        self,
        artifact,
        root_bytes,
        keyset_bytes,
        approvals,
        *,
        pin=None,
        now=NOW_TEXT,
        seen_epoch=3,
    ):
        pin = pin if pin is not None else hashlib.sha256(root_bytes).digest()
        buffers = [
            ctypes.create_string_buffer(value)
            for value in (artifact, root_bytes, keyset_bytes, *approvals, pin)
        ]
        inputs = Input(
            ctypes.cast(buffers[0], ctypes.c_void_p),
            len(artifact),
            ctypes.cast(buffers[1], ctypes.c_void_p),
            len(root_bytes),
            ctypes.cast(buffers[2], ctypes.c_void_p),
            len(keyset_bytes),
            ctypes.cast(buffers[3], ctypes.c_void_p),
            len(approvals[0]),
            ctypes.cast(buffers[4], ctypes.c_void_p),
            len(approvals[1]),
            ctypes.cast(buffers[5], ctypes.c_void_p),
            now.encode(),
            seen_epoch,
        )
        result = Result()
        rc = self.admit(
            ctypes.byref(inputs),
            _sha256_two,
            ctypes.byref(STREAM),
            _sha256,
            _ed25519,
            None,
            ctypes.byref(result),
        )
        self.assertEqual(result.caller_supplied_trust_inputs, 1)
        self.assertEqual(result.execution_authorized, 0)
        return rc, result

    def assert_python_accepts(self, artifact, root_bytes, keyset_bytes, approvals):
        verdict = binary.verify_approved_binary(
            artifact,
            approvals,
            root_bytes,
            keyset_bytes,
            hashlib.sha256(root_bytes).hexdigest(),
            now=NOW,
            minimum_seen_epoch=3,
        )
        self.assertFalse(verdict["execution_authorized"])

    def assert_python_rejects(self, artifact, root_bytes, keyset_bytes, approvals):
        with self.assertRaises(binary.BinaryColdIntentError):
            binary.verify_approved_binary(
                artifact,
                approvals,
                root_bytes,
                keyset_bytes,
                hashlib.sha256(root_bytes).hexdigest(),
                now=NOW,
                minimum_seen_epoch=3,
            )

    def test_all_five_typed_kinds_accept_offline_only(self):
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            with self.subTest(factory=factory.__name__):
                sample = self.fixture(source=intent_fixture(factory()))
                self.assert_python_accepts(*sample)
                rc, result = self.check(*sample)
                self.assertEqual(rc, 0)
                self.assertEqual(
                    (
                        result.structural_valid,
                        result.trust_documents_valid,
                        result.policy_document_match,
                        result.two_person_approvals_valid,
                    ),
                    (1, 1, 1, 1),
                )
                self.assertEqual(result.eligible_author_pairs_checked, 1)

    def test_equivalent_utc_spellings_match_python_across_five_kinds(self):
        # The structural C reader already accepted these source instants;
        # the composed host path previously refused any length other than
        # YYYY-MM-DDTHH:MM:SS+00:00 before it reached policy matching.
        variants = (
            {"created_utc": "2026-12-02T09:00:00Z"},
            {"created_utc": "20261202T100000+0100"},
            {"created_utc": "2026-12-01T22:00:00-11:00"},
            {"created_utc": "2026-W49-3T09:00:00.250000Z"},
            {
                "validity.not_before_utc": "2026-12-02T10:00:00+01:00",
                "validity.expires_utc": "2026-12-03T10:00:00+01:00",
            },
        )
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            for changes in variants:
                with self.subTest(factory=factory.__name__, changes=changes):
                    source = intent_fixture(factory())
                    for path, replacement in changes.items():
                        if path.startswith("validity."):
                            source["validity"][path.split(".", 1)[1]] = replacement
                        else:
                            source[path] = replacement
                    sample = self.fixture(source=source)
                    self.assert_python_accepts(*sample)
                    rc, result = self.check(*sample)
                    self.assertEqual(rc, 0)
                    self.assertEqual(result.two_person_approvals_valid, 1)

    def test_zero_offset_trust_documents_and_signed_approvals_compose(self):
        artifact, root_bytes, keyset_bytes, _ = self.fixture()
        root = json.loads(root_bytes)
        keyset = json.loads(keyset_bytes)
        root["valid_from_utc"] = "2026-12-01T00:00:00Z"
        root["expires_utc"] = "2027-12-01T00:00:00-0000"
        keyset["valid_from_utc"] = "2026-12-01T00:00:00+00"
        keyset["expires_utc"] = "2027-12-01T00:00:00Z"
        for key in keyset["keys"]:
            key["not_before_utc"] = "2026-12-01T00:00:00-00"
            key["expires_utc"] = "2027-12-01T00:00:00+0000"
        keyset_bytes = crypto.canonical_json_bytes(keyset)
        root["trusted_keyset_sha256"] = crypto.sha256_hex(keyset_bytes)
        root_bytes = crypto.canonical_json_bytes(root)
        approvals = []
        for private, key, role in (
            (self.author_private, self.author, "author"),
            (self.reviewer_private, self.reviewer, "independent-reviewer"),
        ):
            statement = binary.make_approval_statement(
                artifact,
                role,
                key["principal_id"],
                key["key_id"],
                "2026-12-02T10:00:00Z",
                "2026-12-03T08:00:00-00:00",
                EVIDENCE,
            )
            signature = private.sign(binary.approval_signing_preimage(statement))
            approvals.append(
                crypto.canonical_json_bytes(
                    binary.assemble_detached_approval(statement, signature)
                )
            )
        sample = artifact, root_bytes, keyset_bytes, tuple(approvals)
        self.assert_python_accepts(*sample)
        rc, result = self.check(*sample, now="2026-12-02T12:02:00Z")
        self.assertEqual(rc, 0)
        self.assertEqual(result.two_person_approvals_valid, 1)
        self.assertEqual(result.execution_authorized, 0)

    def test_binary_encoder_refuses_non_cib1_timezone_second_spelling(self):
        for path, replacement in (
            (("created_utc",), "2026-12-02T10:00+010000"),
            (("target", "state", "captured_utc"), "2026-12-02T09:59+010000"),
            (("validity", "not_before_utc"), "2026-12-02T10:00+010000"),
            (("validity", "expires_utc"), "2026-12-03T10:00+010000"),
        ):
            with self.subTest(path=path):
                source = copy.deepcopy(self.source)
                cursor = source
                for key in path[:-1]:
                    cursor = cursor[key]
                cursor[path[-1]] = replacement
                with self.assertRaisesRegex(
                    binary.BinaryColdIntentError, "CIB1 UTC timestamp|ISO-8601"
                ):
                    binary.encode_binary_intent(crypto.canonical_json_bytes(source))

    def test_fractional_creation_cannot_round_down_past_approval(self):
        source = copy.deepcopy(self.source)
        source["created_utc"] = "2026-12-02T10:00:00.000001Z"
        source["target"]["state"]["captured_utc"] = "2026-12-02T09:59:30Z"
        artifact = binary.encode_binary_intent(crypto.canonical_json_bytes(source))
        approvals = []
        timely_approvals = []
        for private, key, role in (
            (self.author_private, self.author, "author"),
            (self.reviewer_private, self.reviewer, "independent-reviewer"),
        ):
            statement = binary.make_approval_statement(
                artifact,
                role,
                key["principal_id"],
                key["key_id"],
                "2026-12-02T10:00:01+00:00",
                "2026-12-03T08:00:00+00:00",
                EVIDENCE,
            )
            timely_signature = private.sign(binary.approval_signing_preimage(statement))
            timely_approvals.append(
                crypto.canonical_json_bytes(
                    binary.assemble_detached_approval(statement, timely_signature)
                )
            )
            # Re-sign a statement that claims a full second too early. The
            # signature is real; the chronology must independently refuse.
            statement["signed_at_utc"] = "2026-12-02T10:00:00+00:00"
            signature = private.sign(binary.approval_signing_preimage(statement))
            approvals.append(
                crypto.canonical_json_bytes(
                    binary.assemble_detached_approval(statement, signature)
                )
            )
        timely = artifact, self.root_bytes, self.keyset_bytes, tuple(timely_approvals)
        self.assert_python_accepts(*timely)
        rc, result = self.check(*timely)
        self.assertEqual(rc, 0)
        self.assertEqual(result.two_person_approvals_valid, 1)
        sample = artifact, self.root_bytes, self.keyset_bytes, tuple(approvals)
        self.assert_python_rejects(*sample)
        rc, result = self.check(*sample)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.structural_valid, 1)
        self.assertEqual(result.policy_document_match, 1)
        self.assertEqual(result.two_person_approvals_valid, 0)

    def test_reordered_approvals_are_independent(self):
        artifact, root, keyset, approvals = self.fixture()
        self.assert_python_accepts(artifact, root, keyset, approvals[::-1])
        rc, result = self.check(artifact, root, keyset, approvals[::-1])
        self.assertEqual(rc, 0)
        self.assertEqual(result.two_person_approvals_valid, 1)

    def test_caller_supplied_root_pin_and_epoch_refuse(self):
        artifact, root, keyset, approvals = self.fixture()
        rc, result = self.check(artifact, root, keyset, approvals, pin=b"\0" * 32)
        self.assertNotEqual(rc, 0)
        self.assertEqual(
            (result.structural_valid, result.trust_documents_valid), (1, 0)
        )
        rc, result = self.check(artifact, root, keyset, approvals, seen_epoch=4)
        self.assertNotEqual(rc, 0)
        self.assertEqual(
            (result.structural_valid, result.trust_documents_valid), (1, 0)
        )

    def test_mutated_binary_and_approval_refuse(self):
        artifact, root, keyset, approvals = self.fixture()
        damaged = bytearray(artifact)
        damaged[-1] ^= 1
        rc, result = self.check(bytes(damaged), root, keyset, approvals)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.structural_valid, 0)
        approval = json.loads(approvals[0])
        approval["statement"]["campaign_id"] = "forged-campaign"
        modified = crypto.canonical_json_bytes(approval)
        rc, result = self.check(artifact, root, keyset, (modified, approvals[1]))
        self.assertNotEqual(rc, 0)
        self.assertEqual(
            (
                result.structural_valid,
                result.trust_documents_valid,
                result.policy_document_match,
                result.two_person_approvals_valid,
            ),
            (1, 1, 1, 0),
        )

    def test_signed_policy_and_campaign_bind_to_binary(self):
        artifact, root, keyset, approvals = self.fixture()
        altered = copy.deepcopy(self.source)
        altered["authorization_policy"]["policy_id"] = "unknown-policy"
        candidate = self.fixture(source=altered)
        self.assert_python_rejects(*candidate)
        rc, result = self.check(*candidate)
        self.assertNotEqual(rc, 0)
        self.assertEqual(
            (
                result.structural_valid,
                result.trust_documents_valid,
                result.policy_document_match,
            ),
            (1, 1, 0),
        )
        altered = copy.deepcopy(self.source)
        altered["campaign"]["campaign_id"] = "new-campaign"
        altered["glitch_constraints"]["campaign_id"] = "new-campaign"
        candidate = self.fixture(source=altered)
        # Fresh approvals for this candidate are accepted by both models.
        self.assert_python_accepts(*candidate)
        rc, result = self.check(*candidate)
        self.assertEqual(rc, 0)
        self.assertEqual(result.two_person_approvals_valid, 1)
        # The old approvals are still valid signatures over the old bytes,
        # but cannot authorize this new campaign's binary domain.
        rc, result = self.check(candidate[0], root, keyset, approvals)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.two_person_approvals_valid, 0)

    def test_revoked_author_and_policy_digest_refuse(self):
        artifact, root, keyset, approvals = self.fixture()
        revoked_root, revoked_keyset = trust_documents(
            [self.author, self.reviewer],
            revocations=[
                {
                    "key_id": self.author["key_id"],
                    "effective_utc": NOW_TEXT,
                    "reason": "test rotation",
                }
            ],
        )
        self.assert_python_rejects(artifact, revoked_root, revoked_keyset, approvals)
        rc, result = self.check(artifact, revoked_root, revoked_keyset, approvals)
        self.assertNotEqual(rc, 0)
        self.assertEqual(
            (
                result.structural_valid,
                result.trust_documents_valid,
                result.policy_document_match,
                result.two_person_approvals_valid,
            ),
            (1, 1, 1, 0),
        )
        changed_keyset = json.loads(keyset)
        changed_keyset["policies"][0]["policy_sha256"] = "0" * 64
        changed_keyset_bytes = crypto.canonical_json_bytes(changed_keyset)
        changed_root = json.loads(root)
        changed_root["trusted_keyset_sha256"] = hashlib.sha256(
            changed_keyset_bytes
        ).hexdigest()
        changed_root_bytes = crypto.canonical_json_bytes(changed_root)
        self.assert_python_rejects(
            artifact, changed_root_bytes, changed_keyset_bytes, approvals
        )
        rc, result = self.check(
            artifact, changed_root_bytes, changed_keyset_bytes, approvals
        )
        self.assertNotEqual(rc, 0)
        self.assertEqual(
            (
                result.structural_valid,
                result.trust_documents_valid,
                result.policy_document_match,
            ),
            (1, 1, 0),
        )

    def test_signed_minimum_epoch_and_future_validity_refuse(self):
        altered = copy.deepcopy(self.source)
        altered["authorization_policy"]["minimum_trust_epoch"] = 4
        candidate = self.fixture(source=altered)
        self.assert_python_rejects(*candidate)
        rc, result = self.check(*candidate)
        self.assertNotEqual(rc, 0)
        self.assertEqual(
            (
                result.structural_valid,
                result.trust_documents_valid,
                result.policy_document_match,
            ),
            (1, 1, 0),
        )

        altered = copy.deepcopy(self.source)
        altered["validity"]["not_before_utc"] = "2026-12-03T00:00:00+00:00"
        candidate = self.fixture(source=altered)
        self.assert_python_rejects(*candidate)
        rc, result = self.check(*candidate)
        self.assertNotEqual(rc, 0)
        self.assertEqual(
            (
                result.structural_valid,
                result.trust_documents_valid,
                result.policy_document_match,
                result.two_person_approvals_valid,
            ),
            (1, 1, 1, 0),
        )

    def test_multi_key_keyset_selects_exact_approved_pair(self):
        _extra_private, extra = key_material("admit-carol", ("independent-reviewer",))
        root, keyset = trust_documents([self.author, extra, self.reviewer])
        sample = self.fixture(root_bytes=root, keyset_bytes=keyset)
        self.assert_python_accepts(*sample)
        rc, result = self.check(*sample)
        self.assertEqual(rc, 0)
        self.assertEqual(result.two_person_approvals_valid, 1)
        self.assertEqual(result.eligible_author_pairs_checked, 2)

    def test_table_driven_signed_field_changes_require_fresh_approvals(self):
        original_artifact, _root, _keyset, old_approvals = self.fixture()
        cases = (
            "trust_domain",
            "policy_id",
            "policy_sha256",
            "minimum_trust_epoch",
            "campaign_id",
            "epoch_index",
            "transaction_kind",
            "created_utc",
            "not_before_utc",
            "expires_utc",
        )
        for field in cases:
            with self.subTest(field=field):
                altered = (
                    intent_fixture(fpf_plan())
                    if field == "transaction_kind"
                    else copy.deepcopy(self.source)
                )
                root_obj = json.loads(self.root_bytes)
                keyset_obj = json.loads(self.keyset_bytes)
                policy = altered["authorization_policy"]
                if field == "trust_domain":
                    policy[field] = "xray-test-2"
                    root_obj[field] = policy[field]
                    keyset_obj[field] = policy[field]
                elif field == "policy_id":
                    policy[field] = "two-person-v2"
                    keyset_obj["policies"][0][field] = policy[field]
                elif field == "policy_sha256":
                    policy[field] = "8" * 64
                    keyset_obj["policies"][0][field] = policy[field]
                elif field == "minimum_trust_epoch":
                    policy[field] = 4
                    keyset_obj["epoch"] = 4
                elif field == "campaign_id":
                    altered["campaign"][field] = "new-campaign"
                    altered["glitch_constraints"][field] = "new-campaign"
                elif field == "epoch_index":
                    altered["campaign"][field] = 1
                    altered["campaign"]["prior_cold_receipt_sha256"] = "b" * 64
                elif field == "created_utc":
                    altered[field] = "2026-12-02T09:01:00+00:00"
                elif field == "not_before_utc":
                    altered["validity"][field] = "2026-12-02T09:30:00+00:00"
                elif field == "expires_utc":
                    altered["validity"][field] = "2026-12-03T08:30:00+00:00"
                keyset_bytes = crypto.canonical_json_bytes(keyset_obj)
                root_obj["trusted_keyset_sha256"] = hashlib.sha256(
                    keyset_bytes
                ).hexdigest()
                root_bytes = crypto.canonical_json_bytes(root_obj)
                sample = self.fixture(
                    source=altered,
                    root_bytes=root_bytes,
                    keyset_bytes=keyset_bytes,
                )
                artifact, root, keyset, fresh_approvals = sample
                self.assertNotEqual(artifact, original_artifact)
                self.assert_python_accepts(*sample)
                rc, result = self.check(*sample)
                self.assertEqual(rc, 0)
                self.assertEqual(result.two_person_approvals_valid, 1)
                self.assert_python_rejects(artifact, root, keyset, old_approvals)
                rc, result = self.check(artifact, root, keyset, old_approvals)
                self.assertNotEqual(rc, 0)
                self.assertEqual(result.structural_valid, 1)
                self.assertEqual(result.trust_documents_valid, 1)
                self.assertEqual(result.policy_document_match, 1)
                self.assertEqual(result.two_person_approvals_valid, 0)

    def test_resigned_statement_source_hash_mismatch_refuses(self):
        artifact, root, keyset, approvals = self.fixture()
        forged = json.loads(approvals[0])
        forged["statement"]["source_intent_sha256"] = "0" * 64
        forged["signature_base64"] = base64.b64encode(
            self.author_private.sign(
                binary.approval_signing_preimage(forged["statement"])
            )
        ).decode("ascii")
        changed_approvals = (
            crypto.canonical_json_bytes(forged),
            approvals[1],
        )
        self.assert_python_rejects(artifact, root, keyset, changed_approvals)
        rc, result = self.check(artifact, root, keyset, changed_approvals)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.policy_document_match, 1)
        self.assertEqual(result.two_person_approvals_valid, 0)


if __name__ == "__main__":
    unittest.main()
