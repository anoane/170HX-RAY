# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic, adversarial checks for offline volatile SW-IFF A/B semantics."""

from __future__ import annotations

import ast
import copy
import datetime
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import xray_crypto as crypto
import xray_storage_planes as storage
import xray_sw_iff_ab_semantics as ab
from tests.test_physical_evidence import build_fixture

ROOT = Path(__file__).resolve().parents[1]
MAIN = ["0x00000000"] * 512
RIR = ["0x00000000"] * 8
APPLIED = ["0x082381fd", "0x88888888", "0x0823823d", "0x00000008"]
BOUNDS = {"fuseless_start": 484, "fuseless_end": 487, "source": "held-live-boundaries"}
INTENTS = [
    {
        "kind": "write-dword",
        "target_id": "FEAT_OVR_SM_SPD",
        "value": "0x88888888",
        "intent_id": "ss0",
    },
    {
        "kind": "write-dword",
        "target_id": "FEAT_OVR_SM_SPD_1",
        "value": "0x00000008",
        "intent_id": "ss1",
    },
]


def _replace_role(root, manifest, role, value):
    item = next(
        artifact for artifact in manifest["artifacts"] if artifact["role"] == role
    )
    raw = crypto.canonical_json_bytes(value)
    (root / item["path"]).write_bytes(raw)
    item["sha256"] = crypto.sha256_hex(raw)
    item["size_bytes"] = len(raw)


def _role(manifest, role):
    return next(
        artifact for artifact in manifest["artifacts"] if artifact["role"] == role
    )


