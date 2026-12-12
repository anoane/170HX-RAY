# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline binary grammar, detached approval, and mutation tests."""

import copy
import datetime
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import xray_cold_intent_binary_v1 as binary
import xray_cold_intent_v3 as cold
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

NOW = datetime.datetime(2026, 12, 2, 12, 2, tzinfo=datetime.timezone.utc)  # noqa: UP017 -- Python 3.9
EVIDENCE = [{"media_type": "application/json", "sha256": "a" * 64, "size_bytes": 10}]


class BinaryColdIntentTests(unittest.TestCase):
    def setUp(self):
        self.source = crypto.canonical_json_bytes(intent_fixture())
        self.encoded = binary.encode_binary_intent(self.source)
        self.author_private, self.author = key_material("alice-binary", ("author",))
        self.reviewer_private, self.reviewer = key_material(
            "bob-binary", ("independent-reviewer",)
        )
        self.root, self.keyset = trust_documents([self.author, self.reviewer])
        self.pin = hashlib.sha256(self.root).hexdigest()

    def approval(self, private, key, role, encoded=None):
        statement = binary.make_approval_statement(
            self.encoded if encoded is None else encoded,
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

    def verify(self, encoded=None, approvals=None, **changes):
        args = {
            "binary_bytes": self.encoded if encoded is None else encoded,
            "approval_documents": approvals
            if approvals is not None
            else [
                self.approval(self.author_private, self.author, "author"),
                self.approval(
                    self.reviewer_private, self.reviewer, "independent-reviewer"
                ),
            ],
            "root_bytes": self.root,
            "keyset_bytes": self.keyset,
            "trusted_root_sha256": self.pin,
            "now": NOW,
            "minimum_seen_epoch": 3,
        }
        args.update(changes)
        return binary.verify_approved_binary(**args)

    def test_roundtrip_all_typed_ff_fpf_iff_grammars(self):
        for factory in (
            ff_plan,
            fpf_plan,
            iff_empty_plan,
            iff_prefix_plan,
            iff_retarget_plan,
        ):
            with self.subTest(factory=factory.__name__):
                source = crypto.canonical_json_bytes(intent_fixture(factory()))
                encoded = binary.encode_binary_intent(source)
                decoded = binary.decode_binary_intent(encoded)
                self.assertEqual(decoded["intent"], cold.load_cold_intent(source))
                self.assertEqual(
                    decoded["source_intent_sha256"], hashlib.sha256(source).hexdigest()
                )
                self.assertEqual(
                    decoded["transaction_kind"],
                    decoded["intent"]["transaction"]["kind"],
                )
                self.assertTrue(decoded["typed_replay_verified"])
                self.assertTrue(decoded["complete_main_rir_verified"])
                self.assertFalse(decoded["execution_authorized"])
                self.assertEqual(binary.encode_binary_intent(source), encoded)

    def test_nul_in_policy_identifier_is_rejected_before_binary_signing(self):
        intent = intent_fixture()
        intent["campaign"]["campaign_id"] = "campaign\x00tail"
        intent["glitch_constraints"]["campaign_id"] = "campaign\x00tail"
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "NUL"):
            binary.encode_binary_intent(crypto.canonical_json_bytes(intent))

    def test_nul_in_detached_approval_identifier_is_rejected(self):
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "NUL"):
            binary.make_approval_statement(
                self.encoded,
                "author",
                "alice\x00bob",
                self.author["key_id"],
                "2026-12-02T10:00:00+00:00",
                "2026-12-03T08:00:00+00:00",
                EVIDENCE,
            )

    def test_domain_separation_and_two_distinct_verified_roles(self):
        result = self.verify()
        self.assertTrue(result["cryptographic_validity"])
        self.assertTrue(result["independent_approval"])
        for field in (
            "trusted_identity_verified",
            "persistent_rollback_floor_verified",
            "trusted_execution_time_verified",
            "cold_capture_bytes_verified",
            "execution_eligible",
            "physically_validated",
            "execution_authorized",
            "hardware_access_performed",
        ):
            self.assertFalse(result[field], field)
        statement = binary.make_approval_statement(
            self.encoded,
            "author",
            self.author["principal_id"],
            self.author["key_id"],
            "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            EVIDENCE,
        )
        wrong_domain = self.author_private.sign(
            cold.APPROVAL_DOMAIN
            + struct.pack(">Q", len(crypto.canonical_json_bytes(statement)))
            + crypto.canonical_json_bytes(statement)
        )
        wrong_approval = crypto.canonical_json_bytes(
            binary.assemble_detached_approval(statement, wrong_domain)
        )
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "Ed25519"):
            self.verify(
                approvals=[
                    wrong_approval,
                    self.approval(
                        self.reviewer_private, self.reviewer, "independent-reviewer"
                    ),
                ]
            )

    def test_binding_changes_invalidate_approvals_even_when_new_binary_is_valid(self):
        old_approvals = [
            self.approval(self.author_private, self.author, "author"),
            self.approval(self.reviewer_private, self.reviewer, "independent-reviewer"),
        ]
        mutations = (
            (
                "profile",
                lambda x: x["programming_binding"].__setitem__(
                    "profile_sha256", "e" * 64
                ),
            ),
            (
                "waveform",
                lambda x: x["glitch_constraints"].__setitem__(
                    "waveform_profile_sha256", "e" * 64
                ),
            ),
            (
                "identity",
                lambda x: x["target"]["card"].__setitem__("serial", "other-card"),
            ),
            (
                "capture",
                lambda x: x["cold_context"].__setitem__(
                    "power_cycle_id", "other-cycle"
                ),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label):
                value = copy.deepcopy(intent_fixture())
                mutate(value)
                changed = binary.encode_binary_intent(
                    crypto.canonical_json_bytes(value)
                )
                self.assertNotEqual(changed, self.encoded)
                with self.assertRaisesRegex(
                    binary.BinaryColdIntentError, "approval differs"
                ):
                    self.verify(encoded=changed, approvals=old_approvals)

    def test_corruption_and_rehashed_structural_attacks(self):
        for offset in range(len(self.encoded)):
            changed = bytearray(self.encoded)
            changed[offset] ^= 1
            with self.assertRaises(binary.BinaryColdIntentError):
                binary.decode_binary_intent(bytes(changed))
        changed = bytearray(self.encoded)
        changed[0] = 0
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "header"):
            binary.decode_binary_intent(bytes(changed))
        changed = bytearray(self.encoded)
        changed[-1] = 0xFF
        changed[24:56] = hashlib.sha256(changed[56:]).digest()
        with self.assertRaises(binary.BinaryColdIntentError):
            binary.decode_binary_intent(bytes(changed))
        changed = bytearray(self.encoded)
        offset = changed.index(b"PICO-TEST")
        changed[offset] = ord("Q")
        changed[24:56] = hashlib.sha256(changed[56:]).digest()
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "fixed core differs"):
            binary.decode_binary_intent(bytes(changed))
        with self.assertRaises(binary.BinaryColdIntentError):
            binary.decode_binary_intent(self.encoded + b"\x00")

    def test_wire_vector_is_stable(self):
        self.assertEqual(len(self.encoded), 27362)
        self.assertEqual(
            hashlib.sha256(self.encoded).hexdigest(),
            "192f5d5904f2b3be4c7c7b1856ccd16a7fe018603ee71a81ffd5f8daeb1eaf51",
        )

    def test_canonical_tagged_map_refuses_duplicate_and_unsorted_keys(self):
        for record in (
            b"\x06\x02\x00\x01a\x00\x01a\x00",
            b"\x06\x02\x00\x01b\x00\x01a\x00",
            b"\x09",
            b"\x03" + (1 << 63).to_bytes(8, "little"),
            b"\x04\x01\x00\x00\x00\xff",
        ):
            reader = binary._Reader(record)
            with (
                self.subTest(record=record.hex()),
                self.assertRaises(binary.BinaryColdIntentError),
            ):
                reader.value()

    def test_missing_trust_gates_and_approval_reuse_are_rejected(self):
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "pin"):
            self.verify(trusted_root_sha256="0" * 64)
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "rollback"):
            self.verify(minimum_seen_epoch=999)
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "timezone"):
            self.verify(now=datetime.datetime(2026, 12, 2, 12, 2))
        author = self.approval(self.author_private, self.author, "author")
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "duplicate"):
            self.verify(approvals=[author, author])

    def test_valid_signature_on_wrong_bound_hash_is_still_refused(self):
        statement = binary.make_approval_statement(
            self.encoded,
            "author",
            self.author["principal_id"],
            self.author["key_id"],
            "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            EVIDENCE,
        )
        statement["binary_sha256"] = "0" * 64
        signed = self.author_private.sign(binary.approval_signing_preimage(statement))
        wrong = crypto.canonical_json_bytes(
            binary.assemble_detached_approval(statement, signed)
        )
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "approval differs"):
            self.verify(
                approvals=[
                    wrong,
                    self.approval(
                        self.reviewer_private, self.reviewer, "independent-reviewer"
                    ),
                ]
            )

    def test_approval_resource_limits(self):
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "1..64"):
            binary.make_approval_statement(
                self.encoded,
                "author",
                self.author["principal_id"],
                self.author["key_id"],
                "2026-12-02T10:00:00+00:00",
                "2026-12-03T08:00:00+00:00",
                EVIDENCE * 65,
            )
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "bounded size"):
            self.verify(
                approvals=[
                    b" " * (binary.MAX_APPROVAL_BYTES + 1),
                    self.approval(
                        self.reviewer_private, self.reviewer, "independent-reviewer"
                    ),
                ]
            )

    def test_offline_cli_encode_inspect_verify(self):
        cli = (
            Path(__file__).resolve().parents[1]
            / "tools"
            / "170hx_binary_cold_intent.py"
        )
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = folder / "intent.json"
            artifact = folder / "intent.xraycib1"
            source.write_bytes(self.source)
            encoded = subprocess.run(
                [sys.executable, str(cli), "encode", str(source), str(artifact)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(artifact.read_bytes(), self.encoded)
            self.assertFalse(json.loads(encoded.stdout)["execution_authorized"])
            inspected = subprocess.run(
                [sys.executable, str(cli), "inspect", str(artifact)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(
                json.loads(inspected.stdout)["binary_sha256"],
                hashlib.sha256(self.encoded).hexdigest(),
            )
            root = folder / "root.json"
            keyset = folder / "keyset.json"
            root.write_bytes(self.root)
            keyset.write_bytes(self.keyset)
            approvals: list[str] = []
            for name, private, key, role in (
                ("author", self.author_private, self.author, "author"),
                (
                    "reviewer",
                    self.reviewer_private,
                    self.reviewer,
                    "independent-reviewer",
                ),
            ):
                path = folder / f"{name}.json"
                path.write_bytes(self.approval(private, key, role))
                approvals.extend(("--approval", str(path)))
            verified = subprocess.run(
                [
                    sys.executable,
                    str(cli),
                    "verify",
                    str(artifact),
                    *approvals,
                    "--root",
                    str(root),
                    "--keyset",
                    str(keyset),
                    "--trusted-root-sha256",
                    self.pin,
                    "--minimum-seen-epoch",
                    "3",
                    "--now-utc",
                    "2026-12-02T12:02:00+00:00",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            result = json.loads(verified.stdout)
            self.assertTrue(result["cryptographic_validity"])
            self.assertFalse(result["execution_authorized"])


if __name__ == "__main__":
    unittest.main()
