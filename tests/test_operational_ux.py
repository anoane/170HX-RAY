# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline operational store, API, workflow, and support-bundle tests."""

import hashlib
import importlib.util
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPConnection
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_operational_ux as UX  # noqa: E402 - repository root is injected above

SPEC = importlib.util.spec_from_file_location(
    "xray_console_test", ROOT / "tools" / "170hx_xray_console.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load the offline console module")
CONSOLE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CONSOLE)


def event(event_id="event-001"):
    return {
        "schema": UX.EVENT_SCHEMA,
        "event_id": event_id,
        "campaign_id": "campaign-001",
        "created_utc": "2026-12-02T12:00:00+00:00",
        "category": "preflight",
        "status": "observed",
        "artifact_sha256": "a" * 64,
        "summary": "Offline preflight evidence captured",
        "details": {"level": 2, "complete": True},
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def context():
    return {
        "campaign_id": "campaign-001",
        "card_identity_sha256": "b" * 64,
        "artifact_sha256": "c" * 64,
    }


def write_candidate_plan(path):
    value = {
        "schema": UX.CANDIDATE_PLAN_SCHEMA,
        "execution_authorized": False,
        "executable": False,
        "safety_boundary": {
            "offline_only": True,
            "contains_mmio_backend": False,
            "contains_controller_write_primitive": False,
            "contains_otp_apply_mode": False,
            "separate_future_authorization_required": True,
        },
        "selected_profiles": ["specimen-80gb-hbm", "specimen-more-sm"],
        "cards": [{"bdf": "0000:01:00.0", "profiles": []}],
        "finite_measurement": 8.0,
    }
    value["report_content_sha256_excluding_self"] = UX.sha256_hex(
        UX._admission_canonical_json(value)
    )
    path.write_bytes(UX._admission_canonical_json(value))
    return value


def refresh_full_report_manifest(root):
    lines = []
    for target in sorted(root.rglob("*")):
        if target.is_file() and target.name != "SHA256SUMS":
            relative = target.relative_to(root).as_posix()
            lines.append(f"{UX.sha256_hex(target.read_bytes())}  {relative}\n")
    (root / "SHA256SUMS").write_text("".join(lines), encoding="ascii")


def write_full_report(root):
    root.mkdir()
    components = [
        {
            "id": identifier,
            "status": UX.FULL_REPORT_FIXED_STATUSES.get(
                identifier,
                "completed"
                if identifier in ("host-inventory", "nvidia-driver-patch-assessment")
                else "skipped",
            ),
        }
        for identifier in sorted(UX.FULL_REPORT_REQUIRED_COMPONENTS)
    ]
    counts = {name: 0 for name in sorted(UX.COMPONENT_STATUSES)}
    for component in components:
        counts[component["status"]] += 1
    index = {
        "schema": UX.FULL_REPORT_SCHEMA,
        "generated_utc": "2026-12-02T12:00:00+00:00",
        "tool": {
            "name": "170hx_full_report",
            "version": UX.FULL_REPORT_PRODUCER_VERSION,
            "sha256": "a" * 64,
        },
        "report_mode": "report",
        "status": "complete-with-explicit-skips",
        "selected_bdfs": ["0000:01:00.0"],
        "components": components,
        "component_status_counts": counts,
        "safety": {
            "otp_commands": 0,
            "vbios_writes": 0,
            "gpu_resets": 0,
            "generic_user_shell": False,
        },
        "commands": {"inventory": {"executable": "/usr/bin/nvidia-smi"}},
    }
    (root / "report-index.json").write_bytes(UX.canonical_json(index))
    (root / "170HX-XRAY_REPORT_20261202T120000Z.md").write_text(
        "# inert fixture\n", encoding="ascii"
    )
    nested = root / "system"
    nested.mkdir()
    (nested / "inventory.txt").write_text("fixture\n", encoding="ascii")
    (nested / "0000:01:00.0+capture.txt").write_text(
        "portable fixture\n", encoding="ascii"
    )
    (root / ".run.lock").write_text("sealed\n", encoding="ascii")
    refresh_full_report_manifest(root)
    return index


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = UX.initialize_state_root(Path(self.temporary.name) / "state")

    def tearDown(self):
        self.temporary.cleanup()

    def test_private_initialization_and_status(self):
        token_mode = stat.S_IMODE(os.stat(self.root / "api-token").st_mode)
        self.assertEqual(token_mode, 0o600)
        with UX.OperationalStore(self.root) as store:
            self.assertGreaterEqual(len(store.read_token()), 32)
            status = store.status()
        self.assertEqual(status["history_events"], 0)
        self.assertFalse(status["execution_authorized"])
        self.assertFalse(status["hardware_access_performed"])

    def test_history_is_immutable_and_strict(self):
        with UX.OperationalStore(self.root) as store:
            saved = store.add_history(event())
            self.assertRegex(saved["sha256"], r"^[0-9a-f]{64}$")
            with self.assertRaisesRegex(UX.OperationalUXError, "already exists"):
                store.add_history(event())
            indexed = store.history()
        self.assertEqual(indexed[0]["value"]["event_id"], "event-001")
        damaged = event("event-002")
        damaged["execution_authorized"] = True
        with self.assertRaises(UX.OperationalUXError):
            UX.validate_history_event(damaged)

    def test_symlink_components_and_vbios_symlinks_are_rejected_or_ignored(self):
        outside = Path(self.temporary.name) / "outside"
        outside.mkdir()
        link = Path(self.temporary.name) / "link"
        link.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(UX.OperationalUXError, "symlink component"):
            UX.initialize_state_root(link / "state")
        rom = self.root / "vbios" / "card.rom"
        rom.write_bytes(b"ROM-DATA")
        (self.root / "vbios" / "alias.rom").symlink_to(rom)
        with UX.OperationalStore(self.root) as store:
            backups = store.vbios_backups()
        self.assertEqual([item["name"] for item in backups], ["card.rom"])
        self.assertEqual(backups[0]["sha256"], hashlib.sha256(b"ROM-DATA").hexdigest())

    def test_support_bundle_has_verified_closure_and_excludes_secrets_rom_bytes(self):
        (self.root / "vbios" / "card.rom").write_bytes(b"SECRET-ROM-BYTES")
        (self.root / "artifacts" / "capture.json").write_text("{}", encoding="ascii")
        with UX.OperationalStore(self.root) as store:
            store.add_history(event())
            inspection = store.create_support_bundle("support-001")
            second = store.inspect_support_bundle("support-001.zip")
            with self.assertRaises(FileExistsError):
                store.create_support_bundle("support-001")
        self.assertTrue(inspection["closure_verified"])
        self.assertEqual(inspection["sha256"], second["sha256"])
        archive_path = self.root / "support" / "support-001.zip"
        with zipfile.ZipFile(archive_path, "r") as archive:
            names = set(archive.namelist())
            combined = b"".join(archive.read(name) for name in names)
        self.assertNotIn("api-token", names)
        self.assertNotIn("vbios/card.rom", names)
        self.assertNotIn(b"SECRET-ROM-BYTES", combined)
        self.assertIn("vbios-index.json", names)

    def test_support_and_leaf_traversal_fail_closed(self):
        with UX.OperationalStore(self.root) as store:
            with self.assertRaises(UX.OperationalUXError):
                store.inspect_support_bundle("../escape.zip")
            with self.assertRaises(UX.OperationalUXError):
                store.create_support_bundle("../escape")

    def test_strict_json_rejects_duplicates_floats_and_excessive_depth(self):
        with self.assertRaisesRegex(UX.OperationalUXError, "duplicate"):
            UX.strict_json_loads('{"same":1,"same":2}')
        with self.assertRaisesRegex(UX.OperationalUXError, "floating"):
            UX.strict_json_loads('{"float":1.5}')
        value: dict[str, object] = {}
        current = value
        for _ in range(66):
            child: dict[str, object] = {}
            current["next"] = child
            current = child
        with self.assertRaisesRegex(UX.OperationalUXError, "safety limits"):
            UX.canonical_json(value)

    def test_nonprivate_store_or_subdirectory_is_rejected(self):
        # Deliberately weaken permissions to prove that opening fails closed.
        os.chmod(self.root, 0o755)  # nosec B103
        with self.assertRaisesRegex(UX.OperationalUXError, "not private"):
            UX.OperationalStore(self.root)
        os.chmod(self.root, 0o700)
        os.chmod(self.root / "history", 0o755)  # nosec B103
        with self.assertRaisesRegex(UX.OperationalUXError, "unsafe"):
            UX.OperationalStore(self.root)

    def test_support_inspection_rejects_hidden_zip_metadata_and_traversal(self):
        hidden = self.root / "support" / "hidden.zip"
        with zipfile.ZipFile(hidden, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("vbios-index.json", b"{}")
            archive.writestr("manifest.json", b"{}")
            archive.comment = b"undeclared data"
        escaped = self.root / "support" / "escaped.zip"
        with zipfile.ZipFile(escaped, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("../escape", b"data")
            archive.writestr("manifest.json", b"{}")
        with UX.OperationalStore(self.root) as store:
            with self.assertRaisesRegex(UX.OperationalUXError, "comment"):
                store.inspect_support_bundle("hidden.zip")
            with self.assertRaisesRegex(UX.OperationalUXError, "traversal"):
                store.inspect_support_bundle("escaped.zip")

    def test_reinitialization_preserves_store_identity_and_token(self):
        marker = (self.root / "store.json").read_bytes()
        token = (self.root / "api-token").read_bytes()
        UX.initialize_state_root(self.root)
        self.assertEqual((self.root / "store.json").read_bytes(), marker)
        self.assertEqual((self.root / "api-token").read_bytes(), token)

    def test_atomic_write_must_make_progress_and_leaves_no_partial_file(self):
        directory_fd = os.open(self.root / "history", os.O_RDONLY)
        try:
            with (
                mock.patch.object(UX.os, "write", return_value=0),
                self.assertRaisesRegex(OSError, "no progress"),
            ):
                UX._atomic_write_at(directory_fd, "stalled.json", b"data")
        finally:
            os.close(directory_fd)
        self.assertFalse((self.root / "history" / "stalled.json").exists())
        self.assertEqual(list((self.root / "history").iterdir()), [])

    def test_candidate_plan_admission_is_immutable_and_non_authorizing(self):
        source = Path(self.temporary.name) / "candidate.json"
        write_candidate_plan(source)
        with UX.OperationalStore(self.root) as store:
            result = store.admit_artifact("plan-001", "candidate-plan", source)
            admissions = store.artifact_admissions()
            with self.assertRaisesRegex(UX.OperationalUXError, "already exists"):
                store.admit_artifact("plan-001", "candidate-plan", source)
        self.assertEqual(result["kind"], "candidate-plan")
        self.assertTrue(result["artifact"]["self_digest_verified"])
        self.assertTrue(result["artifact"]["envelope_verified"])
        self.assertFalse(result["artifact"]["semantic_correctness_verified"])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(len(admissions), 1)
        serialized = UX.canonical_json(admissions[0]["value"])
        self.assertNotIn(str(source.parent).encode("utf-8"), serialized)

    def test_candidate_plan_authority_and_self_digest_fail_closed(self):
        source = Path(self.temporary.name) / "candidate.json"
        value = write_candidate_plan(source)
        value["execution_authorized"] = True
        source.write_bytes(UX._admission_canonical_json(value))
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "must remain false"),
        ):
            store.admit_artifact("bad-authority", "candidate-plan", source)
        value["execution_authorized"] = False
        value["selected_profiles"].append("tampered-profile")
        source.write_bytes(UX._admission_canonical_json(value))
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "self digest mismatch"),
        ):
            store.admit_artifact("bad-digest", "candidate-plan", source)

    def test_candidate_envelope_rejects_positive_authority_and_duplicate_cards(self):
        source = Path(self.temporary.name) / "candidate.json"
        value = write_candidate_plan(source)
        value["burn_eligible"] = True
        value["report_content_sha256_excluding_self"] = UX.sha256_hex(
            UX._admission_canonical_json(
                {
                    key: item
                    for key, item in value.items()
                    if key != "report_content_sha256_excluding_self"
                }
            )
        )
        source.write_bytes(UX._admission_canonical_json(value))
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "must remain false"),
        ):
            store.admit_artifact("positive-authority", "candidate-plan", source)

        value = write_candidate_plan(source)
        value["cards"].append(dict(value["cards"][0]))
        unsigned = dict(value)
        unsigned.pop("report_content_sha256_excluding_self")
        value["report_content_sha256_excluding_self"] = UX.sha256_hex(
            UX._admission_canonical_json(unsigned)
        )
        source.write_bytes(UX._admission_canonical_json(value))
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "repeats a card BDF"),
        ):
            store.admit_artifact("duplicate-card", "candidate-plan", source)

    def test_candidate_plan_admission_has_a_distinct_bounded_large_limit(self):
        source = Path(self.temporary.name) / "oversized.json"
        with source.open("wb") as handle:
            handle.truncate(UX.MAX_ADMISSION_PLAN_BYTES + 1)
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "exceeds the size limit"),
        ):
            store.admit_artifact("oversized", "candidate-plan", source)

    def test_full_report_admission_verifies_closure_and_explicit_skips(self):
        source = Path(self.temporary.name) / "report"
        write_full_report(source)
        with UX.OperationalStore(self.root) as store:
            result = store.admit_artifact("report-001", "full-report", source)
            status = store.status()
        artifact = result["artifact"]
        self.assertTrue(artifact["content_closure_verified"])
        self.assertEqual(artifact["report_mode"], "report")
        self.assertEqual(artifact["component_status_counts"]["not-yet-supported"], 2)
        self.assertFalse(artifact["physical_truth_verified"])
        self.assertEqual(status["artifact_admissions"], 1)
        self.assertEqual(status["planner_integration"], "implemented-offline-admission")

    def test_actual_producer_report_admits_with_explicit_skips(self):
        # The producer itself, with a hardware-inert runner, supplies the
        # coverage contract that the offline admission checks below.
        from tests.test_full_report import FakeRunner, ROOT as PROJECT, TOOL

        self.assertEqual(UX.FULL_REPORT_PRODUCER_VERSION, TOOL.VERSION)
        for mode in ("report", "report+bench"):
            with self.subTest(mode=mode):
                source = Path(self.temporary.name) / f"producer-{mode}"
                args = TOOL.build_parser().parse_args(
                    [
                        str(source),
                        "--bdf",
                        "0000:01:00.0",
                        "--no-live-capture",
                        "--report-mode",
                        mode,
                    ]
                )
                TOOL.build_report(args, project=PROJECT, runner=FakeRunner())
                with UX.OperationalStore(self.root) as store:
                    record = store.admit_artifact(
                        f"producer-{mode.replace('+', '-')}", "full-report", source
                    )
                self.assertEqual(record["artifact"]["report_mode"], mode)
                self.assertEqual(
                    record["artifact"]["status"], "complete-with-explicit-skips"
                )
                self.assertTrue(record["artifact"]["content_closure_verified"])
                self.assertFalse(record["artifact"]["semantic_correctness_verified"])

    def test_forged_one_component_complete_report_is_not_admitted(self):
        source = Path(self.temporary.name) / "one-component-report"
        index = write_full_report(source)
        index["components"] = [{"id": "host-inventory", "status": "completed"}]
        index["component_status_counts"] = {
            name: int(name == "completed") for name in sorted(UX.COMPONENT_STATUSES)
        }
        index["status"] = "complete"
        (source / "report-index.json").write_bytes(UX.canonical_json(index))
        refresh_full_report_manifest(source)
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "coverage is incomplete"),
        ):
            store.admit_artifact("forged-subset", "full-report", source)

    def test_complete_status_cannot_be_forged_in_stored_admission(self):
        source = Path(self.temporary.name) / "report"
        write_full_report(source)
        with UX.OperationalStore(self.root) as store:
            record = store.admit_artifact("report", "full-report", source)
        record.pop("sha256")  # Return-only digest is not in the stored payload.
        record["artifact"]["status"] = "complete"
        with self.assertRaisesRegex(UX.OperationalUXError, "mode/status is invalid"):
            UX.validate_artifact_admission(record)

    def test_stored_admission_status_must_agree_with_counts(self):
        source = Path(self.temporary.name) / "report"
        write_full_report(source)
        with UX.OperationalStore(self.root) as store:
            record = store.admit_artifact("report", "full-report", source)
        record.pop("sha256")
        counts = record["artifact"]["component_status_counts"]
        total = sum(counts.values())
        for name in counts:
            counts[name] = total if name == "completed" else 0
        with self.assertRaisesRegex(
            UX.OperationalUXError, "disagrees with component counts"
        ):
            UX.validate_artifact_admission(record)

    def test_preceding_reviewed_report_version_remains_importable(self):
        source = Path(self.temporary.name) / "reviewed-previous-report"
        index = write_full_report(source)
        index["tool"]["version"] = "0.8.1"
        (source / "report-index.json").write_bytes(UX.canonical_json(index))
        refresh_full_report_manifest(source)
        with UX.OperationalStore(self.root) as store:
            record = store.admit_artifact("reviewed-previous", "full-report", source)
        self.assertTrue(record["artifact"]["content_closure_verified"])
        self.assertFalse(record["artifact"]["physical_truth_verified"])

    def test_unreviewed_report_producer_version_is_not_promoted(self):
        source = Path(self.temporary.name) / "older-report"
        index = write_full_report(source)
        index["tool"]["version"] = "0.8.0"
        (source / "report-index.json").write_bytes(UX.canonical_json(index))
        refresh_full_report_manifest(source)
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "outside reviewed coverage"),
        ):
            store.admit_artifact("older-report", "full-report", source)

    def test_full_report_extra_symlink_digest_and_status_count_fail_closed(self):
        source = Path(self.temporary.name) / "report"
        index = write_full_report(source)
        (source / "undeclared.txt").write_text("extra\n", encoding="ascii")
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "closure mismatch"),
        ):
            store.admit_artifact("extra", "full-report", source)
        (source / "undeclared.txt").unlink()
        (source / "alias").symlink_to(source / "report-index.json")
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "symlink"),
        ):
            store.admit_artifact("link", "full-report", source)
        (source / "alias").unlink()
        index["component_status_counts"]["completed"] = 9
        (source / "report-index.json").write_bytes(UX.canonical_json(index))
        lines = (source / "SHA256SUMS").read_text(encoding="ascii").splitlines()
        lines = [
            f"{UX.sha256_hex((source / 'report-index.json').read_bytes())}  report-index.json"
            if line.endswith("  report-index.json")
            else line
            for line in lines
        ]
        (source / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="ascii")
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "counts mismatch"),
        ):
            store.admit_artifact("counts", "full-report", source)

    def test_full_report_two_pass_capture_rejects_mixed_epoch(self):
        source = Path(self.temporary.name) / "report"
        write_full_report(source)
        original = UX._open_directory
        root_opens = 0

        def mutate_before_second_pass(path):
            nonlocal root_opens
            if Path(path) == source:
                root_opens += 1
                if root_opens == 2:
                    (source / "system" / "inventory.txt").write_text(
                        "changed epoch\n", encoding="ascii"
                    )
            return original(path)

        with (
            mock.patch.object(
                UX, "_open_directory", side_effect=mutate_before_second_pass
            ),
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(
                UX.OperationalUXError, "independent admission passes"
            ),
        ):
            store.admit_artifact("mixed-epoch", "full-report", source)

    def test_full_report_status_and_identity_invariants_fail_closed(self):
        source = Path(self.temporary.name) / "report"
        index = write_full_report(source)
        index["status"] = "complete"
        (source / "report-index.json").write_bytes(UX.canonical_json(index))
        refresh_full_report_manifest(source)
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "status disagrees"),
        ):
            store.admit_artifact("wrong-status", "full-report", source)

        index["status"] = "complete-with-explicit-skips"
        index["components"].append(dict(index["components"][0]))
        index["component_status_counts"]["completed"] += 1
        (source / "report-index.json").write_bytes(UX.canonical_json(index))
        refresh_full_report_manifest(source)
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "IDs are not unique"),
        ):
            store.admit_artifact("duplicate-component", "full-report", source)

        index["components"].pop()
        index["component_status_counts"]["completed"] -= 1
        index["selected_bdfs"].append(index["selected_bdfs"][0])
        (source / "report-index.json").write_bytes(UX.canonical_json(index))
        refresh_full_report_manifest(source)
        with (
            UX.OperationalStore(self.root) as store,
            self.assertRaisesRegex(UX.OperationalUXError, "contain duplicates"),
        ):
            store.admit_artifact("duplicate-bdf", "full-report", source)