def make_package(root, *, transition="flr"):
    manifest = build_fixture(root, "swiff-volatile-ab")
    manifest["claims"].update(
        {
            "hypothesis_id": "ss0-ss1-volatile",
            "feature_id": "SM_SPEED_SELECT",
            "target_ids": ["FEAT_OVR_SM_SPD", "FEAT_OVR_SM_SPD_1"],
            "transition": transition,
        }
    )
    if transition == "none":
        transition_path = _role(manifest, "swiff-transition-log")["path"]
        manifest["artifacts"] = [
            item
            for item in manifest["artifacts"]
            if item["role"] != "swiff-transition-log"
        ]
        (root / transition_path).unlink()
    card = manifest["target"]["die_identity_sha256"]
    board = manifest["target"]["board_identity_sha256"]

    def common(role, power, epoch, device):
        return {
            "campaign_id": manifest["campaign_id"],
            "bdf": manifest["target"]["bdf"],
            "pci_vendor": manifest["target"]["vendor"],
            "subsystem_vendor": manifest["target"]["subsystem_vendor"],
            "subsystem_device": manifest["target"]["subsystem_device"],
            "board_revision": manifest["target"]["board_revision"],
            "card_identity_sha256": card,
            "board_identity_sha256": board,
            "power_epoch_id": power,
            "device_epoch_id": epoch,
            "device_id": device,
            "observed_at_utc": _role(manifest, role)["capture_utc"],
        }

    for role in ab.READ_ROLES:
        if role.startswith("normal"):
            power, epoch, device = "power-1", "normal-device", "0x20c2"
        elif role.startswith("held"):
            power, epoch, device = "power-1", "held-device", "0x2080"
        else:
            power, epoch, device = "power-2", "cold-device", "0x20c2"
        value = {
            "schema": ab.CAPTURE_SCHEMA,
            **common(role, power, epoch, device),
            "physical_main_words": list(MAIN),
            "physical_rir_words": list(RIR),
        }
        _replace_role(root, manifest, role, value)

    saved_snapshot = {
        "en_sw_override": False,
        "iff_start": 488,
        "iff_last": 487,
        "iff_sw_fusing": False,
        "row_view": "physical",
        "visible_rows_sha256": storage.words_sha256([]),
        "observation_id": "obs-saved",
    }
    applied_snapshot = {
        "en_sw_override": True,
        "iff_start": 484,
        "iff_last": 487,
        "iff_sw_fusing": False,
        "row_view": "software",
        "visible_rows_sha256": storage.words_sha256([int(x, 16) for x in APPLIED]),
        "observation_id": "obs-applied",
    }
    post_snapshot = dict(applied_snapshot, observation_id="obs-post-transition")
    restore_snapshot = dict(saved_snapshot, observation_id="obs-restored")
    values = {
        "swiff-saved-image": ([], saved_snapshot, "held-device"),
        "swiff-applied-readback": (list(APPLIED), applied_snapshot, "held-device"),
        "post-transition-readback": (
            list(APPLIED),
            post_snapshot,
            "post-flr-device" if transition != "none" else "held-device",
        ),
        "swiff-restored-readback": (
            [],
            restore_snapshot,
            "post-flr-device" if transition != "none" else "held-device",
        ),
    }
    observations = {}
    for role, (visible, snapshot, epoch) in values.items():
        value = {
            "schema": ab.OBSERVATION_SCHEMA,
            **common(role, "power-1", epoch, "0x2080"),
            "bounds": dict(BOUNDS),
            "visible_words": visible,
            "snapshot": snapshot,
            "physical_main_words": list(MAIN),
            "physical_rir_words": list(RIR),
        }
        observations[role] = value
        _replace_role(root, manifest, role, value)

    intent = {
        "schema": ab.INTENT_SCHEMA,
        "campaign_id": manifest["campaign_id"],
        "hypothesis_id": manifest["claims"]["hypothesis_id"],
        "feature_id": manifest["claims"]["feature_id"],
        "target_ids": manifest["claims"]["target_ids"],
        "transition": transition,
        "created_utc": _role(manifest, "swiff-intent")["capture_utc"],
        "intents": copy.deepcopy(INTENTS),
    }
    _replace_role(root, manifest, "swiff-intent", intent)

    phases = ["save", "apply"]
    if transition != "none":
        phases.append("transition")
    phases.append("restore")
    mapped_role = {
        "save": "swiff-saved-image",
        "apply": "swiff-applied-readback",
        "transition": "post-transition-readback",
        "restore": "swiff-restored-readback",
    }
    separate_role = {
        "apply": "swiff-apply-command",
        "transition": "swiff-transition-log",
        "restore": "swiff-restore-command",
    }
    events = []
    for sequence, phase in enumerate(phases):
        role = separate_role.get(phase, "swiff-saved-image")
        event = {
            "schema": ab.EVENT_SCHEMA,
            "campaign_id": manifest["campaign_id"],
            "sequence": sequence,
            "kind": phase,
            "event_utc": _role(manifest, role)["capture_utc"],
            "owner_generation": 8 if phase == "restore" and transition != "none" else 7,
            "device_epoch_id": (
                "post-flr-device"
                if phase == "restore" and transition != "none"
                else "held-device"
            ),
            "status": "ok",
            "transport_calls": [
                {
                    "transport": "ioctl",
                    "direction": {
                        "save": "read",
                        "apply": "write",
                        "transition": "control",
                        "restore": "write",
                    }[phase],
                    "endpoint": "typed-transport-evidence",
                    "request_hex": "01020304",
                    "response_hex": "00",
                    "event_utc": _role(manifest, role)["capture_utc"],
                    "status": "ok",
                }
            ],
            "intents": copy.deepcopy(INTENTS) if phase == "apply" else [],
            "observation_sha256": _role(manifest, mapped_role[phase])["sha256"],
        }
        if phase == "transition":
            completed = datetime.datetime.fromisoformat(event["event_utc"])
            event.update(
                {
                    "post_owner_generation": 8,
                    "post_device_epoch_id": "post-flr-device",
                    "reacquired_at_utc": (
                        completed + datetime.timedelta(microseconds=500000)
                    ).isoformat(),
                }
            )
        events.append(event)
        if phase in separate_role:
            _replace_role(root, manifest, separate_role[phase], event)
    transcript = {
        "schema": ab.COMMAND_SCHEMA,
        "campaign_id": manifest["campaign_id"],
        "created_utc": _role(manifest, "swiff-command-transcript")["capture_utc"],
        "events": events,
    }
    _replace_role(root, manifest, "swiff-command-transcript", transcript)
    return manifest, observations, intent, transcript


class SWIFFABSemanticTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.manifest, self.observations, self.intent, self.transcript = make_package(
            self.root
        )

    def tearDown(self):
        self.temporary.cleanup()

    def assess(self):
        return ab.verify_package(crypto.canonical_json_bytes(self.manifest), self.root)

    def test_synthetic_complete_package_is_offline_semantic_match_only(self):
        report = self.assess()
        self.assertEqual(report["status"], "OFFLINE_SEMANTIC_MATCH")
        self.assertTrue(report["semantic_consistency_verified"])
        self.assertEqual(
            report["model_source_file_sha256"]["sandbox"],
            hashlib.sha256((ROOT / "xray_sw_iff_sandbox.py").read_bytes()).hexdigest(),
        )
        for field in (
            "independent_source_provenance_verified",
            "command_transport_semantics_verified",
            "functional_effect_verified",
            "physical_restoration_proven",
            "execution_eligible",
            "physically_validated",
            "execution_authorized",
            "hardware_access_performed",
        ):
            self.assertFalse(report[field], field)

    def test_complete_physical_image_mismatch_is_refused(self):
        for role in (
            "normal-main-rir-pass-2",
            "held-main-rir-pass-2",
            "post-cold-main-rir-pass-1",
        ):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                manifest, _, _, _ = make_package(root)
                raw = crypto.load_canonical_json(
                    (root / _role(manifest, role)["path"]).read_bytes()
                )
                raw["physical_main_words"][7] = "0x00000001"
                _replace_role(root, manifest, role, raw)
                report = ab.verify_package(crypto.canonical_json_bytes(manifest), root)
                self.assertEqual(report["status"], "FAIL")

    def test_wrong_applied_and_post_transition_bytes_are_refused(self):
        for role in ("swiff-applied-readback", "post-transition-readback"):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                manifest, observations, _, _ = make_package(root)
                value = observations[role]
                value["visible_words"][0] = "0x00000000"
                _replace_role(root, manifest, role, value)
                report = ab.verify_package(crypto.canonical_json_bytes(manifest), root)
                self.assertEqual(report["status"], "FAIL")

    def test_restored_row_drift_is_refused(self):
        value = self.observations["swiff-restored-readback"]
        value["physical_main_words"][20] = "0x00000001"
        _replace_role(self.root, self.manifest, "swiff-restored-readback", value)
        self.assertEqual(self.assess()["status"], "FAIL")

    def test_command_transcript_and_individual_event_must_match(self):
        event = copy.deepcopy(self.transcript["events"][1])
        event["transport_calls"][0]["request_hex"] = "beef"
        _replace_role(self.root, self.manifest, "swiff-apply-command", event)
        self.assertEqual(self.assess()["status"], "FAIL")

    def test_command_intents_must_match_preheld_hypothesis(self):
        self.transcript["events"][1]["intents"][0]["value"] = "0x00000000"
        _replace_role(
            self.root, self.manifest, "swiff-command-transcript", self.transcript
        )
        self.assertEqual(self.assess()["status"], "FAIL")

    def test_unsupported_target_remains_refused(self):
        self.intent["intents"][0]["target_id"] = "HBM_DEFECTIVE"
        self.intent["target_ids"][0] = "HBM_DEFECTIVE"
        self.manifest["claims"]["target_ids"][0] = "HBM_DEFECTIVE"
        _replace_role(self.root, self.manifest, "swiff-intent", self.intent)
        self.assertEqual(self.assess()["status"], "FAIL")

    def test_no_transition_can_keep_one_device_epoch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest, _, _, _ = make_package(root, transition="none")
            report = ab.verify_package(crypto.canonical_json_bytes(manifest), root)
            self.assertEqual(report["status"], "OFFLINE_SEMANTIC_MATCH")

    def test_cold_power_epoch_must_be_distinct(self):
        role = "post-cold-main-rir-pass-1"
        value = crypto.load_canonical_json(
            (self.root / _role(self.manifest, role)["path"]).read_bytes()
        )
        value["power_epoch_id"] = "power-1"
        _replace_role(self.root, self.manifest, role, value)
        self.assertEqual(self.assess()["status"], "FAIL")

    def test_capture_pci_identity_must_match_manifest(self):
        role = "held-main-rir-pass-1"
        value = crypto.load_canonical_json(
            (self.root / _role(self.manifest, role)["path"]).read_bytes()
        )
        value["bdf"] = "0000:02:00.0"
        _replace_role(self.root, self.manifest, role, value)
        self.assertEqual(self.assess()["status"], "FAIL")

    def test_device_epochs_must_be_distinct(self):
        for role, duplicate in (
            ("held-main-rir-pass-1", "normal-device"),
            ("post-cold-main-rir-pass-1", "held-device"),
        ):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                manifest, _, _, _ = make_package(root)
                value = crypto.load_canonical_json(
                    (root / _role(manifest, role)["path"]).read_bytes()
                )
                value["device_epoch_id"] = duplicate
                _replace_role(root, manifest, role, value)
                self.assertEqual(
                    ab.verify_package(crypto.canonical_json_bytes(manifest), root)[
                        "status"
                    ],
                    "FAIL",
                )

    def test_transport_call_after_event_or_inverted_is_refused(self):
        for mode in ("after-event", "inverted", "before-save"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                manifest, _, _, transcript = make_package(root)
                event = transcript["events"][1]
                if mode == "after-event":
                    event["transport_calls"][0]["event_utc"] = (
                        "2026-12-02T12:01:59+00:00"
                    )
                elif mode == "inverted":
                    newer = copy.deepcopy(event["transport_calls"][0])
                    newer["event_utc"] = "2026-12-02T12:01:59+00:00"
                    event["transport_calls"].insert(0, newer)
                else:
                    older = copy.deepcopy(event["transport_calls"][0])
                    older["event_utc"] = "2026-12-02T12:00:01+00:00"
                    event["transport_calls"].insert(0, older)
                _replace_role(root, manifest, "swiff-apply-command", event)
                _replace_role(root, manifest, "swiff-command-transcript", transcript)
                self.assertEqual(
                    ab.verify_package(crypto.canonical_json_bytes(manifest), root)[
                        "status"
                    ],
                    "FAIL",
                )

    def test_transition_requires_control_transport_call(self):
        event = self.transcript["events"][2]
        event["transport_calls"][0]["direction"] = "read"
        _replace_role(self.root, self.manifest, "swiff-transition-log", event)
        _replace_role(
            self.root, self.manifest, "swiff-command-transcript", self.transcript
        )
        self.assertEqual(self.assess()["status"], "FAIL")

    def test_save_rejects_declared_write_or_control_after_read(self):
        for direction in ("write", "control"):
            with self.subTest(direction=direction), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                manifest, _, _, transcript = make_package(root)
                extra_call = copy.deepcopy(transcript["events"][0]["transport_calls"][0])
                extra_call["direction"] = direction
                extra_call["endpoint"] = "unexpected-save-side-effect"
                transcript["events"][0]["transport_calls"].append(extra_call)
                _replace_role(root, manifest, "swiff-command-transcript", transcript)
                report = ab.verify_package(crypto.canonical_json_bytes(manifest), root)
                self.assertEqual(report["status"], "FAIL")
                self.assertFalse(report["semantic_consistency_verified"])

    def test_transition_control_and_reacquisition_are_distinct(self):
        for field, value in (
            ("owner_generation", 8),
            ("post_owner_generation", 7),
            ("device_epoch_id", "post-flr-device"),
            ("reacquired_at_utc", "2026-12-02T12:00:01+00:00"),
        ):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                manifest, _, _, transcript = make_package(root)
                event = transcript["events"][2]
                event[field] = value
                _replace_role(root, manifest, "swiff-transition-log", event)
                _replace_role(root, manifest, "swiff-command-transcript", transcript)
                self.assertEqual(
                    ab.verify_package(crypto.canonical_json_bytes(manifest), root)[
                        "status"
                    ],
                    "FAIL",
                )

    def test_restore_cannot_use_pretransition_owner(self):
        self.transcript["events"][3]["owner_generation"] = 7
        _replace_role(
            self.root,
            self.manifest,
            "swiff-restore-command",
            self.transcript["events"][3],
        )
        _replace_role(
            self.root, self.manifest, "swiff-command-transcript", self.transcript
        )
        self.assertEqual(self.assess()["status"], "FAIL")

    def test_raw_transition_and_restore_calls_cannot_precede_observations(self):
        for phase, separate_role, early_time in (
            ("transition", "swiff-transition-log", "2026-12-02T12:00:11.500000+00:00"),
            ("restore", "swiff-restore-command", "2026-12-02T12:00:14.500000+00:00"),
        ):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                manifest, _, _, transcript = make_package(root)
                event = next(
                    item for item in transcript["events"] if item["kind"] == phase
                )
                earlier = copy.deepcopy(event["transport_calls"][0])
                earlier["event_utc"] = early_time
                event["transport_calls"].insert(0, earlier)
                _replace_role(root, manifest, separate_role, event)
                _replace_role(root, manifest, "swiff-command-transcript", transcript)
                self.assertEqual(
                    ab.verify_package(crypto.canonical_json_bytes(manifest), root)[
                        "status"
                    ],
                    "FAIL",
                )

    def test_module_has_no_hardware_transport_import(self):
        tree = ast.parse((ROOT / "xray_sw_iff_ab_semantics.py").read_text())
        imports: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".", 1)[0])
        self.assertFalse(imports & {"ctypes", "fcntl", "mmap", "socket", "subprocess"})

    def test_cli_writes_bounded_offline_report_and_refuses_overwrite(self):
        cli = ROOT / "tools/170hx_sw_iff_ab_semantics.py"
        with tempfile.TemporaryDirectory() as output_dir:
            manifest_path = Path(output_dir) / "manifest.json"
            output_path = Path(output_dir) / "report.json"
            manifest_path.write_bytes(crypto.canonical_json_bytes(self.manifest))
            command = [
                sys.executable,
                str(cli),
                "--manifest",
                str(manifest_path),
                "--evidence-root",
                str(self.root),
                "--output",
                str(output_path),
            ]
            good = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(
                json.loads(output_path.read_bytes())["status"], "OFFLINE_SEMANTIC_MATCH"
            )
            repeat = subprocess.run(
                command, capture_output=True, text=True, check=False
            )
            self.assertEqual(repeat.returncode, 2)
            self.assertIn("File exists", repeat.stderr)
            stdin_manifest = subprocess.run(
                [
                    sys.executable,
                    str(cli),
                    "--manifest",
                    "-",
                    "--evidence-root",
                    str(self.root),
                ],
                input=crypto.canonical_json_bytes(self.manifest),
                capture_output=True,
                check=False,
            )
            self.assertEqual(stdin_manifest.returncode, 2)
            self.assertIn(b"bounded regular file", stdin_manifest.stderr)


if __name__ == "__main__":
    unittest.main()
