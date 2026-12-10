#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline-only v3 preapproval and future held-state binding tests."""

import copy
import datetime
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import xray_cold_intent_v3 as cold
import xray_crypto as crypto
import xray_native_plan_v2 as native_v2
import xray_sealed_capsule_v2 as bridge_v2
from tests.test_native_plan_auth import (
    key_material,
    signed_approval,
    trust_documents,
    valid_plan,
)
from tests.test_native_plan_v2 import (
    ff_plan,
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
    rir_plan,
    swiff_plan,
    vbios_plan,
)

NOW = datetime.datetime(2026, 12, 2, 12, 2, tzinfo=datetime.timezone.utc)
WAVEFORM = b"synthetic offline waveform bytes; no physical measurement"


def intent_fixture(source=None):
    value = copy.deepcopy(ff_plan() if source is None else source)
    value["schema"] = cold.INTENT_SCHEMA
    value.pop("capture_bindings")
    observed = value.pop("waveform_binding")
    value["cold_capture_binding"] = {
        "role": "post-restore-cold-baseline",
        "media_type": "application/json",
        "sha256": value["target"]["state"]["capture_sha256"],
        "size_bytes": 4096,
    }
    value["cold_context"] = {
        "boot_id": "synthetic-post-restore-boot",
        "power_cycle_id": "synthetic-post-restore-cold-cycle",
    }
    source = observed["glitch"]
    value["glitch_constraints"] = {
        "campaign_id": value["campaign"]["campaign_id"],
        "adapter_type": source["adapter_type"],
        "adapter_serial": source["adapter_serial"],
        "hardware_revision": source["hardware_revision"],
        "firmware_sha256": source["firmware_sha256"],
        "board_vrm_profile_sha256": source["board_vrm_profile_sha256"],
        "waveform_profile_sha256": source["waveform_profile_sha256"],
        "parameter_bounds": [
            {
                "name": "delay_ns",
                "unit": "ns",
                "minimum": 90,
                "maximum": 110,
                "step": 1,
            },
            {"name": "width_ns", "unit": "ns", "minimum": 15, "maximum": 25, "step": 1},
        ],
    }
    value["programming_binding"] = observed["programming"]
    held_pci = copy.deepcopy(value["target"]["pci"])
    held_pci["device"] = "0x2080"
    value["runtime_requirements"] = {
        "expected_held_pci": held_pci,
        "max_held_capture_age_seconds": 300,
        "required_dsov": 0,
        "required_crc_status": 0x55,
        "controller_idle": True,
        "link_present": True,
        "d0": True,
        "source_low": True,
        "double_pass": True,
        "same_boot": True,
        "same_power_cycle": True,
    }
    return value


