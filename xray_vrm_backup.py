# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read and retain the documented CMP 170HX MP2888B VRM profile.

This is a snapshot of named PMBus registers, not an EEPROM/NVM image. The Pico
bridge's ``@r`` transaction sends a command-pointer byte before each read, so
the operation belongs to XRAY's semantic-read level, never passive Level 1.
Only ``v``, ``@r`` and ``@q`` are sent; no unlock, profile, reset or voltage
command is available from this module.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

SCHEMA = "170hx-xray-mp2888b-register-backup-v1"
VRM_ADDRESS = 0x25
SOURCE = "portz3r0-pico-ga100vfi-console PMBus bridge @r"
SOURCE_REVISION = (
    "https://github.com/portz3r0/pico-ga100vfi-console/commit/"
    "2a07acca721723a2a29f0f014e54d250db41a9ee"
)

# The six card-specific transient-response words are the only profile bytes
# the current Pico glitch firmware saves and restores. Other names below are
# documented status/configuration reads, not a claim of full NVM coverage.
PROFILE_REGS = (0xBA, 0xB9, 0x30, 0x31, 0x32, 0x45)
FAST_VALUES = {
    0xBA: 0x0001,
    0xB9: 0x0001,
    0x30: 0xCE04,
    0x31: 0x0002,
    0x32: 0x0F81,
    0x45: 0x7218,
}
REGISTERS = (
    (0xBA, 2, "transient_profile_ba"),
    (0xB9, 2, "transient_profile_b9"),
    (0x30, 2, "transient_profile_30"),
    (0x31, 2, "transient_profile_31"),
    (0x32, 2, "transient_profile_32"),
    (0x45, 2, "transient_profile_45"),
    (0x13, 1, "write_protect"),
    (0x46, 2, "configuration_id"),
    (0x7E, 1, "cml_password_status"),
    (0xE1, 2, "rail_control_mode"),
    (0x1F, 2, "vout_min"),
    (0x21, 2, "vout_command"),
    (0x79, 2, "status_word"),
    (0x8B, 2, "read_vout"),
    (0x8D, 2, "read_temp1"),
)
_PROFILE_SET = frozenset(PROFILE_REGS)
_STABLE = _PROFILE_SET | {0x13, 0x46, 0x1F, 0xE1}
_GPU_CONTROL = 0xC2EA
_PMBUS_CONTROL = 0xC2FA
_BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\Z")
_REPLY = re.compile(rb"I2C OK(?: [0-9a-fA-F]{2})+\r?\n?\Z")


class VrmBackupError(RuntimeError):
    """The VRM snapshot could not be made or its retained bytes are invalid."""


def _identity(value: Mapping[str, Any]) -> dict[str, str]:
    if not isinstance(value, Mapping):
        raise VrmBackupError("card identity must be a mapping")
    bdf = value.get("bdf")
    if not isinstance(bdf, str) or _BDF.fullmatch(bdf.lower()) is None:
        raise VrmBackupError("card identity needs a full PCI BDF")
    result = {"bdf": bdf.lower()}
    for key in ("serial", "die_id_sha256", "board_id"):
        item = value.get(key)
        if item is not None:
            if not isinstance(item, str) or not item or len(item) > 256:
                raise VrmBackupError(f"card identity {key} is invalid")
            result[key] = item
    if "serial" not in result and "die_id_sha256" not in result:
        raise VrmBackupError("card identity needs a serial or die ID digest")
    return result


def _pico_usb_inventory(port: str) -> dict[str, Any]:
    """Inventory the *USB adapter*, never claim it authenticates a GPU die."""
    resolved_port = Path(port).resolve(strict=False)
    result: dict[str, Any] = {
        "port_path": port,
        "resolved_port_path": str(resolved_port),
        "source": "linux-sysfs-tty",
        "status": "unavailable",
    }
    if re.fullmatch(r"tty(?:ACM|USB)[0-9]+", resolved_port.name) is None:
        return result
    device = Path("/sys/class/tty") / resolved_port.name / "device"
    try:
        physical = device.resolve(strict=True)
    except (OSError, RuntimeError):
        return result
    result["physical_sysfs_path"] = str(physical)
    for ancestor in (physical, *physical.parents):
        vendor, product = ancestor / "idVendor", ancestor / "idProduct"
        if not (vendor.is_file() and product.is_file()):
            continue
        try:
            for key, path in (
                ("usb_vendor_id", vendor),
                ("usb_product_id", product),
                ("usb_serial", ancestor / "serial"),
                ("usb_manufacturer", ancestor / "manufacturer"),
                ("usb_product", ancestor / "product"),
            ):
                if path.is_file():
                    result[key] = path.read_text(
                        encoding="utf-8", errors="replace"
                    ).strip()[:256]
        except OSError:
            return result
        result["status"] = "observed-usb-identity"
        break
    return result


