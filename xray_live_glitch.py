#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Opt-in, journaled RP2350 glitch transport with XRAY zero-write classification.

This is an independently written adapter for the published Pico line protocol.
It accepts three pinned source dialects, but never treats a controller ACK as
physical proof or a transient DSOV observation as burn eligibility. No direct
userspace GPU MMIO writes, OTP commands, or driver changes occur in the shot
path. A separate guarded command can flash a pinned CiMP Pico UF2 image.
The exact-die preflight uses XRAY helper controller reads operationally.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import io
import json
import os
import re
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from collections.abc import Callable, Mapping
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

import xray_glitch_adapters as adapters
import xray_glitch_bench as bench
from xray_inforom_apply import LIVE_HOST_LOCK, InfoRomApplyError, _host_lock

SCHEMA = "170hx-xray-live-pico-v1"
SOURCE_COMMITS = {
    "console-v2": "160ae9a518e1b96299ed14c429a21f5ecf0de369",
    "dalzyu": "f342d996c02b63a09430febb7a725c271ef13591",
    "cimp-push3": "00ae163296bfd2f23e58e493fc73ee523fb99a0b",
}
FIRMWARE_MARKERS = {
    "console-v2": "lab-psr1-timing1-debug",
    # f342 prints no fw= marker in its status line. Keep its dialect
    # representable for offline review, never claim live identity attestation.
    "dalzyu": None,
    "cimp-push3": "lab-psr1-push3-debug",
}
VRM_REGS = (0xBA, 0xB9, 0x30, 0x31, 0x32, 0x45)
FIELDS = ("vd", "td", "vr", "tr", "tv", "fast", "hold", "pulses",
          "pw", "gap", "delay", "revert")
BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
HEX16_RE = re.compile(r"^0x[0-9a-f]{4}$")
FW_RE = re.compile(r"\bfw=([A-Za-z0-9._-]+)\b")
BOARD_RE = re.compile(r"\bboard=([A-Za-z0-9._-]+)\b")
BUILD_RE = re.compile(r"\bbuild=([A-Za-z0-9._-]+)\b")
ADC_RE = re.compile(r"\bnvvdd=([0-9]+(?:\.[0-9]+)?) V\b")
UNLOCK_RE = re.compile(r"^unlock MATCH wp=00 cfg=1229$", re.MULTILINE)
Z_RE = re.compile(r"\bpwd=([01]) e1=0x([0-9a-fA-F]{4})\b")
REL_RE = re.compile(r"^release_at=(-?\d+) scheduled=0 via=(alarm|fallback)$", re.MULTILINE)
PMBUS_WORD_RE = re.compile(r"^I2C OK ([0-9a-fA-F]{2}) ([0-9a-fA-F]{2})$")
MAX_REPLY = 32768
MAX_SHOTS = 200
CANONICAL_LEDGER_DIR = Path("/var/lib/170hx-xray")


class LiveGlitchError(ValueError):
    """An exact binding, transport, rail, receipt, or probe gate failed."""


def _integer(value: Any, label: str, lower: int, upper: int) -> int:
    if type(value) is not int or not lower <= value <= upper:
        raise LiveGlitchError(f"{label} must be an integer in {lower}..{upper}")
    return value


def _exact(value: Mapping[str, Any], keys: set[str], label: str) -> None:
    if set(value) != keys:
        raise LiveGlitchError(f"{label} keys differ: expected {sorted(keys)}")


