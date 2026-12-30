# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-free tests for the source-pinned Pico live transport."""

import copy
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast
from unittest import mock

import xray_live_glitch as live


def manifest(source="console-v2"):
    return {
        "schema": live.SCHEMA, "source": source,
        "source_commit": live.SOURCE_COMMITS[source],
        "bdf": "0000:01:00.0", "port": "/dev/serial/by-id/pico-test",
        "pci_identity": {"vendor": "0x10de", "device": "0x20c2",
                         "subsystem_vendor": "0x10de", "subsystem_device": "0x1585",
                         "revision": "0xa1"},
        "die_id_rows_sha256": "b" * 64,
        "usb_serial": "PICO-123", "firmware_marker": live.FIRMWARE_MARKERS[source],
        "pico_board_id": "pico2_w-rp2350a" if source == "cimp-push3" else None,
        "pico_build_id": "p3-r1" if source == "cimp-push3" else None,
        "uf2_path": "/tmp/pico-test.uf2", "uf2_sha256": "a" * 64,
        "vrm_profile": {f"0x{reg:02x}": "0x1234" for reg in live.VRM_REGS},
        "shots": [{"vd": 344, "td": -60, "vr": 750, "tr": -20, "tv": 0,
                   "fast": 1, "hold": 0, "pulses": 1, "pw": 82, "gap": 150,
                   "delay": 117, "revert": 1, "reset_at_us": -1000,
                   "dither": 0, "hold_at": "none"}],
        "cooldown_ms": 1000, "xray_helper": "/dev/170hx_xray",
    }


def reply(source="console-v2"):
    echo = ("glitch vd=344 td=-60 vr=750 tr=-20 tv=0 fast=1 hold=0 "
            "pw=82 gap=150 delay=117 revert=1")
    if source == "cimp-push3":
        echo += " reset_at=-1000 dither=0 hold_at=none"
    schedule = [-1200, -1100, -1000, -1000, -700, -600, -500, 0, 100]
    actions = [8, 8, 3, 7, 1, 1, 2, 4, 8]
    if source == "cimp-push3":
        schedule.pop(7)
        actions.pop(7)
    lines = [echo]
    last = -2000
    for index, (scheduled, action) in enumerate(zip(schedule, actions)):
        start = max(scheduled, last)
        end = start + 1
        lines.append(f"timing i={index} scheduled={scheduled} act={action} "
                     f"arg=0 start={start} end={end} ok=1")
        last = end
    if source == "cimp-push3":
        lines.append("release_at=1 scheduled=0 via=alarm")
    lines.append("glitch done pwd=1 e1=0xc2ea writes_failed=0")
    return "\n".join(lines) + "\n"


class FakeChannel(live.PicoChannel):
    def __init__(self, source: str):
        self.source = source
        self.commands: list[str] = []

    def command(self, value: str, terminal: str, timeout: float = 20.0) -> str:
        self.commands.append(value)
        if value == "v":
            board = "  board=pico2_w-rp2350a  build=p3-r1" if self.source == "cimp-push3" else ""
            return ("clk=150 MHz  nvvdd=0.7500 V  last reset: power-on "
                    f"fw={live.FIRMWARE_MARKERS[self.source]}{board}\n")
        if value.startswith("@r "):
            return "I2C OK 34 12\n"
        if value == "u":
            return ("unlock already MATCH (CML 0x08)\n"
                    "unlock MATCH wp=00 cfg=1229\n")
        if value == "z":
            return "cml=0x00 pwd=1 e1=0xc2ea vout=0x007e\n"
        if value == "w":
            return "revert vout=1 mode=1 (PWM-VID restored)\n"
        if value.startswith("g "):
            return reply(self.source)
        raise AssertionError(value)


class ParkChannel(FakeChannel):
    def __init__(self):
        super().__init__("cimp-push3")
        self.held = False
        self.handback = False
        self.low_after_handback = False

    def command(self, value: str, terminal: str, timeout: float = 20.0) -> str:
        self.commands.append(value)
        if value == "z":
            mode = "c2fa" if self.held else "c2ea"
            return f"cml=0x00 pwd=1 e1=0x{mode} vout=0x007e\n"
        if value == "@r 25 79 02":
            return "I2C OK 00 00\n"
        if value == "@r 25 8b 02":
            if self.low_after_handback and self.handback and not self.held:
                return "I2C OK 2c 01\n"
            return "I2C OK f0 02\n"
        if value == "@w 25 e1 fa c2":
            self.held = True
            return "I2C OK\n"
        if value == "@w 25 21 7e 00":
            return "I2C OK\n"
        if value == "r":
            return "PEX_RST_BUF* low 100 ms (PCIe reset)\nreleased\n"
        if value == "w":
            self.held = False
            self.handback = True
            return "revert vout=1 mode=1 (PWM-VID restored)\n"
        self.commands.pop()
        return super().command(value, terminal, timeout)