def held_fixture(intent_bytes):
    intent = cold.load_cold_intent(intent_bytes)
    helper = copy.deepcopy(intent["target"]["helper"])
    helper["capture_transaction_id"] = "synthetic-second-window-held-transaction"
    card = intent["target"]["card"]
    return {
        "schema": cold.HELD_SCHEMA,
        "source_mode": "offline-supplied-untrusted",
        "intent_sha256": crypto.sha256_hex(intent_bytes),
        "captured_utc": "2026-12-02T12:01:00+00:00",
        "campaign_id": intent["campaign"]["campaign_id"],
        "route_id": intent["campaign"]["route_id"],
        "epoch_index": intent["campaign"]["epoch_index"],
        "session_nonce": "8" * 64,
        "owner_generation": "7" * 64,
        "device_epoch": 1,
        "boot_id": intent["cold_context"]["boot_id"],
        "power_cycle_id": intent["cold_context"]["power_cycle_id"],
        "physical_path": intent["target"]["physical_path"],
        "pci": copy.deepcopy(intent["runtime_requirements"]["expected_held_pci"]),
        "card": {
            key: card[key]
            for key in (
                "gpu_uuid",
                "serial",
                "board_id",
                "board_revision",
                "vbios_version",
                "vbios_sha256",
                "spi_rom_sha256",
            )
        },
        "helper": helper,
        "main_passes": [
            copy.deepcopy(intent["planes"]["main"]["pre_words"]) for _ in range(2)
        ],
        "rir_passes": [
            copy.deepcopy(intent["planes"]["rir"]["pre_words"]) for _ in range(2)
        ],
        "controller": {
            "dsov": 0,
            "crc_status": 0x55,
            "controller_idle": True,
            "link_present": True,
            "d0": True,
            "source_low": True,
        },
        "glitch": {
            "adapter_type": intent["glitch_constraints"]["adapter_type"],
            "adapter_serial": intent["glitch_constraints"]["adapter_serial"],
            "hardware_revision": intent["glitch_constraints"]["hardware_revision"],
            "firmware_sha256": intent["glitch_constraints"]["firmware_sha256"],
            "board_vrm_profile_sha256": intent["glitch_constraints"][
                "board_vrm_profile_sha256"
            ],
            "waveform_profile_sha256": intent["glitch_constraints"][
                "waveform_profile_sha256"
            ],
            "exact_parameters": [
                {"name": "delay_ns", "unit": "ns", "value": 100},
                {"name": "width_ns", "unit": "ns", "value": 20},
            ],
            "telemetry_artifact_sha256": crypto.sha256_hex(WAVEFORM),
            "outcome": "goldilocks",
        },
    }


