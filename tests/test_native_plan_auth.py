#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline tests for authenticated native planning; no hardware is accessed."""

import base64
import copy
import datetime
import importlib.util
from pathlib import Path
import sys
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as CRYPTO  # noqa: E402


CLI_PATH = ROOT / "tools" / "170hx_native_plan.py"


def load_cli():
    spec = importlib.util.spec_from_file_location("xray_native_plan_cli_test", CLI_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {CLI_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CLI = load_cli()


def hx(value):
    return "0x%08x" % value


def valid_plan():
    main_pre = [0] * 512
    main_post = list(main_pre)
    word = 0x12340201
    main_post[222] = word
    rir = [0] * 8
    toolchain = []
    for index, role in enumerate(sorted(CRYPTO.REQUIRED_TOOLCHAIN_ROLES)):
        toolchain.append({
            "role": role,
            "name": "component-%d" % index,
            "version": "1.0",
            "sha256": "%064x" % (index + 1),
            "size_bytes": index + 1,
            "abi": "abi-1",
            "build_id": "build-%d" % index,
        })
    main_pre_hash = CRYPTO.packed_u32le_sha256(main_pre)
    main_post_hash = CRYPTO.packed_u32le_sha256(main_post)
    rir_hash = CRYPTO.packed_u32le_sha256(rir)
    policy_hash = "9" * 64
    return {
        "schema": CRYPTO.NATIVE_PLAN_SCHEMA,
        "canonicalization": CRYPTO.CANONICALIZATION,
        "created_utc": "2026-12-02T09:00:00+00:00",
        "validity": {
            "not_before_utc": "2026-12-02T09:00:00+00:00",
            "expires_utc": "2026-12-03T09:00:00+00:00",
            "max_live_capture_age_seconds": 300,
        },
        "campaign": {
            "campaign_id": "campaign-test-1",
            "route_id": "route-common-topology",
            "epoch_index": 0,
            "prior_cold_receipt_sha256": None,
        },
        "intent": {
            "backend_id": "ga100-vfi-ff-append-v1",
            "backend_version": "1",
            "profile_id": "test-profile",
            "storage_plane": "blank-row-ff-append",
            "operation_grammar": "xray-ff-append-v1",
        },
        "target": {
            "pci": {
                "domain_bdf": "0000:01:00.0",
                "vendor": "0x10de",
                "device": "0x20c2",
                "revision": "0xa1",
                "subsystem_vendor": "0x10de",
                "subsystem_device": "0x1585",
                "pci_class": "0x030200",
            },
            "physical_path": "pci-0000:00:01.0/0000:01:00.0",
            "helper": {
                "abi": 7,
                "module_generation": "generation-1",
                "build_id": "kernel-build-1",
                "sha256": "a" * 64,
                "capture_transaction_id": "capture-transaction-1",
            },
            "state": {
                "main_idv2": CRYPTO.state_id_v2(main_pre),
                "main_sha256": main_pre_hash,
                "rir_sha256": rir_hash,
                "capture_sha256": "b" * 64,
                "captured_utc": "2026-12-02T08:59:00+00:00",
            },
            "card": {
                "gpu_uuid": "GPU-test",
                "serial": "123456",
                "board_id": "board-1",
                "board_revision": "rev-a",
                "vbios_version": "test-vbios",
                "vbios_sha256": "c" * 64,
                "spi_rom_sha256": "d" * 64,
                "availability": {},
            },
            "expected_post_identity": {"device": "0x20c2"},
            "allowed_identity_changes": [],
        },
        "toolchain": toolchain,
        "capture_bindings": [{
            "role": "held-capture",
            "media_type": "application/json",
            "sha256": "e" * 64,
            "size_bytes": 4096,
        }],
        "waveform_binding": {
            "glitch": {
                "adapter_type": "pico2",
                "adapter_serial": "PICO-TEST",
                "hardware_revision": "rev1",
                "firmware_sha256": "1" * 64,
                "board_vrm_profile_sha256": "2" * 64,
                "waveform_profile_sha256": "3" * 64,
                "exact_parameters": {"delay_ns": 100, "width_ns": 20},
                "telemetry_artifact_sha256": "4" * 64,
                "campaign_id": "campaign-test-1",
                "outcome": "goldilocks",
                "held_capture_sha256": "e" * 64,
            },
            "programming": {
                "profile_sha256": "5" * 64,
                "controller_firmware_sha256": "6" * 64,
                "electrical_qualification_artifact_sha256": "7" * 64,
                "hardware_interlock_profile_sha256": "8" * 64,
            },
        },
        "planes": {
            "main": {
                "encoding": "u32le",
                "word_count": 512,
                "pre_words": [hx(value) for value in main_pre],
                "post_words": [hx(value) for value in main_post],
                "pre_sha256": main_pre_hash,
                "post_sha256": main_post_hash,
                "pre_idv2": CRYPTO.state_id_v2(main_pre),
                "post_idv2": CRYPTO.state_id_v2(main_post),
            },
            "rir": {
                "encoding": "u32le",
                "word_count": 8,
                "pre_words": [hx(value) for value in rir],
                "post_words": [hx(value) for value in rir],
                "pre_sha256": rir_hash,
                "post_sha256": rir_hash,
                "required_unchanged": True,
            },
        },
        "operations": [{
            "index": 0,
            "plane": "main",
            "grammar": "xray-ff-append-v1",
            "operation_id": "append-row-222",
            "precondition": {"row_value": hx(0)},
            "postcondition": {"row_value": hx(word)},
            "prefix_sha256": main_post_hash,
            "typed_payload": {"row": 222, "word": hx(word)},
        }],
        "proofs": {
            "complete_image_replay": True,
            "monotonicity": True,
            "rir_unchanged": True,
            "allocator_policy_sha256": "a" * 64,
            "semantic_validator_sha256": "b" * 64,
        },
        "expected_post_state": {
            "immediate_main_sha256": main_post_hash,
            "cold_main_sha256": main_post_hash,
            "immediate_rir_sha256": rir_hash,
            "cold_rir_sha256": rir_hash,
            "post_idv2": CRYPTO.state_id_v2(main_post),
            "masked_register_conditions": [],
            "iff_frontier": 488,
            "recovery_reserve": 16,
            "functional_validation_pending": True,
        },
        "authorization_policy": {
            "trust_domain": "xray-test",
            "policy_id": "two-person-v1",
            "policy_sha256": policy_hash,
            "minimum_trust_epoch": 3,
            "required_roles": list(CRYPTO.REQUIRED_APPROVAL_ROLES),
            "approvals_required": 2,
            "require_distinct_principals": True,
            "require_distinct_keys": True,
            "owner_ack_required": True,
        },
        "execution_authorized": False,
    }


def key_material(principal, roles):
    private = Ed25519PrivateKey.generate()
    public = private.public_key()
    der = public.public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private, {
        "key_id": CRYPTO.key_id_from_spki_der(der),
        "principal_id": principal,
        "organization_id": "org-" + principal,
        "roles": list(roles),
        "not_before_utc": "2026-12-01T00:00:00+00:00",
        "expires_utc": "2027-12-01T00:00:00+00:00",
        "spki_der_base64": base64.b64encode(der).decode("ascii"),
        "status": "active",
    }


def trust_documents(keys, revocations=None, epoch=3):
    keyset = {
        "schema": CRYPTO.TRUST_KEYSET_SCHEMA,
        "trust_domain": "xray-test",
        "epoch": epoch,
        "previous_keyset_sha256": None,
        "valid_from_utc": "2026-12-01T00:00:00+00:00",
        "expires_utc": "2027-12-01T00:00:00+00:00",
        "keys": keys,
        "policies": [{
            "policy_id": "two-person-v1",
            "policy_sha256": "9" * 64,
            "required_roles": list(CRYPTO.REQUIRED_APPROVAL_ROLES),
            "approvals_required": 2,
            "require_distinct_principals": True,
            "require_distinct_keys": True,
        }],
        "revocations": list(revocations or []),
    }
    keyset_bytes = CRYPTO.canonical_json_bytes(keyset)
    root = {
        "schema": CRYPTO.TRUST_ROOT_SCHEMA,
        "trust_domain": "xray-test",
        "root_fingerprint": "f" * 64,
        "minimum_keyset_epoch": 3,
        "trusted_keyset_sha256": CRYPTO.sha256_hex(keyset_bytes),
        "valid_from_utc": "2026-12-01T00:00:00+00:00",
        "expires_utc": "2027-12-01T00:00:00+00:00",
    }
    return CRYPTO.canonical_json_bytes(root), keyset_bytes


def signed_approval(plan_bytes, private, key, role, principal=None):
    statement = CRYPTO.make_approval_statement(
        plan_bytes,
        role=role,
        principal_id=principal or key["principal_id"],
        key_id=key["key_id"],
        signed_at_utc="2026-12-02T10:00:00+00:00",
        approval_expires_utc="2026-12-03T08:00:00+00:00",
        review_evidence=[{
            "media_type": "application/json",
            "sha256": "a" * 64,
            "size_bytes": 10,
        }],
    )
    signature = private.sign(CRYPTO.approval_signing_preimage(statement))
    return CRYPTO.canonical_json_bytes(
        CRYPTO.assemble_detached_approval(statement, signature)
    )


NOW = datetime.datetime(2026, 12, 2, 12, 0, tzinfo=datetime.timezone.utc)


class NativePlanAuthTests(unittest.TestCase):
    def setUp(self):
        self.plan = valid_plan()
        self.plan_bytes = CRYPTO.canonical_json_bytes(self.plan)
        self.author_private, self.author_key = key_material("alice", ("author",))
        self.reviewer_private, self.reviewer_key = key_material(
            "bob", ("independent-reviewer",)
        )

    def approvals(self, plan_bytes=None):
        target = plan_bytes or self.plan_bytes
        return [
            signed_approval(target, self.author_private, self.author_key, "author"),
            signed_approval(
                target, self.reviewer_private, self.reviewer_key,
                "independent-reviewer",
            ),
        ]

    @staticmethod
    def root_pin(root):
        return CRYPTO.sha256_hex(root)

    def test_strict_canonical_plan_and_semantic_replay(self):
        loaded = CRYPTO.load_canonical_json(self.plan_bytes, CRYPTO.NATIVE_PLAN_SCHEMA)
        result = CRYPTO.validate_native_plan(loaded)
        self.assertTrue(result["semantic_correctness"])
        with self.assertRaises(CRYPTO.NativePlanError):
            CRYPTO.load_canonical_json(self.plan_bytes + b"\n")
        with self.assertRaises(CRYPTO.NativePlanError):
            CRYPTO.strict_json_loads(b'{"a":1,"a":2}')
        with self.assertRaises(CRYPTO.NativePlanError):
            CRYPTO.strict_json_loads(b'{"a":1.5}')

    def test_complete_image_mutation_is_rejected(self):
        damaged = copy.deepcopy(self.plan)
        damaged["planes"]["main"]["post_words"][223] = hx(1)
        with self.assertRaisesRegex(CRYPTO.NativePlanError, "post_sha256 mismatch"):
            CRYPTO.validate_native_plan(damaged)

    def test_capture_freshness_and_approval_lifecycle_are_bound(self):
        stale = copy.deepcopy(self.plan)
        stale["target"]["state"]["captured_utc"] = "2026-12-02T08:00:00+00:00"
        with self.assertRaisesRegex(CRYPTO.NativePlanError, "already stale"):
            CRYPTO.validate_native_plan(stale)
        with self.assertRaisesRegex(CRYPTO.NativePlanError, "predate"):
            CRYPTO.make_approval_statement(
                self.plan_bytes, "author", self.author_key["principal_id"],
                self.author_key["key_id"], "2026-12-02T08:00:00+00:00",
                "2026-12-02T12:00:00+00:00",
                [{"media_type": "application/json", "sha256": "a" * 64,
                  "size_bytes": 10}],
            )
        with self.assertRaisesRegex(CRYPTO.NativePlanError, "outlive"):
            CRYPTO.make_approval_statement(
                self.plan_bytes, "author", self.author_key["principal_id"],
                self.author_key["key_id"], "2026-12-02T10:00:00+00:00",
                "2026-12-04T12:00:00+00:00",
                [{"media_type": "application/json", "sha256": "a" * 64,
                  "size_bytes": 10}],
            )

    def test_two_person_approval_authorizes_intent_but_not_execution(self):
        root, keyset = trust_documents([self.author_key, self.reviewer_key])
        result = CRYPTO.verify_native_authorization(
            self.plan_bytes, self.approvals(), root, keyset,
            self.root_pin(root), now=NOW
        )
        verdicts = result["verdicts"]
        self.assertEqual(verdicts["cryptographic_validity"]["status"], "PASS")
        self.assertEqual(verdicts["semantic_correctness"]["status"], "PASS")
        self.assertEqual(verdicts["independent_approval"]["status"], "PASS")
        self.assertEqual(verdicts["authorization"]["status"], "PASS")
        self.assertEqual(verdicts["execution_eligibility"]["status"], "FAIL")
        self.assertFalse(result["execution_authorized"])

    def test_same_principal_fails_independent_review(self):
        reviewer_private, reviewer_key = key_material(
            "alice", ("independent-reviewer",)
        )
        root, keyset = trust_documents([self.author_key, reviewer_key])
        approvals = [
            signed_approval(self.plan_bytes, self.author_private, self.author_key, "author"),
            signed_approval(
                self.plan_bytes, reviewer_private, reviewer_key,
                "independent-reviewer",
            ),
        ]
        result = CRYPTO.verify_native_authorization(
            self.plan_bytes, approvals, root, keyset,
            self.root_pin(root), now=NOW
        )
        self.assertEqual(
            result["verdicts"]["independent_approval"]["status"], "FAIL"
        )
        self.assertEqual(result["verdicts"]["authorization"]["status"], "FAIL")

    def test_revocation_fails_current_crypto_and_authorization(self):
        root, keyset = trust_documents(
            [self.author_key, self.reviewer_key],
            revocations=[{
                "key_id": self.reviewer_key["key_id"],
                "effective_utc": "2026-12-02T11:00:00+00:00",
                "reason": "reviewer key compromised",
            }],
        )
        result = CRYPTO.verify_native_authorization(
            self.plan_bytes, self.approvals(), root, keyset,
            self.root_pin(root), now=NOW
        )
        self.assertEqual(
            result["verdicts"]["cryptographic_validity"]["status"], "FAIL"
        )
        self.assertEqual(result["verdicts"]["authorization"]["status"], "FAIL")

    def test_valid_signatures_do_not_repair_bad_semantics(self):
        damaged = copy.deepcopy(self.plan)
        damaged["planes"]["main"]["post_sha256"] = "0" * 64
        damaged_bytes = CRYPTO.canonical_json_bytes(damaged)

        def approval_for_bad(private, key, role):
            statement = CRYPTO.make_approval_statement(
                self.plan_bytes, role, key["principal_id"], key["key_id"],
                "2026-12-02T10:00:00+00:00", "2026-12-03T08:00:00+00:00",
                [{"media_type": "application/json", "sha256": "a" * 64,
                  "size_bytes": 10}],
            )
            statement["plan_sha256"] = CRYPTO.sha256_hex(damaged_bytes)
            statement["plan_size_bytes"] = len(damaged_bytes)
            CRYPTO.validate_approval_statement(statement)
            signature = private.sign(CRYPTO.approval_signing_preimage(statement))
            return CRYPTO.canonical_json_bytes(
                CRYPTO.assemble_detached_approval(statement, signature)
            )

        approvals = [
            approval_for_bad(self.author_private, self.author_key, "author"),
            approval_for_bad(
                self.reviewer_private, self.reviewer_key, "independent-reviewer"
            ),
        ]
        root, keyset = trust_documents([self.author_key, self.reviewer_key])
        result = CRYPTO.verify_native_authorization(
            damaged_bytes, approvals, root, keyset,
            self.root_pin(root), now=NOW
        )
        self.assertEqual(
            result["verdicts"]["cryptographic_validity"]["status"], "PASS"
        )
        self.assertEqual(
            result["verdicts"]["semantic_correctness"]["status"], "FAIL"
        )
        self.assertEqual(result["verdicts"]["authorization"]["status"], "FAIL")

    def test_unsupported_spki_algorithm_is_typed_refusal(self):
        keyset = CRYPTO.load_canonical_json(
            trust_documents([self.author_key, self.reviewer_key])[1]
        )
        malformed = bytearray(base64.b64decode(self.author_key["spki_der_base64"]))
        malformed[8] ^= 1  # Unknown OID; cryptography raises UnsupportedAlgorithm.
        keyset["keys"][0]["spki_der_base64"] = base64.b64encode(malformed).decode()
        with self.assertRaisesRegex(CRYPTO.NativePlanError, "invalid SubjectPublicKeyInfo DER"):
            CRYPTO.validate_trust_keyset(keyset)

    def test_keyset_rollback_is_rejected(self):
        root, keyset = trust_documents([self.author_key, self.reviewer_key], epoch=3)
        result = CRYPTO.verify_native_authorization(
            self.plan_bytes, self.approvals(), root, keyset,
            self.root_pin(root), now=NOW,
            minimum_seen_epoch=4,
        )
        self.assertEqual(result["verdicts"]["authorization"]["status"], "FAIL")
        self.assertTrue(any(
            "rollback" in reason
            for reason in result["verdicts"]["authorization"]["reasons"]
        ))

    def test_signature_domain_separation_and_wrong_key(self):
        statement = CRYPTO.make_approval_statement(
            self.plan_bytes, "author", self.author_key["principal_id"],
            self.author_key["key_id"], "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            [{"media_type": "application/json", "sha256": "a" * 64,
              "size_bytes": 10}],
        )
        preimage = CRYPTO.approval_signing_preimage(statement)
        signature = self.author_private.sign(preimage)
        author_der = base64.b64decode(self.author_key["spki_der_base64"])
        reviewer_der = base64.b64decode(self.reviewer_key["spki_der_base64"])
        self.assertTrue(CRYPTO.verify_ed25519_spki_der(author_der, preimage, signature))
        with self.assertRaises(CRYPTO.NativePlanError):
            CRYPTO.verify_ed25519_spki_der(reviewer_der, preimage, signature)
        with self.assertRaises(CRYPTO.NativePlanError):
            CRYPTO.verify_ed25519_spki_der(
                author_der, CRYPTO.canonical_json_bytes(statement), signature
            )

    def test_epoch_rebase_invalidates_old_approvals(self):
        rebased = copy.deepcopy(self.plan)
        rebased["campaign"]["epoch_index"] = 1
        rebased["campaign"]["prior_cold_receipt_sha256"] = "1" * 64
        rebased_bytes = CRYPTO.canonical_json_bytes(rebased)
        CRYPTO.validate_native_plan(rebased)
        root, keyset = trust_documents([self.author_key, self.reviewer_key])
        result = CRYPTO.verify_native_authorization(
            rebased_bytes, self.approvals(), root, keyset,
            self.root_pin(root), now=NOW
        )
        self.assertEqual(
            result["verdicts"]["cryptographic_validity"]["status"], "PASS"
        )
        self.assertEqual(result["verdicts"]["authorization"]["status"], "FAIL")
        self.assertTrue(any(
            "binding differs" in reason
            for reason in result["verdicts"]["authorization"]["reasons"]
        ))

    def test_attacker_supplied_root_and_keyset_need_an_external_pin(self):
        root, keyset = trust_documents([self.author_key, self.reviewer_key])
        result = CRYPTO.verify_native_authorization(
            self.plan_bytes, self.approvals(), root, keyset,
            "0" * 64, now=NOW,
        )
        self.assertEqual(result["verdicts"]["authorization"]["status"], "FAIL")
        self.assertIn(
            "trust root digest differs from the independently pinned digest",
            result["verdicts"]["authorization"]["reasons"],
        )

    def test_cli_exposes_no_private_key_or_signing_operation(self):
        help_text = CLI.parser().format_help().lower()
        self.assertNotIn("private-key", help_text)
        self.assertNotIn("seed", help_text)
        self.assertNotIn("pkcs11", help_text)
        self.assertNotIn(" sign ", " " + help_text + " ")
        commands = CLI.parser()._subparsers._group_actions[0].choices
        self.assertNotIn("execute", commands)
        self.assertNotIn("sign", commands)


if __name__ == "__main__":
    unittest.main()