def parse_manifest(raw: bytes | str | Mapping[str, Any]) -> dict[str, Any]:
    """Parse native microsecond shots; advanced CiMP fields stay representable."""
    if isinstance(raw, (bytes, str)):
        try:
            value = bench.strict_json_loads(raw)
        except bench.GlitchBenchError as exc:
            raise LiveGlitchError(str(exc)) from exc
    else:
        value = raw
    if not isinstance(value, Mapping):
        raise LiveGlitchError("manifest must be a JSON object")
    required = {"schema", "source", "source_commit", "bdf", "pci_identity",
                "die_id_rows_sha256", "port", "usb_serial",
                "firmware_marker", "pico_board_id", "pico_build_id",
                "uf2_path", "uf2_sha256", "vrm_profile",
                "shots", "cooldown_ms", "xray_helper"}
    _exact(value, required, "manifest")
    source = value["source"]
    if source not in SOURCE_COMMITS or value["source_commit"] != SOURCE_COMMITS[source]:
        raise LiveGlitchError("source name or reviewed commit differs")
    if value["schema"] != SCHEMA:
        raise LiveGlitchError("manifest schema differs")
    if not isinstance(value["bdf"], str) or not BDF_RE.fullmatch(value["bdf"]):
        raise LiveGlitchError("canonical PCI BDF is required")
    identity = value["pci_identity"]
    if not isinstance(identity, Mapping):
        raise LiveGlitchError("exact PCI identity is required")
    _exact(identity, {"vendor", "device", "subsystem_vendor", "subsystem_device",
                      "revision"}, "PCI identity")
    for key, word in identity.items():
        width = 2 if key == "revision" else 4
        if not isinstance(word, str) or re.fullmatch(r"0x[0-9a-f]{" + str(width) + r"}", word) is None:
            raise LiveGlitchError(f"PCI {key} needs exact lowercase hex value")
    if identity["vendor"] != "0x10de" or identity["device"] not in ("0x20c2", "0x2080"):
        raise LiveGlitchError("live target must be an exact GA100 CMP/glitch identity")
    if (not isinstance(value["die_id_rows_sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", value["die_id_rows_sha256"]) is None):
        raise LiveGlitchError("exact MAIN rows 8..15 die-ID digest is required")
    if (not isinstance(value["port"], str)
            or not value["port"].startswith("/dev/serial/by-id/")
            or not Path(value["port"]).name):
        raise LiveGlitchError("port must be a stable /dev/serial/by-id path")
    if not isinstance(value["usb_serial"], str) or not 1 <= len(value["usb_serial"]) <= 128:
        raise LiveGlitchError("exact USB serial is required")
    if value["firmware_marker"] != FIRMWARE_MARKERS[source]:
        raise LiveGlitchError("source-specific debug firmware marker differs")
    if source == "cimp-push3":
        if value["pico_board_id"] not in ("pico2_w-rp2350a", "pico2-rp2350a", "rp2350b"):
            raise LiveGlitchError("CiMP Pico board ID differs from reviewed pinouts")
        if (not isinstance(value["pico_build_id"], str)
                or re.fullmatch(r"[A-Za-z0-9._-]{1,64}", value["pico_build_id"]) is None):
            raise LiveGlitchError("CiMP Pico build ID is required")
    elif value["pico_board_id"] is not None or value["pico_build_id"] is not None:
        raise LiveGlitchError("source firmware has no board/build status attestation")
    if (not isinstance(value["uf2_path"], str)
            or not Path(value["uf2_path"]).is_absolute()):
        raise LiveGlitchError("absolute UF2 file path is required")
    if (not isinstance(value["uf2_sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", value["uf2_sha256"]) is None):
        raise LiveGlitchError("UF2 SHA-256 must be lowercase hex")
    if not isinstance(value["xray_helper"], str) or not value["xray_helper"].startswith("/dev/"):
        raise LiveGlitchError("absolute /dev XRAY helper is required")
    profile = value["vrm_profile"]
    if not isinstance(profile, Mapping):
        raise LiveGlitchError("six-register VRM profile is required")
    _exact(profile, {f"0x{reg:02x}" for reg in VRM_REGS}, "VRM profile")
    for key, word in profile.items():
        if not isinstance(word, str) or not HEX16_RE.fullmatch(word):
            raise LiveGlitchError(f"{key} needs exact 16-bit hex value")
    shots = value["shots"]
    if not isinstance(shots, list) or not 1 <= len(shots) <= MAX_SHOTS:
        raise LiveGlitchError("shots must contain 1..200 entries per boot")
    for i, shot in enumerate(shots):
        if not isinstance(shot, Mapping):
            raise LiveGlitchError(f"shot {i} must be an object")
        _exact(shot, set(FIELDS) | {"reset_at_us", "dither", "hold_at"}, f"shot {i}")
        bounds = {
            "vd": (200, 500), "td": (-500, 500), "vr": (500, 787),
            "tr": (-20000, 500), "tv": (0, 1000), "fast": (0, 7),
            "hold": (0, 2000), "pulses": (1, 3), "pw": (36, 2000),
            "gap": (36, 2000), "delay": (0, 1000), "revert": (0, 2),
            "reset_at_us": (-20000, -1000), "dither": (0, 1),
        }
        for key, (low, high) in bounds.items():
            _integer(shot[key], f"shot {i}.{key}", low, high)
        if shot["hold_at"] not in ("none", "release", "post"):
            raise LiveGlitchError(f"shot {i}.hold_at differs")
        if source != "cimp-push3" and (
            shot["reset_at_us"] != -1000 or shot["dither"] != 0
            or shot["fast"] > 1 or shot["revert"] == 2
        ):
            raise LiveGlitchError("extended waveform requires CiMP push3 firmware")
        if shot["dither"] != (shot["revert"] == 2):
            raise LiveGlitchError("CiMP dither and revert=2 must agree")
        if shot["reset_at_us"] != min(shot["tr"], -1000):
            raise LiveGlitchError("reset_at_us disagrees with source tr encoding")
        # The release/post choice depends on the resolved train end and is
        # an observation, not an operator-controlled wire argument.
        if (shot["hold_at"] != ("none" if shot["hold"] == 0 else "post")
                and (shot["hold_at"] != "release" or shot["hold"] == 0)):
            raise LiveGlitchError("hold_at is not a possible source outcome")
    _integer(value["cooldown_ms"], "cooldown_ms", 1000, 60000)
    return dict(value)


def runnable_refusals(manifest: Mapping[str, Any]) -> list[str]:
    """Keep source-specific extensions visible without issuing guessed shots."""
    refusals = []
    if manifest["source"] == "dalzyu":
        refusals.append(
            "dalzyu f342 has no fw= identity marker or timing receipt, "
            "does not read back unlock wp/cfg, and restores a fixed VRM profile"
        )
    for index, shot in enumerate(manifest["shots"], 1):
        if shot["revert"] != 1:
            refusals.append(f"shot {index}: retained PMBus/dither requires separate park qualification")
        if shot["reset_at_us"] != -1000 or shot["fast"] > 1:
            refusals.append(f"shot {index}: CiMP reset-lead/fast-subset needs its own trace-bound executor")
        if shot["hold_at"] == "release":
            refusals.append(f"shot {index}: hold-at-release is firmware-derived and not yet trace-bound")
    return refusals


class PicoChannel:
    """Bounded line transport; injected serial object allows hardware-free tests."""

    def __init__(self, serial_port: Any, journal: Callable[[dict[str, Any]], None]):
        self.serial_port = serial_port
        self.journal = journal

    def command(self, command: str, terminal: str, timeout: float = 20.0) -> str:
        if not (command in ("v", "z", "u", "w") or
                command == "r" or
                re.fullmatch(r"@r 25 [0-9a-f]{2} 02", command) or
                command in ("@w 25 21 7e 00", "@w 25 e1 fa c2") or
                command.startswith("g ")):
            raise LiveGlitchError("command is outside the Pico transport allowlist")
        data = (command + "\n").encode("ascii")
        if len(data) >= 96:
            raise LiveGlitchError("command exceeds the firmware's 96-byte line buffer")
        if getattr(self.serial_port, "in_waiting", 0):
            raise LiveGlitchError("unconsumed Pico reply bytes remain; no new command")
        self.journal({"phase": "before-wire-command", "command": command})
        if self.serial_port.write(data) != len(data):
            raise LiveGlitchError("short Pico serial write; controller state uncertain")
        self.serial_port.flush()
        deadline = time.monotonic() + timeout
        lines: list[bytes] = []
        total = 0
        while time.monotonic() < deadline:
            line = self.serial_port.readline()
            if not line:
                continue
            total += len(line)
            if total > MAX_REPLY or not line.endswith(b"\n"):
                raise LiveGlitchError("Pico reply is oversized or incomplete")
            lines.append(line)
            if line.startswith(terminal.encode("ascii")):
                raw = b"".join(lines)
                try:
                    result = raw.decode("ascii", errors="strict")
                except UnicodeError as exc:
                    raise LiveGlitchError("Pico reply is not ASCII") from exc
                self.journal({"phase": "wire-reply", "command": command,
                              "reply_sha256": hashlib.sha256(raw).hexdigest(),
                              "reply": result})
                return result
            if line.startswith((b"glitch ABORT", b"I2C ERR")):
                raise LiveGlitchError(line.decode("ascii", errors="replace").strip())
        raise LiveGlitchError("Pico reply timed out; controller state uncertain")


def _rail_status(channel: PicoChannel, manifest: Mapping[str, Any]) -> dict[str, Any]:
    raw = channel.command("v", "clk=", timeout=3.0)
    marker = FW_RE.search(raw)
    adc = ADC_RE.search(raw)
    if marker is None or marker.group(1) != manifest["firmware_marker"]:
        raise LiveGlitchError("Pico firmware marker differs")
    if manifest["source"] == "cimp-push3":
        board = BOARD_RE.search(raw)
        build = BUILD_RE.search(raw)
        if (board is None or board.group(1) != manifest["pico_board_id"]
                or build is None or build.group(1) != manifest["pico_build_id"]):
            raise LiveGlitchError("CiMP Pico board/build identity differs")
    if adc is None:
        raise LiveGlitchError("debug ADC rail reading is required before PCI access")
    try:
        voltage = Decimal(adc.group(1)) * 1000
    except InvalidOperation as exc:
        raise LiveGlitchError("Pico ADC rail reading is invalid") from exc
    if voltage < 500 or voltage > 1200:
        raise LiveGlitchError("Pico reports NVVDD outside 500..1200 mV; no PCI access")
    return {"firmware": marker.group(1), "nvvdd_mv": str(voltage)}


def _park_firmware_identity(channel: PicoChannel, manifest: Mapping[str, Any]) -> None:
    """Check push3 identity without demanding a healthy rail on a crashed die."""
    raw = channel.command("v", "clk=", timeout=3.0)
    marker = FW_RE.search(raw)
    board = BOARD_RE.search(raw)
    build = BUILD_RE.search(raw)
    if (marker is None or marker.group(1) != manifest["firmware_marker"]
            or board is None or board.group(1) != manifest["pico_board_id"]
            or build is None or build.group(1) != manifest["pico_build_id"]):
        raise LiveGlitchError("CiMP Pico firmware/board/build identity differs")


def _pmbus_word(channel: PicoChannel, register: int) -> int:
    raw = channel.command(f"@r 25 {register:02x} 02", "I2C OK", timeout=3.0)
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if len(lines) != 1:
        raise LiveGlitchError(f"MP2888B {register:#x} response shape differs")
    match = PMBUS_WORD_RE.fullmatch(lines[0])
    if match is None:
        raise LiveGlitchError(f"MP2888B {register:#x} word response differs")
    return int.from_bytes(bytes.fromhex(match.group(1) + match.group(2)), "little")


def park_cimp(manifest: Mapping[str, Any], channel: PicoChannel,
              config_read: Callable[[str], int],
              journal: Callable[[dict[str, Any]], None],
              sleeper: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Explicit CiMP stock-held park. Never read PCI before a verified hold."""
    if manifest["source"] != "cimp-push3":
        raise LiveGlitchError("stock-held park is qualified only for CiMP push3")
    _park_firmware_identity(channel, manifest)
    # A latched-off controller needs a power cycle, not more bus commands.
    status = _pmbus_word(channel, 0x79)
    if status & 0x0040:
        raise LiveGlitchError("MP2888B STATUS_WORD reports output OFF; power cycle required")
    lock_raw = channel.command("z", "cml=", timeout=3.0)
    lock = Z_RE.search(lock_raw)
    if lock is None:
        raise LiveGlitchError("MP2888B lock/mode readback differs")
    if int(lock.group(2), 16) not in (0xC2EA, 0xC2FA):
        raise LiveGlitchError("MP2888B pre-park rail ownership is unknown")
    if lock.group(1) == "0":
        unlocked = channel.command("u", "unlock MATCH wp=00 cfg=1229", timeout=5.0)
        if UNLOCK_RE.search(unlocked) is None:
            raise LiveGlitchError("MP2888B unlock/write-protect/config-ID readback differs")
    journal({"phase": "park-stock-hold-intent", "stock_vout_code": "0x007e",
             "pmbus_control_word": "0xc2fa", "pci_reads_before_hold": 0})
    for command in ("@w 25 21 7e 00", "@w 25 e1 fa c2"):
        if channel.command(command, "I2C OK", timeout=3.0).strip() != "I2C OK":
            raise LiveGlitchError("stock-held PMBus write receipt differs")
    sleeper(0.3)
    held_mv = _pmbus_word(channel, 0x8B)
    held_status = channel.command("z", "cml=", timeout=3.0)
    held_lock = Z_RE.search(held_status)
    if (not 700 <= held_mv <= 830 or held_lock is None
            or held_lock.group(1) != "1" or int(held_lock.group(2), 16) != 0xC2FA):
        journal({"phase": "park-hold-unproven", "held_mv": held_mv,
                 "pci_reads_after_failure": 0, "rail_state_uncertain": True})
        raise LiveGlitchError("stock-held voltage/mode is unproven; no PCI access")
    journal({"phase": "park-stock-hold-proven", "held_mv": held_mv})
    # A profile mismatch is not repaired by writing CiMP's default register table.
    _vrm_profile(channel, manifest)
    reset_reply = channel.command("r", "released", timeout=3.0)
    if reset_reply.splitlines() != ["PEX_RST_BUF* low 100 ms (PCIe reset)", "released"]:
        raise LiveGlitchError("CiMP PEX_RST pulse receipt differs; rail remains held")
    sleeper(1.5)
    expected = 0x20B510DE if manifest["pci_identity"]["device"] == "0x20b5" else 0x20C210DE
    # One delayed retry is source-qualified; repeated reads of a half-booted
    # endpoint are deliberately omitted in this conservative adapter.
    try:
        cfg_held = config_read(manifest["bdf"])
    except OSError as exc:
        raise LiveGlitchError("PCI config read failed while stock-held; rail remains held") from exc
    journal({"phase": "park-config-while-held", "cfg_dword0": f"0x{cfg_held:08x}"})
    if cfg_held != expected:
        return {"parked": False, "rail_held": True, "held_mv": held_mv,
                "cfg_held": f"0x{cfg_held:08x}", "handback_sent": False}
    # Only an exact link while stock-held permits handing control to GPU PWM-VID.
    handback = channel.command("w", "revert", timeout=5.0)
    if handback.strip() != "revert vout=1 mode=1 (PWM-VID restored)":
        raise LiveGlitchError("qualified hand-back receipt differs; rail state uncertain")
    sleeper(1.0)
    gpu_mv = _pmbus_word(channel, 0x8B)
    if gpu_mv < 500:
        # Source behavior re-holds before another config read; leave the rail
        # stable and require an operator to diagnose the failed hand-back.
        for command in ("@w 25 21 7e 00", "@w 25 e1 fa c2"):
            if channel.command(command, "I2C OK", timeout=3.0).strip() != "I2C OK":
                raise LiveGlitchError("re-hold receipt differs; rail state uncertain")
        sleeper(0.3)
        if not 700 <= _pmbus_word(channel, 0x8B) <= 830:
            raise LiveGlitchError("re-hold voltage is unproven; no PCI access")
        return {"parked": False, "rail_held": True, "held_mv": held_mv,
                "gpu_mv_after_handback": gpu_mv, "handback_sent": True}
    final_mode = channel.command("z", "cml=", timeout=3.0)
    mode = Z_RE.search(final_mode)
    if mode is None or int(mode.group(2), 16) != 0xC2EA:
        raise LiveGlitchError("post-handback PWM-VID mode differs; no PCI access")
    try:
        cfg_after = config_read(manifest["bdf"])
    except OSError as exc:
        raise LiveGlitchError("post-handback PCI config read failed") from exc
    parked = cfg_after == expected
    journal({"phase": "park-final", "cfg_dword0": f"0x{cfg_after:08x}",
             "gpu_mv": gpu_mv, "parked": parked})
    return {"parked": parked, "rail_held": False, "held_mv": held_mv,
            "cfg_held": f"0x{cfg_held:08x}", "cfg_after": f"0x{cfg_after:08x}",
            "gpu_mv_after_handback": gpu_mv, "handback_sent": True}


def _vrm_profile(channel: PicoChannel, manifest: Mapping[str, Any]) -> None:
    for reg in VRM_REGS:
        raw = channel.command(f"@r 25 {reg:02x} 02", "I2C OK", timeout=3.0)
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        if len(lines) != 1 or not re.fullmatch(r"I2C OK [0-9a-fA-F]{2} [0-9a-fA-F]{2}", lines[0]):
            raise LiveGlitchError(f"MP2888B register {reg:#x} reply differs")
        parts = lines[0].split()
        actual = int.from_bytes(bytes.fromhex(parts[2] + parts[3]), "little")
        if actual != int(manifest["vrm_profile"][f"0x{reg:02x}"], 16):
            raise LiveGlitchError(f"MP2888B register {reg:#x} differs from card baseline")


def _waveform_command(shot: Mapping[str, Any]) -> str:
    return "g " + " ".join(str(shot[field]) for field in FIELDS)


def _review_cimp_timing(echo_line: str, timing: list[str], done_line: str
                        ) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
    """Push3 uses an alarm release line and has no timing act=4 step."""
    if not 8 <= len(timing) <= 41:
        raise LiveGlitchError("CiMP push3 requires 8..41 complete timing steps")
    previous_scheduled = -(1 << 31)
    previous_end = -(1 << 63)
    reset_assertions = 0
    for index, line in enumerate(timing):
        match = adapters.PORTZ_TIMING_RE.fullmatch(line)
        if match is None:
            raise LiveGlitchError("CiMP push3 timing step is malformed")
        actual_index, scheduled, action, _argument, start, end, ok = map(int, match.groups())
        if (actual_index != index or action not in range(1, 9) or action == 4
                or scheduled < previous_scheduled or start < scheduled
                or start < previous_end or end < start or ok != 1):
            raise LiveGlitchError("CiMP push3 timing order, action or result differs")
        if action == 3:
            if scheduled != -1000:
                raise LiveGlitchError("CiMP push3 reset assertion schedule differs")
            reset_assertions += 1
        previous_scheduled = scheduled
        previous_end = end
    if reset_assertions != 1:
        raise LiveGlitchError("CiMP push3 needs exactly one reset assertion")
    try:
        native = adapters.parse_portz3r0_observation(
            (echo_line + "\n" + done_line + "\n").encode("ascii")
        )
        review = adapters.review_portz3r0_shot(native)
    except (UnicodeError, adapters.GlitchAdapterError) as exc:
        raise LiveGlitchError("CiMP push3 echo or completion differs") from exc
    return native, review


def _review_reply(raw: str, shot: Mapping[str, Any], source: str) -> dict[str, Any]:
    if "glitch ABORT" in raw or "glitch WARN" in raw or "rail_code=ERR" in raw:
        raise LiveGlitchError("firmware reported ABORT/WARN/rail uncertainty")
    lines = raw.splitlines()
    echo = [line for line in lines if line.startswith("glitch vd=")]
    done = [line for line in lines if line.startswith("glitch done")]
    if len(echo) != 1 or len(done) != 1:
        raise LiveGlitchError("shot needs exactly one echo and completion")
    echo_line = echo[0]
    if source == "cimp-push3":
        split = echo_line.rsplit(" reset_at=", 1)
        if len(split) != 2:
            raise LiveGlitchError("CiMP extended echo is missing")
        extra = re.fullmatch(r"(-?\d+) dither=([01]) hold_at=(none|release|post)", split[1])
        if (extra is None or int(extra.group(1)) != shot["reset_at_us"]
                or int(extra.group(2)) != shot["dither"]
                or extra.group(3) != shot["hold_at"]):
            raise LiveGlitchError("CiMP extended echo differs from requested profile")
        echo_line = split[0]
    timing = [line for line in lines if line.startswith("timing ")]
    if source == "cimp-push3":
        native, review = _review_cimp_timing(echo_line, timing, done[0])
    else:
        if not 9 <= len(timing) <= 42:
            raise LiveGlitchError("timing1 requires 9..42 complete steps")
        try:
            native = adapters.parse_portz3r0_timing_observation(
                (echo_line + "\n" + "\n".join(timing) + "\n" + done[0] + "\n").encode()
            )
        except adapters.GlitchAdapterError as exc:
            raise LiveGlitchError("timing1 reply failed XRAY's strict parser") from exc
        review = adapters.review_portz3r0_shot(native)
    observed = native["parsed"]["echo"]
    for name in observed:
        if observed[name] != shot[name]:
            raise LiveGlitchError(f"firmware echo changed requested {name}")
    if review["stop_reason"] is not None:
        raise LiveGlitchError("shot controller receipt is uncertain")
    if source == "cimp-push3":
        releases = [REL_RE.fullmatch(line) for line in lines if line.startswith("release_at=")]
        if len(releases) != 1 or releases[0] is None or releases[0].group(2) != "alarm":
            raise LiveGlitchError("CiMP release alarm evidence is missing")
        if not 0 <= int(releases[0].group(1)) <= 4:
            raise LiveGlitchError("CiMP reset release is outside 0..4 us")
    return {"raw_sha256": hashlib.sha256(raw.encode()).hexdigest(), "review": review,
            "native": native, "timing_line_count": len(timing)}


def _stable_hex(registers: Any, name: str) -> int | None:
    field = registers.get(name) if isinstance(registers, Mapping) else None
    if not isinstance(field, Mapping) or field.get("status") != "ok":
        return None
    try:
        return int(field["raw"], 0)
    except (KeyError, TypeError, ValueError):
        return None


def classify_xray_capture(capture: Mapping[str, Any], bdf: str) -> str:
    """Classify only the exact card and a zero-device-write XRAY observation."""
    cards = capture.get("cards")
    access = capture.get("access")
    contract = capture.get("glitch_read_contract")
    if not isinstance(cards, list) or len(cards) != 1:
        return "link-loss"
    if (not isinstance(access, Mapping) or access.get("effective_access") != "glitch-read"
            or access.get("direct_user_mmio_writes") != 0
            or access.get("controller_read_commands_issued") != 0
            or not isinstance(contract, Mapping)
            or contract.get("zero_operational_device_mmio_writes_required") is not True):
        return "controller-uncertain"
    card = cards[0]
    if not isinstance(card, Mapping) or card.get("card", {}).get("domain_bdf") != bdf:
        return "controller-uncertain"
    if card.get("capture", {}).get("backend") != "170hx-xray-helper-allowlisted-read32":
        return "controller-uncertain"
    if card.get("state_qualification", {}).get("qualified") is True:
        return "goldilocks" if contract.get("all_cards_qualified") is True else "controller-uncertain"
    identity = str(card.get("card", {}).get("device", "")).lower()
    registers = card.get("registers", {})
    dsov = _stable_hex(registers, "DISABLE_SW_OVERRIDE_STATUS")
    crc = _stable_hex(registers, "CRC_STATUS")
    ctrl = _stable_hex(registers, "FUSECTRL")
    if ctrl is None or (ctrl & 0xFFFF0000) in (0xBADF0000, 0xBAD00000):
        return "controller-uncertain"
    if (identity == "0x20c2" and dsov is not None and dsov & 1
            and crc == 0x55 and card.get("capture", {}).get("coherence", {}).get("coherent") is True):
        return "ordinary"
    return "partial"


def run_campaign(manifest: Mapping[str, Any], channel: PicoChannel,
                 probe: Callable[[str], Mapping[str, Any]],
                 journal: Callable[[dict[str, Any]], None],
                 identity_check: Callable[[], None],
                 sleeper: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Issue bounded shots; stop on any state other than a clean ordinary one."""
    refusals = runnable_refusals(manifest)
    if refusals:
        raise LiveGlitchError("execution refused: " + "; ".join(refusals))
    _rail_status(channel, manifest)
    _vrm_profile(channel, manifest)
    identity_check()
    results = []
    for number, shot in enumerate(manifest["shots"], 1):
        if number > 1:
            sleeper(manifest["cooldown_ms"] / 1000.0)
            _rail_status(channel, manifest)
            _vrm_profile(channel, manifest)
            identity_check()
        journal({"phase": "shot-intent", "shot": number, "waveform": dict(shot)})
        # The firmware emits an initial CML line, then a distinct wp/cfg
        # readback. The first line is not the command's completion receipt.
        unlock = channel.command("u", "unlock MATCH wp=00 cfg=1229", timeout=5.0)
        if UNLOCK_RE.search(unlock) is None:
            raise LiveGlitchError("MP2888B unlock/write-protect/config-ID readback differs")
        raw = channel.command(_waveform_command(shot), "glitch done", timeout=25.0)
        receipt = _review_reply(raw, shot, manifest["source"])
        rail = _rail_status(channel, manifest)
        lock_status = channel.command("z", "cml=", timeout=3.0)
        match = Z_RE.search(lock_status)
        if match is None or match.group(1) != "1" or int(match.group(2), 16) != 0xC2EA:
            raise LiveGlitchError("post-shot MP2888B PWM-VID readback differs")
        _vrm_profile(channel, manifest)
        observation = probe(manifest["bdf"])
        outcome = classify_xray_capture(observation, manifest["bdf"])
        event = {"shot": number, "waveform": dict(shot), "receipt": receipt,
                 "rail": rail, "observation_sha256": hashlib.sha256(
                     json.dumps(observation, sort_keys=True).encode()).hexdigest(),
                 "outcome": outcome, "eligible_to_burn": False}
        journal({"phase": "classified", **event})
        results.append(event)
        if outcome != "ordinary":
            break
    return {"schema": "170hx-xray-live-pico-result-v1", "source": manifest["source"],
            "bdf": manifest["bdf"], "results": results,
            "outcome": results[-1]["outcome"] if results else "not-run",
            "eligible_to_burn": False, "execution_authorized_for_otp": False}


def finish_campaign(result: Mapping[str, Any], channel: PicoChannel,
                    manifest: Mapping[str, Any],
                    journal: Callable[[dict[str, Any]], None]) -> None:
    """Only a completely ordinary result may use the simple hand-back path."""
    if result["outcome"] != "ordinary":
        journal({"phase": "manual-stock-held-park-required",
                 "outcome": result["outcome"], "no_further_pci_or_bar_reads": True})
        return
    handback = channel.command("w", "revert", timeout=5.0)
    if handback.strip() != "revert vout=1 mode=1 (PWM-VID restored)":
        raise LiveGlitchError("ordinary-exit hand-back write receipt differs")
    _rail_status(channel, manifest)
    lock_status = channel.command("z", "cml=", timeout=3.0)
    mode = Z_RE.search(lock_status)
    if mode is None or mode.group(1) != "1" or int(mode.group(2), 16) != 0xC2EA:
        raise LiveGlitchError("ordinary-exit PWM-VID readback differs")
    journal({"phase": "ordinary-exit-rail-handback-confirmed"})


def _probe_xray(bdf: str, helper: str) -> Mapping[str, Any]:
    script = Path(__file__).with_name("170HX-XRAY.py")
    command = [sys.executable, "-B", str(script), "capture", "--access", "glitch-read",
               "--bdf", bdf, "--device", "0x20c2", "--device", "0x2080",
               "--backend", "xray-helper", "--controller-helper", helper,
               "--no-driver-queries", "--passes", "3", "--output", "-"]
    completed = subprocess.run(command, capture_output=True, timeout=30, check=False)
    if completed.returncode not in (0, 2):
        raise LiveGlitchError("XRAY zero-write probe failed")
    try:
        value = bench.strict_json_loads(completed.stdout)
    except bench.GlitchBenchError as exc:
        raise LiveGlitchError("XRAY zero-write probe returned invalid JSON") from exc
    if not isinstance(value, Mapping):
        raise LiveGlitchError("XRAY zero-write probe returned no capture")
    return value


def _pci_preflight(manifest: Mapping[str, Any]) -> None:
    """Check exact endpoint and D0 with the driver unbound, after rail proof."""
    device = Path("/sys/bus/pci/devices") / manifest["bdf"]
    if not device.is_dir() or (device / "driver").is_symlink():
        raise LiveGlitchError("exact PCI endpoint is absent or driver-owned")
    for key, expected in manifest["pci_identity"].items():
        try:
            observed = (device / key).read_text(encoding="ascii").strip().lower()
        except OSError as exc:
            raise LiveGlitchError(f"PCI {key} read failed") from exc
        if observed != expected:
            raise LiveGlitchError(f"PCI {key} differs from bound identity")
    power = device / "power_state"
    if not power.is_file() or power.read_text(encoding="ascii").strip() != "D0":
        raise LiveGlitchError("PCI endpoint D0 state is not proven")
    if (device / "enable").read_text(encoding="ascii").strip() != "1":
        raise LiveGlitchError("PCI endpoint decode is not enabled")


def _preflight_die_id(manifest: Mapping[str, Any]) -> None:
    """Bind physical MAIN rows 8..15 before the first shot and every repeat."""
    script = Path(__file__).with_name("170HX-XRAY.py")
    command = [sys.executable, "-B", str(script), "capture", "--access", "semantic-read",
               "--bdf", manifest["bdf"], "--device", "0x20c2", "--device", "0x2080",
               "--backend", "xray-helper",
               "--controller-helper", manifest["xray_helper"],
               "--no-driver-queries", "--passes", "2", "--output", "-"]
    completed = subprocess.run(command, capture_output=True, timeout=60, check=False)
    if completed.returncode != 0:
        raise LiveGlitchError("pre-shot exact-die physical MAIN capture failed")
    try:
        report = bench.strict_json_loads(completed.stdout)
        cards = report["cards"]
        card = cards[0]
        physical = card["physical_rows"]
        rows = physical["rows"]
        if (len(cards) != 1 or card["card"]["domain_bdf"] != manifest["bdf"]
                or physical["available"] is not True
                or physical["coherent"] is not True
                or physical["certification"]["driver_unbound"] is not True
                or len(rows) != 512):
            raise LiveGlitchError("pre-shot physical MAIN or card identity is uncertified")
        raw = struct.pack("<8I", *(int(rows[index], 0) for index in range(8, 16)))
    except (KeyError, IndexError, TypeError, ValueError, struct.error,
            bench.GlitchBenchError) as exc:
        raise LiveGlitchError("pre-shot physical MAIN shape is invalid") from exc
    if hashlib.sha256(raw).hexdigest() != manifest["die_id_rows_sha256"]:
        raise LiveGlitchError("physical MAIN rows 8..15 disagree with exact-die binding")


def _write_all(descriptor: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(descriptor, view)
        if written <= 0:
            raise LiveGlitchError("durable journal write made no progress")
        view = view[written:]
    os.fsync(descriptor)


def review_boot_budget(events: list[Mapping[str, Any]], boot_id: str,
                       bdf: str, planned_shots: int) -> dict[str, Any]:
    """Reject another campaign after an uncertain or held same-boot outcome."""
    prior = 0
    terminal = False
    open_run = False
    pending_shots = 0
    for event in events:
        if event.get("boot_id") != boot_id or event.get("bdf") != bdf:
            continue
        phase = event.get("phase")
        if phase == "run-start":
            if open_run or pending_shots:
                terminal = True
            open_run = True
        elif phase == "shot-intent":
            if not open_run:
                terminal = True
            prior += 1
            pending_shots += 1
        elif phase == "classified":
            if not open_run or pending_shots == 0:
                terminal = True
            else:
                pending_shots -= 1
        elif phase in ("run-end", "run-abort"):
            if not open_run or pending_shots:
                terminal = True
            open_run = False
        if ((phase == "run-abort"
             and event.get("controller_or_gpu_state_uncertain") is True)
                or event.get("outcome") in
                ("link-loss", "partial", "controller-uncertain", "goldilocks")):
            terminal = True
    if open_run or pending_shots:
        terminal = True
    if terminal or prior + planned_shots > MAX_SHOTS:
        raise LiveGlitchError("same-boot stop or 200-shot budget already reached")
    return {"prior_shots": prior, "remaining_after_plan": MAX_SHOTS - prior - planned_shots}


def review_park_provenance(events: list[Mapping[str, Any]], boot_id: str,
                           bdf: str, digest: str) -> None:
    """Allow recovery only after this manifest actually started a same-boot shot."""
    relevant = [event for event in events
                if event.get("boot_id") == boot_id and event.get("bdf") == bdf]
    starts = [index for index, event in enumerate(relevant)
              if event.get("phase") == "run-start"]
    if not starts:
        raise LiveGlitchError("stock-held park needs a prior same-boot XRAY run")
    index = starts[-1]
    start = relevant[index]
    if (start.get("manifest_sha256") != digest
            or start.get("source") != "cimp-push3"
            or not any(event.get("phase") == "shot-intent"
                       for event in relevant[index + 1:])):
        raise LiveGlitchError("stock-held park is not bound to a prior CiMP shot")
    if any(event.get("phase") == "park-final" and event.get("parked") is True
           for event in relevant[index + 1:]):
        raise LiveGlitchError("stock-held park already completed for this boot")
    if any(event.get("phase") == "run-end"
           and isinstance(event.get("result"), Mapping)
           and event["result"].get("outcome") == "ordinary"
           for event in relevant[index + 1:]):
        raise LiveGlitchError("ordinary XRAY run does not require stock-held park")


class DurableJournal:
    """Persistent boot budget plus per-run record, fsynced before every command."""

    def __init__(self, path: Path, ledger_path: Path, boot_id: str,
                 bdf: str, planned_shots: int,
                 recovery_digest: str | None = None):
        if recovery_digest is not None and planned_shots != 0:
            raise LiveGlitchError("recovery journal cannot allocate shots")
        if ledger_path != CANONICAL_LEDGER_DIR / "live-pico.jsonl":
            raise LiveGlitchError("persistent ledger path differs from canonical state")
        parent = CANONICAL_LEDGER_DIR.parent
        try:
            parent_stat = parent.lstat()
        except OSError as exc:
            raise LiveGlitchError("persistent ledger parent is unavailable") from exc
        if (not stat.S_ISDIR(parent_stat.st_mode)
                or parent_stat.st_uid not in (0, os.geteuid())
                or parent_stat.st_mode & 0o022):
            raise LiveGlitchError("persistent ledger parent is not protected")
        try:
            CANONICAL_LEDGER_DIR.mkdir(mode=0o700)
        except FileExistsError:
            pass
        parent_fd = os.open(
            parent, os.O_RDONLY | os.O_CLOEXEC |
            getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
        root_stat = CANONICAL_LEDGER_DIR.lstat()
        if (not stat.S_ISDIR(root_stat.st_mode)
                or root_stat.st_uid != os.geteuid()
                or stat.S_IMODE(root_stat.st_mode) != 0o700):
            raise LiveGlitchError("persistent ledger directory is not owner-private")
        self.ledger_fd = os.open(ledger_path, os.O_CREAT | os.O_RDWR | os.O_APPEND
                                 | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0), 0o600)
        self.run_fd = -1
        try:
            ledger_stat = os.fstat(self.ledger_fd)
            leaf_stat = ledger_path.lstat()
            if (not stat.S_ISREG(ledger_stat.st_mode)
                    or ledger_stat.st_uid != os.geteuid()
                    or stat.S_IMODE(ledger_stat.st_mode) != 0o600
                    or ledger_stat.st_nlink != 1
                    or (leaf_stat.st_dev, leaf_stat.st_ino)
                    != (ledger_stat.st_dev, ledger_stat.st_ino)):
                raise LiveGlitchError("persistent ledger file is not owner-private")
            fcntl.flock(self.ledger_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            size = os.fstat(self.ledger_fd).st_size
            if size > 64 * 1024 * 1024:
                raise LiveGlitchError("persistent ledger requires archival review")
            os.lseek(self.ledger_fd, 0, os.SEEK_SET)
            retained = bytearray()
            while len(retained) < size:
                chunk = os.read(self.ledger_fd, min(65536, size - len(retained)))
                if not chunk:
                    raise LiveGlitchError("persistent ledger became truncated")
                retained.extend(chunk)
            events = []
            for line in retained.splitlines():
                try:
                    event = bench.strict_json_loads(line)
                except bench.GlitchBenchError as exc:
                    raise LiveGlitchError("persistent ledger has invalid JSON") from exc
                if not isinstance(event, Mapping):
                    raise LiveGlitchError("persistent ledger event is invalid")
                events.append(event)
            if recovery_digest is None:
                review_boot_budget(events, boot_id, bdf, planned_shots)
            else:
                review_park_provenance(events, boot_id, bdf, recovery_digest)
            self.run_fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY
                                  | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0), 0o600)
            directory_fd = os.open(
                CANONICAL_LEDGER_DIR, os.O_RDONLY | os.O_CLOEXEC |
                getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            # The separate run log must also survive a crash after a shot
            # intent, including its newly created output directory entry.
            for directory in (path.parent, path.parent.parent):
                run_directory_fd = os.open(
                    directory, os.O_RDONLY | os.O_CLOEXEC |
                    getattr(os, "O_DIRECTORY", 0) |
                    getattr(os, "O_NOFOLLOW", 0))
                try:
                    os.fsync(run_directory_fd)
                finally:
                    os.close(run_directory_fd)
        except BaseException:
            if self.run_fd >= 0:
                os.close(self.run_fd)
            os.close(self.ledger_fd)
            raise
        self.boot_id = boot_id
        self.bdf = bdf
        self.shot_intents = 0

    def __call__(self, event: dict[str, Any]) -> None:
        if event.get("phase") == "shot-intent":
            self.shot_intents += 1
        full = {"boot_id": self.boot_id, "bdf": self.bdf,
                "observed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                **event}
        payload = json.dumps(full, sort_keys=True, allow_nan=False).encode() + b"\n"
        _write_all(self.ledger_fd, payload)
        # A shot/PMBus intent must survive a host crash before hardware I/O.
        os.fsync(self.ledger_fd)
        _write_all(self.run_fd, payload)
        os.fsync(self.run_fd)

    def close(self) -> None:
        os.close(self.run_fd)
        os.close(self.ledger_fd)


def _serial_open(manifest: Mapping[str, Any]) -> Any:
    try:
        import serial  # type: ignore[import-not-found,import-untyped]
        from serial.tools import list_ports  # type: ignore[import-not-found,import-untyped]
    except ImportError as exc:
        raise LiveGlitchError("live Pico transport requires pyserial>=3.5") from exc
    target = os.path.realpath(manifest["port"])
    matched = [port for port in list_ports.comports()
               if os.path.realpath(port.device) == target]
    if len(matched) != 1 or matched[0].serial_number != manifest["usb_serial"]:
        raise LiveGlitchError("Pico USB serial/path identity differs or is ambiguous")
    return serial.Serial(manifest["port"], 115200, timeout=0.1, write_timeout=1)


def _park_config_dword0(bdf: str) -> int:
    """Called exclusively after stock voltage and PMBus ownership are proven."""
    config = Path("/sys/bus/pci/devices") / bdf / "config"
    with config.open("rb", buffering=0) as stream:
        raw = stream.read(4)
    if len(raw) != 4:
        raise LiveGlitchError("short PCI config read while stock-held")
    return int.from_bytes(raw, "little")


def build_cimp_flash_command(repo: Path, board: str, uf2: Path, port: str,
                             debug: bool = False) -> list[str]:
    """Use CiMP's own guarded BOOTSEL writer without copying its code."""
    if board not in ("pico2", "pico2_w", "rp2350b"):
        raise LiveGlitchError("CiMP Pico board must be an allowlisted RP2350 variant")
    if not port.startswith("/dev/serial/by-id/"):
        raise LiveGlitchError("post-flash Pico port must be stable by-id path")
    if not repo.is_absolute() or not (repo / "tools/cimp/cimp_pico.py").is_file():
        raise LiveGlitchError("exact CiMP checkout is required")
    result = [sys.executable, "-I", "-B", str(repo / "tools/cimp/cimp_pico.py"),
              "flash", "--local", "--board", board, "--uf2", str(uf2),
              "--card-parked", "--port", port, "--method", "picotool",
              "--wait-bootsel", "60", "--json"]
    if debug:
        result.extend(("--debug", "--allow-debug"))
    return result


def _approved_uf2_fd(path: Path, digest: str) -> int:
    """Copy approved bytes into a sealed Linux memfd for the flash subprocess."""
    memfd_create = getattr(os, "memfd_create", None)
    memfd_cloexec = getattr(os, "MFD_CLOEXEC", None)
    memfd_sealing = getattr(os, "MFD_ALLOW_SEALING", None)
    seal_command = getattr(fcntl, "F_ADD_SEALS", None)
    seal_flags = [getattr(fcntl, name, None) for name in
                  ("F_SEAL_SEAL", "F_SEAL_SHRINK", "F_SEAL_GROW", "F_SEAL_WRITE")]
    if (not callable(memfd_create) or memfd_cloexec is None or memfd_sealing is None
            or seal_command is None or any(flag is None for flag in seal_flags)
            or not Path("/proc/self/fd").is_dir()):
        raise LiveGlitchError("CiMP flash requires Linux sealed memfd support")
    source = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        info = os.fstat(source)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 16 * 1024 * 1024:
            raise LiveGlitchError("UF2 must be a nonempty regular file of at most 16 MiB")
        chunks = bytearray()
        while len(chunks) <= 16 * 1024 * 1024:
            part = os.read(source, min(65536, 16 * 1024 * 1024 + 1 - len(chunks)))
            if not part:
                break
            chunks.extend(part)
        if len(chunks) > 16 * 1024 * 1024 or hashlib.sha256(chunks).hexdigest() != digest:
            raise LiveGlitchError("UF2 file differs from its approval hash")
    finally:
        os.close(source)
    create_memfd = cast("Callable[[str, int], int]", memfd_create)
    descriptor = create_memfd(  # pylint: disable=not-callable -- guarded optional Linux syscall
        "170hx-xray-approved-uf2", memfd_cloexec | memfd_sealing)
    try:
        _write_all(descriptor, bytes(chunks))
        confirmed_seals = cast("list[int]", seal_flags)
        fcntl.fcntl(descriptor, seal_command,
                    confirmed_seals[0] | confirmed_seals[1] |
                    confirmed_seals[2] | confirmed_seals[3])
        os.lseek(descriptor, 0, os.SEEK_SET)
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _extract_pinned_cimp(repo: Path, destination: Path) -> None:
    """Execute tracked commit bytes, never ignored files from the worktree."""
    archived = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=tar",
         SOURCE_COMMITS["cimp-push3"], "tools/cimp"],
        capture_output=True, timeout=30, check=False,
    )
    if archived.returncode != 0:
        raise LiveGlitchError("pinned CiMP source archive failed")
    try:
        with tarfile.open(fileobj=io.BytesIO(archived.stdout), mode="r:") as tar:
            members = tar.getmembers()
            if not members:
                raise LiveGlitchError("pinned CiMP source archive is empty")
            total_bytes = 0
            for member in members:
                parts = Path(member.name).parts
                if (parts[:2] != ("tools", "cimp") and parts != ("tools",)
                        or ".." in parts or not (member.isfile() or member.isdir())):
                    raise LiveGlitchError("pinned CiMP archive contains an unsafe path or link")
                target = destination.joinpath(*parts)
                if member.isdir():
                    target.mkdir(mode=0o700, parents=True, exist_ok=True)
                    continue
                total_bytes += member.size
                if member.size < 0 or total_bytes > 64 * 1024 * 1024:
                    raise LiveGlitchError("pinned CiMP archive exceeds the source size limit")
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                source = tar.extractfile(member)
                if source is None:
                    raise LiveGlitchError("pinned CiMP archive file cannot be read")
                descriptor = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY |
                                     getattr(os, "O_NOFOLLOW", 0), 0o600)
                with source, os.fdopen(descriptor, "wb") as output:
                    remaining = member.size
                    while remaining:
                        block = source.read(min(65536, remaining))
                        if not block:
                            raise LiveGlitchError("pinned CiMP archive file is truncated")
                        output.write(block)
                        remaining -= len(block)
    except tarfile.TarError as exc:
        raise LiveGlitchError("pinned CiMP source archive is invalid") from exc
    if not (destination / "tools/cimp/cimp_pico.py").is_file():
        raise LiveGlitchError("pinned CiMP flash entry point is absent")


def _flash_cimp(args: Any) -> int:
    repo = Path(args.repo).resolve()
    supplied_uf2 = Path(args.uf2)
    if not supplied_uf2.is_absolute() or supplied_uf2.is_symlink():
        raise LiveGlitchError("UF2 must be an absolute regular path, not a symlink")
    uf2 = supplied_uf2.resolve()
    if args.confirm_sha256 != args.sha256 or not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        raise LiveGlitchError("UF2 hash confirmation differs")
    approved_fd = _approved_uf2_fd(uf2, args.sha256)
    try:
        return _flash_cimp_approved(args, repo, approved_fd)
    finally:
        os.close(approved_fd)


def _flash_cimp_approved(args: Any, repo: Path, approved_fd: int) -> int:
    """Run only archived CiMP source against the sealed approved UF2 image."""
    revision = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10, check=False)
    status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain=v1",
                             "--untracked-files=all"], capture_output=True, text=True,
                            timeout=10, check=False)
    if (revision.returncode != 0 or revision.stdout.strip() != SOURCE_COMMITS["cimp-push3"]
            or status.returncode != 0 or status.stdout.strip()):
        raise LiveGlitchError("CiMP source checkout differs from reviewed clean commit")
    output = Path(args.output_dir)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="170hx-xray-pinned-cimp-") as temporary:
        pinned = Path(temporary)
        _extract_pinned_cimp(repo, pinned)
        command = build_cimp_flash_command(
            pinned, args.board, Path(f"/proc/self/fd/{approved_fd}"), args.port, args.debug
        )
        intent = {"schema": "170hx-xray-cimp-pico-flash-v1", "source_commit": revision.stdout.strip(),
                  "uf2_sha256": args.sha256, "board": args.board, "port": args.port,
                  "card_parked_caller_asserted": True, "debug_1_50v_caller_requested": args.debug,
                  "source_extracted_from_pinned_commit": True, "uf2_memfd_sealed": True,
                  "command": command}
        intent_path = output / "flash-intent.json"
        intent_path.write_text(json.dumps(intent, sort_keys=True, indent=2) + "\n")
        with intent_path.open("rb") as stream:
            os.fsync(stream.fileno())
        environment = dict(os.environ)
        environment.pop("PYTHONPATH", None)
        environment["PYTHONNOUSERSITE"] = "1"
        completed = subprocess.run(command, cwd=pinned, capture_output=True,
                                   text=True, timeout=180, check=False,
                                   pass_fds=(approved_fd,), env=environment)
    (output / "source-stdout.txt").write_text(completed.stdout)
    (output / "source-stderr.txt").write_text(completed.stderr)
    result = {"schema": "170hx-xray-cimp-pico-flash-result-v1",
              "source_commit": revision.stdout.strip(), "uf2_sha256": args.sha256,
              "source_exit_code": completed.returncode,
              "flashed_firmware_bytes_attested_by_xray": False,
              "source_flash_and_post_banner_reported_success": completed.returncode == 0}
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if completed.returncode == 0 else 2