class WorkflowTests(unittest.TestCase):
    def test_all_hardware_workflows_are_manual_or_not_supported(self):
        for kind in UX.WORKFLOW_KINDS:
            with self.subTest(kind=kind):
                result = UX.guided_workflow(kind, context())
                self.assertIn(result["status"], ("manual-only", "not-supported"))
                self.assertEqual(result["completion_state"], "not-complete")
                self.assertFalse(result["gate"]["may_execute"])
                self.assertGreaterEqual(len(result["prerequisites"]), 2)
                self.assertEqual(result["commands"], [])
                self.assertFalse(result["execution_authorized"])
                self.assertFalse(result["hardware_access_performed"])

    def test_recovery_is_stop_first_and_command_free(self):
        for scenario in UX.RECOVERY_SCENARIOS:
            result = UX.recovery_guidance(scenario, "campaign-001")
            self.assertTrue(result["stop_required"])
            self.assertEqual(result["commands"], [])
            self.assertFalse(result["execution_authorized"])

    def test_ambiguous_recovery_preserves_power_until_independent_review(self):
        for scenario in ("controller-uncertain", "link-loss", "ambiguous-pulse"):
            with self.subTest(scenario=scenario):
                result = UX.recovery_guidance(scenario, "campaign-001")
                actions = [item.lower() for item in result["actions"]]
                joined = " ".join(actions)
                self.assertIn("controller access", joined)
                self.assertIn("preserve", joined)
                self.assertIn("power", joined)
                self.assertIn("journal", joined)
                self.assertIn("independent review", joined)
                self.assertLess(
                    next(index for index, item in enumerate(actions)
                         if "preserve" in item and "power" in item),
                    next(index for index, item in enumerate(actions)
                         if "cold" in item),
                )
                self.assertEqual(result["commands"], [])

    def test_capability_states_are_explicit(self):
        value = UX.capabilities()
        self.assertEqual(
            value["operations"]["vbios-backup-browser"], "implemented-read-only"
        )
        self.assertEqual(value["operations"]["pico-firmware-flashing"], "not-supported")
        self.assertEqual(value["operations"]["cold-power-cycle"], "manual-only")
        self.assertEqual(
            value["operations"]["planner-integration"],
            "implemented-offline-admission",
        )
        self.assertEqual(value["operations"]["hbm-preflight"], "disabled-by-default")
        self.assertEqual(value["hardware_transport"], "absent")


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = UX.initialize_state_root(Path(self.temporary.name) / "state")
        self.store = UX.OperationalStore(self.root)
        self.token = self.store.read_token()
        self.server = CONSOLE.make_server(self.store, self.token, "127.0.0.1", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.store.close()
        self.temporary.cleanup()

    def request(self, method, path, body=None, auth=True, csrf=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {}
        if auth:
            headers["Authorization"] = "Bearer " + self.token
        if csrf is not None:
            headers["X-XRAY-CSRF"] = csrf
        encoded = None
        if body is not None:
            encoded = json.dumps(body).encode("ascii")
            headers["Content-Type"] = "application/json"
        connection.request(method, path, body=encoded, headers=headers)
        response = connection.getresponse()
        payload = response.read()
        status = response.status
        connection.close()
        return status, payload

    def raw_request(self, method, path, headers, body=b""):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for name, value in headers:
            connection.putheader(name, value)
        connection.endheaders(body)
        response = connection.getresponse()
        payload = response.read()
        status = response.status
        connection.close()
        return status, payload

    def enable_hbm_preflight(self, hbm):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        with mock.patch.object(CONSOLE, "_load_hbm_preflight", return_value=hbm):
            self.server = CONSOLE.make_server(
                self.store,
                self.token,
                "127.0.0.1",
                0,
                enable_hbm_preflight=True,
            )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def test_hbm_preflight_is_disabled_by_default(self):
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        with mock.patch.object(
            CONSOLE, "_load_hbm_preflight", side_effect=AssertionError("loaded")
        ):
            status, payload = self.request(
                "POST",
                "/api/v1/hbm/preflight",
                {"bdf": "0000:01:00.0", "requested_bytes": 4096},
                csrf=csrf,
            )
        self.assertEqual(status, 404, payload)
        self.assertFalse(json.loads(payload)["hardware_access_performed"])
        status, payload = self.request("GET", "/api/v1/capabilities")
        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(payload)["operations"]["hbm-preflight"],
            "disabled-by-default",
        )

    def test_system_log_requires_opt_in_auth_and_csrf(self):
        body = {"boot": 0, "source": "gpu", "level": 7, "find": "",
                "max_events": 10,
                "include_messages": False}
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        status, _ = self.request("POST", "/api/v1/system-log", body, csrf=csrf)
        self.assertEqual(status, 404)
        fake = mock.Mock()
        fake.collect_log_snapshot.return_value = {
            "schema": "170hx-xray-system-log-snapshot-v1", "events": [],
            "read_only_observation": True, "sampled_incomplete": True,
        }
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        with mock.patch.object(CONSOLE, "_load_system_diagnostics", return_value=fake):
            self.server = CONSOLE.make_server(
                self.store, self.token, "127.0.0.1", 0,
                enable_system_log=True,
            )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]
        status, _ = self.request("POST", "/api/v1/system-log", body, auth=False)
        self.assertEqual(status, 401)
        status, _ = self.request("POST", "/api/v1/system-log", body, csrf="wrong")
        self.assertEqual(status, 403)
        self.assertEqual(fake.collect_log_snapshot.call_count, 0)
        status, payload = self.request("POST", "/api/v1/system-log", body, csrf=csrf)
        self.assertEqual(status, 200, payload)
        self.assertEqual(json.loads(payload)["events"], [])
        fake.collect_log_snapshot.assert_called_once_with(**body)
        status, payload = self.request("GET", "/api/v1/capabilities")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(payload)["operations"]["system-log-summary"],
                         "implemented-read-only-observation")
        self.assertEqual(json.loads(payload)["hardware_transport"],
                         "local-host-log-read")
        self.assertIn("readonly-system-log-summary",
                      json.loads(payload)["completion_claim"])
        bad = dict(body, max_events=5000)
        status, _ = self.request("POST", "/api/v1/system-log", bad, csrf=csrf)
        self.assertEqual(status, 422)
        self.assertEqual(fake.collect_log_snapshot.call_count, 1)

    def test_opt_in_hbm_preflight_is_authenticated_read_only_and_exact_bdf(self):
        hbm = CONSOLE._load_hbm_preflight()
        self.enable_hbm_preflight(hbm)
        body = {"bdf": "0000:01:00.0", "requested_bytes": 4096}
        with (
            mock.patch.object(
                hbm,
                "read_ga100_pci_identity",
                return_value={
                    "bdf": body["bdf"],
                    "vendor_id": "0x10de",
                    "device_id": "0x20c2",
                },
            ) as identity,
            mock.patch.object(
                hbm,
                "nvidia_smi_compute_owners",
                side_effect=[
                    {
                        "bdf": body["bdf"],
                        "uuid": "GPU-test",
                        "other_compute_pids": [],
                        "other_compute_process_count": 0,
                        "preflight_power_limit_watts": 150.0,
                    },
                    {
                        "bdf": body["bdf"],
                        "uuid": "GPU-test",
                        "other_compute_pids": [42],
                        "other_compute_process_count": 1,
                        "preflight_power_limit_watts": 150.0,
                    },
                ],
            ) as owners,
            mock.patch.object(
                hbm, "CudaDriver", side_effect=AssertionError("CUDA context")
            ),
        ):
            status, _ = self.request("POST", "/api/v1/hbm/preflight", body, auth=False)
            self.assertEqual(status, 401)
            status, _ = self.request(
                "POST", "/api/v1/hbm/preflight", body, csrf="wrong"
            )
            self.assertEqual(status, 403)
            self.assertEqual(identity.call_count, 0)
            self.assertEqual(owners.call_count, 0)
            _, session = self.request("GET", "/api/v1/session")
            csrf = json.loads(session)["csrf_token"]
            status, payload = self.request(
                "POST", "/api/v1/hbm/preflight", body, csrf=csrf
            )
            self.assertEqual(status, 200, payload)
            clear = json.loads(payload)
            self.assertEqual(clear["status"], "PREFLIGHT_CLEAR")
            self.assertTrue(clear["read_only_observation"])
            self.assertTrue(clear["hardware_access_performed"])
            self.assertFalse(clear["gpu_workload_started"])
            self.assertFalse(clear["execution_authorized"])
            self.assertFalse(clear["cuda_free_memory_checked"])
            self.assertIsNone(clear["reserve_satisfied"])
            self.assertFalse(clear["workload_eligibility_assessed"])
            self.assertIn("one PCI identity", clear["owner_observation_scope"])
            status, payload = self.request(
                "POST", "/api/v1/hbm/preflight", body, csrf=csrf
            )
            self.assertEqual(status, 200, payload)
            self.assertEqual(json.loads(payload)["status"], "BLOCKED")
            self.assertEqual(identity.call_count, 4)
            self.assertEqual(owners.call_count, 2)
            self.assertEqual(identity.call_args.args, (body["bdf"],))
            self.assertEqual(owners.call_args.args, (body["bdf"],))
        status, payload = self.request("GET", "/api/v1/capabilities")
        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(payload)["operations"]["hbm-preflight"],
            "implemented-read-only-observation",
        )
        self.assertIn(
            "readonly-hbm-owner-preflight", json.loads(payload)["completion_claim"]
        )

    def test_hbm_preflight_refuses_invalid_request_before_reads_and_marks_failed_query(
        self,
    ):
        hbm = CONSOLE._load_hbm_preflight()
        self.enable_hbm_preflight(hbm)
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        with (
            mock.patch.object(
                hbm,
                "read_ga100_pci_identity",
                return_value={
                    "bdf": "0000:01:00.0",
                    "vendor_id": "0x10de",
                    "device_id": "0x20c2",
                },
            ) as identity,
            mock.patch.object(
                hbm,
                "nvidia_smi_compute_owners",
                side_effect=hbm.HBMError("owner query unavailable"),
            ) as owners,
        ):
            for body in (
                {"bdf": "01:00.0", "requested_bytes": 4096},
                {"bdf": "0000:01:00.0", "requested_bytes": -1},
                {"bdf": "0000:01:00.0", "requested_bytes": 4096, "output": "-"},
            ):
                status, payload = self.request(
                    "POST", "/api/v1/hbm/preflight", body, csrf=csrf
                )
                self.assertEqual(status, 422, payload)
                self.assertFalse(json.loads(payload)["hardware_access_performed"])
            self.assertEqual(identity.call_count, 0)
            self.assertEqual(owners.call_count, 0)
            status, payload = self.request(
                "POST",
                "/api/v1/hbm/preflight",
                {"bdf": "0000:01:00.0", "requested_bytes": 4096},
                csrf=csrf,
            )
            self.assertEqual(status, 422, payload)
            self.assertTrue(json.loads(payload)["hardware_access_performed"])
            self.assertEqual(identity.call_count, 1)
            self.assertEqual(owners.call_count, 1)

    def test_hbm_preflight_refuses_pci_identity_drift_after_owner_query(self):
        hbm = CONSOLE._load_hbm_preflight()
        self.enable_hbm_preflight(hbm)
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        with (
            mock.patch.object(
                hbm,
                "read_ga100_pci_identity",
                side_effect=[
                    {
                        "bdf": "0000:01:00.0",
                        "vendor_id": "0x10de",
                        "device_id": "0x20c2",
                    },
                    {
                        "bdf": "0000:01:00.0",
                        "vendor_id": "0x10de",
                        "device_id": "0x20b5",
                    },
                ],
            ) as identity,
            mock.patch.object(
                hbm,
                "nvidia_smi_compute_owners",
                return_value={
                    "bdf": "0000:01:00.0",
                    "uuid": "GPU-test",
                    "other_compute_pids": [],
                    "other_compute_process_count": 0,
                    "preflight_power_limit_watts": 150.0,
                },
            ) as owners,
        ):
            status, payload = self.request(
                "POST",
                "/api/v1/hbm/preflight",
                {"bdf": "0000:01:00.0", "requested_bytes": 4096},
                csrf=csrf,
            )
            self.assertEqual(status, 422, payload)
            result = json.loads(payload)
            self.assertIn("identity changed", result["error"])
            self.assertTrue(result["hardware_access_performed"])
            self.assertFalse(result["gpu_workload_started"])
            self.assertEqual(identity.call_count, 2)
            self.assertEqual(owners.call_count, 1)

    def test_hbm_preflight_serializes_read_queries(self):
        hbm = CONSOLE._load_hbm_preflight()
        self.enable_hbm_preflight(hbm)
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        entered = threading.Event()
        release = threading.Event()
        result = []

        def held_owner_query(bdf):
            entered.set()
            self.assertTrue(release.wait(4))
            return {
                "bdf": bdf,
                "uuid": "GPU-test",
                "other_compute_pids": [],
                "other_compute_process_count": 0,
                "preflight_power_limit_watts": 150.0,
            }

        with (
            mock.patch.object(
                hbm,
                "read_ga100_pci_identity",
                return_value={
                    "bdf": "0000:01:00.0",
                    "vendor_id": "0x10de",
                    "device_id": "0x20c2",
                },
            ),
            mock.patch.object(
                hbm, "nvidia_smi_compute_owners", side_effect=held_owner_query
            ) as owners,
        ):

            def first_request():
                result.append(
                    self.request(
                        "POST",
                        "/api/v1/hbm/preflight",
                        {"bdf": "0000:01:00.0", "requested_bytes": 4096},
                        csrf=csrf,
                    )
                )

            worker = threading.Thread(target=first_request)
            worker.start()
            self.assertTrue(entered.wait(2))
            status, payload = self.request(
                "POST",
                "/api/v1/hbm/preflight",
                {"bdf": "0000:01:00.0", "requested_bytes": 4096},
                csrf=csrf,
            )
            self.assertEqual(status, 429, payload)
            self.assertEqual(owners.call_count, 1)
            release.set()
            worker.join(timeout=4)
            self.assertEqual(result[0][0], 200)

    def test_root_is_static_but_api_requires_bearer_and_csrf(self):
        status, html = self.request("GET", "/", auth=False)
        self.assertEqual(status, 200)
        self.assertIn(b"Hardware-inert", html)
        status, _ = self.request("GET", "/api/v1/status", auth=False)
        self.assertEqual(status, 401)
        status, payload = self.request("GET", "/api/v1/session")
        self.assertEqual(status, 200)
        csrf = json.loads(payload)["csrf_token"]
        body = {"kind": "vbios-flash", "context": context()}
        status, _ = self.request(
            "POST", "/api/v1/workflows/preflight", body, csrf="wrong"
        )
        self.assertEqual(status, 403)
        status, payload = self.request(
            "POST", "/api/v1/workflows/preflight", body, csrf=csrf
        )
        self.assertEqual(status, 200)
        result = json.loads(payload)
        self.assertEqual(result["status"], "not-supported")
        self.assertFalse(result["execution_authorized"])

    def test_header_and_status_bind_current_on_disk_frontend_bytes(self):
        source_root = Path(self.temporary.name) / "frontend"
        source_root.mkdir()
        source_path = source_root / "170HX-XRAY.py"
        with mock.patch.object(CONSOLE, "ROOT", source_root):
            for version in ("4.11.0", "4.11.1"):
                source = f'TOOL_VERSION = "{version}"\n# test source\n'.encode()
                source_path.write_bytes(source)
                digest = hashlib.sha256(source).hexdigest()
                status, page = self.request("GET", "/", auth=False)
                self.assertEqual(status, 200)
                self.assertIn(f"Frontend version {version}".encode(), page)
                self.assertIn(digest.encode(), page)
                self.assertIn(b"not hardware execution authority", page)
                status, payload = self.request("GET", "/api/v1/status")
                self.assertEqual(status, 200)
                info = json.loads(payload)["frontend_source"]
                self.assertEqual(info["tool_version"], version)
                self.assertEqual(info["sha256"], digest)
                self.assertFalse(info["execution_authorized"])
                self.assertFalse(info["hardware_access_performed"])

    def test_nonloopback_bind_is_refused(self):
        with self.assertRaisesRegex(CONSOLE.UX.OperationalUXError, "loopback"):
            # This all-interface literal must be rejected before bind.
            CONSOLE.make_server(
                self.store,
                self.token,
                "0.0.0.0",  # nosec B104
                0,
            )

    def test_history_post_is_durable_and_authenticated(self):
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        status, payload = self.request("POST", "/api/v1/history", event(), csrf=csrf)
        self.assertEqual(status, 200, payload)
        status, payload = self.request("GET", "/api/v1/history")
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(payload)["events"]), 1)

    def test_support_bundle_create_and_inspect_endpoint(self):
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        status, created = self.request(
            "POST",
            "/api/v1/support-bundles",
            {"bundle_id": "api-support-001"},
            csrf=csrf,
        )
        self.assertEqual(status, 200, created)
        status, inspected = self.request(
            "GET", "/api/v1/support-bundles/api-support-001.zip"
        )
        self.assertEqual(status, 200, inspected)
        value = json.loads(inspected)
        self.assertTrue(value["closure_verified"])
        self.assertFalse(value["execution_authorized"])

    def test_artifact_admission_index_endpoint_is_read_only(self):
        source = Path(self.temporary.name) / "candidate.json"
        write_candidate_plan(source)
        self.store.admit_artifact("api-plan-001", "candidate-plan", source)
        status, payload = self.request("GET", "/api/v1/artifact-admissions")
        self.assertEqual(status, 200, payload)
        value = json.loads(payload)
        self.assertEqual(len(value["admissions"]), 1)
        self.assertFalse(value["execution_authorized"])
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        status, _ = self.request("POST", "/api/v1/artifact-admissions", {}, csrf=csrf)
        self.assertEqual(status, 404)

    def test_unknown_and_traversal_endpoints_fail_closed(self):
        status, _ = self.request("GET", "/api/v1/not-present")
        self.assertEqual(status, 404)
        status, _ = self.request("GET", "/api/v1/support-bundles/..%2Fsecret")
        self.assertIn(status, (404, 422))

    def test_host_origin_and_duplicate_length_headers_fail_closed(self):
        host = f"127.0.0.1:{self.port}"
        status, _ = self.raw_request("GET", "/", [("Host", "example.invalid")])
        self.assertEqual(status, 400)
        status, _ = self.raw_request(
            "GET",
            "/api/v1/status",
            [
                ("Host", host),
                ("Origin", "https://example.invalid"),
                ("Authorization", "Bearer " + self.token),
            ],
        )
        self.assertEqual(status, 400)
        status, _ = self.raw_request(
            "GET",
            "/api/v1/status",
            [
                ("Host", host),
                ("Origin", f"http://localhost:{self.port}"),
                ("Authorization", "Bearer " + self.token),
            ],
        )
        self.assertEqual(status, 400)
        status, _ = self.raw_request(
            "GET",
            "/api/v1/status",
            [
                ("Host", host),
                ("Origin", f"http://{host}"),
                ("Authorization", "Bearer " + self.token),
            ],
        )
        self.assertEqual(status, 200)
        _, session = self.request("GET", "/api/v1/session")
        csrf = json.loads(session)["csrf_token"]
        body = b"{}"
        common = [
            ("Host", host),
            ("Authorization", "Bearer " + self.token),
            ("X-XRAY-CSRF", csrf),
            ("Content-Type", "application/json"),
        ]
        status, _ = self.raw_request(
            "POST",
            "/api/v1/support-bundles",
            common + [("Content-Length", "2"), ("Content-Length", "2")],
            body,
        )
        self.assertEqual(status, 422)
        status, _ = self.raw_request(
            "POST",
            "/api/v1/support-bundles",
            common + [("Content-Length", "2"), ("Transfer-Encoding", "chunked")],
            body,
        )
        self.assertEqual(status, 422)

    def test_server_shutdown_and_reuse_policy_is_explicit(self):
        self.assertTrue(self.server.daemon_threads)
        self.assertTrue(self.server.block_on_close)
        self.assertFalse(self.server.allow_reuse_address)