def _pass(
    reader: Callable[[int, int], bytes],
) -> tuple[list[dict[str, Any]], list[str]]:
    entries: list[dict[str, Any]] = []
    errors: list[str] = []
    for reg, width, name in REGISTERS:
        try:
            raw = reader(reg, width)
            if type(raw) is not bytes or len(raw) != width:
                raise VrmBackupError("unexpected byte count")
            entries.append(
                {
                    "register": f"0x{reg:02x}",
                    "name": name,
                    "width": width,
                    "raw_hex": raw.hex(),
                    "value_le": int.from_bytes(raw, "little"),
                }
            )
        except Exception as exc:  # noqa: BLE001 - retain every bridge read failure
            entries.append(
                {
                    "register": f"0x{reg:02x}",
                    "name": name,
                    "width": width,
                    "raw_hex": None,
                    "value_le": None,
                }
            )
            errors.append(f"0x{reg:02x}: {type(exc).__name__}: {exc}")
    return entries, errors


def _values(entries: list[dict[str, Any]]) -> dict[int, int | None]:
    return {int(entry["register"], 16): entry["value_le"] for entry in entries}


def _base_document(card: dict[str, str], transport: str) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "identity": card,
        "controller": "MP2888B",
        "address_7bit": f"0x{VRM_ADDRESS:02x}",
        "transport": transport,
        "protocol_source_revision": SOURCE_REVISION,
        "minimum_read_level": "semantic-read",
        "operational_write": "i2c-command-pointer-only",
        "coverage": {
            "scope": "documented-transient-profile-and-selected-status",
            "profile_registers": [f"0x{reg:02x}" for reg in PROFILE_REGS],
            "other_registers": [
                f"0x{reg:02x}" for reg, _, _ in REGISTERS if reg not in _PROFILE_SET
            ],
            "controller_nvm": "not-captured",
            "unknown_registers": "not-scanned",
            "not_captured": [
                "MP2888B internal nonvolatile configuration image: no validated read-only export",
                "Undocumented PMBus commands and register widths: no blanket scan",
                "Other board VRMs and phase controllers: no identified address/map",
            ],
        },
        "identity_binding": "caller-supplied-port-to-card-association-not-hardware-attested",
        "status": "partial",
        "rail_control": "unknown",
        "errors": {"first": [], "second": []},
        "stable_mismatches": [],
        "all_pass_mismatches": [],
        "fast_profile_matches": [],
        "full_known_fast_profile_match": False,
        "passes": [],
        "profile_u16le_hex": None,
        "profile_sha256": None,
        "transcript": [],
    }


