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

import xray_operational_ux as UX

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
        value = current = {}
        for _ in range(66):
            child = {}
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

    def test_capability_states_are_explicit(self):
        value = UX.capabilities()
        self.assertEqual(
            value["operations"]["vbios-backup-browser"], "implemented-read-only"
        )
        self.assertEqual(value["operations"]["pico-firmware-flashing"], "not-supported")
        self.assertEqual(value["operations"]["cold-power-cycle"], "manual-only")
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
        self.assertEqual(value["completion_claim"], "operational-ux-foundation-only")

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
            with mock.patch.object(
                CONSOLE, "make_server", return_value=InterruptedServer()
            ), redirect_stderr(stderr):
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