class CliTests(unittest.TestCase):
    def test_capabilities_needs_no_state_root(self):
        output = StringIO()
        with redirect_stdout(output):
            result = CONSOLE.main(["capabilities"])
        self.assertEqual(result, 0)
        value = json.loads(output.getvalue())
        self.assertFalse(value["execution_authorized"])
        self.assertEqual(
            value["completion_claim"],
            "operational-ux-offline-artifact-integration",
        )

    def test_json_input_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "context.json"
            target.write_text(json.dumps(context()), encoding="ascii")
            alias = Path(temporary) / "alias.json"
            alias.symlink_to(target)
            with self.assertRaisesRegex(
                CONSOLE.UX.OperationalUXError, "symlink component"
            ):
                CONSOLE.read_json(str(alias))

    def test_state_and_support_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = str(Path(temporary) / "state")
            for arguments in (
                ["init", "--state-root", state],
                ["status", "--state-root", state],
                [
                    "support-create",
                    "--state-root",
                    state,
                    "--bundle-id",
                    "cli-support-001",
                ],
                [
                    "support-inspect",
                    "--state-root",
                    state,
                    "--bundle",
                    "cli-support-001.zip",
                ],
            ):
                output = StringIO()
                with redirect_stdout(output):
                    result = CONSOLE.main(arguments)
                self.assertEqual(result, 0, arguments)
                value = json.loads(output.getvalue())
                self.assertFalse(value["execution_authorized"])

    def test_artifact_admission_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = str(Path(temporary) / "state")
            source = Path(temporary) / "candidate.json"
            write_candidate_plan(source)
            with redirect_stdout(StringIO()):
                self.assertEqual(CONSOLE.main(["init", "--state-root", state]), 0)
            output = StringIO()
            with redirect_stdout(output):
                result = CONSOLE.main(
                    [
                        "artifact-admit",
                        "--state-root",
                        state,
                        "--admission-id",
                        "cli-plan-001",
                        "--kind",
                        "candidate-plan",
                        "--source",
                        str(source),
                    ]
                )
            self.assertEqual(result, 0)
            value = json.loads(output.getvalue())
            self.assertFalse(value["execution_authorized"])
            output = StringIO()
            with redirect_stdout(output):
                self.assertEqual(
                    CONSOLE.main(["artifact-list", "--state-root", state]), 0
                )
            self.assertEqual(len(json.loads(output.getvalue())["admissions"]), 1)

    def test_serve_keyboard_interrupt_is_a_clean_shutdown(self):
        class InterruptedServer:
            server_address = ("127.0.0.1", 8765)

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, traceback):
                return False

            @staticmethod
            def serve_forever():
                raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as temporary:
            state = str(Path(temporary) / "state")
            with redirect_stdout(StringIO()):
                self.assertEqual(CONSOLE.main(["init", "--state-root", state]), 0)
            stderr = StringIO()
            with (
                mock.patch.object(
                    CONSOLE, "make_server", return_value=InterruptedServer()
                ),
                redirect_stderr(stderr),
            ):
                result = CONSOLE.main(
                    ["serve", "--state-root", state, "--port", "8765"]
                )
            self.assertEqual(result, 130)
            self.assertIn("offline console: stopped", stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())


class StaticBoundaryTests(unittest.TestCase):
    def test_implementation_has_no_command_runner(self):
        source = (ROOT / "xray_operational_ux.py").read_text(encoding="utf-8")
        console = (ROOT / "tools" / "170hx_xray_console.py").read_text(encoding="utf-8")
        combined = source + console
        self.assertNotIn("import subprocess", combined)
        self.assertNotIn("os.system", combined)
        self.assertNotIn("Popen(", combined)
        choices = CONSOLE.parser()._subparsers._group_actions[0].choices
        self.assertNotIn("execute", choices)
        self.assertNotIn("flash", choices)
        for command in choices.values():
            self.assertNotIn("--output", command._option_string_actions)


if __name__ == "__main__":
    unittest.main()