class ColdIntentV3Tests(unittest.TestCase):
    def setUp(self):
        self.intent = intent_fixture()
        self.intent_bytes = crypto.canonical_json_bytes(self.intent)
        self.author_private, self.author = key_material("alice-v3", ("author",))
        self.reviewer_private, self.reviewer = key_material(
            "bob-v3", ("independent-reviewer",)
        )
        self.root, self.keyset = trust_documents([self.author, self.reviewer])
        self.pin = crypto.sha256_hex(self.root)
        self.approvals = [
            self.approval(self.author_private, self.author, "author"),
            self.approval(self.reviewer_private, self.reviewer, "independent-reviewer"),
        ]

    def approval(self, private, key, role):
        statement = cold.make_approval_statement(
            self.intent_bytes,
            role,
            key["principal_id"],
            key["key_id"],
            "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            [{"media_type": "application/json", "sha256": "a" * 64, "size_bytes": 10}],
        )
        signature = private.sign(cold.approval_signing_preimage(statement))
        return crypto.canonical_json_bytes(
            cold.assemble_detached_approval(statement, signature)
        )

    def verify(self, **overrides):
        args = {
            "intent_bytes": self.intent_bytes,
            "approval_documents": self.approvals,
            "root_bytes": self.root,
            "keyset_bytes": self.keyset,
            "trusted_root_sha256": self.pin,
            "now": NOW,
            "minimum_seen_epoch": 3,
        }
        args.update(overrides)
        return cold.verify_approved_intent(**args)

    def bind(self, held=None, waveform=WAVEFORM, **overrides):
        args = {
            "intent_bytes": self.intent_bytes,
            "approval_documents": self.approvals,
            "root_bytes": self.root,
            "keyset_bytes": self.keyset,
            "trusted_root_sha256": self.pin,
            "held_bytes": crypto.canonical_json_bytes(
                held or held_fixture(self.intent_bytes)
            ),
            "waveform_bytes": waveform,
            "now": NOW,
            "minimum_seen_epoch": 3,
        }
        args.update(overrides)
        return cold.bind_held_attestation(**args)

    def test_preapproval_exists_before_a_future_held_capture(self):
        summary = cold.validate_cold_intent(self.intent)
        self.assertTrue(summary["typed_replay_verified"])
        self.assertNotIn(b"held_capture_sha256", self.intent_bytes)
        self.assertNotIn(b"telemetry_artifact_sha256", self.intent_bytes)
        result = self.verify()
        self.assertTrue(result["cryptographic_validity"])
        self.assertTrue(result["independent_approval"])
        self.assertTrue(result["offline_approval_consistency_verified"])
        for key in (
            "cold_capture_bytes_verified",
            "trusted_identity_verified",
            "persistent_rollback_floor_verified",
            "trusted_execution_time_verified",
            "execution_eligible",
            "physically_validated",
            "execution_authorized",
            "hardware_access_performed",
        ):
            self.assertFalse(result[key], key)

    def test_second_window_rejects_review_volatile_and_vbios_grammars(self):
        for producer in (rir_plan, swiff_plan, vbios_plan):
            with self.subTest(producer=producer.__name__):
                with self.assertRaisesRegex(
                    cold.ColdIntentError, "only plannable typed MAIN OTP planes"
                ):
                    cold.validate_cold_intent(intent_fixture(producer()))

    def test_exact_cold_to_held_identity_and_firmware_are_required(self):
        mutations = {
            "wrong-cold-device": lambda x: x["target"]["pci"].__setitem__(
                "device", "0x20b5"
            ),
            "wrong-held-revision": lambda x: x["runtime_requirements"][
                "expected_held_pci"
            ].__setitem__("revision", "0xa2"),
            "wrong-held-class": lambda x: x["runtime_requirements"][
                "expected_held_pci"
            ].__setitem__("pci_class", "0x030000"),
            "missing-vbios-version": lambda x: x["target"]["card"].__setitem__(
                "vbios_version", None
            ),
            "missing-vbios-hash": lambda x: x["target"]["card"].__setitem__(
                "vbios_sha256", None
            ),
            "missing-spi-hash": lambda x: x["target"]["card"].__setitem__(
                "spi_rom_sha256", None
            ),
        }
        for label, mutate in mutations.items():
            with self.subTest(label=label):
                changed = copy.deepcopy(self.intent)
                mutate(changed)
                with self.assertRaises(cold.ColdIntentError):
                    cold.validate_cold_intent(changed)

    def test_all_typed_main_otp_grammars_remain_replayable(self):
        for producer in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            with self.subTest(producer=producer.__name__):
                result = cold.validate_cold_intent(intent_fixture(producer()))
                self.assertTrue(result["typed_replay_verified"])
                self.assertFalse(result["execution_authorized"])

    def test_future_held_artifact_binds_without_mutating_signed_intent(self):
        original = self.intent_bytes
        result = self.bind()
        self.assertTrue(result["offline_consistency_verified"])
        self.assertFalse(result["trusted_kernel_held_capture"])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(self.intent_bytes, original)

    def test_schema_and_canonical_bytes_refuse_v1_v2_substitution(self):
        invalid = copy.deepcopy(self.intent)
        invalid["schema"] = native_v2.NATIVE_PLAN_V2_SCHEMA
        with self.assertRaises(cold.ColdIntentError):
            cold.load_cold_intent(crypto.canonical_json_bytes(invalid))
        old_plan = crypto.canonical_json_bytes(ff_plan())
        old_approval = signed_approval(
            crypto.canonical_json_bytes(valid_plan()),
            self.author_private,
            self.author,
            "author",
        )
        self.assertNotEqual(cold.APPROVAL_DOMAIN, native_v2.APPROVAL_DOMAIN_V2)
        with self.assertRaises(cold.ColdIntentError):
            self.verify(approval_documents=[old_approval, self.approvals[1]])
        v2_statement = native_v2.make_approval_statement(
            old_plan,
            "author",
            self.author["principal_id"],
            self.author["key_id"],
            "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            [{"media_type": "application/json", "sha256": "a" * 64, "size_bytes": 10}],
        )
        v2_approval = crypto.canonical_json_bytes(
            native_v2.assemble_detached_approval(
                v2_statement,
                self.author_private.sign(
                    native_v2.approval_signing_preimage(v2_statement)
                ),
            )
        )
        with self.assertRaises(cold.ColdIntentError):
            self.verify(approval_documents=[v2_approval, self.approvals[1]])
        v3_statement = cold.make_approval_statement(
            self.intent_bytes,
            "author",
            self.author["principal_id"],
            self.author["key_id"],
            "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            [{"media_type": "application/json", "sha256": "a" * 64, "size_bytes": 10}],
        )
        canonical_statement = crypto.canonical_json_bytes(v3_statement)
        wrong_domain_preimage = (
            native_v2.APPROVAL_DOMAIN_V2
            + struct.pack(">Q", len(canonical_statement))
            + canonical_statement
        )
        wrong_domain_approval = crypto.canonical_json_bytes(
            cold.assemble_detached_approval(
                v3_statement, self.author_private.sign(wrong_domain_preimage)
            )
        )
        with self.assertRaisesRegex(cold.ColdIntentError, "verification failed"):
            self.verify(approval_documents=[wrong_domain_approval, self.approvals[1]])
        self.assertNotEqual(old_plan, self.intent_bytes)
        with self.assertRaises(cold.ColdIntentError):
            cold.load_cold_intent(
                b'{"schema":"'
                + cold.INTENT_SCHEMA.encode()
                + b'","schema":"'
                + cold.INTENT_SCHEMA.encode()
                + b'"}'
            )

    def test_old_v2_capsule_bridge_refuses_v3_intent_and_approvals(self):
        with self.assertRaisesRegex(
            bridge_v2.CapsuleV2Error, "native-plan-v2 authentication failed"
        ):
            bridge_v2.compile_authenticated_capsule_v2(
                self.intent_bytes,
                self.approvals,
                self.root,
                self.keyset,
                self.pin,
                now=NOW,
                minimum_seen_epoch=3,
            )

    def test_signed_intent_mutation_root_pin_revocation_and_rollback_refuse(self):
        changed = copy.deepcopy(self.intent)
        changed["glitch_constraints"]["parameter_bounds"][0]["maximum"] = 111
        changed_bytes = crypto.canonical_json_bytes(changed)
        with self.assertRaises(cold.ColdIntentError):
            self.verify(intent_bytes=changed_bytes)
        with self.assertRaises(cold.ColdIntentError):
            self.verify(trusted_root_sha256="0" * 64)
        with self.assertRaisesRegex(cold.ColdIntentError, "rollback"):
            self.verify(minimum_seen_epoch=4)
        late_keyset = crypto.strict_json_loads(self.keyset)
        late_keyset["valid_from_utc"] = "2026-12-02T11:00:00+00:00"
        late_keyset_bytes = crypto.canonical_json_bytes(late_keyset)
        late_root = crypto.strict_json_loads(self.root)
        late_root["trusted_keyset_sha256"] = crypto.sha256_hex(late_keyset_bytes)
        late_root_bytes = crypto.canonical_json_bytes(late_root)
        with self.assertRaisesRegex(cold.ColdIntentError, "time is inconsistent"):
            self.verify(
                root_bytes=late_root_bytes,
                keyset_bytes=late_keyset_bytes,
                trusted_root_sha256=crypto.sha256_hex(late_root_bytes),
            )
        tampered = crypto.strict_json_loads(self.approvals[0])
        lead = "B" if tampered["signature_base64"].startswith("A") else "A"
        tampered["signature_base64"] = lead + tampered["signature_base64"][1:]
        with self.assertRaisesRegex(cold.ColdIntentError, "verification failed"):
            self.verify(
                approval_documents=[
                    crypto.canonical_json_bytes(tampered),
                    self.approvals[1],
                ]
            )
        root, keyset = trust_documents(
            [self.author, self.reviewer],
            revocations=[
                {
                    "key_id": self.author["key_id"],
                    "effective_utc": "2026-12-02T11:00:00+00:00",
                    "reason": "synthetic test",
                }
            ],
        )
        with self.assertRaisesRegex(cold.ColdIntentError, "revoked"):
            self.verify(
                root_bytes=root,
                keyset_bytes=keyset,
                trusted_root_sha256=crypto.sha256_hex(root),
            )

    def test_held_identity_state_goldilocks_and_bounds_mutations_refuse(self):
        mutations = {
            "wrong-intent": lambda x: x.__setitem__("intent_sha256", "0" * 64),
            "wrong-board": lambda x: x["card"].__setitem__("serial", "other"),
            "wrong-vbios-version": lambda x: x["card"].__setitem__(
                "vbios_version", "other"
            ),
            "wrong-pci": lambda x: x["pci"].__setitem__("device", "0x20c2"),
            "wrong-boot": lambda x: x.__setitem__("boot_id", "other"),
            "wrong-power-cycle": lambda x: x.__setitem__("power_cycle_id", "other"),
            "wrong-main": lambda x: x["main_passes"][1].__setitem__(0, "0x00000001"),
            "wrong-rir": lambda x: x["rir_passes"][0].__setitem__(0, "0x00000001"),
            "dsov": lambda x: x["controller"].__setitem__("dsov", 1),
            "crc": lambda x: x["controller"].__setitem__("crc_status", 0x54),
            "link": lambda x: x["controller"].__setitem__("link_present", False),
            "not-low": lambda x: x["controller"].__setitem__("source_low", False),
            "partial": lambda x: x["glitch"].__setitem__("outcome", "partial"),
            "adapter": lambda x: x["glitch"].__setitem__("adapter_serial", "other"),
            "parameter": lambda x: x["glitch"]["exact_parameters"][0].__setitem__(
                "value", 111
            ),
            "reused-capture": lambda x: x["helper"].__setitem__(
                "capture_transaction_id",
                self.intent["target"]["helper"]["capture_transaction_id"],
            ),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                evidence = held_fixture(self.intent_bytes)
                mutate(evidence)
                with self.assertRaises(cold.ColdIntentError):
                    self.bind(evidence)

    def test_held_freshness_waveform_integrity_and_nonce_history_refuse(self):
        with self.assertRaisesRegex(cold.ColdIntentError, "telemetry digest"):
            self.bind(waveform=b"different waveform")
        with self.assertRaisesRegex(cold.ColdIntentError, "too old"):
            self.bind(now=NOW + datetime.timedelta(minutes=6))
        with self.assertRaisesRegex(cold.ColdIntentError, "session nonce"):
            self.bind(previous_session_nonces=["8" * 64])
        evidence = held_fixture(self.intent_bytes)
        evidence["captured_utc"] = "2026-12-02T09:30:00+00:00"
        with self.assertRaisesRegex(cold.ColdIntentError, "follow"):
            self.bind(evidence)

    def test_malformed_input_types_fail_as_typed_errors(self):
        malformed_intents = []
        bad = copy.deepcopy(self.intent)
        bad["glitch_constraints"]["adapter_type"] = []
        malformed_intents.append(bad)
        bad = copy.deepcopy(self.intent)
        bad["glitch_constraints"]["parameter_bounds"][0]["unit"] = {}
        malformed_intents.append(bad)
        bad = copy.deepcopy(self.intent)
        bad["target"]["card"]["serial"] = None
        malformed_intents.append(bad)
        for bad in malformed_intents:
            with self.subTest(bad=bad):
                with self.assertRaises(cold.ColdIntentError):
                    cold.validate_cold_intent(bad)

    def test_offline_cli_end_to_end_and_file_guards(self):
        script = (
            Path(__file__).resolve().parents[1] / "tools" / "170hx_cold_intent_v3.py"
        )

        def run(*args, expected=0):
            result = subprocess.run(
                [sys.executable, str(script), *map(str, args)],
                capture_output=True,
                check=False,
                timeout=20,
            )
            self.assertEqual(result.returncode, expected, result.stderr.decode())
            return result

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            draft = root / "draft.json"
            intent_path = root / "cold-intent.json"
            draft.write_text(json.dumps(self.intent, indent=2), encoding="ascii")
            run("build", "--input", draft, "--output", intent_path)
            self.assertEqual(intent_path.read_bytes(), self.intent_bytes)
            run("inspect", "--intent", intent_path, "--output", root / "inspect.json")
            evidence_path = root / "review.txt"
            evidence_path.write_bytes(
                b"reviewed synthetic cold intent and card identity"
            )
            approval_paths = []
            for role, key, private in (
                ("author", self.author, self.author_private),
                ("independent-reviewer", self.reviewer, self.reviewer_private),
            ):
                statement = root / (role + "-statement.json")
                preimage = root / (role + "-preimage.bin")
                signature = root / (role + "-signature.bin")
                approval = root / (role + "-approval.json")
                run(
                    "request-approval",
                    "--intent",
                    intent_path,
                    "--role",
                    role,
                    "--principal-id",
                    key["principal_id"],
                    "--key-id",
                    key["key_id"],
                    "--signed-at-utc",
                    "2026-12-02T10:00:00+00:00",
                    "--approval-expires-utc",
                    "2026-12-03T08:00:00+00:00",
                    "--review-evidence",
                    evidence_path,
                    "--output",
                    statement,
                )
                run(
                    "emit-signing-preimage",
                    "--statement",
                    statement,
                    "--output",
                    preimage,
                )
                signature.write_bytes(private.sign(preimage.read_bytes()))
                run(
                    "assemble-approval",
                    "--statement",
                    statement,
                    "--signature",
                    signature,
                    "--output",
                    approval,
                )
                approval_paths.append(approval)
            root_path = root / "trust-root.json"
            keyset_path = root / "trust-keyset.json"
            root_path.write_bytes(self.root)
            keyset_path.write_bytes(self.keyset)
            shared = (
                "--intent",
                intent_path,
                "--approval",
                approval_paths[0],
                "--approval",
                approval_paths[1],
                "--trust-root",
                root_path,
                "--trust-keyset",
                keyset_path,
                "--trusted-root-sha256",
                self.pin,
                "--minimum-seen-epoch",
                "3",
                "--now",
                "2026-12-02T12:02:00+00:00",
            )
            verification = root / "verified.json"
            run("verify", *shared, "--output", verification)
            report = crypto.strict_json_loads(verification.read_bytes())
            self.assertTrue(report["offline_approval_consistency_verified"])
            self.assertFalse(report["execution_authorized"])
            held_path = root / "held.json"
            waveform_path = root / "waveform.bin"
            held_path.write_bytes(
                crypto.canonical_json_bytes(held_fixture(self.intent_bytes))
            )
            waveform_path.write_bytes(WAVEFORM)
            binding_path = root / "held-binding.json"
            run(
                "bind-held",
                *shared,
                "--held",
                held_path,
                "--waveform",
                waveform_path,
                "--output",
                binding_path,
            )
            binding = crypto.strict_json_loads(binding_path.read_bytes())
            self.assertTrue(binding["offline_consistency_verified"])
            self.assertFalse(binding["trusted_kernel_held_capture"])
            run("verify", *shared, "--output", verification, expected=2)
            alias = root / "alias.json"
            alias.symlink_to(intent_path)
            run("inspect", "--intent", alias, expected=2)
            fifo = root / "unwritten.fifo"
            os.mkfifo(fifo)
            run("inspect", "--intent", fifo, expected=2)
        with self.assertRaises(cold.ColdIntentError):
            self.verify(approval_documents=None)
        evidence = held_fixture(self.intent_bytes)
        evidence["epoch_index"] = False
        with self.assertRaises(cold.ColdIntentError):
            self.bind(evidence)
        evidence = held_fixture(self.intent_bytes)
        evidence["helper"]["abi"] = True
        with self.assertRaises(cold.ColdIntentError):
            self.bind(evidence)
        with self.assertRaises(cold.ColdIntentError):
            self.bind(previous_session_nonces=None)


if __name__ == "__main__":
    unittest.main()
