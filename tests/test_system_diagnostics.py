# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded host-log and backup inventory tests; no GPU access."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import xray_system_diagnostics as diag


def result(data: bytes, *, returncode: int = 0, truncated: bool = False,
           timed_out: bool = False) -> dict[str, object]:
    return {"status": "bounded-sample", "returncode": returncode,
            "data": data, "truncated": truncated,
            "timed_out": timed_out, "reason": None}


def journal(message: str, *, priority: int = 4,
            origin: str = "kernel", unit: str = "") -> bytes:
    return json.dumps({
        "__REALTIME_TIMESTAMP": "1798675200000000",
        "PRIORITY": str(priority), "SYSLOG_IDENTIFIER": origin,
        "MESSAGE": message, "_SYSTEMD_UNIT": unit,
    }).encode() + b"\n"


class SystemLogTests(unittest.TestCase):
    def test_journal_gpu_sample_is_classified_and_has_no_raw_text(self) -> None:
        data = (journal("NVRM: Xid (PCI:0000:01:00): 79, token=hidden789")
                + journal("AER: PCIe Bus Error", priority=3)
                + journal("ordinary daemon note", priority=6))
        with (mock.patch.object(diag, "_protected_executable", return_value="/usr/bin/journalctl"),
              mock.patch.object(diag, "_bounded_command", return_value=result(data)) as command):
            snapshot = diag.collect_log_snapshot(boot=-1, source="gpu")
        self.assertEqual(snapshot["status"], "bounded-sample")
        self.assertEqual(snapshot["summary"]["sampled_xids"], 1)
        self.assertEqual(snapshot["summary"]["sampled_errors"], 1)
        self.assertEqual(snapshot["summary"]["sampled_warnings"], 1)
        self.assertEqual(len(snapshot["events"]), 2)
        self.assertNotIn("hidden789", json.dumps(snapshot))
        self.assertFalse(snapshot["includes_message_text"])
        self.assertFalse(snapshot["summary"]["absence_proven"])
        self.assertFalse(snapshot["complete_boot_log"])
        self.assertIn("--boot=-1", command.call_args.args[0])

    def test_explicit_messages_are_redacted_but_not_certified(self) -> None:
        data = journal("NVRM: Xid (PCI:0000:01:00): 31 token=visibleSecret")
        with (mock.patch.object(diag, "_protected_executable", return_value="/usr/bin/journalctl"),
              mock.patch.object(diag, "_bounded_command", return_value=result(data))):
            snapshot = diag.collect_log_snapshot(include_messages=True)
        self.assertNotIn("visibleSecret", json.dumps(snapshot))
        self.assertIn("[redacted]", snapshot["events"][0]["message_best_effort_redacted"])
        self.assertFalse(snapshot["message_redaction_is_complete"])

    def test_incomplete_journal_never_proves_absence(self) -> None:
        data = journal("ordinary note") + b'{"MESSAGE":"partial'
        with (mock.patch.object(diag, "_protected_executable", return_value="/usr/bin/journalctl"),
              mock.patch.object(diag, "_bounded_command", return_value=result(data, truncated=True))):
            snapshot = diag.collect_log_snapshot(source="all")
        self.assertEqual(snapshot["status"], "incomplete")
        self.assertEqual(snapshot["summary"]["sampled_events"], 1)
        self.assertFalse(snapshot["summary"]["absence_proven"])
        self.assertFalse(snapshot["complete_boot_log"])

    def test_kernel_source_uses_dmesg_filter(self) -> None:
        with (mock.patch.object(diag, "_protected_executable", return_value="/usr/bin/journalctl"),
              mock.patch.object(diag, "_bounded_command", return_value=result(b"")) as command):
            diag.collect_log_snapshot(source="kernel")
        self.assertIn("--dmesg", command.call_args.args[0])

    def test_console_unit_filter_is_separate_from_xray(self) -> None:
        data = (journal("request finished", origin="python3",
                        unit="ga100-fuse-console.service")
                + journal("170HX-XRAY report completed", origin="python3"))
        with (mock.patch.object(diag, "_protected_executable", return_value="/usr/bin/journalctl"),
              mock.patch.object(diag, "_bounded_command", return_value=result(data)) as command):
            console = diag.collect_log_snapshot(source="console")
            xray = diag.collect_log_snapshot(source="xray")
        self.assertIn("--unit=ga100-*", command.call_args_list[0].args[0])
        self.assertEqual(console["events"][0]["kind"], "console")
        self.assertEqual(xray["events"][0]["kind"], "xray")

    def test_boots_requires_complete_parseable_list(self) -> None:
        boots = json.dumps([
            {"index": 0, "first_entry": 1798675200000000,
             "last_entry": 1798675300000000},
            {"index": -1, "first_entry": 1798588800000000,
             "last_entry": 1798588900000000},
        ]).encode()
        with (mock.patch.object(diag, "_protected_executable", return_value="/usr/bin/journalctl"),
              mock.patch.object(diag, "_bounded_command", return_value=result(boots))):
            listing = diag.list_journal_boots()
        self.assertEqual(listing["status"], "complete")
        self.assertEqual([row["boot"] for row in listing["boots"]], [0, -1])
        with (mock.patch.object(diag, "_protected_executable", return_value="/usr/bin/journalctl"),
              mock.patch.object(diag, "_bounded_command", return_value=result(boots, truncated=True))):
            listing = diag.list_journal_boots()
        self.assertEqual(listing["status"], "incomplete")
        self.assertEqual(listing["boots"], [])
        self.assertFalse(listing["complete_boot_list"])

    def test_syslog_fallback_is_bounded_and_historical_boot_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "syslog"
            path.write_text("Dec 31 host kernel: NVRM: Xid (PCI:0000:01:00): 13\n"
                            "Dec 31 host daemon: ordinary\n", encoding="utf-8")
            with (mock.patch.object(diag, "_protected_executable", return_value=None),
                  mock.patch.object(diag, "SYSLOG_FILES", (path,))):
                snapshot = diag.collect_log_snapshot(source="kernel")
                historical = diag.collect_log_snapshot(boot=-1)
        self.assertEqual(snapshot["origin"], "syslog-file-tail")
        self.assertEqual(snapshot["summary"]["sampled_xids"], 1)
        self.assertEqual(len(snapshot["events"]), 1)
        self.assertEqual(historical["status"], "unavailable")
        self.assertFalse(historical["summary"]["absence_proven"])

    def test_invalid_args_refuse_before_command(self) -> None:
        with mock.patch.object(diag, "_bounded_command") as command:
            for arguments in ({"boot": -12}, {"source": "everything"},
                              {"level": 5}, {"find": "secret\n"},
                              {"max_events": 2001}, {"include_messages": 1}):
                with self.assertRaises(diag.SystemDiagnosticsError):
                    diag.collect_log_snapshot(**arguments)
        command.assert_not_called()

    def test_priority_and_find_use_redacted_text(self) -> None:
        data = (journal("NVRM: Xid (PCI:0000:01:00): 31 token=secretToken")
                + journal("NVRM: Xid (PCI:0000:01:00): 32 visibleMarker"))
        with (mock.patch.object(diag, "_protected_executable", return_value="/usr/bin/journalctl"),
              mock.patch.object(diag, "_bounded_command", return_value=result(data)) as command):
            found = diag.collect_log_snapshot(level=4, find="visibleMarker")
            hidden = diag.collect_log_snapshot(level=4, find="secretToken")
        self.assertIn("--priority=4", command.call_args.args[0])
        self.assertEqual(found["summary"]["sampled_xids"], 1)
        self.assertEqual(hidden["events"], [])
        self.assertFalse(hidden["summary"]["absence_proven"])

    def test_bounded_subprocess_truncates_and_times_out(self) -> None:
        output = diag._bounded_command(
            [sys.executable, "-c", "import sys; sys.stdout.write('x'*20000)"],
            maximum=100, timeout=2)
        self.assertEqual(len(output["data"]), 100)
        self.assertTrue(output["truncated"])
        sleepy = diag._bounded_command(
            [sys.executable, "-c", "import time; time.sleep(2)"],
            maximum=100, timeout=0.1)
        self.assertTrue(sleepy["timed_out"])


