# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline tests for strict multi-epoch advancement; no hardware is accessed."""

import base64
import copy
import datetime
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto
import xray_epoch_routes as routes
import xray_epoch_validation as validation
from tests.test_epoch_validation import build_fixture

NOW = datetime.datetime(
    2026, 12, 2, 12, 10, tzinfo=datetime.timezone.utc  # noqa: UP017 -- Python 3.9
)


def hx(value):
    return f"0x{value:08x}"


def key(principal, roles):
    private = Ed25519PrivateKey.generate()
    der = private.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private, {
        "key_id": crypto.key_id_from_spki_der(der),
        "principal_id": principal,
        "roles": list(roles),
        "spki_der_base64": base64.b64encode(der).decode("ascii"),
        "not_before_utc": "2026-12-01T00:00:00+00:00",
        "expires_utc": "2027-12-01T00:00:00+00:00",
        "revoked_at_utc": None,
    }


def signed(payload, artifact_type, private, public, signed_at):
    statement = routes.make_statement(
        payload, artifact_type, "epoch-test", public["key_id"], signed_at
    )
    signature = private.sign(routes.signing_preimage(statement))
    return routes.canonical_bytes(routes.assemble_signed(statement, signature))


def target(route):
    return {
        "schema": routes.TARGET_SCHEMA,
        "domain_bdf": "0000:01:00.0",
        "physical_path": "pci-0000:00:01.0/0000:01:00.0",
        "board_id": "board-a",
        "board_revision": "rev-a",
        "serial": "SERIAL-1",
        "initial_device": "0x20c2",
        "expected_final_device": "0x20b5" if route == "convert-a100-20b5" else "0x20c2",
        "target_hbm_gib": 80,
        "capacity_projection_sha256": "0" * 64,
        "source_vbios_sha256": "1" * 64,
        "target_vbios_filename": (
            routes.A100_VBIOS_FILENAME if route == "convert-a100-20b5" else None
        ),
        "target_vbios_sha256": (
            routes.A100_VBIOS_SHA256 if route == "convert-a100-20b5" else None
        ),
        "target_vbios_size_bytes": (
            routes.A100_VBIOS_SIZE_BYTES if route == "convert-a100-20b5" else None
        ),
    }


def recovery():
    return {
        "schema": routes.RECOVERY_SCHEMA,
        "board_id": "board-a",
        "spi_backup_sha256": "3" * 64,
        "spi_backup_size_bytes": 1048576,
        "external_programmer_profile_sha256": "4" * 64,
        "recovery_procedure_sha256": "5" * 64,
        "restore_test_artifact_sha256": "6" * 64,
        "restore_test_status": "independently-verified",
        "otp_recovery_claimed": False,
    }


def capture_payload(campaign, route, purpose, stage_index, stage_id, receipt_sha,
                    main, rir, device, vbios, boot, power_cycle, cold,
                    captured_at):
    return {
        "schema": routes.CAPTURE_SCHEMA,
        "campaign_id": campaign,
        "route_id": route,
        "purpose": purpose,
        "stage_index": stage_index,
        "stage_id": stage_id,
        "receipt_sha256": receipt_sha,
        "captured_at_utc": captured_at,
        "source_mode": "kernel-owned-exclusive-live",
        "capture_transaction_id": f"capture-{stage_id}-{stage_index}",
        "helper_sha256": "7" * 64,
        "domain_bdf": "0000:01:00.0",
        "physical_path": "pci-0000:00:01.0/0000:01:00.0",
        "board_id": "board-a",
        "board_revision": "rev-a",
        "serial": "SERIAL-1",
        "device": device,
        "vbios_sha256": vbios,
        "boot_id": boot,
        "power_cycle_id": power_cycle,
        "cold_power_cycle": cold,
        "owner_exclusive": True,
        "hardware_atomic_snapshot": False,
        "main_passes_equal": True,
        "rir_passes_equal": True,
        "main_words": [hx(value) for value in main],
        "rir_words": [hx(value) for value in rir],
        "main_sha256": crypto.packed_u32le_sha256(main),
        "main_idv2": crypto.state_id_v2(main),
        "rir_sha256": crypto.packed_u32le_sha256(rir),
    }