def capture_vrm_profile(
    reader: Callable[[int, int], bytes],
    *,
    identity: Mapping[str, Any],
    transport: str = "caller-provided-pmbus-reader",
    transcript: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Double-read allowlisted registers without changing a VRM value.

    The caller must bind the physical Pico connection to ``identity`` outside
    this function; the MP2888B cannot authenticate a GPU die over PMBus.
    Results remain partial if any read fails or stable configuration differs.
    """
    card = _identity(identity)
    if not callable(reader):
        raise VrmBackupError("reader must be callable")
    if not isinstance(transport, str) or not transport:
        raise VrmBackupError("transport name is invalid")
    first, first_errors = _pass(reader)
    second, second_errors = _pass(reader)
    a, b = _values(first), _values(second)
    mismatches = [
        f"0x{reg:02x}"
        for reg in sorted(_STABLE)
        if a.get(reg) is not None and b.get(reg) is not None and a[reg] != b[reg]
    ]
    all_mismatches = [
        f"0x{reg:02x}"
        for reg, _, _ in REGISTERS
        if a.get(reg) is not None and b.get(reg) is not None and a[reg] != b[reg]
    ]
    fast = [
        f"0x{reg:02x}"
        for reg in PROFILE_REGS
        if a.get(reg) == FAST_VALUES[reg] or b.get(reg) == FAST_VALUES[reg]
    ]
    full_fast = all(
        a.get(reg) == FAST_VALUES[reg] and b.get(reg) == FAST_VALUES[reg]
        for reg in PROFILE_REGS
    )
    mode = a.get(0xE1) if a.get(0xE1) == b.get(0xE1) else None
    control = (
        "gpu-pwm-vid"
        if mode == _GPU_CONTROL
        else "pmbus-held"
        if mode == _PMBUS_CONTROL
        else "unknown"
    )
    profile_words = [a.get(reg) for reg in PROFILE_REGS]
    profile_image = (
        b"".join(
            word.to_bytes(2, "little") for word in profile_words if word is not None
        )
        if all(word is not None for word in profile_words)
        else None
    )
    complete = (
        not (first_errors or second_errors or mismatches) and profile_image is not None
    )
    status = (
        "matches-known-fast-profile"
        if complete and full_fast
        else "complete-observed-gpu-control"
        if complete and control == "gpu-pwm-vid"
        else "complete-observed-pmbus-control"
        if complete and control == "pmbus-held"
        else "partial"
    )
    wire = transcript if transcript is not None else []
    if not isinstance(wire, list) or not all(isinstance(item, dict) for item in wire):
        raise VrmBackupError("transcript is invalid")
    result = _base_document(card, transport)
    result.update(
        {
            "status": status,
            "rail_control": control,
            "errors": {"first": first_errors, "second": second_errors},
            "stable_mismatches": mismatches,
            "all_pass_mismatches": all_mismatches,
            "fast_profile_matches": fast,
            "full_known_fast_profile_match": full_fast,
            "passes": [first, second],
            "profile_u16le_hex": profile_image.hex()
            if profile_image is not None
            else None,
            "profile_sha256": hashlib.sha256(profile_image).hexdigest()
            if profile_image is not None
            else None,
            "transcript": list(wire),
        }
    )
    return result


class PicoPmbusReader:
    """A bounded `@r`-only Pico bridge transport using optional pyserial."""

    def __init__(self, port: str, *, timeout: float = 2.0) -> None:
        if not isinstance(port, str) or not port.startswith("/dev/"):
            raise VrmBackupError("Pico port must be an absolute /dev path")
        if not 0.1 <= timeout <= 10.0:
            raise VrmBackupError("serial timeout is outside 0.1..10 seconds")
        self.port = port
        self.timeout = timeout
        self.serial: Any = None
        self.transcript: list[dict[str, str]] = []
        self.firmware_status: bytes = b""
        self.release_confirmed = False

    def __enter__(self) -> PicoPmbusReader:  # noqa: PYI034 - Python 3.9 support
        try:
            import serial  # type: ignore[import-not-found,import-untyped]
        except ImportError as exc:
            raise VrmBackupError("pyserial is required for Pico VRM reads") from exc
        try:
            self.serial = serial.Serial(
                self.port,
                baudrate=115200,
                timeout=self.timeout,
                write_timeout=self.timeout,
                exclusive=True,
            )
            self.serial.reset_input_buffer()
            # Debug and normal builds both expose `last reset:`; only the
            # normal build includes fw=lab-psr1 on this line. Read-only
            # capture does not require the save/restore patch used by shots.
            self.firmware_status = self._exchange(b"v", marker=b"last reset:")
        except Exception:
            if self.serial is not None:
                self.serial.close()
                self.serial = None
            raise
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if self.serial is not None:
            try:
                self._exchange(b"@q\n", marker=b"I2C released")
                self.release_confirmed = True
            finally:
                self.serial.close()
                self.serial = None

    def _exchange(self, command: bytes, *, marker: bytes) -> bytes:
        if self.serial is None:
            raise VrmBackupError("Pico port is closed")
        raw_parts: list[bytes] = []
        try:
            self.serial.write(command)
            self.serial.flush()
            for _ in range(8):
                reply = self.serial.readline()
                if len(reply) > 512:
                    raw_parts.append(reply[:512])
                    raise VrmBackupError(
                        "Pico reply is oversized; retained first 512 bytes"
                    )
                raw_parts.append(reply)
                if marker in reply:
                    return reply
                if reply.startswith(b"I2C ERR") or not reply:
                    break
        finally:
            self.transcript.append(
                {"command_hex": command.hex(), "reply_hex": b"".join(raw_parts).hex()}
            )
        raise VrmBackupError("Pico bridge did not return the expected response")

    def __call__(self, reg: int, width: int) -> bytes:
        widths = {item[0]: item[1] for item in REGISTERS}
        if reg not in widths or width != widths[reg]:
            raise VrmBackupError("register read is outside the documented allowlist")
        command = f"@r {VRM_ADDRESS:02x} {reg:02x} {width:02x}\n".encode("ascii")
        reply = self._exchange(command, marker=b"I2C OK")
        if _REPLY.fullmatch(reply) is None:
            raise VrmBackupError("malformed I2C OK response")
        fields = reply.strip().split()[2:]
        if len(fields) != width:
            raise VrmBackupError("Pico returned the wrong byte count")
        return bytes(int(field, 16) for field in fields)


def capture_pico_vrm_profile(
    port: str, *, identity: Mapping[str, Any]
) -> dict[str, Any]:
    """Capture selected MP2888B registers, retaining partial transport evidence."""
    card = _identity(identity)
    bridge = PicoPmbusReader(port)
    result: dict[str, Any] | None = None
    transport_errors: list[str] = []
    try:
        with bridge:
            result = capture_vrm_profile(
                bridge, identity=card, transport=SOURCE, transcript=bridge.transcript
            )
    except Exception as exc:  # noqa: BLE001 - return partial transport evidence
        transport_errors.append(f"{type(exc).__name__}: {exc}"[:300])
    if result is None:
        result = _base_document(card, SOURCE)
    if transport_errors:
        result["status"] = "partial"
    # `@q` is sent and acknowledged in __exit__; retain its raw reply too.
    result["transcript"] = list(bridge.transcript)
    result["pico_port"] = port
    result["pico_usb_inventory"] = _pico_usb_inventory(port)
    result["firmware_status_raw_hex"] = bridge.firmware_status.hex()
    result["firmware_profile_save_restore_marker"] = (
        b"fw=lab-psr1" in bridge.firmware_status
    )
    result["bridge_release_confirmed"] = bridge.release_confirmed
    result["transport_errors"] = transport_errors
    return result