class BackupInventoryTests(unittest.TestCase):
    def test_pstore_inventory_hashes_only_bounded_regular_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            record = root / "dmesg-efi-secretToken"
            record.write_bytes(b"GHES secretToken crash text")
            (root / "latest").symlink_to(record)
            result = diag.collect_pstore_inventory((("test-pstore", root),))
        self.assertEqual(result["status"], "bounded-scan")
        self.assertFalse(result["absence_proven"])
        self.assertEqual(result["entries"][0]["content_sha256"],
                         hashlib.sha256(b"GHES secretToken crash text").hexdigest())
        self.assertEqual(result["entries"][0]["size_bytes"], 27)
        self.assertNotIn("secretToken", json.dumps(result))
        self.assertFalse(result["raw_content_included"])
        self.assertFalse(result["raw_filenames_included"])

    def test_pstore_budget_failure_is_incomplete_not_absence(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "record").write_bytes(b"abc")
            with mock.patch.object(diag, "MAX_PSTORE_FILE_BYTES", 2):
                result = diag.collect_pstore_inventory((("test-pstore", root),))
        self.assertEqual(result["status"], "incomplete")
        self.assertFalse(result["absence_proven"])
        self.assertEqual(result["sources"][0]["status"], "incomplete")

    def test_hashes_files_and_skips_symlinks_without_copying(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "state"
            root.mkdir()
            (root / "card-a").mkdir()
            content = b"sample VBIOS bytes"
            (root / "card-a" / "rom.bin").write_bytes(content)
            (root / "link.bin").symlink_to(root / "card-a" / "rom.bin")
            inventory = diag.inventory_backups(root)
        self.assertEqual(len(inventory["files"]), 1)
        self.assertEqual(inventory["files"][0]["relative_path"], "card-a/rom.bin")
        self.assertEqual(inventory["files"][0]["sha256"], hashlib.sha256(content).hexdigest())
        self.assertEqual(inventory["skipped"], [{"path": "link.bin", "reason": "symlink"}])
        self.assertFalse(inventory["backup_bytes_copied"])
        self.assertFalse(inventory["hardware_access_performed"])

    def test_file_budget_and_relative_root_are_refused(self) -> None:
        with self.assertRaises(diag.SystemDiagnosticsError):
            diag.inventory_backups(Path("relative"))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "oversize").write_bytes(b"abc")
            with (mock.patch.object(diag, "MAX_BACKUP_TOTAL_BYTES", 2),
                  self.assertRaises(diag.SystemDiagnosticsError)):
                diag.inventory_backups(root)

    def test_private_support_bundle_has_manifest_and_no_raw_messages_or_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            backup = root / "private-token=secretToken"
            backup.mkdir()
            (backup / "rom-secretToken.bin").write_bytes(b"raw-rom-secretToken")
            output = root / "support.zip"
            boots = {"status": "complete", "boots": [{"boot": 0}],
                     "complete_boot_list": True}
            sample = {"status": "bounded-sample", "events": [],
                      "summary": {"sampled_events": 0, "absence_proven": False}}
            host = {"missing_sources": [{"source": "nvidia_module_version",
                                         "reason": "FileNotFoundError"}]}
            pstore = {"status": "bounded-scan", "sources": [
                {"source": "test-pstore", "status": "bounded-scan"}],
                "entries": [], "raw_content_included": False}
            with (mock.patch.object(diag, "collect_host_inventory", return_value=host),
                  mock.patch.object(diag, "collect_pstore_inventory", return_value=pstore),
                  mock.patch.object(diag, "list_journal_boots", return_value=boots),
                  mock.patch.object(diag, "collect_log_snapshot", return_value=sample)):
                receipt = diag.write_support_bundle(
                    output, backup_root=backup, boot_count=2)
            self.assertEqual(receipt["mode"], 0o600)
            self.assertEqual(receipt["entry_count"], 9)
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(archive.testzip(), None)
                manifest = json.loads(archive.read("manifest.json"))
                inventory = json.loads(archive.read("backup-inventory.json"))
                crash = json.loads(archive.read("crash-pstore.json"))
                combined = b"".join(archive.read(name) for name in archive.namelist())
            self.assertEqual(len(manifest["entries"]), receipt["entry_count"] - 1)
            self.assertEqual(manifest["manifest_self_hash"], "omitted-by-design")
            self.assertEqual(inventory["files"][0]["sha256"],
                             hashlib.sha256(b"raw-rom-secretToken").hexdigest())
            self.assertNotIn(b"raw-rom-secretToken", combined)
            self.assertNotIn(b"secretToken", combined)
            self.assertFalse(crash["raw_content_included"])
            self.assertIn({"source": "journal-boot:-1",
                           "reason": "not-listed-or-list-unavailable"},
                          manifest["missing_sources"])
            with self.assertRaises(diag.SystemDiagnosticsError):
                diag.write_support_bundle(output, boot_count=1)

    def test_cli_prints_json(self) -> None:
        with (mock.patch.object(diag, "_protected_executable", return_value=None),
              mock.patch.object(diag, "SYSLOG_FILES", ())):
            output = io.StringIO()
            with redirect_stdout(output):
                code = diag.main(["logs"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
