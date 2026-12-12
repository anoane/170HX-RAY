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
from typing import Any

import xray_crypto as crypto
from tests import test_cib1_host_admission as host
from tests.test_cib1_trust_docs import Snapshot
from tests.test_cib1_trust_rotation_host import RotationResult


class ContinuityResult(ctypes.Structure):
    _fields_ = [
        ("admission", host.Result),
        ("rotation", RotationResult),
        ("root_transition_consistent", ctypes.c_ubyte),
    ]


class Cib1HostContinuityTests(unittest.TestCase):
    library: ctypes.CDLL
    parse_document: Any  # Dynamic ctypes symbols with runtime-assigned signatures.
    admit_continuous: Any
    root_guard: Any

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
        cls.root_guard = cls.library.xray_td_root_transition_consistent
        cls.root_guard.argtypes = [
            ctypes.POINTER(Snapshot), ctypes.POINTER(Snapshot)
        ]
        cls.root_guard.restype = ctypes.c_int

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

    def candidate(self, *, epoch: int, backlink: Optional[str],
                  root_minimum: Optional[int] = None,
                  extra_policy: bool = False):
        keyset = copy.deepcopy(json.loads(self.helper.keyset_bytes))
        keyset["epoch"] = epoch
        keyset["previous_keyset_sha256"] = backlink
        if extra_policy:
            additional = copy.deepcopy(keyset["policies"][0])
            additional["policy_id"] = "extra-policy-v1"
            additional["policy_sha256"] = "8" * 64
            keyset["policies"].append(additional)
        keyset_bytes = crypto.canonical_json_bytes(keyset)
        root = copy.deepcopy(json.loads(self.helper.root_bytes))
        if root_minimum is not None:
            root["minimum_keyset_epoch"] = root_minimum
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
        self.assertEqual(result.root_transition_consistent, 1)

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
        self.assertEqual(result.root_transition_consistent, 1)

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

    def test_root_floor_downgrade_refuses_after_keyset_continuity(self) -> None:
        lowered = self.candidate(
            epoch=4,
            backlink=hashlib.sha256(self.helper.keyset_bytes).hexdigest(),
            root_minimum=0,
        )
        old_rc, old_result = self.helper.check(*lowered)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(lowered, self.prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.admission.trust_documents_valid, 1)
        self.assertEqual(result.rotation.continuity_valid, 1)
        self.assertEqual(result.root_transition_consistent, 0)
        self.assertEqual(result.admission.policy_document_match, 0)

    def test_added_policy_refuses_after_keyset_continuity(self) -> None:
        widened = self.candidate(
            epoch=4,
            backlink=hashlib.sha256(self.helper.keyset_bytes).hexdigest(),
            extra_policy=True,
        )
        old_rc, old_result = self.helper.check(*widened)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(widened, self.prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.admission.trust_documents_valid, 1)
        self.assertEqual(result.rotation.continuity_valid, 1)
        self.assertEqual(result.root_transition_consistent, 0)
        self.assertEqual(result.admission.policy_document_match, 0)

    def test_retained_key_cannot_drop_prior_revocation(self) -> None:
        prior_keyset = copy.deepcopy(json.loads(self.helper.keyset_bytes))
        prior_keyset["revocations"] = [{
            "key_id": self.helper.author["key_id"],
            "effective_utc": "2026-12-02T11:00:00+00:00",
            "reason": "compromised signing key",
        }]
        prior_bytes = crypto.canonical_json_bytes(prior_keyset)
        prior_root = copy.deepcopy(json.loads(self.helper.root_bytes))
        prior_root["trusted_keyset_sha256"] = hashlib.sha256(prior_bytes).hexdigest()
        prior = self.parse_prior(crypto.canonical_json_bytes(prior_root), prior_bytes)

        candidate_keyset = copy.deepcopy(prior_keyset)
        candidate_keyset["epoch"] = 4
        candidate_keyset["previous_keyset_sha256"] = hashlib.sha256(
            prior_bytes
        ).hexdigest()
        candidate_keyset["revocations"] = []
        candidate_bytes = crypto.canonical_json_bytes(candidate_keyset)
        candidate_root = copy.deepcopy(prior_root)
        candidate_root["trusted_keyset_sha256"] = hashlib.sha256(
            candidate_bytes
        ).hexdigest()
        specimen = self.helper.fixture(
            root_bytes=crypto.canonical_json_bytes(candidate_root),
            keyset_bytes=candidate_bytes,
        )

        # A fresh caller-pinned root and valid pair of signatures alone do not
        # justify resurrecting a previously revoked author in a rotation.
        old_rc, old_result = self.helper.check(*specimen)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(specimen, prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.rotation.continuity_valid, 1)
        self.assertEqual(result.root_transition_consistent, 0)
        self.assertEqual(result.admission.two_person_approvals_valid, 0)

    def test_revocation_effective_time_cannot_move_later(self) -> None:
        prior_keyset = copy.deepcopy(json.loads(self.helper.keyset_bytes))
        prior_keyset["revocations"] = [{
            "key_id": self.helper.author["key_id"],
            "effective_utc": "2026-12-03T00:00:00+00:00",
            "reason": "scheduled retirement",
        }]
        prior_bytes = crypto.canonical_json_bytes(prior_keyset)
        prior_root = copy.deepcopy(json.loads(self.helper.root_bytes))
        prior_root["trusted_keyset_sha256"] = hashlib.sha256(prior_bytes).hexdigest()
        prior = self.parse_prior(crypto.canonical_json_bytes(prior_root), prior_bytes)

        candidate_keyset = copy.deepcopy(prior_keyset)
        candidate_keyset["epoch"] = 4
        candidate_keyset["previous_keyset_sha256"] = hashlib.sha256(
            prior_bytes
        ).hexdigest()
        candidate_keyset["revocations"][0]["effective_utc"] = (
            "2026-12-04T00:00:00+00:00"
        )
        candidate_bytes = crypto.canonical_json_bytes(candidate_keyset)
        candidate_root = copy.deepcopy(prior_root)
        candidate_root["trusted_keyset_sha256"] = hashlib.sha256(
            candidate_bytes
        ).hexdigest()
        specimen = self.helper.fixture(
            root_bytes=crypto.canonical_json_bytes(candidate_root),
            keyset_bytes=candidate_bytes,
        )

        old_rc, old_result = self.helper.check(*specimen)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(specimen, prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.rotation.continuity_valid, 1)
        self.assertEqual(result.root_transition_consistent, 0)

        # An earlier effective time remains an allowed, stricter successor.
        candidate_keyset["revocations"][0]["effective_utc"] = (
            "2026-12-02T18:00:00+00:00"
        )
        earlier_bytes = crypto.canonical_json_bytes(candidate_keyset)
        candidate_root["trusted_keyset_sha256"] = hashlib.sha256(
            earlier_bytes
        ).hexdigest()
        earlier = self.parse_prior(
            crypto.canonical_json_bytes(candidate_root), earlier_bytes
        )
        self.assertEqual(
            self.root_guard(ctypes.byref(prior), ctypes.byref(earlier)), 0
        )

    def test_same_epoch_root_replacement_refuses(self) -> None:
        root = copy.deepcopy(json.loads(self.helper.root_bytes))
        root["expires_utc"] = "2028-12-01T00:00:00+00:00"
        replaced = self.helper.fixture(root_bytes=crypto.canonical_json_bytes(root))
        old_rc, old_result = self.helper.check(*replaced)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(replaced, self.prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.rotation.continuity_valid, 1)
        self.assertEqual(result.root_transition_consistent, 0)

    def test_root_fingerprint_change_requires_separate_handoff(self) -> None:
        candidate = self.candidate(
            epoch=4,
            backlink=hashlib.sha256(self.helper.keyset_bytes).hexdigest(),
        )
        root = copy.deepcopy(json.loads(candidate[1]))
        root["root_fingerprint"] = "e" * 64
        changed = self.helper.fixture(
            root_bytes=crypto.canonical_json_bytes(root),
            keyset_bytes=candidate[2],
        )
        old_rc, old_result = self.helper.check(*changed)
        self.assertEqual(old_rc, 0)
        self.assertEqual(old_result.two_person_approvals_valid, 1)
        rc, result = self.call(changed, self.prior)
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.rotation.continuity_valid, 1)
        self.assertEqual(result.root_transition_consistent, 0)

    def test_policy_reorder_and_monotone_floor_remain_representable(self) -> None:
        original_keyset = copy.deepcopy(json.loads(self.helper.keyset_bytes))
        extra = copy.deepcopy(original_keyset["policies"][0])
        extra["policy_id"] = "extra-policy-v1"
        extra["policy_sha256"] = "8" * 64
        original_keyset["policies"].append(extra)
        original_keyset_bytes = crypto.canonical_json_bytes(original_keyset)
        original_root = copy.deepcopy(json.loads(self.helper.root_bytes))
        original_root["trusted_keyset_sha256"] = hashlib.sha256(
            original_keyset_bytes
        ).hexdigest()
        prior = self.parse_prior(
            crypto.canonical_json_bytes(original_root), original_keyset_bytes
        )
        candidate_keyset = copy.deepcopy(original_keyset)
        candidate_keyset["epoch"] = 4
        candidate_keyset["previous_keyset_sha256"] = hashlib.sha256(
            original_keyset_bytes
        ).hexdigest()
        candidate_keyset["policies"].reverse()
        candidate_keyset_bytes = crypto.canonical_json_bytes(candidate_keyset)
        candidate_root = copy.deepcopy(original_root)
        candidate_root["minimum_keyset_epoch"] = 4
        candidate_root["trusted_keyset_sha256"] = hashlib.sha256(
            candidate_keyset_bytes
        ).hexdigest()
        successor = self.parse_prior(
            crypto.canonical_json_bytes(candidate_root), candidate_keyset_bytes
        )
        self.assertEqual(self.root_guard(ctypes.byref(prior), ctypes.byref(successor)), 0)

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
