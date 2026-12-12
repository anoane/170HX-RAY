# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""VRM capture coverage, mismatch, and command-surface checks."""

import hashlib
import sys
import types
import unittest
from typing import ClassVar, Optional
from unittest import mock

import xray_vrm_backup as vrm

IDENTITY = {"bdf": "0000:01:00.0", "die_id_sha256": "a" * 64}
WORDS = {reg: 0x2010 + reg for reg, width, _ in vrm.REGISTERS if width == 2}
WORDS[0xE1] = 0xC2EA
WORDS.update({0x13: 0x00, 0x7E: 0x08})


def read_good(reg, width):
    return WORDS[reg].to_bytes(width, "little")


class VrmBackupTests(unittest.TestCase):
    def test_double_pass_produces_card_bound_raw_profile(self):
        calls = []

        def reader(reg, width):
            calls.append((reg, width))
            return read_good(reg, width)

        result = vrm.capture_vrm_profile(reader, identity=IDENTITY)
        image = b"".join(read_good(reg, 2) for reg in vrm.PROFILE_REGS)
        self.assertEqual(result["status"], "complete-observed-gpu-control")
        self.assertEqual(result["minimum_read_level"], "semantic-read")
        self.assertEqual(result["profile_u16le_hex"], image.hex())
        self.assertEqual(result["profile_sha256"], hashlib.sha256(image).hexdigest())
        self.assertEqual(result["coverage"]["controller_nvm"], "not-captured")
        self.assertEqual(calls, [(reg, width) for reg, width, _ in vrm.REGISTERS] * 2)

    def test_changed_critical_register_and_partial_read_do_not_pass(self):
        count = 0

        def reader(reg, width):
            nonlocal count
            count += 1
            if count > len(vrm.REGISTERS) and reg == 0x13:
                return b"\x01"
            if reg == 0x8D:
                raise OSError("read timeout")
            return read_good(reg, width)

        result = vrm.capture_vrm_profile(reader, identity=IDENTITY)
        self.assertEqual(result["status"], "partial")
        self.assertIn("0x13", result["stable_mismatches"])
        self.assertTrue(result["errors"]["first"])
        self.assertEqual(count, len(vrm.REGISTERS) * 2)

    def test_vout_min_change_is_flagged_even_if_output_voltage_is_dynamic(self):
        count = 0

        def reader(reg, width):
            nonlocal count
            count += 1
            if count > len(vrm.REGISTERS) and reg == 0x1F:
                return (WORDS[reg] + 1).to_bytes(width, "little")
            return read_good(reg, width)

        result = vrm.capture_vrm_profile(reader, identity=IDENTITY)
        self.assertEqual(result["status"], "partial")
        self.assertIn("0x1f", result["stable_mismatches"])

    def test_single_fast_value_is_a_warning_not_proof_of_profile(self):
        def reader(reg, width):
            if reg == 0xE1:
                return (0xC2FA).to_bytes(2, "little")
            if reg == 0xBA:
                return vrm.FAST_VALUES[reg].to_bytes(2, "little")
            return read_good(reg, width)

        result = vrm.capture_vrm_profile(reader, identity=IDENTITY)
        self.assertEqual(result["rail_control"], "pmbus-held")
        self.assertEqual(result["status"], "complete-observed-pmbus-control")
        self.assertIn("0xba", result["fast_profile_matches"])
        self.assertFalse(result["full_known_fast_profile_match"])

    def test_full_fast_set_is_observed_not_inferred_stock(self):
        def reader(reg, width):
            if reg in vrm.FAST_VALUES:
                return vrm.FAST_VALUES[reg].to_bytes(2, "little")
            return read_good(reg, width)

        result = vrm.capture_vrm_profile(reader, identity=IDENTITY)
        self.assertEqual(result["status"], "matches-known-fast-profile")
        self.assertTrue(result["full_known_fast_profile_match"])

    def test_identity_is_required_for_separate_per_card_backup(self):
        with self.assertRaisesRegex(vrm.VrmBackupError, "serial or die ID"):
            vrm.capture_vrm_profile(read_good, identity={"bdf": "0000:01:00.0"})