def _park_cimp_cli(args: Any, manifest: Mapping[str, Any], digest: str) -> int:
    """Opt-in stock-held recovery, never a campaign epilogue."""
    if manifest["source"] != "cimp-push3":
        raise LiveGlitchError("park-cimp requires the reviewed CiMP push3 source")
    if args.confirm_bdf != manifest["bdf"] or args.confirm_sha256 != digest:
        raise LiveGlitchError("manual park BDF or manifest hash confirmation differs")
    uf2 = Path(manifest["uf2_path"])
    if (not uf2.is_file() or uf2.is_symlink() or uf2.stat().st_size > 16 * 1024 * 1024
            or hashlib.sha256(uf2.read_bytes()).hexdigest() != manifest["uf2_sha256"]):
        raise LiveGlitchError("local CiMP UF2 image hash differs")
    endpoint = Path("/sys/bus/pci/devices") / manifest["bdf"]
    if not endpoint.is_dir() or (endpoint / "driver").is_symlink():
        raise LiveGlitchError("stock-held park needs the exact unbound sysfs endpoint")
    output = Path(args.output_dir)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    if re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", boot_id) is None:
        raise LiveGlitchError("Linux boot ID is unavailable")
    journal = DurableJournal(output / "park-cimp.jsonl",
                             CANONICAL_LEDGER_DIR / "live-pico.jsonl",
                             boot_id, manifest["bdf"], 0, recovery_digest=digest)
    try:
        journal({"phase": "park-start", "manifest_sha256": digest,
                 "source": "cimp-push3", "no_automatic_shot_retry": True})
        lock_fd = os.open("/run/lock/vfi-pico.lock", os.O_CREAT | os.O_RDWR | os.O_CLOEXEC, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            serial_port = _serial_open(manifest)
            try:
                result = park_cimp(manifest, PicoChannel(serial_port, journal),
                                   _park_config_dword0, journal)
            finally:
                serial_port.close()
        finally:
            os.close(lock_fd)
        journal({"phase": "park-end", "result": result})
        (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))
        return 0 if result["parked"] is True else 1
    except BaseException as exc:
        journal({"phase": "park-abort", "reason": str(exc),
                 "no_automatic_handback_or_retry": True})
        raise
    finally:
        journal.close()


