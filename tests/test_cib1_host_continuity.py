# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Host-only composition of signed CIB1 admission with keyset continuity.

The retained snapshot, root pin, clock and cryptographic callbacks are test
inputs. These tests make no device call and grant no execution authority.
"""

from __future__ import annotations

import copy
import ctypes
import hashlib
import json
import unittest
from typing import Optional

import xray_crypto as crypto
from tests import test_cib1_host_admission as host
from tests.test_cib1_trust_docs import Snapshot
from tests.test_cib1_trust_rotation_host import RotationResult


class ContinuityResult(ctypes.Structure):
    _fields_ = [("admission", host.Result), ("rotation", RotationResult)]


class Cib1HostContinuityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        host.Cib1HostAdmissionTests.setUpClass()
        cls.library = host.Cib1HostAdmissionTests.library
        cls.parse_document = cls.library.xray_td_parse
        cls.parse_document.argtypes = [
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_uint64,
            host.HASH,
            ctypes.c_void_p,
            ctypes.POINTER(Snapshot),
        ]
        cls.parse_document.restype = ctypes.c_int
        cls.admit_continuous = cls.library.xray_cib1_host_admit_continuous
        cls.admit_continuous.argtypes = [
            ctypes.POINTER(host.Input),
            ctypes.POINTER(Snapshot),
            host.SHA2,
            ctypes.POINTER(host.Stream),
            host.HASH,
            host.VERIFY,
            ctypes.c_void_p,
            ctypes.POINTER(ContinuityResult),
        ]
        cls.admit_continuous.restype = ctypes.c_int

    @classmethod
    def tearDownClass(cls) -> None:
        host.Cib1HostAdmissionTests.tearDownClass()
        super().tearDownClass()

    def setUp(self) -> None:
        self.helper = host.Cib1HostAdmissionTests(
            "test_all_five_typed_kinds_accept_offline_only"
        )
        self.helper.setUp()
        self.prior = self.parse_prior(self.helper.root_bytes, self.helper.keyset_bytes)

    def parse_prior(self, root: bytes, keyset: bytes) -> Snapshot:
        root_buffer = ctypes.create_string_buffer(root)
        keyset_buffer = ctypes.create_string_buffer(keyset)
        pin = ctypes.create_string_buffer(hashlib.sha256(root).digest())
        snapshot = Snapshot()
        rc = self.parse_document(
            root_buffer,
            len(root),
            keyset_buffer,
            len(keyset),
            pin,
            host.NOW_TEXT.encode("ascii"),
            0,
            host._sha256,
            None,
            ctypes.byref(snapshot),
        )
        self.assertEqual(rc, 0)
        return snapshot

    def candidate(self, *, epoch: int, backlink: Optional[str]):
        keyset = copy.deepcopy(json.loads(self.helper.keyset_bytes))
        keyset["epoch"] = epoch
        keyset["previous_keyset_sha256"] = backlink
        keyset_bytes = crypto.canonical_json_bytes(keyset)
        root = copy.deepcopy(json.loads(self.helper.root_bytes))
        root["trusted_keyset_sha256"] = hashlib.sha256(keyset_bytes).hexdigest()
        root_bytes = crypto.canonical_json_bytes(root)
        return self.helper.fixture(root_bytes=root_bytes, keyset_bytes=keyset_bytes)

    def call(self, sample, prior: Optional[Snapshot]):
        artifact, root, keyset, approvals = sample
        pin = hashlib.sha256(root).digest()
        buffers = [
            ctypes.create_string_buffer(value)
            for value in (artifact, root, keyset, *approvals, pin)
        ]
        request = host.Input(
            ctypes.cast(buffers[0], ctypes.c_void_p),
            len(artifact),
            ctypes.cast(buffers[1], ctypes.c_void_p),
            len(root),
            ctypes.cast(buffers[2], ctypes.c_void_p),
            len(keyset),
            ctypes.cast(buffers[3], ctypes.c_void_p),
            len(approvals[0]),
            ctypes.cast(buffers[4], ctypes.c_void_p),
            len(approvals[1]),
            ctypes.cast(buffers[5], ctypes.c_void_p),
            host.NOW_TEXT.encode("ascii"),
            3,
        )
        result = ContinuityResult()
        result.admission.execution_authorized = 1
        result.rotation.execution_authorized = 1
        rc = self.admit_continuous(
            ctypes.byref(request),
            ctypes.byref(prior) if prior is not None else None,
            host._sha256_two,
            ctypes.byref(host.STREAM),
            host._sha256,
            host._ed25519,
            None,
            ctypes.byref(result),
        )
        self.assertEqual(result.admission.execution_authorized, 0)
        self.assertEqual(result.rotation.execution_authorized, 0)
        return rc, result

    def test_exact_replay_and_correct_one_step_rotation_pass_offline(self) -> None:
        same = self.helper.fixture()
        old_rc, old_result = self.helper.check(*same)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(same, self.prior)
        self.assertEqual(rc, 0)
        self.assertEqual(result.admission.two_person_approvals_valid, 1)
        self.assertEqual(result.rotation.continuity_valid, 1)
        self.assertEqual(result.rotation.advanced_one_epoch, 0)

        next_keyset = self.candidate(
            epoch=4,
            backlink=hashlib.sha256(self.helper.keyset_bytes).hexdigest(),
        )
        old_rc, old_result = self.helper.check(*next_keyset)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(next_keyset, self.prior)
        self.assertEqual(rc, 0)
        self.assertEqual(result.admission.two_person_approvals_valid, 1)
        self.assertEqual(result.rotation.advanced_one_epoch, 1)

    def test_wrong_backlink_fails_after_valid_root_but_before_approvals(self) -> None:
        specimen = self.candidate(epoch=4, backlink="0" * 64)
        old_rc, old_result = self.helper.check(*specimen)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)

        rc, result = self.call(specimen, self.prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.admission.structural_valid, 1)
        self.assertEqual(result.admission.trust_documents_valid, 1)
        self.assertEqual(result.rotation.continuity_valid, 0)
        self.assertEqual(result.admission.policy_document_match, 0)
        self.assertEqual(result.admission.two_person_approvals_valid, 0)

    def test_missing_prior_and_skipped_epoch_fail_closed(self) -> None:
        specimen = self.helper.fixture()
        old_rc, old_result = self.helper.check(*specimen)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(specimen, None)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.rotation.caller_supplied_prior, 0)
        self.assertEqual(result.admission.two_person_approvals_valid, 0)

        skipped = self.candidate(
            epoch=5,
            backlink=hashlib.sha256(self.helper.keyset_bytes).hexdigest(),
        )
        old_rc, old_result = self.helper.check(*skipped)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(skipped, self.prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.rotation.continuity_valid, 0)
        self.assertEqual(result.admission.trust_documents_valid, 1)

    def test_same_epoch_replacement_and_rollback_fail_closed(self) -> None:
        keyset = copy.deepcopy(json.loads(self.helper.keyset_bytes))
        keyset["expires_utc"] = "2028-12-01T00:00:00+00:00"
        keyset_bytes = crypto.canonical_json_bytes(keyset)
        root = copy.deepcopy(json.loads(self.helper.root_bytes))
        root["trusted_keyset_sha256"] = hashlib.sha256(keyset_bytes).hexdigest()
        replacement = self.helper.fixture(
            root_bytes=crypto.canonical_json_bytes(root),
            keyset_bytes=keyset_bytes,
        )
        old_rc, old_result = self.helper.check(*replacement)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(replacement, self.prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.rotation.continuity_valid, 0)

        advanced = self.candidate(
            epoch=4,
            backlink=hashlib.sha256(self.helper.keyset_bytes).hexdigest(),
        )
        future_prior = self.parse_prior(advanced[1], advanced[2])
        original = self.helper.fixture()
        old_rc, old_result = self.helper.check(*original)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(original, future_prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.rotation.continuity_valid, 0)


if __name__ == "__main__":
    unittest.main()