class FakeSerial:
    instances: ClassVar[list] = []
    fail_release = False
    fail_status = False
    fail_reg: ClassVar[Optional[int]] = None

    def __init__(self, _port, **_kwargs):
        self.commands = []
        self.next_reply = b""
        self.closed = False
        self.__class__.instances.append(self)

    def reset_input_buffer(self):
        pass

    def write(self, command):
        self.commands.append(command)
        if command == b"v":
            self.next_reply = (
                b""
                if self.fail_status
                else b"clk=150 MHz last reset: none fw=lab-psr1\n"
            )
        elif command.startswith(b"@r "):
            _, addr, reg_hex, count_hex = command.strip().split()
            assert addr == b"25"
            width = int(count_hex, 16)
            reg = int(reg_hex, 16)
            if reg == self.fail_reg:
                self.next_reply = b"I2C ERR -1\n"
            else:
                raw = read_good(reg, width)
                self.next_reply = (
                    b"I2C OK "
                    + b" ".join(f"{byte:02x}".encode() for byte in raw)
                    + b"\n"
                )
        elif command == b"@q\n":
            self.next_reply = b"" if self.fail_release else b"I2C released\n"
        else:
            raise AssertionError(f"unsafe command: {command!r}")
        return len(command)

    def flush(self):
        pass

    def readline(self):
        reply, self.next_reply = self.next_reply, b""
        return reply

    def close(self):
        self.closed = True


class PicoTransportTests(unittest.TestCase):
    def test_bridge_never_sends_unlock_or_value_write(self):
        FakeSerial.instances.clear()
        with mock.patch.dict(
            sys.modules, {"serial": types.SimpleNamespace(Serial=FakeSerial)}
        ):
            result = vrm.capture_pico_vrm_profile("/dev/ttyACM0", identity=IDENTITY)
        bridge = FakeSerial.instances[-1]
        self.assertTrue(bridge.closed)
        self.assertEqual(result["status"], "complete-observed-gpu-control")
        self.assertEqual(bridge.commands[0], b"v")
        self.assertEqual(bridge.commands[-1], b"@q\n")
        self.assertEqual(
            len([c for c in bridge.commands if c.startswith(b"@r ")]),
            2 * len(vrm.REGISTERS),
        )
        self.assertTrue(
            all(c in (b"v", b"@q\n") or c.startswith(b"@r ") for c in bridge.commands)
        )
        self.assertTrue(result["bridge_release_confirmed"])
        self.assertEqual(result["pico_usb_inventory"]["port_path"], "/dev/ttyACM0")

    def test_release_failure_keeps_complete_reads_but_marks_capture_partial(self):
        FakeSerial.instances.clear()
        FakeSerial.fail_release = True
        try:
            with mock.patch.dict(
                sys.modules, {"serial": types.SimpleNamespace(Serial=FakeSerial)}
            ):
                result = vrm.capture_pico_vrm_profile("/dev/ttyACM0", identity=IDENTITY)
        finally:
            FakeSerial.fail_release = False
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(result["passes"]), 2)
        self.assertFalse(result["bridge_release_confirmed"])
        self.assertTrue(result["transport_errors"])
        self.assertEqual(
            bytes.fromhex(result["transcript"][-1]["command_hex"]), b"@q\n"
        )

    def test_status_timeout_keeps_raw_command_evidence(self):
        FakeSerial.instances.clear()
        FakeSerial.fail_status = True
        try:
            with mock.patch.dict(
                sys.modules, {"serial": types.SimpleNamespace(Serial=FakeSerial)}
            ):
                result = vrm.capture_pico_vrm_profile("/dev/ttyACM0", identity=IDENTITY)
        finally:
            FakeSerial.fail_status = False
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["passes"], [])
        self.assertEqual(bytes.fromhex(result["transcript"][0]["command_hex"]), b"v")
        self.assertFalse(result["bridge_release_confirmed"])

    def test_pmbus_nack_retains_raw_reply_and_other_registers(self):
        FakeSerial.instances.clear()
        FakeSerial.fail_reg = 0x46
        try:
            with mock.patch.dict(
                sys.modules, {"serial": types.SimpleNamespace(Serial=FakeSerial)}
            ):
                result = vrm.capture_pico_vrm_profile("/dev/ttyACM0", identity=IDENTITY)
        finally:
            FakeSerial.fail_reg = None
        self.assertEqual(result["status"], "partial")
        self.assertTrue(result["bridge_release_confirmed"])
        self.assertEqual(len(result["passes"]), 2)
        self.assertTrue(any("0x46" in error for error in result["errors"]["first"]))
        self.assertTrue(
            any(
                b"I2C ERR -1" in bytes.fromhex(entry["reply_hex"])
                for entry in result["transcript"]
            )
        )

    def test_out_of_allowlist_read_is_rejected_before_io(self):
        FakeSerial.instances.clear()
        patcher = mock.patch.dict(
            sys.modules, {"serial": types.SimpleNamespace(Serial=FakeSerial)}
        )
        checker = self.assertRaisesRegex(vrm.VrmBackupError, "allowlist")
        with patcher, vrm.PicoPmbusReader("/dev/ttyACM0") as bridge, checker:
            bridge(0x03, 1)
        self.assertEqual(FakeSerial.instances[-1].commands, [b"v", b"@q\n"])


if __name__ == "__main__":
    unittest.main()