def _main_unlocked(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Source-pinned live Pico voltage-glitch transport")
    sub = parser.add_subparsers(dest="command", required=True)
    inspect = sub.add_parser("inspect", help="validate manifest without hardware access")
    inspect.add_argument("manifest")
    run = sub.add_parser("run", help="explicit voltage/reset actuation with durable journal")
    run.add_argument("manifest")
    run.add_argument("--output-dir", required=True)
    run.add_argument("--execute", action="store_true", required=True)
    run.add_argument("--confirm-bdf", required=True)
    run.add_argument("--confirm-sha256", required=True,
                     help="repeat the exact SHA-256 printed by inspect")
    park = sub.add_parser("park-cimp", help="explicit CiMP stock-held recovery after an XRAY shot")
    park.add_argument("manifest")
    park.add_argument("--output-dir", required=True)
    park.add_argument("--execute", action="store_true", required=True)
    park.add_argument("--confirm-bdf", required=True)
    park.add_argument("--confirm-sha256", required=True)
    flash = sub.add_parser("flash-cimp", help="delegate a hash-bound UF2 flash to pinned CiMP")
    flash.add_argument("--repo", required=True, help="clean checkout at reviewed CiMP commit")
    flash.add_argument("--board", required=True, choices=("pico2", "pico2_w", "rp2350b"))
    flash.add_argument("--uf2", required=True)
    flash.add_argument("--sha256", required=True)
    flash.add_argument("--port", required=True)
    flash.add_argument("--debug", action="store_true",
                       help="explicitly request CiMP's 1.50 V debug UF2 and ADC build")
    flash.add_argument("--output-dir", required=True)
    flash.add_argument("--execute", action="store_true", required=True)
    flash.add_argument("--confirm-card-parked", action="store_true", required=True)
    flash.add_argument("--confirm-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "flash-cimp":
            return _flash_cimp(args)
        raw = Path(args.manifest).read_bytes()
        manifest = parse_manifest(raw)
        digest = hashlib.sha256(raw).hexdigest()
        if args.command == "park-cimp":
            return _park_cimp_cli(args, manifest, digest)
        refusals = runnable_refusals(manifest)
        if args.command == "inspect":
            print(json.dumps({"schema": SCHEMA, "manifest_sha256": digest,
                              "source": manifest["source"], "bdf": manifest["bdf"],
                              "shots": len(manifest["shots"]), "execution_refusals": refusals,
                              "hardware_access": False, "eligible_to_burn": False}, indent=2))
            return 0
        if args.confirm_bdf != manifest["bdf"]:
            raise LiveGlitchError("manual BDF confirmation differs")
        if args.confirm_sha256 != digest:
            raise LiveGlitchError("manual manifest digest confirmation differs")
        if refusals:
            raise LiveGlitchError("execution refused: " + "; ".join(refusals))
        uf2 = Path(manifest["uf2_path"])
        if (not uf2.is_file() or uf2.is_symlink() or uf2.stat().st_size > 16 * 1024 * 1024
                or hashlib.sha256(uf2.read_bytes()).hexdigest() != manifest["uf2_sha256"]):
            raise LiveGlitchError("local UF2 image hash differs; flashed code is still unproven")
        output = Path(args.output_dir)
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
        boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
        if re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", boot_id) is None:
            raise LiveGlitchError("Linux boot ID is unavailable")
        journal = DurableJournal(output / "live-pico.jsonl",
                                 Path("/var/lib/170hx-xray/live-pico.jsonl"),
                                 boot_id, manifest["bdf"], len(manifest["shots"]))
        try:
            journal({"phase": "run-start", "manifest_sha256": digest,
                     "bdf": manifest["bdf"], "source": manifest["source"]})
            lock_fd = os.open("/run/lock/vfi-pico.lock", os.O_CREAT | os.O_RDWR | os.O_CLOEXEC, 0o600)
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                serial_port = _serial_open(manifest)
                try:
                    channel = PicoChannel(serial_port, journal)
                    def check_identity() -> None:
                        _pci_preflight(manifest)
                        _preflight_die_id(manifest)

                    try:
                        result = run_campaign(
                            manifest, channel,
                            lambda bdf: _probe_xray(bdf, manifest["xray_helper"]),
                            journal, check_identity,
                        )
                        finish_campaign(result, channel, manifest, journal)
                    except BaseException:
                        journal({"phase": "manual-stock-held-park-required",
                                 "outcome": "abort-or-uncertain",
                                 "no_further_pci_or_bar_reads": True})
                        raise
                finally:
                    serial_port.close()
            finally:
                os.close(lock_fd)
            journal({"phase": "run-end", "result": result})
            (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
            print(json.dumps(result, indent=2))
            return 0 if result["outcome"] == "goldilocks" else 1
        except BaseException as exc:
            journal({"phase": "run-abort", "reason": str(exc),
                     "controller_or_gpu_state_uncertain": journal.shot_intents > 0})
            raise
        finally:
            journal.close()  # type: ignore[attr-defined]
    except (LiveGlitchError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


def main(argv: list[str] | None = None) -> int:
    """Exclude other XRAY live routes for the whole actuation transaction."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0] not in ("run", "park-cimp", "flash-cimp"):
        return _main_unlocked(arguments)
    try:
        with _host_lock(LIVE_HOST_LOCK):
            return _main_unlocked(arguments)
    except InfoRomApplyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
