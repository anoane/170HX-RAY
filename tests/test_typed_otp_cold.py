# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic, read-only tests of source-typed OTP cold evidence."""

import base64
import copy
import datetime
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import otp_vfi_append as otp
from tests.test_live_otp_import import bound_fixture
from xray_live_otp_import import (
    _canonical,
    _sha,
    verify_two_person_approval,
)
from xray_typed_otp_cold import (
    TypedColdError,
    _expected_pulses,
    _require_post_power_capture,
    validate_cold_receipt,
    verify_cold,
    verify_typed_journal,
)


class TypedColdTests(unittest.TestCase):
    def test_held_capture_cannot_be_substituted_after_power_cycle(self):
        power = {"powered_on_utc": "2026-12-30T12:02:00+00:00"}
        held = {
            "card_started_utc": "2026-12-30T12:00:00+00:00",
            "capture_generated_utc": "2026-12-30T12:01:00+00:00",
            "main_dsov": 0, "rir_dsov": 0,
        }
        with self.assertRaisesRegex(TypedColdError, "predates attested power-on"):
            _require_post_power_capture(held, power)
        held["capture_generated_utc"] = "2026-12-30T12:03:00+00:00"
        held["card_started_utc"] = "2026-12-30T12:04:00+00:00"
        with self.assertRaisesRegex(TypedColdError, "held DSOV=0"):
            _require_post_power_capture(held, power)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.state.mkdir(mode=0o700)
        self.intent, _rows = bound_fixture()
        self.intent_path = self.root / "intent.json"
        self.trust_path = self.root / "trust.json"
        self.approvals_path = self.root / "approvals.json"
        self._keys = [(role, Ed25519PrivateKey.generate())
                      for role in ("author", "reviewer")]
        keys = []
        for role, private in self._keys:
            pem = private.public_key().public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            ).decode("ascii")
            keys.append({"id": role, "role": role, "revoked": False,
                         "public_key_pem": pem})
        self.trust = {"schema": "170hx-xray-typed-otp-trust-v1", "keys": keys}
        self.trust_path.write_bytes(_canonical(self.trust))
        self._sign_intent()
        self.held_path = self.root / "held-state.json"
        self.held_path.write_text("{}", encoding="utf-8")
        self.runtime_baseline = list(self.intent["baseline_main_rows"])
        self.runtime_baseline[500] ^= 0x10000000
        held = {
            "file_sha256": _sha(self.held_path.read_bytes()),
            "runtime_baseline": self.runtime_baseline,
        }
        held_patch = mock.patch.object(otp, "validate_held_state_capture",
                                       return_value=held)
        held_patch.start()
        self.addCleanup(held_patch.stop)
        self.journal_path = self.state / "0000-01-00-0-typed-test.jsonl"
        self.pulses, self.expected_runtime = _expected_pulses(
            self.intent, self.runtime_baseline)
        _cold_pulses, self.expected = _expected_pulses(self.intent)
        self._write_journal()

    def _sign_intent(self):
        self.intent["live_binding"]["trust_store_sha256"] = _sha(
            self.trust_path.read_bytes())
        self.intent["intent_sha256"] = _sha(_canonical(
            {key: value for key, value in self.intent.items()
             if key != "intent_sha256"}))
        self.intent_path.write_bytes(_canonical(self.intent))
        message = b"170HX-XRAY typed OTP intent v1\0" + bytes.fromhex(
            self.intent["intent_sha256"])
        signatures = [{"key_id": role,
                       "signature_base64": base64.b64encode(
                           private.sign(message)).decode("ascii")}
                      for role, private in self._keys]
        self.approvals = {
            "schema": "170hx-xray-typed-otp-approvals-v1",
            "intent_sha256": self.intent["intent_sha256"],
            "signatures": signatures,
        }
        self.approvals_path.write_bytes(_canonical(self.approvals))
        self.certified = verify_two_person_approval(
            self.intent, self.approvals, self.trust)

    def _write_journal(self, *, changed_target=False, omit_final=False):
        binding = {
            "bdf": self.intent["bdf"],
            "path": str(self.intent_path),
            "file_sha256": _sha(self.intent_path.read_bytes()),
            "content_sha256": self.intent["intent_sha256"],
            "profile_id": f"{self.intent['source_variant']}-typed-otp-experimental",
        }
        boot = "12345678-1234-1234-1234-123456789abc"
        journal = otp.DurableJournal(
            self.journal_path, binding, boot,
            self.intent["live_binding"]["tool_sha256"],
            write_strategy=(otp.STRATEGY_PUBLIC_DIRECT if self.intent[
                "source_variant"] == "console" else otp.STRATEGY_EVIDENCE_GUARDED))
        prefix = [
            ("CREATED", "session-created"),
            ("IDENTITY_BOUND", "identity-bound"),
            ("RUNTIME_AUTHORIZED", "runtime-authorized"),
            ("LIVE_PREFLIGHT", "typed-live-preflight"),
            ("OPERATOR_CONFIRMED", "typed-operator-confirmed"),
            ("GOLDILOCKS_PASSIVE", "goldilocks-passive"),
            ("LIVE_IMAGE_BOUND", "live-image-bound"),
            ("SETUP_INTENT", "setup-intent"),
        ]
        if self.intent["source_variant"] == "cimp":
            prefix.append(("EN_LATCHED", "en-latched"))
        prefix.extend([
            ("SENSE_BOUNDARY", "sense-command-boundary"),
            ("SENSE_VERIFIED", "sense-verified"),
            ("ARMED", "armed"),
            ("ARMED_IMAGE_BOUND", "armed-image-bound"),
        ])
        for state, event in prefix:
            details = ({"complete_main_u32le_sha256":
                        otp._packed_sha256(self.runtime_baseline)}
                       if event in ("typed-live-preflight", "live-image-bound",
                                    "armed-image-bound") else {})
            if event == "session-created":
                details["held_state_capture_sha256"] = _sha(
                    self.held_path.read_bytes())
                details["otp_backend_sha256"] = self.intent[
                    "live_binding"]["otp_backend_sha256"]
                details["signed_approval"] = self.certified
            if event == "runtime-authorized":
                details.update({
                    "signed_approval": self.certified,
                    "intent_path": str(self.intent_path),
                    "intent_file_sha256": _sha(self.intent_path.read_bytes()),
                    "approvals_path": str(self.approvals_path),
                    "approvals_file_sha256": _sha(self.approvals_path.read_bytes()),
                    "trust_store_path": str(self.trust_path),
                    "trust_store_file_sha256": _sha(self.trust_path.read_bytes()),
                })
            journal.append(state, event, **details)
        current = list(self.runtime_baseline)
        for index, pulse in enumerate(self.pulses):
            row, target = pulse["row"], pulse["target"]
            token = f"{index + 1:032x}"
            commit_target = target + 1 if changed_target else target
            journal.append(
                "ATTEMPT_COMMITTED", "attempt-committed",
                plane=pulse["plane"], row=row,
                step=pulse["stage"],
                expected_old=f"0x{pulse['old']:08x}",
                target=f"0x{commit_target:08x}",
                delta=f"0x{pulse['delta']:08x}",
                attempt_token=token,
                before_image_sha256=pulse["before_image_sha256"])
            sequence = []
            if self.intent["source_variant"] == "console":
                sequence.append(("GPIO_HIGH_BOUNDARY", "gpio-high-boundary"))
            sequence.extend((
                ("COMMAND_BOUNDARY", "program-command-boundary"),
                ("COMMAND_ISSUED", "program-command-issued"),
                ("COMMAND_IDLE", "program-command-idle"),
            ))
            if self.intent["source_variant"] == "console":
                sequence.append(("GPIO_LOW", "gpio-low"))
            for state, event in sequence:
                journal.append(state, event, row=row, step=pulse["stage"],
                               attempt_token=token)
            current[row] = target
            if self.intent["source_variant"] == "console":
                journal.append(
                    "ROW_VERIFIED", "row-verified", row=row,
                    step=pulse["stage"], attempt_token=token,
                    word=f"0x{target:08x}", target=f"0x{target:08x}")
            else:
                journal.append(
                    "PREFIX_IMAGE_VERIFIED", "prefix-image-verified",
                    row=row, attempt_token=token,
                    complete_main_u32le_sha256=otp._packed_sha256(current))
        if not omit_final:
            journal.append(
                "FINAL_IMAGE_VERIFIED", "typed-final-image-verified",
                complete_main_u32le_sha256=otp._packed_sha256(current))
        journal.append(
            "PENDING_COLD_VERIFY", "session-terminal",
            rows_verified=[op["row"] for op in self.intent["operations"]],
            cold_verify_required=True, execution_qualified=False)
        journal.close()

    def test_exact_source_typed_journal_verifies(self):
        result = verify_typed_journal(
            self.intent_path, self.journal_path, self.held_path)
        self.assertEqual(result["status"], "PENDING_COLD_VERIFY")
        self.assertEqual(result["physical_pulses"], 1)
        self.assertEqual(result["expected_main"], self.expected)

    def test_console_ff_uses_two_distinct_cold_verifiable_pulses(self):
        self.journal_path.unlink()
        intent = copy.deepcopy(self.intent)
        intent["source_variant"] = "console"
        intent["source_format"] = "console-master-plan-v2"
        mirror = copy.deepcopy(intent["operations"][0])
        mirror["row"] = 7
        intent["operations"].append(mirror)
        word = (2 << 16) | (11 << 6) | 1
        intent["operations"].append({
            "plane": "ff", "group": "ff-chain1", "row": 301,
            "chain": 1, "block": 11, "logical_before": 0,
            "logical_after": 2, "before": 0, "after": word, "word": word,
        })
        final = list(intent["baseline_main_rows"])
        for operation in intent["operations"]:
            final[operation["row"]] = operation["after"]
        intent["proposed_main_sha256"] = otp._packed_sha256(final)
        self.intent = intent
        self._sign_intent()
        self.pulses, self.expected_runtime = _expected_pulses(
            intent, self.runtime_baseline)
        _cold_pulses, self.expected = _expected_pulses(intent)
        self._write_journal()
        result = verify_typed_journal(
            self.intent_path, self.journal_path, self.held_path)
        self.assertEqual(result["physical_pulses"], 4)
        self.assertEqual(result["verified_rows"], [6, 7, 301])

    def test_changed_target_with_valid_hash_chain_is_rejected(self):
        self.journal_path.unlink()
        self._write_journal(changed_target=True)
        with self.assertRaisesRegex(TypedColdError, "signed image replay"):
            verify_typed_journal(
                self.intent_path, self.journal_path, self.held_path)

    def test_missing_final_complete_image_is_rejected(self):
        self.journal_path.unlink()
        self._write_journal(omit_final=True)
        with self.assertRaisesRegex(TypedColdError, "final verification"):
            verify_typed_journal(
                self.intent_path, self.journal_path, self.held_path)

    def test_hash_chain_tamper_is_rejected(self):
        lines = self.journal_path.read_text(encoding="utf-8").splitlines()
        record = json.loads(lines[-2])
        record["details"]["complete_main_u32le_sha256"] = "0" * 64
        lines[-2] = json.dumps(record, sort_keys=True)
        self.journal_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(TypedColdError, "event digest differs"):
            verify_typed_journal(
                self.intent_path, self.journal_path, self.held_path)

    def test_cold_receipt_does_not_claim_feature_health(self):
        capture = self.root / "capture.json"
        capture.write_text("{}", encoding="utf-8")
        attestation = self.root / "attestation.json"
        attestation.write_text("{}", encoding="utf-8")
        post_boot = self.root / "post-boot-id"
        post_boot.write_text(
            "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee\n", encoding="ascii")
        identity = self.intent["live_binding"]["identity"]
        native = {
            "path": str(capture), "file_sha256": _sha(capture.read_bytes()),
            "identity": identity, "main": self.expected,
            "rir": self.intent["live_binding"]["rir"],
        }
        later = datetime.datetime.now(
            datetime.timezone.utc) + datetime.timedelta(minutes=1)  # noqa: UP017  # Python 3.9
        power = ({"host_remained_powered": False,
                  "powered_off_utc": later.isoformat(),
                  "powered_on_utc": (later + datetime.timedelta(minutes=1)).isoformat()},
                 attestation.read_bytes())
        native.update({
            "capture_generated_utc": (later + datetime.timedelta(minutes=2)).isoformat(),
            "card_started_utc": (later + datetime.timedelta(minutes=3)).isoformat(),
            "main_dsov": 1, "rir_dsov": 1,
        })
        with mock.patch.object(otp, "_validate_native_cold_capture",
                               return_value=native) as native_validator, \
                mock.patch.object(otp, "_validate_power_attestation",
                                  return_value=power) as power_validator:
            receipt = verify_cold(
                self.intent_path, self.journal_path, self.held_path,
                capture, attestation,
                post_boot_id_path=str(post_boot))
        self.assertEqual(receipt["status"], "COLD_PERSISTENCE_VERIFIED")
        self.assertFalse(receipt["feature_validation_complete"])
        self.assertFalse(receipt["execution_qualified"])
        native_validator.assert_called_once()
        power_validator.assert_called_once()
        receipt_path = self.root / "receipt.json"
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        with mock.patch.object(otp, "_validate_native_cold_capture",
                               return_value=native) as native_validator, \
                mock.patch.object(otp, "_validate_power_attestation",
                                  return_value=power) as power_validator:
            validated = validate_cold_receipt(receipt_path)
        self.assertEqual(validated["status"], "COLD_PERSISTENCE_VERIFIED")
        native_validator.assert_called_once()
        power_validator.assert_called_once()
        canonical_receipt = Path(str(self.journal_path) + ".cold.json")
        canonical_receipt.write_text(json.dumps(receipt), encoding="utf-8")
        with mock.patch.object(otp, "_validate_native_cold_capture",
                               return_value=native), \
                mock.patch.object(otp, "_validate_power_attestation",
                                  return_value=power):
            otp.assert_no_unresolved_journals(
                self.state, {"bdf": self.intent["bdf"]},
                self.state / "0000-01-00-0-next.jsonl")

    def test_receipt_requires_fresh_physical_evidence_revalidation(self):
        capture = self.root / "capture.json"
        capture.write_text("{}", encoding="utf-8")
        attestation = self.root / "attestation.json"
        attestation.write_text("{}", encoding="utf-8")
        post_boot = self.root / "post-boot-id"
        post_boot.write_text(
            "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee\n", encoding="ascii")
        identity = self.intent["live_binding"]["identity"]
        native = {
            "path": str(capture), "file_sha256": _sha(capture.read_bytes()),
            "identity": identity, "main": self.expected,
            "rir": self.intent["live_binding"]["rir"],
        }
        later = datetime.datetime.now(
            datetime.timezone.utc) + datetime.timedelta(minutes=1)  # noqa: UP017  # Python 3.9
        power = ({"host_remained_powered": False,
                  "powered_off_utc": later.isoformat(),
                  "powered_on_utc": (later + datetime.timedelta(minutes=1)).isoformat()},
                 attestation.read_bytes())
        native.update({
            "capture_generated_utc": (later + datetime.timedelta(minutes=2)).isoformat(),
            "card_started_utc": (later + datetime.timedelta(minutes=3)).isoformat(),
            "main_dsov": 1, "rir_dsov": 1,
        })
        with mock.patch.object(otp, "_validate_native_cold_capture",
                               return_value=native), \
                mock.patch.object(otp, "_validate_power_attestation",
                                  return_value=power):
            receipt = verify_cold(
                self.intent_path, self.journal_path, self.held_path,
                capture, attestation,
                post_boot_id_path=str(post_boot))
        receipt_path = self.root / "receipt.json"
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        with (mock.patch.object(otp, "_validate_native_cold_capture",
                                side_effect=otp.VfiAppendError("native image changed")),
              self.assertRaisesRegex(otp.VfiAppendError, "native image changed")):
            validate_cold_receipt(receipt_path)


if __name__ == "__main__":
    unittest.main()