def capture(goldilocks=True):
    registers = {
        "DISABLE_SW_OVERRIDE_STATUS": {"status": "ok", "raw": "0x00000001"},
        "CRC_STATUS": {"status": "ok", "raw": "0x00000055"},
        "FUSECTRL": {"status": "ok", "raw": "0xe0040000"},
    }
    return {"access": {"effective_access": "glitch-read",
                       "direct_user_mmio_writes": 0,
                       "controller_read_commands_issued": 0},
            "glitch_read_contract": {"zero_operational_device_mmio_writes_required": True,
                                     "all_cards_qualified": goldilocks},
            "cards": [{"card": {"domain_bdf": "0000:01:00.0",
                                "device": "0x2080" if goldilocks else "0x20c2"},
                       "state_qualification": {"qualified": goldilocks},
                       "capture": {"backend": "170hx-xray-helper-allowlisted-read32",
                                   "coherence": {"coherent": True}},
                       "registers": registers}]}


class LiveGlitchTests(unittest.TestCase):
    def test_explicit_cimp_park_proves_stock_hold_before_any_pci_read(self):
        config = live.parse_manifest(manifest("cimp-push3"))
        channel = ParkChannel()
        events: list[dict[str, Any]] = []

        def config_read(bdf):
            self.assertEqual(bdf, config["bdf"])
            self.assertTrue(channel.held or channel.handback)
            self.assertIn("r", channel.commands)
            self.assertTrue(any(event["phase"] == "park-stock-hold-proven"
                                for event in events))
            return 0x20C210DE

        result = live.park_cimp(config, channel, config_read, events.append, lambda _: None)
        self.assertTrue(result["parked"])
        self.assertEqual(channel.commands.count("w"), 1)
        self.assertEqual(channel.commands.count("r"), 1)

    def test_cimp_park_keeps_stock_rail_if_config_does_not_return(self):
        config = live.parse_manifest(manifest("cimp-push3"))
        channel = ParkChannel()
        result = live.park_cimp(config, channel, lambda _: 0xFFFFFFFF,
                                lambda _: None, lambda _: None)
        self.assertFalse(result["parked"])
        self.assertTrue(result["rail_held"])
        self.assertNotIn("w", channel.commands)

    def test_cimp_park_refuses_pci_access_if_stock_voltage_unproven(self):
        class BadHoldChannel(ParkChannel):
            def command(self, value: str, terminal: str, timeout: float = 20.0) -> str:
                if value == "@r 25 8b 02":
                    self.commands.append(value)
                    return "I2C OK 2c 01\n"
                return super().command(value, terminal, timeout)

        config = live.parse_manifest(manifest("cimp-push3"))
        channel = BadHoldChannel()
        with self.assertRaisesRegex(live.LiveGlitchError, "no PCI access"):
            live.park_cimp(config, channel,
                           lambda _: self.fail("PCI read before hold proof"),
                           lambda _: None, lambda _: None)
        self.assertNotIn("r", channel.commands)
        self.assertNotIn("w", channel.commands)

    def test_cimp_park_reholds_low_rail_without_second_pci_read(self):
        config = live.parse_manifest(manifest("cimp-push3"))
        channel = ParkChannel()
        channel.low_after_handback = True
        reads: list[int] = []

        def config_read(_bdf: str) -> int:
            reads.append(1)
            return 0x20C210DE

        result = live.park_cimp(config, channel,
                                config_read,
                                lambda _: None, lambda _: None)
        self.assertFalse(result["parked"])
        self.assertTrue(result["rail_held"])
        self.assertEqual(len(reads), 1)

    def test_cimp_park_requires_same_boot_shot_and_does_not_clear_stop(self):
        boot = "12345678-1234-1234-1234-123456789abc"
        bdf = "0000:01:00.0"
        digest = "a" * 64
        events: list[Mapping[str, Any]] = [{"boot_id": boot, "bdf": bdf, "phase": "run-start",
                   "manifest_sha256": digest, "source": "cimp-push3"},
                  {"boot_id": boot, "bdf": bdf, "phase": "shot-intent"}]
        live.review_park_provenance(events, boot, bdf, digest)
        with self.assertRaisesRegex(live.LiveGlitchError, "same-boot"):
            live.review_boot_budget(events, boot, bdf, 1)
        with self.assertRaisesRegex(live.LiveGlitchError, "not bound"):
            live.review_park_provenance(events, boot, bdf, "b" * 64)
        with self.assertRaisesRegex(live.LiveGlitchError, "already completed"):
            live.review_park_provenance(events + [{"boot_id": boot, "bdf": bdf,
                                                  "phase": "park-final", "parked": True}],
                                        boot, bdf, digest)

    def test_cli_inspect_is_hardware_inert(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "manifest.json"
            path.write_text(json.dumps(manifest()), encoding="utf-8")
            script = Path(__file__).resolve().parents[1] / "xray_live_glitch.py"
            result = subprocess.run([sys.executable, "-B", str(script), "inspect", str(path)],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["source"], "console-v2")
            self.assertFalse(report["hardware_access"])

    def test_hash_pinned_cimp_flash_command_has_no_force_bootsel(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            tool = repo / "tools/cimp/cimp_pico.py"
            tool.parent.mkdir(parents=True)
            tool.write_text("# fixture\n")
            command = live.build_cimp_flash_command(
                repo, "pico2_w", repo / "candidate.uf2", "/dev/serial/by-id/pico-test"
            )
            self.assertIn("--card-parked", command)
            self.assertNotIn("--allow-debug", command)
            self.assertEqual(command[-3:], ["--wait-bootsel", "60", "--json"])
            self.assertNotIn("--auto-bootsel", command)
            self.assertNotIn("--allow-unverified", command)
            debug = live.build_cimp_flash_command(
                repo, "pico2_w", repo / "candidate.uf2", "/dev/serial/by-id/pico-test", True
            )
            self.assertEqual(debug[-2:], ["--debug", "--allow-debug"])
            with self.assertRaisesRegex(live.LiveGlitchError, "allowlisted"):
                live.build_cimp_flash_command(repo, "rp2040", repo / "candidate.uf2",
                                              "/dev/serial/by-id/pico-test")

    def test_pinned_cimp_extraction_ignores_worktree_import_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary) / "source"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            tool = repo / "tools/cimp/cimp_pico.py"
            tool.parent.mkdir(parents=True)
            tool.write_text("print('tracked')\n", encoding="ascii")
            (repo / ".gitignore").write_text("__pycache__/\n", encoding="ascii")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=test",
                            "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture"],
                           check=True)
            ignored = tool.parent / "__pycache__/cimp_update.cpython-39.pyc"
            ignored.parent.mkdir()
            ignored.write_bytes(b"not trusted")
            dest = Path(temporary) / "private"
            dest.mkdir()
            fixture_commit = subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "HEAD"],
                check=True, capture_output=True, text=True).stdout.strip()
            with mock.patch.dict(live.SOURCE_COMMITS,
                                 {"cimp-push3": fixture_commit}):
                live._extract_pinned_cimp(repo, dest)
            self.assertEqual((dest / "tools/cimp/cimp_pico.py").read_text(),
                             "print('tracked')\n")
            self.assertFalse((dest / "tools/cimp/__pycache__").exists())

    def test_pinned_cimp_archive_rejects_traversal_and_symlink(self):
        for unsafe in ("tools/cimp/../../outside", "tools/cimp/link"):
            with self.subTest(unsafe=unsafe), tempfile.TemporaryDirectory() as temporary:
                archive = io.BytesIO()
                with tarfile.open(fileobj=archive, mode="w:") as writer:
                    member = tarfile.TarInfo(unsafe)
                    if unsafe.endswith("link"):
                        member.type = tarfile.SYMTYPE
                        member.linkname = "../../outside"
                        writer.addfile(member)
                    else:
                        payload = b"untrusted"
                        member.size = len(payload)
                        writer.addfile(member, io.BytesIO(payload))
                completed = subprocess.CompletedProcess(
                    args=["git", "archive"], returncode=0, stdout=archive.getvalue())
                destination = Path(temporary) / "private"
                destination.mkdir()
                with (mock.patch.object(live.subprocess, "run", return_value=completed),
                      self.assertRaisesRegex(live.LiveGlitchError, "unsafe path or link")):
                    live._extract_pinned_cimp(Path(temporary), destination)
                self.assertFalse((Path(temporary) / "outside").exists())

    @unittest.skipUnless(hasattr(os, "memfd_create"), "Linux sealed memfd required")
    def test_approved_uf2_is_sealed_against_later_path_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "approved.uf2"
            path.write_bytes(b"approved bytes")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            fd = live._approved_uf2_fd(path, digest)
            try:
                path.write_bytes(b"different bytes")
                with open(f"/proc/self/fd/{fd}", "rb") as stream:
                    self.assertEqual(stream.read(), b"approved bytes")
                with self.assertRaises(OSError):
                    os.write(fd, b"tamper")
            finally:
                os.close(fd)

    def test_persistent_boot_budget_refuses_reuse_after_uncertain_or_hold(self):
        boot = "12345678-1234-1234-1234-123456789abc"
        bdf = "0000:01:00.0"
        ordinary: list[dict[str, Any]] = [{"boot_id": boot, "bdf": bdf, "phase": phase,
                     **({"outcome": "ordinary"} if phase == "classified" else {})}
                    for phase in ("run-start", "shot-intent", "classified", "run-end")]
        self.assertEqual(live.review_boot_budget(cast(list[Mapping[str, Any]], ordinary),
                                                 boot, bdf, 1)["prior_shots"], 1)
        with self.assertRaisesRegex(live.LiveGlitchError, "200-shot"):
            live.review_boot_budget(cast(list[Mapping[str, Any]], ordinary * 200), boot, bdf, 1)
        for outcome in ("link-loss", "partial", "controller-uncertain", "goldilocks"):
            with self.subTest(outcome=outcome), self.assertRaisesRegex(
                live.LiveGlitchError, "same-boot"
            ):
                terminal = copy.deepcopy(ordinary)
                terminal[2]["outcome"] = outcome
                live.review_boot_budget(cast(list[Mapping[str, Any]], terminal), boot, bdf, 1)
        self.assertEqual(live.review_boot_budget(cast(list[Mapping[str, Any]], ordinary),
                                                 "different-boot", bdf, 1)["prior_shots"], 0)

    def test_persistent_ledger_is_private_and_writes_ledger_before_run_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            state = base / "state"
            run = base / "run.jsonl"
            with mock.patch.object(live, "CANONICAL_LEDGER_DIR", state):
                journal = live.DurableJournal(
                    run, state / "live-pico.jsonl", "boot-1", "0000:01:00.0", 1,
                )
                try:
                    self.assertEqual(state.stat().st_mode & 0o777, 0o700)
                    self.assertEqual((state / "live-pico.jsonl").stat().st_mode & 0o777, 0o600)
                    original = live._write_all

                    def fail_run(descriptor, data):
                        if descriptor == journal.run_fd:
                            raise OSError("simulated run-file write failure")
                        return original(descriptor, data)

                    with (mock.patch.object(live, "_write_all", side_effect=fail_run),
                          mock.patch.object(live.os, "fsync", wraps=os.fsync) as sync,
                          self.assertRaisesRegex(OSError, "run-file")):
                        journal({"phase": "shot-intent"})
                    self.assertIn(mock.call(journal.ledger_fd), sync.call_args_list)
                    self.assertIn('"phase": "shot-intent"',
                                  (state / "live-pico.jsonl").read_text())
                finally:
                    journal.close()

    def test_live_cli_refuses_shared_host_lock_contention(self):
        from xray_inforom_apply import InfoRomApplyError

        with mock.patch.object(live, "_host_lock",
                               side_effect=InfoRomApplyError("host busy")):
            self.assertEqual(live.main(["run"]), 2)

    def test_persistent_ledger_refuses_insecure_parent_root_and_leaf(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            state = base / "state"
            ledger = state / "live-pico.jsonl"
            with mock.patch.object(live, "CANONICAL_LEDGER_DIR", state):
                base.chmod(0o777)
                try:
                    with self.assertRaisesRegex(live.LiveGlitchError, "parent"):
                        live.DurableJournal(base / "run1", ledger, "boot", "0000:01:00.0", 1)
                finally:
                    base.chmod(0o700)
                state.mkdir(mode=0o755)
                with self.assertRaisesRegex(live.LiveGlitchError, "owner-private"):
                    live.DurableJournal(base / "run2", ledger, "boot", "0000:01:00.0", 1)
                state.chmod(0o700)
                ledger.write_text("")
                ledger.chmod(0o644)
                with self.assertRaisesRegex(live.LiveGlitchError, "owner-private"):
                    live.DurableJournal(base / "run3", ledger, "boot", "0000:01:00.0", 1)
                ledger.chmod(0o600)
                os.link(ledger, base / "hard-link")
                with self.assertRaisesRegex(live.LiveGlitchError, "owner-private"):
                    live.DurableJournal(base / "run4", ledger, "boot", "0000:01:00.0", 1)

    def test_persistent_ledger_refuses_state_directory_symlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            target = base / "target"
            target.mkdir(mode=0o700)
            state = base / "state"
            state.symlink_to(target, target_is_directory=True)
            with (mock.patch.object(live, "CANONICAL_LEDGER_DIR", state),
                  self.assertRaisesRegex(live.LiveGlitchError, "owner-private")):
                live.DurableJournal(base / "run", state / "live-pico.jsonl",
                                    "boot", "0000:01:00.0", 1)

    def test_persistent_boot_budget_refuses_crash_between_intent_and_result(self):
        boot = "12345678-1234-1234-1234-123456789abc"
        bdf = "0000:01:00.0"
        for phases in (("run-start",), ("run-start", "shot-intent"),
                       ("run-start", "shot-intent", "classified"),
                       ("shot-intent",)):
            with self.subTest(phases=phases), self.assertRaisesRegex(
                live.LiveGlitchError, "same-boot"
            ):
                live.review_boot_budget(
                    [{"boot_id": boot, "bdf": bdf, "phase": phase} for phase in phases],
                    boot, bdf, 1,
                )

    def test_serial_pending_bytes_are_not_discarded(self):
        class FakeSerial:
            in_waiting = 1

            def write(self, _data):
                raise AssertionError("must not transmit with pending bytes")

        events: list[dict[str, Any]] = []
        channel = live.PicoChannel(FakeSerial(), events.append)
        with self.assertRaisesRegex(live.LiveGlitchError, "unconsumed"):
            channel.command("v", "clk=")
        self.assertEqual(events, [])

    def test_unlock_waits_for_second_readback_line(self):
        class FakeSerial:
            in_waiting = 0

            def __init__(self):
                self.lines = iter((b"unlock already MATCH (CML 0x08)\n",
                                   b"unlock MATCH wp=00 cfg=1229\n"))

            def write(self, data):
                self.sent = data
                return len(data)

            def flush(self):
                pass

            def readline(self):
                return next(self.lines, b"")

        serial_port = FakeSerial()
        raw = live.PicoChannel(serial_port, lambda _: None).command(
            "u", "unlock MATCH wp=00 cfg=1229")
        self.assertEqual(serial_port.sent, b"u\n")
        self.assertEqual(raw.splitlines(), ["unlock already MATCH (CML 0x08)",
                                            "unlock MATCH wp=00 cfg=1229"])

    def test_source_pins_and_advanced_cimp_are_represented_but_refused(self):
        for source in live.SOURCE_COMMITS:
            with self.subTest(source=source):
                self.assertEqual(live.parse_manifest(manifest(source))["source"], source)
        self.assertIn("dalzyu f342", "; ".join(live.runnable_refusals(
            live.parse_manifest(manifest("dalzyu")))))
        self.assertIsNone(manifest("dalzyu")["firmware_marker"])
        advanced = manifest("cimp-push3")
        advanced["shots"][0].update(tr=-2000, reset_at_us=-2000, fast=3)
        self.assertIn("trace-bound executor", "; ".join(live.runnable_refusals(
            live.parse_manifest(advanced))))
        wrong = manifest()
        wrong["source_commit"] = "0" * 40
        with self.assertRaisesRegex(live.LiveGlitchError, "commit"):
            live.parse_manifest(wrong)

    def test_timing_and_cimp_alarm_are_checked(self):
        for source in ("console-v2", "cimp-push3"):
            with self.subTest(source=source):
                result = live._review_reply(reply(source), manifest(source)["shots"][0], source)
                self.assertIsNone(result["review"]["stop_reason"])
        bad = reply("cimp-push3").replace("via=alarm", "via=fallback")
        with self.assertRaisesRegex(live.LiveGlitchError, "release alarm"):
            live._review_reply(bad, manifest("cimp-push3")["shots"][0], "cimp-push3")
        bad = reply("cimp-push3").replace("act=8 arg=0 start=100", "act=4 arg=0 start=100")
        with self.assertRaisesRegex(live.LiveGlitchError, "timing order"):
            live._review_reply(bad, manifest("cimp-push3")["shots"][0], "cimp-push3")
        bad = reply().replace("ok=1", "ok=0", 1)
        with self.assertRaisesRegex(live.LiveGlitchError, "receipt is uncertain"):
            live._review_reply(bad, manifest()["shots"][0], "console-v2")

    def test_successful_live_campaign_stops_on_goldilocks_without_otp_authority(self):
        config = live.parse_manifest(manifest())
        channel = FakeChannel("console-v2")
        journal: list[dict[str, Any]] = []
        result = live.run_campaign(config, channel, lambda _: capture(), journal.append,
                                   lambda: None,
                                   lambda _: None)
        self.assertEqual(result["outcome"], "goldilocks")
        self.assertFalse(result["eligible_to_burn"])
        self.assertEqual(channel.commands.count("g 344 -60 750 -20 0 1 0 1 82 150 117 1"), 1)
        self.assertEqual(channel.commands.count("v"), 2)
        self.assertEqual(len([c for c in channel.commands if c.startswith("@r ")]), 12)

    def test_nonordinary_result_never_issues_bare_revert(self):
        config = live.parse_manifest(manifest())
        for outcome in ("goldilocks", "partial", "link-loss", "controller-uncertain"):
            with self.subTest(outcome=outcome):
                channel = FakeChannel("console-v2")
                journal: list[dict[str, Any]] = []
                live.finish_campaign({"outcome": outcome}, channel, config, journal.append)
                self.assertEqual(channel.commands, [])
                self.assertEqual(journal[0]["phase"], "manual-stock-held-park-required")
                self.assertTrue(journal[0]["no_further_pci_or_bar_reads"])
        channel = FakeChannel("console-v2")
        journal = []
        live.finish_campaign({"outcome": "ordinary"}, channel, config, journal.append)
        self.assertEqual(channel.commands, ["w", "v", "z"])
        self.assertEqual(journal[0]["phase"], "ordinary-exit-rail-handback-confirmed")

    def test_low_post_shot_rail_blocks_pci_probe(self):
        config = live.parse_manifest(manifest())
        channel = FakeChannel("console-v2")
        original = channel.command
        counter = [0]

        def altered(value, terminal, timeout=20.0):
            result = original(value, terminal, timeout)
            if value == "v":
                counter[0] += 1
                if counter[0] == 2:
                    return result.replace("0.7500 V", "0.0410 V")
            return result

        probes: list[str] = []

        def probe(bdf: str) -> dict[str, Any]:
            probes.append(bdf)
            return capture()

        with (mock.patch.object(channel, "command", side_effect=altered),
              self.assertRaisesRegex(live.LiveGlitchError, "NVVDD outside")):
            live.run_campaign(config, channel, probe,
                              lambda _: None, lambda: None, lambda _: None)
        self.assertEqual(probes, [])

    def test_cimp_board_build_status_must_match_manifest(self):
        config = live.parse_manifest(manifest("cimp-push3"))
        channel = FakeChannel("cimp-push3")
        self.assertEqual(live._rail_status(channel, config)["firmware"],
                         "lab-psr1-push3-debug")
        wrong = copy.deepcopy(config)
        wrong["pico_board_id"] = "rp2350b"
        with self.assertRaisesRegex(live.LiveGlitchError, "board/build"):
            live._rail_status(channel, wrong)

    def test_capture_classification_rejects_nonzero_writes_or_wrong_identity(self):
        self.assertEqual(live.classify_xray_capture(capture(), "0000:01:00.0"), "goldilocks")
        self.assertEqual(live.classify_xray_capture(capture(False), "0000:01:00.0"), "ordinary")
        wrong = copy.deepcopy(capture())
        wrong["access"]["direct_user_mmio_writes"] = 1
        self.assertEqual(live.classify_xray_capture(wrong, "0000:01:00.0"),
                         "controller-uncertain")
        wrong = copy.deepcopy(capture(False))
        wrong["cards"][0]["card"]["domain_bdf"] = "0000:02:00.0"
        self.assertEqual(live.classify_xray_capture(wrong, "0000:01:00.0"),
                         "controller-uncertain")


if __name__ == "__main__":
    unittest.main()
