# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded host-only rotation continuity cases; no authority or device I/O."""

from __future__ import annotations

import copy
import ctypes
import datetime
import hashlib
import os
import platform
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

import xray_crypto as crypto
from tests.test_cib1_trust_docs import HASH, Snapshot, _sha256
from tests.test_native_plan_auth import key_material, trust_documents

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"
NOW = b"2026-12-02T12:00:00+00:00"


class RotationResult(ctypes.Structure):
    _fields_ = [
        ("retained_epoch", ctypes.c_uint64),
        ("candidate_epoch", ctypes.c_uint64),
        ("retained_keyset_sha256", ctypes.c_ubyte * 32),
        ("candidate_keyset_sha256", ctypes.c_ubyte * 32),
        ("continuity_valid", ctypes.c_ubyte),
        ("advanced_one_epoch", ctypes.c_ubyte),
        ("caller_supplied_prior", ctypes.c_ubyte),
        ("execution_authorized", ctypes.c_ubyte),
    ]


class HostRotationTests(unittest.TestCase):
    temporary: tempfile.TemporaryDirectory[str]
    library: ctypes.CDLL
    parse_document: Any  # Dynamic ctypes symbol with runtime-assigned signature.
    check_rotation: Any
    rotation_scope: Any

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        suffix = ".dylib" if platform.system() == "Darwin" else ".so"
        shared = "-dynamiclib" if platform.system() == "Darwin" else "-shared"
        library_path = Path(cls.temporary.name) / ("librotation" + suffix)
        sanitizer = os.environ.get("XRAY_ROTATION_SANITIZERS", "")
        if sanitizer and sanitizer != "undefined":
            raise ValueError("unsupported trust rotation sanitizer selection")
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
                    ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
                    if sanitizer
                    else []
                ),
                "-DXRAY_TRUST_DOCS_HOST_TEST",
                str(KERNEL / "170hx_xray_trust_docs.c"),
                str(KERNEL / "170hx_xray_trust_rotation_host.c"),
                "-o",
                str(library_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        cls.library = ctypes.CDLL(str(library_path))
        cls.parse_document = cls.library.xray_td_parse
        cls.parse_document.argtypes = [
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
        cls.parse_document.restype = ctypes.c_int
        cls.check_rotation = cls.library.xray_td_rotation_check
        cls.check_rotation.argtypes = [
            ctypes.POINTER(Snapshot),
            ctypes.POINTER(Snapshot),
            ctypes.POINTER(RotationResult),
        ]
        cls.check_rotation.restype = ctypes.c_int
        cls.rotation_scope = cls.library.xray_td_rotation_scope
        cls.rotation_scope.argtypes = [ctypes.POINTER(RotationResult)]
        cls.rotation_scope.restype = ctypes.c_char_p

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        _, author = key_material("rotation-author", ("author",))
        _, reviewer = key_material("rotation-reviewer", ("independent-reviewer",))
        root_bytes, keyset_bytes = trust_documents([author, reviewer])
        self.root = crypto.load_canonical_json(root_bytes)
        self.keyset = crypto.load_canonical_json(keyset_bytes)
        self.retained = self.parse(self.root, self.keyset)

    def parse(self, root, keyset):
        root_bytes = crypto.canonical_json_bytes(root)
        keyset_bytes = crypto.canonical_json_bytes(keyset)
        root_buffer = ctypes.create_string_buffer(root_bytes)
        keyset_buffer = ctypes.create_string_buffer(keyset_bytes)
        pin = ctypes.create_string_buffer(hashlib.sha256(root_bytes).digest())
        result = Snapshot()
        rc = self.parse_document(
            root_buffer,
            len(root_bytes),
            keyset_buffer,
            len(keyset_bytes),
            pin,
            NOW,
            0,
            _sha256,
            None,
            ctypes.byref(result),
        )
        self.assertEqual(rc, 0)
        return result

    def candidate(self, *, epoch=4, backlink=True, domain=None, policy=None):
        keyset = copy.deepcopy(self.keyset)
        keyset["epoch"] = epoch
        keyset["previous_keyset_sha256"] = (
            crypto.sha256_hex(crypto.canonical_json_bytes(self.keyset))
            if backlink is True
            else backlink
        )
        if domain is not None:
            keyset["trust_domain"] = domain
        if policy is not None:
            keyset["policies"][0]["policy_sha256"] = policy
        root = copy.deepcopy(self.root)
        root["trust_domain"] = keyset["trust_domain"]
        root["trusted_keyset_sha256"] = crypto.sha256_hex(
            crypto.canonical_json_bytes(keyset)
        )
        return self.parse(root, keyset)

    def check(self, retained, candidate, *, accepted, advanced=False):
        result = RotationResult()
        rc = self.check_rotation(
            ctypes.byref(retained),
            ctypes.byref(candidate),
            ctypes.byref(result),
        )
        self.assertEqual(rc == 0, accepted)
        self.assertEqual(result.caller_supplied_prior, 1)
        self.assertEqual(result.execution_authorized, 0)
        self.assertEqual(result.continuity_valid, int(accepted))
        self.assertEqual(result.advanced_one_epoch, int(accepted and advanced))
        return result

    def test_exact_replay_and_one_step_backlink(self):
        same = self.parse(self.root, self.keyset)
        self.check(self.retained, same, accepted=True)
        next_snapshot = self.candidate()
        result = self.check(self.retained, next_snapshot, accepted=True, advanced=True)
        self.assertEqual((result.retained_epoch, result.candidate_epoch), (3, 4))
        self.assertEqual(
            bytes(result.retained_keyset_sha256),
            hashlib.sha256(crypto.canonical_json_bytes(self.keyset)).digest(),
        )
        self.assertEqual(
            self.rotation_scope(ctypes.byref(result)),
            b"keyset-only;root-transition-unverified",
        )

    def test_new_caller_pinned_root_does_not_upgrade_keyset_continuity(self):
        changed_root = copy.deepcopy(self.root)
        changed_root["minimum_keyset_epoch"] = 0
        candidate = self.parse(changed_root, self.keyset)
        self.assertNotEqual(
            bytes(self.retained.root_sha256), bytes(candidate.root_sha256)
        )
        self.assertEqual(
            bytes(self.retained.keyset_sha256), bytes(candidate.keyset_sha256)
        )
        result = self.check(self.retained, candidate, accepted=True)
        self.assertEqual(result.execution_authorized, 0)
        self.assertEqual(
            self.rotation_scope(ctypes.byref(result)),
            b"keyset-only;root-transition-unverified",
        )

    def test_tampered_prior_digest_and_same_epoch_replacement(self):
        next_snapshot = self.candidate()
        forged_prior = Snapshot.from_buffer_copy(bytes(self.retained))
        forged_prior.keyset_sha256[0] ^= 1
        self.check(forged_prior, next_snapshot, accepted=False)
        replacement = self.candidate(epoch=3, policy="8" * 64, backlink=None)
        self.check(self.retained, replacement, accepted=False)

    def test_missing_and_wrong_backlink_refuse(self):
        self.check(self.retained, self.candidate(backlink=None), accepted=False)
        self.check(self.retained, self.candidate(backlink="0" * 64), accepted=False)

    def test_existing_python_trust_status_does_not_check_backlink(self):
        keyset = copy.deepcopy(self.keyset)
        keyset["epoch"] = 4
        keyset["previous_keyset_sha256"] = "0" * 64
        keyset_bytes = crypto.canonical_json_bytes(keyset)
        root = copy.deepcopy(self.root)
        root["trusted_keyset_sha256"] = crypto.sha256_hex(keyset_bytes)
        root_bytes = crypto.canonical_json_bytes(root)
        status = crypto.trust_status(
            root_bytes,
            keyset_bytes,
            crypto.sha256_hex(root_bytes),
            now=datetime.datetime.fromisoformat(NOW.decode("ascii")),
            minimum_seen_epoch=3,
        )
        self.assertEqual(status["status"], "PASS")
        candidate = self.parse(root, keyset)
        self.check(self.retained, candidate, accepted=False)

    def test_intermediate_snapshot_closes_two_step_chain(self):
        epoch4_keyset = copy.deepcopy(self.keyset)
        epoch4_keyset["epoch"] = 4
        epoch4_keyset["previous_keyset_sha256"] = crypto.sha256_hex(
            crypto.canonical_json_bytes(self.keyset)
        )
        epoch4_root = copy.deepcopy(self.root)
        epoch4_root["trusted_keyset_sha256"] = crypto.sha256_hex(
            crypto.canonical_json_bytes(epoch4_keyset)
        )
        epoch4 = self.parse(epoch4_root, epoch4_keyset)
        epoch5_keyset = copy.deepcopy(epoch4_keyset)
        epoch5_keyset["epoch"] = 5
        epoch5_keyset["previous_keyset_sha256"] = crypto.sha256_hex(
            crypto.canonical_json_bytes(epoch4_keyset)
        )
        epoch5_root = copy.deepcopy(self.root)
        epoch5_root["trusted_keyset_sha256"] = crypto.sha256_hex(
            crypto.canonical_json_bytes(epoch5_keyset)
        )
        epoch5 = self.parse(epoch5_root, epoch5_keyset)
        self.check(self.retained, epoch4, accepted=True, advanced=True)
        self.check(epoch4, epoch5, accepted=True, advanced=True)
        self.check(self.retained, epoch5, accepted=False)

    def test_skipped_epoch_rollback_and_domain_change_refuse(self):
        self.check(self.retained, self.candidate(epoch=5), accepted=False)
        advanced = self.candidate()
        self.check(advanced, self.retained, accepted=False)
        self.check(self.retained, self.candidate(domain="other-domain"), accepted=False)

    def test_null_prior_refuses_without_authority(self):
        result = RotationResult()
        result.continuity_valid = 1
        result.execution_authorized = 1
        candidate = self.candidate()
        rc = self.check_rotation(None, ctypes.byref(candidate), ctypes.byref(result))
        self.assertNotEqual(rc, 0)
        self.assertEqual(result.continuity_valid, 0)
        self.assertEqual(result.execution_authorized, 0)
        self.assertEqual(result.caller_supplied_prior, 0)
        self.assertEqual(
            self.rotation_scope(ctypes.byref(result)), b"no-keyset-continuity"
        )

    def test_noncanonical_snapshot_domain_refuses(self):
        candidate = self.candidate()
        forged_prior = Snapshot.from_buffer_copy(bytes(self.retained))
        domain_offset = Snapshot.trust_domain.offset
        raw = bytearray(bytes(forged_prior))
        nul = raw.index(0, domain_offset, domain_offset + 97)
        raw[nul + 1] = ord("X")
        forged_prior = Snapshot.from_buffer_copy(raw)
        self.check(forged_prior, candidate, accepted=False)


if __name__ == "__main__":
    unittest.main()