class EpochRouteTests(unittest.TestCase):
    def setUp(self):
        self.executor_private, self.executor_key = key(
            "executor", ("executor-receipt",)
        )
        self.capture_private, self.capture_key = key(
            "capture-team", ("capture-attestor",)
        )
        self.trust = {
            "schema": routes.TRUST_SCHEMA,
            "trust_domain": "epoch-test",
            "valid_from_utc": "2026-12-01T00:00:00+00:00",
            "expires_utc": "2027-12-01T00:00:00+00:00",
            "keys": [self.executor_key, self.capture_key],
        }
        self.trust_bytes = routes.canonical_bytes(self.trust)
        self.trust_pin = routes.sha256_hex(self.trust_bytes)
        self.campaign = "campaign-epoch-test"
        self.main = [0] * 512
        self.rir = [0] * 8

    def initialize(self, route="convert-a100-20b5"):
        baseline = capture_payload(
            self.campaign, route, "baseline", -1, "baseline", None,
            self.main, self.rir, "0x20c2", "1" * 64, "boot-0", "power-0",
            False, "2026-12-02T12:00:00+00:00",
        )
        signed_baseline = signed(
            baseline, "capture", self.capture_private, self.capture_key,
            "2026-12-02T12:01:00+00:00",
        )
        return routes.initialize_route(
            route, self.campaign, target(route), recovery(), signed_baseline,
            self.trust_bytes, self.trust_pin, NOW,
        )

    def make_epoch(self, state, post_main=None, post_device=None,
                   post_vbios=None, same_signer=False,
                   binding_overrides=None):
        stage = state["stages"][state["current_stage_index"]]
        event_base = datetime.datetime(
            2026, 12, 2, 12, 2, tzinfo=datetime.timezone.utc
        ) + datetime.timedelta(seconds=4 * stage["index"])
        def event_time(seconds):
            return (event_base + datetime.timedelta(seconds=seconds)).isoformat()
        baseline = state["baseline"]
        before_main = [int(value, 16) for value in baseline["main_words"]]
        before_rir = [int(value, 16) for value in baseline["rir_words"]]
        after_main = list(before_main if post_main is None else post_main)
        if post_main is None and stage["kind"].startswith("otp-"):
            after_main[222 + stage["index"]] |= 1 << stage["index"]
        device = post_device or stage["expected_post_device"]
        vbios = post_vbios or baseline["vbios_sha256"]
        cold = stage["requires_cold_power_cycle"]
        boot = "boot-{}".format(stage["index"] + 1) if cold else baseline["boot_id"]
        power = "power-{}".format(stage["index"] + 1) if cold else baseline["power_cycle_id"]
        if stage["kind"] == "signed-vbios-migration":
            bindings = {
                "board_id": state["target"]["board_id"],
                "source_vbios_sha256": baseline["vbios_sha256"],
                "target_hbm_gib": state["target"]["target_hbm_gib"],
                "capacity_projection_sha256": state["target"][
                    "capacity_projection_sha256"
                ],
                "target_vbios_filename": state["target"]["target_vbios_filename"],
                "target_vbios_sha256": state["target"]["target_vbios_sha256"],
                "target_vbios_size_bytes": state["target"]["target_vbios_size_bytes"],
                "spi_backup_sha256": state["recovery"]["spi_backup_sha256"],
                "external_programmer_profile_sha256": state["recovery"]["external_programmer_profile_sha256"],
                "recovery_procedure_sha256": state["recovery"]["recovery_procedure_sha256"],
                "restore_test_artifact_sha256": state["recovery"]["restore_test_artifact_sha256"],
            }
        elif stage["kind"] == "efi-driver-continuation":
            bindings = {
                "efi_artifact_sha256": "8" * 64,
                "driver_artifact_sha256": "9" * 64,
                "driver_patch_manifest_sha256": "a" * 64,
                "software_validation_sha256": "b" * 64,
            }
        else:
            bindings = {
                "native_plan_sha256": "c" * 64,
                "authorization_bundle_sha256": "d" * 64,
                "waveform_profile_sha256": "e" * 64,
                "electrical_qualification_sha256": "f" * 64,
            }
        if binding_overrides:
            bindings.update(binding_overrides)
        receipt = {
            "schema": routes.RECEIPT_SCHEMA,
            "campaign_id": state["campaign_id"],
            "route_id": state["route_id"],
            "stage_index": stage["index"],
            "stage_id": stage["stage_id"],
            "stage_kind": stage["kind"],
            "prior_state_sha256": routes.sha256_hex(routes.canonical_bytes(state)),
            "plan_sha256": "c" * 64,
            "journal_sha256": "d" * 64,
            "attestation_sha256": "e" * 64,
            "completed_at_utc": event_time(0),
            "pre_state": {
                "main_sha256": baseline["main_sha256"],
                "main_idv2": baseline["main_idv2"],
                "rir_sha256": baseline["rir_sha256"],
                "device": baseline["device"],
                "vbios_sha256": baseline["vbios_sha256"],
                "boot_id": baseline["boot_id"],
                "power_cycle_id": baseline["power_cycle_id"],
            },
            "expected_post": {
                "main_sha256": crypto.packed_u32le_sha256(after_main),
                "main_idv2": crypto.state_id_v2(after_main),
                "rir_sha256": crypto.packed_u32le_sha256(before_rir),
                "device": device,
                "vbios_sha256": vbios,
                "boot_id": boot,
                "power_cycle_id": power,
            },
            "operation_bindings": bindings,
            "command_outcome": "unambiguous-complete",
            "source_proven_low": True,
            "controller_poisoned": False,
            "ambiguous_attempt": False,
        }
        signed_receipt = signed(
            receipt, "receipt", self.executor_private, self.executor_key,
            event_time(1),
        )
        capture = capture_payload(
            state["campaign_id"], state["route_id"], "post-stage-live",
            stage["index"], stage["stage_id"], routes.sha256_hex(signed_receipt),
            after_main, before_rir, device, vbios, boot, power, cold,
            event_time(2),
        )
        capture_private = self.executor_private if same_signer else self.capture_private
        capture_key = self.executor_key if same_signer else self.capture_key
        signed_capture = signed(
            capture, "capture", capture_private, capture_key,
            event_time(3),
        )
        return routes.canonical_bytes(state), signed_receipt, signed_capture

    def make_refresh(self, state, captured_at, overrides=None):
        stage = state["stages"][state["current_stage_index"]]
        baseline = state["baseline"]
        captured = capture_payload(
            state["campaign_id"], state["route_id"], "baseline-refresh",
            stage["index"], stage["stage_id"], None,
            [int(word, 16) for word in baseline["main_words"]],
            [int(word, 16) for word in baseline["rir_words"]],
            baseline["device"], baseline["vbios_sha256"],
            baseline["boot_id"], baseline["power_cycle_id"], False,
            captured_at.isoformat(),
        )
        captured["capture_transaction_id"] = "refresh-" + captured_at.isoformat()
        captured["helper_sha256"] = baseline["helper_sha256"]
        captured["prior_state_sha256"] = routes.sha256_hex(
            routes.canonical_bytes(state)
        )
        captured["refresh_origin_capture_sha256"] = baseline.get(
            "refresh_origin_capture_sha256", baseline["capture_sha256"]
        )
        if overrides:
            captured.update(overrides)
        return signed(
            captured, "capture", self.capture_private, self.capture_key,
            (captured_at + datetime.timedelta(seconds=1)).isoformat(),
        )

    def accept_validation(self, state, signed_receipt, signed_capture):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = build_fixture(root)
            replacements = {
                "capture.bin": signed_capture,
                "cold-receipt.json": signed_receipt,
            }
            for path, data in replacements.items():
                (root / path).write_bytes(data)
                artifact = next(item for item in manifest["artifacts"]
                                if item["path"] == path)
                artifact["sha256"] = validation.sha256_hex(data)
                artifact["size_bytes"] = len(data)
            latest = state["completed_epochs"][-1]
            previous = (None if len(state["completed_epochs"]) == 1 else
                        state["completed_epochs"][-2][
                            "functional_validation_manifest_sha256"
                        ])
            manifest.update({
                "campaign_id": state["campaign_id"],
                "route_id": state["route_id"],
                "epoch_index": latest["index"],
                "epoch_label": latest["stage_id"],
            })
            manifest["target"].update({
                "bdf": state["target"]["domain_bdf"],
                "vendor": "0x10de",
                "device": state["baseline"]["device"],
                "serial": state["target"]["serial"],
                "board_id": state["target"]["board_id"],
                "board_revision": state["target"]["board_revision"],
            })
            manifest["state_binding"] = {
                "main_idv2": state["baseline"]["main_idv2"],
                "main_sha256": state["baseline"]["main_sha256"],
                "rir_sha256": state["baseline"]["rir_sha256"],
                "capture_artifact_sha256": validation.sha256_hex(signed_capture),
                "cold_receipt_artifact_sha256": validation.sha256_hex(signed_receipt),
                "prior_epoch_validation_sha256": previous,
            }
            manifest["cold_cycle"]["boot_id"] = state["baseline"]["boot_id"]
            manifest["epoch_binding_sha256"] = validation.epoch_binding_sha256(manifest)
            for result in manifest["test_results"]:
                result["epoch_binding_sha256"] = manifest["epoch_binding_sha256"]
            manifest_bytes = validation.canonical_json(manifest)
            closed, report = routes.accept_epoch_validation(
                routes.canonical_bytes(state), manifest_bytes, root
            )
            self.assertEqual(report["overall_status"], "PASS")
            return closed

    def test_initialization_and_next_request_are_nonexecuting(self):
        state = self.initialize()
        routes.validate_state(state)
        request = routes.next_plan_request(state, NOW)
        self.assertEqual(request["stage"]["stage_id"], "common-topology")
        self.assertEqual(len(request["exact_baseline"]["main_words"]), 512)
        self.assertFalse(request["execution_authorized"])
        self.assertFalse(state["next_epoch_execution_eligible"])

    def test_next_request_refuses_malformed_baseline_capture_time(self):
        state = self.initialize()
        state["baseline"]["captured_at_utc"] = "not-a-time"
        with self.assertRaisesRegex(routes.EpochRouteError, "must be ISO-8601"):
            routes.next_plan_request(state, NOW)

    def test_next_request_refuses_stale_or_future_baseline_but_inspect_is_archival(self):
        state = self.initialize()
        state_bytes = routes.canonical_bytes(state)
        stale_now = NOW + datetime.timedelta(minutes=6)
        future_now = NOW - datetime.timedelta(minutes=11)
        for check_now in (stale_now, future_now):
            with self.subTest(check_now=check_now):
                with self.assertRaisesRegex(
                    routes.EpochRouteError, "outside the current freshness window"
                ):
                    routes.next_plan_request(state, check_now)
        inspection = routes.inspect_state(state_bytes)
        self.assertEqual(inspection["generation"], 0)
        self.assertFalse(inspection["execution_authorized"])

    def test_signed_same_state_refresh_reopens_stale_planning_request(self):
        state = self.initialize()
        now = NOW + datetime.timedelta(minutes=20)
        with self.assertRaisesRegex(routes.EpochRouteError, "freshness window"):
            routes.next_plan_request(state, now)
        capture = self.make_refresh(state, now - datetime.timedelta(seconds=2))
        refreshed = routes.refresh_baseline(
            routes.canonical_bytes(state), capture,
            self.trust_bytes, self.trust_pin, now,
        )
        self.assertEqual(refreshed["generation"], 0)
        self.assertEqual(refreshed["current_stage_index"], 0)
        self.assertEqual(refreshed["baseline"]["refresh_origin_capture_sha256"],
                         state["baseline"]["capture_sha256"])
        self.assertFalse(refreshed["execution_authorized"])
        self.assertFalse(refreshed["next_epoch_execution_eligible"])
        altered_state = copy.deepcopy(refreshed)
        altered_state["baseline"]["captured_at_utc"] = now.isoformat()
        with self.assertRaisesRegex(routes.EpochRouteError,
                                    "differs from its signed capture proof"):
            routes.validate_state(altered_state)
        altered_origin = copy.deepcopy(refreshed)
        altered_origin["baseline"]["refresh_origin_capture_sha256"] = "f" * 64
        with self.assertRaisesRegex(routes.EpochRouteError,
                                    "differs from its signed capture proof"):
            routes.validate_state(altered_origin)
        altered_campaign = copy.deepcopy(refreshed)
        altered_campaign["campaign_id"] = "different-campaign"
        with self.assertRaisesRegex(routes.EpochRouteError,
                                    "capture binding differs at campaign_id"):
            routes.validate_state(altered_campaign)
        request = routes.next_plan_request(refreshed, now)
        self.assertEqual(request["stage"]["stage_id"], "common-topology")
        self.assertEqual(request["exact_baseline"]["capture_sha256"],
                         routes.sha256_hex(capture))
        later = now + datetime.timedelta(seconds=60)
        repeated_capture = self.make_refresh(
            refreshed, later - datetime.timedelta(seconds=2)
        )
        repeated = routes.refresh_baseline(
            routes.canonical_bytes(refreshed), repeated_capture,
            self.trust_bytes, self.trust_pin, later,
        )
        self.assertEqual(
            repeated["baseline"]["refresh_origin_capture_sha256"],
            state["baseline"]["capture_sha256"],
        )
        self.assertEqual(repeated["generation"], 0)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "state.json").write_bytes(routes.canonical_bytes(state))
            (root / "capture.json").write_bytes(capture)
            (root / "trust.json").write_bytes(self.trust_bytes)
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "170hx_epoch_route.py"),
                 "refresh-baseline", "--state", str(root / "state.json"),
                 "--capture", str(root / "capture.json"),
                 "--trust-keyset", str(root / "trust.json"),
                 "--trusted-keyset-sha256", self.trust_pin,
                 "--now", now.isoformat(),
                 "--output", str(root / "refreshed.json")],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                routes.load_canonical((root / "refreshed.json").read_bytes()),
                refreshed,
            )

        # A completed epoch retains its original signed post-stage anchor.
        old_bytes, receipt, post_capture = self.make_epoch(state)
        pending = routes.advance_route(
            old_bytes, receipt, post_capture, self.trust_bytes, self.trust_pin,
            NOW,
        )
        closed = self.accept_validation(pending, receipt, post_capture)
        post_refresh = self.make_refresh(
            closed, now - datetime.timedelta(seconds=2)
        )
        rebased = routes.refresh_baseline(
            routes.canonical_bytes(closed), post_refresh,
            self.trust_bytes, self.trust_pin, now,
        )
        self.assertEqual(
            rebased["baseline"]["refresh_origin_capture_sha256"],
            closed["completed_epochs"][-1]["signed_capture_sha256"],
        )
        routes.validate_state(rebased)
        self.assertEqual(routes.next_plan_request(rebased, now)["stage"]["index"], 1)

    def test_refresh_rejects_replay_drift_and_pending_validation(self):
        state = self.initialize()
        now = NOW + datetime.timedelta(minutes=20)
        timestamp = now - datetime.timedelta(seconds=2)
        baseline = state["baseline"]
        cases = (
            ({"prior_state_sha256": "0" * 64}, "exact prior route-state"),
            ({"refresh_origin_capture_sha256": "f" * 64},
             "original stage capture"),
            ({"capture_transaction_id": baseline["capture_transaction_id"]},
             "reused the prior capture"),
            ({"captured_at_utc": baseline["captured_at_utc"]},
             "outside the signed exact-current freshness window"),
            ({"boot_id": "unexpected-boot"}, "changed exact-current state at boot_id"),
            ({"cold_power_cycle": True}, "must not claim a cold power cycle"),
            ({"device": "0x20b5"}, "changed exact-current state at device"),
        )
        for overrides, message in cases:
            with self.subTest(overrides=overrides):
                capture = self.make_refresh(state, timestamp, overrides)
                with self.assertRaisesRegex(routes.EpochRouteError, message):
                    routes.refresh_baseline(
                        routes.canonical_bytes(state), capture,
                        self.trust_bytes, self.trust_pin, now,
                    )
        altered_main = [int(word, 16) for word in baseline["main_words"]]
        altered_main[0] = 1
        image_drift = {
            "main_words": [hx(word) for word in altered_main],
            "main_sha256": crypto.packed_u32le_sha256(altered_main),
            "main_idv2": crypto.state_id_v2(altered_main),
        }
        with self.assertRaisesRegex(routes.EpochRouteError,
                                    "changed exact-current state at main_words"):
            routes.refresh_baseline(
                routes.canonical_bytes(state),
                self.make_refresh(state, timestamp, image_drift),
                self.trust_bytes, self.trust_pin, now,
            )
        state_bytes, receipt, post_capture = self.make_epoch(state)
        pending = routes.advance_route(
            state_bytes, receipt, post_capture,
            self.trust_bytes, self.trust_pin, NOW,
        )
        pending_refresh = self.make_refresh(pending, timestamp)
        with self.assertRaisesRegex(routes.EpochRouteError,
                                    "requires an open route with closed validation"):
            routes.refresh_baseline(
                routes.canonical_bytes(pending), pending_refresh,
                self.trust_bytes, self.trust_pin, now,
            )

    def test_cli_next_request_freshness_and_historical_inspection(self):
        state = self.initialize()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path = root / "epoch.state.json"
            request_path = root / "epoch.plan-request.json"
            inspection_path = root / "epoch.inspection.json"
            state_path.write_bytes(routes.canonical_bytes(state))
            cli = ROOT / "tools" / "170hx_epoch_route.py"
            base = [sys.executable, str(cli)]
            stale = subprocess.run(
                base + ["next-plan-request", "--state", str(state_path),
                        "--now", "2026-12-02T12:15:01+00:00",
                        "--output", str(request_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(stale.returncode, 2, stale.stderr)
            self.assertIn("freshness window", stale.stderr)
            self.assertFalse(request_path.exists())
            historical = subprocess.run(
                base + ["inspect", "--state", str(state_path),
                        "--output", str(inspection_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(historical.returncode, 0, historical.stderr)
            self.assertTrue(inspection_path.exists())
            fresh = subprocess.run(
                base + ["next-plan-request", "--state", str(state_path),
                        "--now", "2026-12-02T12:10:00+00:00",
                        "--output", str(request_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(fresh.returncode, 0, fresh.stderr)
            self.assertTrue(request_path.exists())

    def test_a100_route_rejects_any_other_target_vbios(self):
        cases = (
            ("target_vbios_sha256", "2" * 64, "canonical 92.00.A0.00.03"),
            ("target_vbios_filename", "other.rom", "canonical 92.00.A0.00.03"),
            ("target_vbios_filename", "../target.rom", "basename"),
            ("target_vbios_size_bytes", 1048575, "canonical 92.00.A0.00.03"),
        )
        for key, value, message in cases:
            with self.subTest(key=key, value=value):
                wrong = target("convert-a100-20b5")
                wrong[key] = value
                with self.assertRaisesRegex(routes.EpochRouteError, message):
                    routes.validate_target(wrong, "convert-a100-20b5")

    def test_retain_route_rejects_a100_vbios_identity(self):
        wrong = target("retain-cmp-20c2")
        wrong["target_vbios_filename"] = routes.A100_VBIOS_FILENAME
        with self.assertRaisesRegex(routes.EpochRouteError, "must not declare"):
            routes.validate_target(wrong, "retain-cmp-20c2")

    def test_old_v1_target_and_route_state_are_explicitly_rejected(self):
        wrong_target = target("convert-a100-20b5")
        wrong_target["schema"] = "170hx-xray-epoch-target-v1"
        with self.assertRaisesRegex(routes.EpochRouteError, "schema mismatch"):
            routes.validate_target(wrong_target, "convert-a100-20b5")
        wrong_state = self.initialize()
        wrong_state["schema"] = "170hx-xray-epoch-route-state-v1"
        with self.assertRaisesRegex(routes.EpochRouteError, "schema/type mismatch"):
            routes.validate_state(wrong_state)
        state = self.initialize()
        wrong_request = routes.next_plan_request(state, NOW)
        wrong_request["schema"] = "170hx-xray-epoch-plan-request-v1"
        with self.assertRaisesRegex(routes.EpochRouteError, "schema must be"):
            routes.load_canonical(
                routes.canonical_bytes(wrong_request), routes.PLAN_REQUEST_SCHEMA
            )
        _state_bytes, signed_receipt, _capture = self.make_epoch(state)
        envelope = routes.load_canonical(signed_receipt, routes.SIGNED_SCHEMA)
        wrong_receipt = copy.deepcopy(envelope["statement"]["payload"])
        wrong_receipt["schema"] = "170hx-xray-epoch-receipt-v1"
        with self.assertRaisesRegex(routes.EpochRouteError, "schema mismatch"):
            routes.validate_receipt(wrong_receipt)

    def test_reviewed_80gb_vbios_is_rejected_for_64_or_96gb_target(self):
        for capacity in (64, 96):
            wrong = target("convert-a100-20b5")
            wrong["target_hbm_gib"] = capacity
            with self.assertRaisesRegex(
                    routes.EpochRouteError, "cannot be used for a 64/96-GiB"):
                routes.validate_target(wrong, "convert-a100-20b5")

    def test_64_or_96gb_target_requires_a_distinct_bound_image(self):
        for capacity in (64, 96):
            candidate = target("convert-a100-20b5")
            candidate["target_hbm_gib"] = capacity
            candidate["target_vbios_filename"] = "reviewed-%dgb.rom" % capacity
            candidate["target_vbios_sha256"] = "3" * 64
            candidate["target_vbios_size_bytes"] = 2097152
            self.assertIs(
                routes.validate_target(candidate, "convert-a100-20b5"),
                candidate,
            )

    def test_full_a100_route_advances_only_through_fresh_rebases(self):
        state = self.initialize()
        for index in range(5):
            stage = state["stages"][state["current_stage_index"]]
            request = routes.next_plan_request(state, NOW)
            if stage["kind"] == "signed-vbios-migration":
                binding = request["vbios_migration_binding"]
                self.assertEqual(
                    binding["target_vbios_filename"], routes.A100_VBIOS_FILENAME
                )
                self.assertEqual(
                    binding["target_vbios_sha256"], routes.A100_VBIOS_SHA256
                )
                self.assertEqual(
                    binding["target_vbios_size_bytes"],
                    routes.A100_VBIOS_SIZE_BYTES,
                )
            main = [int(value, 16) for value in state["baseline"]["main_words"]]
            if stage["kind"].startswith("otp-"):
                main[222 + index] = 1 << index
            device = "0x20b5" if stage["index"] >= 2 else "0x20c2"
            vbios = (
                routes.A100_VBIOS_SHA256 if stage["index"] >= 3 else "1" * 64
            )
            state_bytes, receipt, capture = self.make_epoch(
                state, post_main=main, post_device=device, post_vbios=vbios
            )
            state = routes.advance_route(
                state_bytes, receipt, capture, self.trust_bytes,
                self.trust_pin, NOW,
            )
            self.assertTrue(state["validation_pending"])
            with self.assertRaisesRegex(routes.EpochRouteError, "validation is pending"):
                routes.next_plan_request(state, NOW)
            state = self.accept_validation(state, receipt, capture)
        self.assertTrue(state["route_complete"])
        self.assertEqual(state["baseline"]["device"], "0x20b5")
        self.assertEqual(
            state["baseline"]["vbios_sha256"], routes.A100_VBIOS_SHA256
        )
        self.assertEqual(len(state["completed_epochs"]), 5)
        self.assertFalse(state["execution_authorized"])
        with self.assertRaises(routes.EpochRouteError):
            routes.next_plan_request(state, NOW)

    def test_signed_next_epoch_cannot_bypass_pending_validation(self):
        state = self.initialize()
        state_bytes, receipt, capture = self.make_epoch(state)
        pending = routes.advance_route(
            state_bytes, receipt, capture, self.trust_bytes, self.trust_pin, NOW
        )
        self.assertTrue(pending["validation_pending"])
        next_state, next_receipt, next_capture = self.make_epoch(pending)
        with self.assertRaisesRegex(
            routes.EpochRouteError, "functional validation is pending"
        ):
            routes.advance_route(
                next_state, next_receipt, next_capture,
                self.trust_bytes, self.trust_pin, NOW,
            )
        validated = self.accept_validation(pending, receipt, capture)
        validated_bytes, validated_receipt, validated_capture = self.make_epoch(
            validated
        )
        advanced = routes.advance_route(
            validated_bytes, validated_receipt, validated_capture,
            self.trust_bytes, self.trust_pin, NOW,
        )
        self.assertEqual(advanced["current_stage_index"], 2)
        self.assertTrue(advanced["validation_pending"])

    def test_receipt_must_bind_exact_state_bytes(self):
        state = self.initialize()
        _state_bytes, receipt, capture = self.make_epoch(state)
        altered = copy.deepcopy(state)
        altered["baseline"]["capture_transaction_id"] = "other"
        with self.assertRaisesRegex(routes.EpochRouteError, "prior route-state"):
            routes.advance_route(
                routes.canonical_bytes(altered), receipt, capture,
                self.trust_bytes, self.trust_pin, NOW,
            )

    def test_receipt_completion_must_follow_exact_baseline_capture(self):
        state = self.initialize()
        state_bytes, signed_receipt, signed_capture = self.make_epoch(state)
        receipt = routes.load_canonical(
            signed_receipt, routes.SIGNED_SCHEMA
        )["statement"]["payload"]
        receipt["completed_at_utc"] = "2026-12-02T11:59:59+00:00"
        signed_receipt = signed(
            receipt, "receipt", self.executor_private, self.executor_key,
            "2026-12-02T12:02:01+00:00",
        )
        capture = routes.load_canonical(
            signed_capture, routes.SIGNED_SCHEMA
        )["statement"]["payload"]
        capture["receipt_sha256"] = routes.sha256_hex(signed_receipt)
        signed_capture = signed(
            capture, "capture", self.capture_private, self.capture_key,
            "2026-12-02T12:02:03+00:00",
        )
        with self.assertRaisesRegex(
            routes.EpochRouteError, "predates exact baseline capture"
        ):
            routes.advance_route(
                state_bytes, signed_receipt, signed_capture,
                self.trust_bytes, self.trust_pin, NOW,
            )

    def test_receipt_completion_requires_fresh_exact_baseline(self):
        state = self.initialize()
        state_bytes, signed_receipt, signed_capture = self.make_epoch(state)
        original_receipt = routes.load_canonical(
            signed_receipt, routes.SIGNED_SCHEMA
        )["statement"]["payload"]
        original_capture = routes.load_canonical(
            signed_capture, routes.SIGNED_SCHEMA
        )["statement"]["payload"]
        baseline_time = datetime.datetime(
            2026, 12, 2, 12, tzinfo=datetime.timezone.utc  # noqa: UP017 -- Python 3.9
        )
        for seconds, accepted in ((900, True), (901, False)):
            with self.subTest(seconds=seconds):
                completed = baseline_time + datetime.timedelta(seconds=seconds)
                receipt = copy.deepcopy(original_receipt)
                receipt["completed_at_utc"] = completed.isoformat()
                receipt_bytes = signed(
                    receipt, "receipt", self.executor_private,
                    self.executor_key,
                    (completed + datetime.timedelta(seconds=1)).isoformat(),
                )
                capture = copy.deepcopy(original_capture)
                capture["receipt_sha256"] = routes.sha256_hex(receipt_bytes)
                capture["captured_at_utc"] = (
                    completed + datetime.timedelta(seconds=2)
                ).isoformat()
                capture_bytes = signed(
                    capture, "capture", self.capture_private,
                    self.capture_key,
                    (completed + datetime.timedelta(seconds=3)).isoformat(),
                )
                check_time = completed + datetime.timedelta(seconds=5)
                if accepted:
                    advanced = routes.advance_route(
                        state_bytes, receipt_bytes, capture_bytes,
                        self.trust_bytes, self.trust_pin, check_time,
                    )
                    self.assertTrue(advanced["validation_pending"])
                else:
                    with self.assertRaisesRegex(routes.EpochRouteError,
                                                "exact baseline.*freshness window"):
                        routes.advance_route(
                            state_bytes, receipt_bytes, capture_bytes,
                            self.trust_bytes, self.trust_pin, check_time,
                        )

    def test_historical_capture_is_never_promoted(self):
        route = "retain-cmp-20c2"
        baseline = capture_payload(
            self.campaign, route, "baseline", -1, "baseline", None,
            self.main, self.rir, "0x20c2", "1" * 64, "boot-0", "power-0",
            False, "2026-12-02T12:00:00+00:00",
        )
        baseline["source_mode"] = "historical-import"
        artifact = signed(
            baseline, "capture", self.capture_private, self.capture_key,
            "2026-12-02T12:01:00+00:00",
        )
        with self.assertRaisesRegex(routes.EpochRouteError, "Historical|historical"):
            routes.initialize_route(
                route, self.campaign, target(route), recovery(), artifact,
                self.trust_bytes, self.trust_pin, NOW,
            )

    def test_unpinned_trust_document_is_rejected(self):
        state = self.initialize()
        state_bytes, receipt, capture = self.make_epoch(state)
        with self.assertRaisesRegex(routes.EpochRouteError, "independently pinned"):
            routes.advance_route(
                state_bytes, receipt, capture, self.trust_bytes, "0" * 64, NOW
            )

    def test_signature_must_be_created_inside_trust_validity(self):
        trust = copy.deepcopy(self.trust)
        trust["valid_from_utc"] = "2026-12-02T00:00:00+00:00"
        trust_bytes = routes.canonical_bytes(trust)
        trust_pin = routes.sha256_hex(trust_bytes)
        baseline = capture_payload(
            self.campaign, "convert-a100-20b5", "baseline", -1, "baseline",
            None, self.main, self.rir, "0x20c2", "1" * 64, "boot-0",
            "power-0", False, "2026-12-01T11:59:00+00:00",
        )
        artifact = signed(
            baseline, "capture", self.capture_private, self.capture_key,
            "2026-12-01T12:00:00+00:00",
        )
        with self.assertRaisesRegex(routes.EpochRouteError, "outside trust-keyset"):
            routes.verify_signed(
                artifact, trust_bytes, trust_pin, "capture", NOW
            )

    def test_executor_and_capture_attestor_must_be_independent(self):
        shared_private, shared_key = key(
            "same-person", ("executor-receipt", "capture-attestor")
        )
        self.executor_private = shared_private
        self.executor_key = shared_key
        self.capture_private = shared_private
        self.capture_key = shared_key
        self.trust["keys"] = [shared_key]
        self.trust_bytes = routes.canonical_bytes(self.trust)
        self.trust_pin = routes.sha256_hex(self.trust_bytes)
        state = self.initialize()
        state_bytes, receipt, capture = self.make_epoch(state, same_signer=True)
        with self.assertRaisesRegex(routes.EpochRouteError, "independent"):
            routes.advance_route(
                state_bytes, receipt, capture, self.trust_bytes,
                self.trust_pin, NOW,
            )

    def test_vbios_change_is_rejected_outside_migration_epoch(self):
        state = self.initialize()
        state_bytes, receipt, capture = self.make_epoch(
            state, post_vbios=routes.A100_VBIOS_SHA256
        )
        with self.assertRaisesRegex(routes.EpochRouteError, "VBIOS changed"):
            routes.advance_route(
                state_bytes, receipt, capture, self.trust_bytes,
                self.trust_pin, NOW,
            )

    def test_vbios_receipt_filename_size_and_projection_binding_cannot_drift(self):
        for _index in range(3):
            if _index == 0:
                state = self.initialize()
            state_bytes, receipt, capture = self.make_epoch(state)
            state = routes.advance_route(
                state_bytes, receipt, capture, self.trust_bytes,
                self.trust_pin, NOW,
            )
            state = self.accept_validation(state, receipt, capture)
        self.assertEqual(
            state["stages"][state["current_stage_index"]]["kind"],
            "signed-vbios-migration",
        )
        cases = (
            {"target_vbios_filename": "other.rom"},
            {"target_vbios_size_bytes": routes.A100_VBIOS_SIZE_BYTES - 1},
            {"capacity_projection_sha256": "f" * 64},
            {"target_hbm_gib": 64},
        )
        for overrides in cases:
            with self.subTest(overrides=overrides):
                state_bytes, receipt, capture = self.make_epoch(
                    state, post_vbios=routes.A100_VBIOS_SHA256,
                    binding_overrides=overrides,
                )
                with self.assertRaisesRegex(
                        routes.EpochRouteError, "VBIOS migration bindings"):
                    routes.advance_route(
                        state_bytes, receipt, capture, self.trust_bytes,
                        self.trust_pin, NOW,
                    )

    def test_tampered_capture_signature_fails(self):
        state = self.initialize()
        state_bytes, receipt, capture = self.make_epoch(state)
        damaged = bytearray(capture)
        damaged[-5] ^= 1
        with self.assertRaises(routes.EpochRouteError):
            routes.advance_route(
                state_bytes, receipt, bytes(damaged), self.trust_bytes,
                self.trust_pin, NOW,
            )

    def test_completed_epoch_history_cannot_be_relabelled(self):
        state = self.initialize()
        state_bytes, receipt, capture = self.make_epoch(state)
        advanced = routes.advance_route(
            state_bytes, receipt, capture, self.trust_bytes,
            self.trust_pin, NOW,
        )
        advanced = self.accept_validation(advanced, receipt, capture)
        advanced["completed_epochs"][0]["stage_id"] = "a100-identity"
        with self.assertRaisesRegex(routes.EpochRouteError, "fixed stage graph"):
            routes.validate_state(advanced)

    def test_later_otp_epoch_cannot_clear_an_existing_main_bit(self):
        state = self.initialize()
        state_bytes, receipt, capture = self.make_epoch(state)
        state = routes.advance_route(
            state_bytes, receipt, capture, self.trust_bytes,
            self.trust_pin, NOW,
        )
        state = self.accept_validation(state, receipt, capture)
        damaged_post = [int(value, 16) for value in state["baseline"]["main_words"]]
        damaged_post[222] = 0
        damaged_post[223] = 2
        state_bytes, receipt, capture = self.make_epoch(
            state, post_main=damaged_post
        )
        with self.assertRaisesRegex(routes.EpochRouteError, "clear a MAIN bit"):
            routes.advance_route(
                state_bytes, receipt, capture, self.trust_bytes,
                self.trust_pin, NOW,
            )


if __name__ == "__main__":
    unittest.main()
