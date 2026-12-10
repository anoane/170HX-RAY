#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline tests for the read-only, date-pinned upstream drift sentinel."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import check_upstream_tips as watch

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "R&D/research-evidence/repository-refresh-ledger-2026-12-10.md"
WORKFLOW = ROOT / ".github/workflows/upstream-tip-watch.yml"


class UpstreamTipWatchTests(unittest.TestCase):
    def setUp(self):
        self.manifest = watch.load_manifest()

    def test_exact_pins_are_present_in_dated_read_only_ledger(self):
        ledger = LEDGER.read_text(encoding="utf-8")
        self.assertEqual(len(self.manifest["remotes"]), 9)
        self.assertEqual(self.manifest["observed_utc"], "2026-12-10T14:06:00Z")
        for pin in self.manifest["remotes"]:
            with self.subTest(name=pin["name"]):
                self.assertIn(
                    f"| `{pin['url']}` | `{pin['ref']}` | `{pin['commit']}` |",
                    ledger,
                )

    def test_all_current_is_zero_exit_and_never_promotes_authority(self):
        pins = {(pin["url"], pin["ref"]): pin for pin in self.manifest["remotes"]}

        def fake_run(command, **_kwargs):
            pin = pins[(command[-2], command[-1])]
            return subprocess.CompletedProcess(
                command, 0, f"{pin['commit']}\t{pin['ref']}\n", ""
            )

        with mock.patch.object(watch.subprocess, "run", side_effect=fake_run) as called:
            report, exit_code = watch.check(self.manifest)
        self.assertEqual(called.call_count, 9)
        self.assertEqual(exit_code, 0)
        self.assertEqual(report["decision"], "NO_CHANGE")
        self.assertEqual(
            report["summary"], {"current": 9, "changed": 0, "remote_error": 0}
        )
        self.assertFalse(any(report["authority"].values()))

    def test_changed_tip_is_review_required_without_pin_mutation(self):
        pinned = [dict(pin) for pin in self.manifest["remotes"]]
        first = pinned[0]

        def fake_run(command, **_kwargs):
            pin = next(pin for pin in pinned if pin["url"] == command[-2])
            commit = "f" * 40 if pin is first else pin["commit"]
            return subprocess.CompletedProcess(
                command, 0, f"{commit}\t{pin['ref']}\n", ""
            )

        with mock.patch.object(watch.subprocess, "run", side_effect=fake_run):
            report, exit_code = watch.check(self.manifest)
        self.assertEqual(exit_code, 1)
        self.assertEqual(report["decision"], "REVIEW_REQUIRED")
        self.assertEqual(
            report["summary"], {"current": 8, "changed": 1, "remote_error": 0}
        )
        self.assertEqual(report["results"][0]["pinned_commit"], first["commit"])
        self.assertEqual(report["results"][0]["observed_commit"], "f" * 40)
        self.assertEqual(self.manifest["remotes"][0]["commit"], first["commit"])

    def test_transport_failure_takes_precedence_over_detected_drift(self):
        pins = self.manifest["remotes"]

        def fake_run(command, **_kwargs):
            pin = next(pin for pin in pins if pin["url"] == command[-2])
            if pin is pins[1]:
                return subprocess.CompletedProcess(command, 128, "", "offline")
            commit = "f" * 40 if pin is pins[0] else pin["commit"]
            return subprocess.CompletedProcess(
                command, 0, f"{commit}\t{pin['ref']}\n", ""
            )

        with mock.patch.object(watch.subprocess, "run", side_effect=fake_run):
            report, exit_code = watch.check(self.manifest)
        self.assertEqual(exit_code, 2)
        self.assertEqual(report["decision"], "REMOTE_ERROR")
        self.assertEqual(
            report["summary"], {"current": 7, "changed": 1, "remote_error": 1}
        )
        self.assertEqual(report["results"][1]["status"], "remote_error")
        self.assertNotIn("observed_commit", report["results"][1])

    def test_malformed_or_ambiguous_remote_reply_is_an_error(self):
        pin = self.manifest["remotes"][0]
        for stdout in ("", "f" * 40 + "\trefs/heads/main\n", "f" * 40 + "\tHEAD\n" * 2):
            with self.subTest(stdout=stdout):
                with mock.patch.object(
                    watch.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess([], 0, stdout, ""),
                ):
                    result = watch.probe(pin)
                self.assertEqual(result["status"], "remote_error")

    def test_manifest_rejects_missing_pin_duplicate_and_unsafe_transport(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "pins.json"
            for mutation in (
                lambda document: document["remotes"].pop(),
                lambda document: document["remotes"][1].update(
                    name=document["remotes"][0]["name"]
                ),
                lambda document: document["remotes"][0].update(
                    url="file:///tmp/not-an-upstream.git"
                ),
            ):
                document = json.loads(json.dumps(self.manifest))
                mutation(document)
                path.write_text(json.dumps(document), encoding="utf-8")
                with self.assertRaises(watch.PinError):
                    watch.load_manifest(path)

    def test_cli_exit_codes_with_fake_git_and_no_network(self):
        with tempfile.TemporaryDirectory() as temporary:
            fake_git = Path(temporary) / "git"
            fake_git.write_text(
                "#!/bin/sh\n"
                'test "$5" = ls-remote || exit 96\n'
                'test "$6" = --exit-code || exit 97\n'
                "printf '%s\\t%s\\n' \"" + "f" * 40 + '" "$8"\n',
                encoding="utf-8",
            )
            fake_git.chmod(0o755)
            env = dict(os.environ)
            env.update(PATH=temporary + os.pathsep + env["PATH"])
            command = [sys.executable, "-B", str(ROOT / "tools/check_upstream_tips.py")]
            changed = subprocess.run(
                command, env=env, capture_output=True, text=True, check=False
            )
            self.assertEqual(changed.returncode, 1, changed.stderr)
            self.assertEqual(json.loads(changed.stdout)["decision"], "REVIEW_REQUIRED")
            fake_git.write_text(
                "#!/bin/sh\necho offline >&2\nexit 128\n", encoding="utf-8"
            )
            failed = subprocess.run(
                command, env=env, capture_output=True, text=True, check=False
            )
            self.assertEqual(failed.returncode, 2, failed.stderr)
            self.assertEqual(json.loads(failed.stdout)["decision"], "REMOTE_ERROR")

    def test_probe_ignores_hostile_git_environment_and_local_config(self):
        pin = self.manifest["remotes"][0]
        real_run = subprocess.run
        fake_prefix = Path(tempfile.gettempdir())
        hostile = {
            "GIT_SSL_NO_VERIFY": "1",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "url.file:///tmp/fake.insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/",
            "GIT_CONFIG_PARAMETERS": "'http.sslVerify=false'",
            "GIT_CONFIG_GLOBAL": str(fake_prefix / "fake-global-config"),
            "GIT_DIR": str(ROOT / ".git"),
            "GIT_WORK_TREE": str(ROOT),
            "GIT_ASKPASS": str(fake_prefix / "fake-askpass"),
            "CURL_CA_BUNDLE": str(fake_prefix / "fake-ca"),
            "SSL_CERT_FILE": str(fake_prefix / "fake-ca"),
            "HTTPS_PROXY": "http://attacker.invalid:8080",
            "TMPDIR": str(ROOT),
        }

        def fake_run(command, **kwargs):
            environment = kwargs["env"]
            scratch = Path(kwargs["cwd"])
            self.assertTrue(scratch.is_dir())
            self.assertFalse(scratch.is_relative_to(ROOT))
            self.assertEqual(environment["XDG_CONFIG_HOME"], str(scratch))
            self.assertEqual(environment["GIT_CEILING_DIRECTORIES"], str(scratch))
            self.assertEqual(environment["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertEqual(environment["GIT_CONFIG_SYSTEM"], os.devnull)
            self.assertEqual(environment["GIT_CONFIG_COUNT"], "0")
            self.assertEqual(environment["GIT_SSL_NO_VERIFY"], "false")
            self.assertEqual(environment["GIT_ALLOW_PROTOCOL"], "https")
            for name in (
                "GIT_CONFIG_KEY_0",
                "GIT_CONFIG_VALUE_0",
                "GIT_CONFIG_PARAMETERS",
                "GIT_DIR",
                "GIT_WORK_TREE",
                "GIT_ASKPASS",
                "CURL_CA_BUNDLE",
                "SSL_CERT_FILE",
                "HTTPS_PROXY",
                "TMPDIR",
            ):
                self.assertNotIn(name, environment)
            self.assertEqual(
                command[:7],
                [
                    "git",
                    "-c",
                    "http.sslVerify=true",
                    "-c",
                    "credential.helper=",
                    "ls-remote",
                    "--exit-code",
                ],
            )
            effective = real_run(
                ["git", "config", "--list"],
                env=environment,
                cwd=scratch,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(effective.returncode, 0, effective.stderr)
            self.assertNotIn("insteadof", effective.stdout.lower())
            self.assertNotIn("sslverify=false", effective.stdout.lower())
            return subprocess.CompletedProcess(
                command, 0, f"{pin['commit']}\t{pin['ref']}\n", ""
            )

        with mock.patch.dict(os.environ, hostile, clear=False):
            with mock.patch.object(watch.subprocess, "run", side_effect=fake_run):
                result = watch.probe(pin)
        self.assertEqual(result["status"], "current")

    def test_scheduled_workflow_has_read_only_permissions_and_no_external_action(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn('cron: "17 6 * * *"', workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("permissions:\n  contents: read", workflow)
        self.assertNotIn("uses:", workflow)
        self.assertNotIn("git push", workflow)
        self.assertNotIn("contents: write", workflow)


if __name__ == "__main__":
    unittest.main()
