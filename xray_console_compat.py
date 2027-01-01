#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Strict, read-only compatibility for current pico-ga100vfi-console artifacts.

This module preserves the console's typed Snapshot/Plan, burn queue and planner
journal containers without flattening direct columns, FF appends, IFF appends
and IFF patches into one generic row writer.  It has no device or execution
surface.  B4 is reported only against a separately supplied complete post
image.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import struct
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence, Tuple


class ConsoleCompatError(ValueError):
    """Artifact is malformed, ambiguous or inconsistent with its baseline."""


MAIN_ROWS = 512
RIR_ROWS = 8
FF_START = 222
CONSOLE_REVISION = "160ae9a518e1b96299ed14c429a21f5ecf0de369"
CMP_DEVICE = 0x20C2
A100_DEVICE = 0x20B5
BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
FEATURES = frozenset(
    (
        "sms",
        "vram",
        "nvlink",
        "pcie",
        "devid",
        "sm_speed",
        "mig",
        "nvdec",
        "nvjpg",
        "ofa",
        "ecc",
        "opengl",
        "vgx",
        "p2p",
        "ss_override",
    )
)

P2P_PLM = 0x13AFFC
TRAP13_ACTION = 0x122634
P2P_HEADER = (P2P_PLM << 4) | 0x3D
TRAP13_HEADER = (TRAP13_ACTION << 4) | 0x3D
TRAP13_DATA = 8
SS0_ADDRESS, SS1_ADDRESS = 0x0082381C, 0x00823820
SS0_VALUE, SS1_VALUE = 0x88888888, 0x00000008
SS_OVERRIDE_TARGETS = ((SS0_ADDRESS, SS0_VALUE), (SS1_ADDRESS, SS1_VALUE))
SS_OVERRIDE_ROWS = {
    484: 0x082381FD,
    485: SS0_VALUE,
    486: 0x0823823D,
    487: SS1_VALUE,
}
IFF_COUNTS = {0: 1, 0x1C: 3, 0x1D: 2, 0x1E: 1, 0x1F: 1}
CONSOLE_GUARD_REVISION = "f0b199bdb0c44999f9668da016d5604b67c6fa0f"

# Categorical prohibitions from console 2.1.1. They do not make any other
# operation safe or authorized. Direct column bit 5 remains valid for typed
# option pairs; FF bit 5 would change record/replay interpretation.
NEVER_WRITE_IFF_TARGETS = {
    0x823824: "FEAT_OVR_ROW_REMAP",
    0x823808: "FEAT_OVR_QUADRO",
}


def never_write_reason(row: Optional[int], value: int, kind: str) -> Optional[str]:
    """Return a categorical physical-write refusal, if present."""
    if row in (0, 1):
        return "physical fuse rows 0 and 1 are never write targets"
    if kind in ("ff", "ff-append") and value & 0x20:
        return "FF record bit 5 is set and would change replay interpretation"
    if kind in ("iff", "iff-append", "iff-patch") and value & 0x3F == 0x3D:
        address = ((value >> 6) & 0x3FFFFF) << 2
        name = NEVER_WRITE_IFF_TARGETS.get(address)
        if name is not None:
            return f"IFF WRITE_DW to {name} (0x{address:06X}) is prohibited"
    return None


def require_not_never_write(row: Optional[int], value: int, kind: str) -> None:
    reason = never_write_reason(row, value, kind)
    if reason is not None:
        raise ConsoleCompatError(reason)

# ColumnField allowlist checked against console 2.0.0 at 160ae9a.
# The relation is typed; never replace it with a generic bit^1 rule.
COLUMN_ALLOWLIST = {
    (6, 28): ("OPT_ECC_EN", 29),
    (7, 28): ("OPT_ECC_EN", 29),
    (48, 5): ("OPT_ROW_REMAPPER_EN", None),
    (49, 5): ("OPT_ROW_REMAPPER_EN", None),
    (2, 21): ("OPT_SM_TTU_EN_CONTROL", 20),
    (3, 21): ("OPT_SM_TTU_EN_CONTROL", 20),
    (6, 27): ("OPT_SM_SPEED_SELECT_DP_CONTROL", 26),
    (7, 27): ("OPT_SM_SPEED_SELECT_DP_CONTROL", 26),
    (6, 18): ("OPT_OPENGL_EN", 19),
    (7, 18): ("OPT_OPENGL_EN", 19),
    (22, 19): ("OPT_VGX_EN", 20),
    (23, 19): ("OPT_VGX_EN", 20),
}

_column_pair_rows: dict[tuple[str, int], set[int]] = {}
for _coordinate, _relation in COLUMN_ALLOWLIST.items():
    _column_pair_rows.setdefault((_relation[0], _coordinate[1]), set()).add(
        _coordinate[0]
    )
COLUMN_PAIR_ROWS: dict[tuple[str, int], tuple[int, ...]] = {
    key: tuple(sorted(rows)) for key, rows in _column_pair_rows.items()
}


def _duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ConsoleCompatError("duplicate JSON key %r" % key)
        result[key] = value
    return result


def _reject_number(value):
    raise ConsoleCompatError(
        "floating-point/nonfinite JSON value is forbidden: %s" % value
    )


def strict_json_loads(data):
    if isinstance(data, bytes):
        try:
            data = data.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise ConsoleCompatError("artifact is not UTF-8") from exc
    if not isinstance(data, str):
        raise ConsoleCompatError("JSON input must be bytes or text")
    try:
        return json.loads(
            data,
            object_pairs_hook=_duplicates,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
    except json.JSONDecodeError as exc:
        raise ConsoleCompatError("invalid JSON: %s" % exc) from exc


def _document(value, root_type=dict):
    if isinstance(value, bytes):
        source = bytes(value)
        parsed = strict_json_loads(value)
    elif isinstance(value, str):
        source = value.encode("utf-8")
        parsed = strict_json_loads(value)
    else:
        source = None
        parsed = deepcopy(value)
    if not isinstance(parsed, root_type):
        raise ConsoleCompatError("artifact root has the wrong type")
    return parsed, source


def _canonical(value):
    return json.dumps(
        value,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("ascii")


def _u32(value, label):
    if isinstance(value, bool):
        raise ConsoleCompatError("%s is boolean, not u32" % label)
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = int(value, 0)
        except ValueError as exc:
            raise ConsoleCompatError("%s is not an integer" % label) from exc
    else:
        raise ConsoleCompatError("%s is not an integer" % label)
    if not 0 <= parsed <= 0xFFFFFFFF:
        raise ConsoleCompatError("%s is outside u32" % label)
    return parsed


def _bounded(value, maximum, label):
    parsed = _u32(value, label)
    if parsed > maximum:
        raise ConsoleCompatError("%s exceeds %d" % (label, maximum))
    return parsed


def _string(value, label, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty and not value):
        raise ConsoleCompatError(
            "%s must be %sa string"
            % (
                label,
                "" if allow_empty else "a nonempty ",
            )
        )
    return value


def _timestamp(value, label):
    _string(value, label)
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ConsoleCompatError("%s is not ISO-8601" % label) from exc
    if parsed.tzinfo is None:
        raise ConsoleCompatError("%s lacks a timezone" % label)
    return parsed.astimezone(datetime.timezone.utc)


def _digest(value, label):
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise ConsoleCompatError("%s is not lowercase SHA-256" % label)
    return value


def digest_rows(rows):
    if len(rows) != MAIN_ROWS:
        raise ConsoleCompatError("row digest requires exactly 512 words")
    return hashlib.sha256(struct.pack("<512I", *rows)).hexdigest()


def _rows(value, count, label):
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        raise ConsoleCompatError("%s must be an array" % label)
    if len(value) != count:
        raise ConsoleCompatError("%s must contain exactly %d words" % (label, count))
    return tuple(
        _u32(word, "%s[%d]" % (label, index)) for index, word in enumerate(value)
    )


def decode_rir_columns(value):
    """Return valid GA100 RIR target columns from eight packed 16-bit pairs."""
    rows = _rows(value, RIR_ROWS, "RIR rows")
    records = []
    for row, word in enumerate(rows):
        for half, shift in enumerate((0, 16)):
            entry = (word >> shift) & 0xFFFF
            records.append(
                {
                    "rir_row": row,
                    "half": half,
                    "entry": entry,
                    "valid": bool(entry & 1),
                    "target_column": entry >> 2 if entry & 1 else None,
                }
            )
    return rows, tuple(records)


def _source_bytes(original, source_bytes):
    return bytes(source_bytes) if source_bytes is not None else _canonical(original)


def iff_boundary(rows):
    return next(
        (
            index
            for index in range(FF_START, MAIN_ROWS)
            if rows[index] != 0xFFFFFFFF and rows[index] & 0x20
        ),
        MAIN_ROWS,
    )


@dataclass(frozen=True)
class ConsoleIffCommand:
    """One independently decoded physical IFF command."""

    row: int
    opcode: int
    words: Tuple[int, ...]
    address: Optional[int]


def decode_iff(rows, start):
    """Decode the complete IFF suffix, consuming operands as data words."""
    if len(rows) != MAIN_ROWS:
        raise ConsoleCompatError("IFF decoding requires exactly 512 MAIN rows")
    row = _bounded(start, MAIN_ROWS, "IFF start")
    commands = []
    while row < MAIN_ROWS:
        opcode = rows[row] & 0x1F
        if opcode not in IFF_COUNTS:
            raise ConsoleCompatError(
                "unknown IFF opcode 0x%x at row %d" % (opcode, row)
            )
        count = IFF_COUNTS[opcode]
        if row + count > MAIN_ROWS:
            raise ConsoleCompatError("truncated IFF command at row %d" % row)
        address = (
            (((rows[row] >> 6) & 0x3FFFFF) << 2) if opcode in (0x1C, 0x1D) else None
        )
        commands.append(
            ConsoleIffCommand(row, opcode, tuple(rows[row : row + count]), address)
        )
        row += count
    return tuple(commands)


def _iff_known_u32(commands, address):
    """Replay WRITE_DW/MODIFY_DW at one address without assuming an initial value."""
    known, value = 0, 0
    for command in commands:
        if command.address != address:
            continue
        if command.opcode == 0x1D:
            known, value = 0xFFFFFFFF, command.words[1]
        elif command.opcode == 0x1C:
            and_mask, or_mask = command.words[1:]
            known = ((known & and_mask) | (~and_mask & 0xFFFFFFFF) | or_mask)
            value = (value & and_mask) | or_mask
    return value if known == 0xFFFFFFFF else None


def _verify_ss_override(snapshot, iff_items, image, planned_iff):
    """Check the console 2.0 SS0/SS1 pair as a conditional, typed IFF append.

    The producer's observed recipe is a four-word macro at rows 484..487.
    Existing exact targets need no append. A partial target or mixed macro
    remains review-only because the public source has no qualified repair
    recipe for that state.
    """
    baseline = tuple(snapshot.rows[row] for row in SS_OVERRIDE_ROWS)
    expected = tuple(SS_OVERRIDE_ROWS.values())
    if any(word not in (0, want) for word, want in zip(baseline, expected)):
        raise ConsoleCompatError("SS0/SS1 macro slot holds a foreign word")
    if baseline not in ((0, 0, 0, 0), expected):
        raise ConsoleCompatError("SS0/SS1 macro tuple is partially present")

    missing = [
        address
        for address, target in SS_OVERRIDE_TARGETS
        if _iff_known_u32(snapshot.iff_commands, address) != target
    ]
    appended = [
        (_bounded(iff_items[index]["row"], MAIN_ROWS - 1, "SS0/SS1 row"),
         _u32(iff_items[index]["address"], "SS0/SS1 address"))
        for index in range(0, len(iff_items), 2)
        if iff_items[index]["address"] in (SS0_ADDRESS, SS1_ADDRESS)
    ]
    if missing:
        if (
            len(missing) != 2
            or baseline != (0, 0, 0, 0)
            or snapshot.physical_iff_start != 488
            or tuple(image[row] for row in SS_OVERRIDE_ROWS) != expected
            or appended != [(484, SS0_ADDRESS), (486, SS1_ADDRESS)]
        ):
            raise ConsoleCompatError(
                "SS0/SS1 requires the exact blank 484..487 four-word tuple"
            )
    elif appended:
        raise ConsoleCompatError("SS0/SS1 target is already recorded; duplicate append")

    if any(
        _iff_known_u32(planned_iff, address) != target
        for address, target in SS_OVERRIDE_TARGETS
    ):
        raise ConsoleCompatError("planned IFF does not leave SS0/SS1 at target")


def _snapshot_geometry(rows, registers):
    if "iff" not in registers:
        raise ConsoleCompatError("snapshot lacks the live iff register")
    live_start = registers["iff"] & 0x1FF
    live_last = (registers["iff"] >> 16) & 0x1FF
    if not FF_START < live_start <= 488 or not live_start <= live_last < MAIN_ROWS:
        raise ConsoleCompatError(
            "snapshot live IFF bounds are outside the console contract"
        )
    boundary = iff_boundary(rows)
    if not FF_START < boundary <= live_start:
        raise ConsoleCompatError(
            "physical IFF boundary disagrees with the live descriptor"
        )
    return boundary, live_start, live_last


def _replay_ff(rows, end):
    state = {}
    for row in range(FF_START, end):
        value = rows[row]
        if value in (0, 0xFFFFFFFF):
            continue
        if value & 0x20:
            raise ConsoleCompatError(
                "unexpected IFF word inside FF history at row %d" % row
            )
        chain = value & 0x1F
        if chain in (0, 31):
            continue
        state[(chain, (value >> 6) & 0x3FF)] = value >> 16
    return state


@dataclass(frozen=True)
class ConsoleSnapshotIR:
    original: Mapping[str, Any]
    rows: Tuple[int, ...]
    registers: Mapping[str, int]
    bdf: str
    boot_id: str
    pci_device: int
    source_sha256: str
    physical_iff_start: int
    live_iff_start: int
    live_iff_last: int
    ff_state: Mapping[Tuple[int, int], int]
    iff_commands: Tuple[ConsoleIffCommand, ...]
    rir_rows: Optional[Tuple[int, ...]]
    roundtrip_levels: Tuple[str, ...]
    source_bytes: Optional[bytes] = field(default=None, repr=False)

    def to_source_document(self):
        return deepcopy(dict(self.original))

    def to_source_bytes(self):
        return _source_bytes(self.original, self.source_bytes)


def parse_console_snapshot(value):
    document, source = _document(value)
    required = {
        "bdf",
        "rows",
        "registers",
        "boot_id",
        "pci_device",
        "captured_utc",
        "rir_rows",
        "card_id",
    }
    if not required <= set(document):
        raise ConsoleCompatError(
            "console Snapshot lacks %s" % sorted(required - set(document))
        )
    bdf = document["bdf"]
    if not isinstance(bdf, str) or BDF_RE.fullmatch(bdf) is None:
        raise ConsoleCompatError("snapshot bdf is not canonical")
    rows = _rows(document["rows"], MAIN_ROWS, "snapshot.rows")
    if not isinstance(document["registers"], Mapping):
        raise ConsoleCompatError("snapshot.registers must be an object")
    registers = {}
    for name, raw in document["registers"].items():
        _string(name, "register name")
        registers[name] = _u32(raw, "snapshot.registers.%s" % name)
    boot_id = _string(document["boot_id"], "snapshot.boot_id")
    device = _bounded(document["pci_device"], 0xFFFF, "snapshot.pci_device")
    if device not in (CMP_DEVICE, A100_DEVICE):
        raise ConsoleCompatError("snapshot device is not console-supported GA100")
    captured = document["captured_utc"]
    if captured:
        _timestamp(captured, "snapshot.captured_utc")
    elif not isinstance(captured, str):
        raise ConsoleCompatError("snapshot.captured_utc must be a string")
    _string(document["card_id"], "snapshot.card_id", allow_empty=True)
    rir = (
        None
        if document["rir_rows"] is None
        else _rows(document["rir_rows"], RIR_ROWS, "snapshot.rir_rows")
    )
    boundary, live_start, live_last = _snapshot_geometry(rows, registers)
    ff_state = _replay_ff(rows, boundary)
    iff_commands = decode_iff(rows, boundary)
    if not rows[boundary] & 0x20:
        raise ConsoleCompatError("physical IFF start is not an IFF command")
    if live_start not in {command.row for command in iff_commands}:
        raise ConsoleCompatError("live IFF start falls inside an IFF operand")
    return ConsoleSnapshotIR(
        original=document,
        rows=rows,
        registers=registers,
        bdf=bdf,
        boot_id=boot_id,
        pci_device=device,
        source_sha256=digest_rows(rows),
        physical_iff_start=boundary,
        live_iff_start=live_start,
        live_iff_last=live_last,
        ff_state=ff_state,
        iff_commands=iff_commands,
        rir_rows=rir,
        roundtrip_levels=(
            ("B0", "B1", "B2", "B3") if source is not None else ("B1", "B2", "B3")
        ),
        source_bytes=source,
    )


@dataclass(frozen=True)
class ConsoleOperation:
    order: int
    plane: str
    row: int
    before: int
    after: int
    delta: int
    metadata: Mapping[str, Any]


@dataclass(frozen=True)
class ConsolePlanIR:
    original: Mapping[str, Any]
    snapshot: ConsoleSnapshotIR
    operations: Tuple[ConsoleOperation, ...]
    post_rows: Tuple[int, ...]
    required_rchk_columns: Tuple[int, ...]
    roundtrip_levels: Tuple[str, ...]
    projection_losses: Tuple[str, ...]
    validation: Mapping[str, Any]
    source_bytes: Optional[bytes] = field(default=None, repr=False)

    def to_source_document(self):
        return deepcopy(dict(self.original))

    def to_source_bytes(self):
        return _source_bytes(self.original, self.source_bytes)


def _list(document, name):
    value = document.get(name)
    if not isinstance(value, list):
        raise ConsoleCompatError("console plan %s must be a list" % name)
    return value


def _record_keys(value, required, label):
    if not isinstance(value, Mapping) or not set(required) <= set(value):
        raise ConsoleCompatError("%s lacks required fields" % label)


def _operation(operations, plane, row, before, after, metadata):
    require_not_never_write(row, after, plane)
    if (
        (after & before) != before
        or after == before
        and not metadata.get("zero_operand")
    ):
        raise ConsoleCompatError(
            "%s row %d is not a strict monotonic addition" % (plane, row)
        )
    operations.append(
        ConsoleOperation(
            len(operations),
            plane,
            row,
            before,
            after,
            after & ~before,
            deepcopy(dict(metadata)),
        )
    )


def _expected_rows(value):
    if value is None:
        return None
    if isinstance(value, ConsoleSnapshotIR):
        return value.rows
    return _rows(value, MAIN_ROWS, "expected_post")


def parse_console_plan(value, snapshot, expected_post=None, rir_rows=None):
    document, source = _document(value)
    if not isinstance(snapshot, ConsoleSnapshotIR):
        snapshot = parse_console_snapshot(snapshot)
    required = {
        "bdf",
        "boot_id",
        "source_sha256",
        "features",
        "targets",
        "records",
        "free_before",
        "gen3_bit",
        "iff_records",
        "iff_start_after",
        "column_records",
        "iff_patches",
    }
    if not required <= set(document):
        raise ConsoleCompatError(
            "console Plan lacks %s" % sorted(required - set(document))
        )
    if document["bdf"] != snapshot.bdf or document["boot_id"] != snapshot.boot_id:
        raise ConsoleCompatError("console Plan target/boot differs from Snapshot")
    if (
        _digest(document["source_sha256"], "plan.source_sha256")
        != snapshot.source_sha256
    ):
        raise ConsoleCompatError("console Plan source digest differs from Snapshot")
    features = document["features"]
    if (
        not isinstance(features, list)
        or not features
        or len(features) != len(set(features))
        or any(feature not in FEATURES for feature in features)
    ):
        raise ConsoleCompatError("console Plan features are invalid")
    if not isinstance(document["targets"], Mapping):
        raise ConsoleCompatError("console Plan targets must be an object")
    for name, raw in document["targets"].items():
        _string(name, "target name")
        _u32(raw, "target %s" % name)
    free_before = _bounded(document["free_before"], MAIN_ROWS, "plan.free_before")
    gen3_bit = document["gen3_bit"]
    if gen3_bit is not None:
        _bounded(gen3_bit, 31, "plan.gen3_bit")

    image = list(snapshot.rows)
    patched_original_iff = list(snapshot.rows)
    operations: list[ConsoleOperation] = []
    used_rows: set[int] = set()
    protected: set[int] = set()
    selected_column_coordinates: set[tuple[int, int]] = set()
    selected_column_rows: dict[tuple[str, int], set[int]] = {}

    # Actual current executor order: columns, conventional FF, IFF append,
    # then typed IFF patches.  Coordinates must remain disjoint.
    for index, item in enumerate(_list(document, "column_records")):
        label = "column_records[%d]" % index
        _record_keys(item, ("row", "bit", "before", "after", "name"), label)
        row = _bounded(item["row"], MAIN_ROWS - 1, label + ".row")
        bit = _bounded(item["bit"], 31, label + ".bit")
        before = _u32(item["before"], label + ".before")
        after = _u32(item["after"], label + ".after")
        relation = COLUMN_ALLOWLIST.get((row, bit))
        if relation is None or item["name"] != relation[0]:
            raise ConsoleCompatError("%s is outside the typed column allowlist" % label)
        if image[row] != before or after != before | (1 << bit) or before & (1 << bit):
            raise ConsoleCompatError("%s baseline/delta mismatch" % label)
        coordinate = (row, bit)
        if coordinate in selected_column_coordinates:
            raise ConsoleCompatError("plan repeats column row %d bit %d" % coordinate)
        selected_column_coordinates.add(coordinate)
        selected_column_rows.setdefault((item["name"], bit), set()).add(row)
        image[row] = after
        protected.add(row * 32 + bit)
        if relation[1] is not None:
            protected.add(row * 32 + relation[1])
        _operation(
            operations,
            "direct-column",
            row,
            before,
            after,
            {
                "name": item["name"],
                "bit": bit,
                "typed_adjacent_bit": relation[1],
            },
        )

    for key, actual_rows in selected_column_rows.items():
        expected_rows = set(COLUMN_PAIR_ROWS[key])
        if actual_rows != expected_rows:
            raise ConsoleCompatError(
                "%s bit %d lacks its complete primary/redundant row pair" % key
            )
        related = COLUMN_ALLOWLIST[(next(iter(expected_rows)), key[1])][1]
        relevant = (1 << key[1]) | (0 if related is None else 1 << related)
        copy_values = {snapshot.rows[row] & relevant for row in expected_rows}
        if len(copy_values) != 1:
            raise ConsoleCompatError(
                "%s primary/redundant source copies disagree" % key[0]
            )

    effective_rir = snapshot.rir_rows
    if rir_rows is not None:
        supplied_rir = _rows(rir_rows, RIR_ROWS, "plan RIR rows")
        if effective_rir is not None and supplied_rir != effective_rir:
            raise ConsoleCompatError("explicit RIR rows differ from Snapshot RIR rows")
        effective_rir = supplied_rir
    rir_records: Tuple[Mapping[str, Any], ...] = ()
    if effective_rir is not None:
        _, rir_records = decode_rir_columns(effective_rir)
        collisions = [
            record
            for record in rir_records
            if record["valid"] and record["target_column"] in protected
        ]
        if collisions:
            raise ConsoleCompatError(
                "RIR targets selected direct-column coordinates: %s"
                % sorted({record["target_column"] for record in collisions})
            )

    ff_state = _replay_ff(snapshot.rows, snapshot.physical_iff_start)
    occupied = [
        row
        for row in range(FF_START, snapshot.physical_iff_start)
        if snapshot.rows[row]
    ]
    free = list(
        range(max(occupied, default=FF_START - 1) + 1, snapshot.physical_iff_start)
    )
    if free_before != len(free):
        raise ConsoleCompatError(
            "plan.free_before differs from dynamic Snapshot free rows"
        )
    ff_items = _list(document, "records")
    if len(ff_items) > len(free):
        raise ConsoleCompatError("console FF plan exceeds the dynamic free interval")
    seen_locations = set()
    for index, item in enumerate(ff_items):
        label = "records[%d]" % index
        _record_keys(item, ("row", "chain", "block", "before", "after"), label)
        row = _bounded(item["row"], MAIN_ROWS - 1, label + ".row")
        chain = _bounded(item["chain"], 31, label + ".chain")
        block = _bounded(item["block"], 1023, label + ".block")
        before_data = _bounded(item["before"], 0xFFFF, label + ".before")
        after_data = _bounded(item["after"], 0xFFFF, label + ".after")
        if chain not in (1, 2):
            raise ConsoleCompatError(
                "%s chain is not current executor-supported" % label
            )
        if row != free[index] or image[row] != 0:
            raise ConsoleCompatError(
                "%s is not the next dynamic blank append row" % label
            )
        location = (chain, block)
        if location in seen_locations or ff_state.get(location, 0) != before_data:
            raise ConsoleCompatError("%s logical baseline/repetition mismatch" % label)
        seen_locations.add(location)
        encoded = (after_data << 16) | (block << 6) | chain
        used_rows.add(row)
        image[row] = encoded
        ff_state[location] = after_data
        _operation(
            operations,
            "ff-append",
            row,
            0,
            encoded,
            {
                "chain": chain,
                "block": block,
                "logical_before": before_data,
                "logical_after": after_data,
                "two_step": True,
            },
        )

    iff_items = _list(document, "iff_records")
    iff_start_after = _bounded(
        document["iff_start_after"], MAIN_ROWS, "plan.iff_start_after"
    )
    if len(iff_items) % 2:
        raise ConsoleCompatError("console IFF append must contain header/data pairs")
    expected_iff_start = snapshot.physical_iff_start - len(iff_items)
    if iff_start_after != expected_iff_start:
        raise ConsoleCompatError(
            "plan.iff_start_after does not match its IFF append length"
        )
    for index, item in enumerate(iff_items):
        label = "iff_records[%d]" % index
        _record_keys(item, ("row", "word", "address", "role"), label)
        row = _bounded(item["row"], MAIN_ROWS - 1, label + ".row")
        word = _u32(item["word"], label + ".word")
        address = _u32(item["address"], label + ".address")
        role = item["role"]
        expected_row = iff_start_after + index
        expected_role = "WRITE_DW header" if index % 2 == 0 else "data"
        if row != expected_row or role != expected_role or image[row] != 0:
            raise ConsoleCompatError("%s row/role/baseline mismatch" % label)
        if index % 2 == 0:
            if address & 3 or word != ((address >> 2) << 6) | 0x3D:
                raise ConsoleCompatError(
                    "%s is not the declared WRITE_DW header" % label
                )
        elif address != _u32(iff_items[index - 1]["address"], "prior IFF address"):
            raise ConsoleCompatError("%s address differs from its header" % label)
        if row in used_rows:
            raise ConsoleCompatError("plan repeats physical row %d" % row)
        used_rows.add(row)
        image[row] = word
        _operation(
            operations,
            "iff-append",
            row,
            0,
            word,
            {
                "address": address,
                "role": role,
                "zero_operand": word == 0,
            },
        )

    patch_items = _list(document, "iff_patches")
    if patch_items and (len(patch_items) != 2 or "p2p" not in features):
        raise ConsoleCompatError(
            "P2P IFF retarget requires exactly one typed header/data pair"
        )
    for index, item in enumerate(patch_items):
        label = "iff_patches[%d]" % index
        _record_keys(item, ("row", "before", "after", "address", "role"), label)
        row = _bounded(item["row"], MAIN_ROWS - 1, label + ".row")
        before = _u32(item["before"], label + ".before")
        after = _u32(item["after"], label + ".after")
        address = _u32(item["address"], label + ".address")
        role = item["role"]
        allowed = address == P2P_PLM and (role, before, after) in (
            ("header", TRAP13_HEADER, P2P_HEADER),
            ("data", TRAP13_DATA, 0xFFFFFFFF),
        )
        if not allowed or not snapshot.live_iff_start <= row <= snapshot.live_iff_last:
            raise ConsoleCompatError(
                "%s is outside the current P2P patch allowlist/window" % label
            )
        if row in used_rows or image[row] != before:
            raise ConsoleCompatError("%s baseline/row collision" % label)
        used_rows.add(row)
        image[row] = after
        patched_original_iff[row] = after
        _operation(
            operations,
            "iff-patch",
            row,
            before,
            after,
            {
                "address": address,
                "role": role,
            },
        )

    existing_p2p = [
        command for command in snapshot.iff_commands if command.address == P2P_PLM
    ]
    if patch_items:
        header, operand = patch_items
        if (
            header["role"] != "header"
            or operand["role"] != "data"
            or _u32(operand["row"], "P2P data row")
            != _u32(header["row"], "P2P header row") + 1
        ):
            raise ConsoleCompatError(
                "P2P IFF patch is not one adjacent header/data pair"
            )
        sources = [
            command
            for command in snapshot.iff_commands
            if command.address == TRAP13_ACTION
            and command.words == (TRAP13_HEADER, TRAP13_DATA)
        ]
        if (
            len(sources) != 1
            or sources[0].row != _u32(header["row"], "P2P header row")
            or existing_p2p
        ):
            raise ConsoleCompatError(
                "P2P retarget source is missing, ambiguous, or target already exists"
            )
    elif "p2p" in features and not (
        len(existing_p2p) == 1 and existing_p2p[0].words == (P2P_HEADER, 0xFFFFFFFF)
    ):
        raise ConsoleCompatError(
            "selected P2P feature has neither an exact patch nor target"
        )

    if len(ff_items) + len(iff_items) > free_before:
        raise ConsoleCompatError(
            "plan consumes more dynamic append slots than available"
        )
    if iff_boundary(image) != iff_start_after:
        raise ConsoleCompatError(
            "planned physical IFF boundary differs from iff_start_after"
        )
    planned_iff = decode_iff(image, iff_start_after)
    patched_suffix = decode_iff(patched_original_iff, snapshot.physical_iff_start)
    prefix_commands = len(iff_items) // 2
    if planned_iff[prefix_commands:] != patched_suffix:
        raise ConsoleCompatError(
            "planned IFF stream changes the existing command/operand suffix"
        )
    for index, command in enumerate(planned_iff[:prefix_commands]):
        header = iff_items[2 * index]
        operand = iff_items[2 * index + 1]
        if (
            command.opcode != 0x1D
            or command.address != _u32(header["address"], "IFF header address")
            or command.words
            != (
                _u32(header["word"], "IFF header word"),
                _u32(operand["word"], "IFF data word"),
            )
        ):
            raise ConsoleCompatError("planned IFF prefix does not decode as declared")
    if patch_items:
        resulting_p2p = [
            command
            for command in planned_iff
            if command.address == P2P_PLM and command.words == (P2P_HEADER, 0xFFFFFFFF)
        ]
        if len(resulting_p2p) != 1:
            raise ConsoleCompatError(
                "P2P IFF patch does not establish the exact target"
            )
    if "ss_override" in features:
        _verify_ss_override(snapshot, iff_items, image, planned_iff)

    expected = _expected_rows(expected_post)
    levels = ["B1", "B2", "B3"]
    if source is not None:
        levels.insert(0, "B0")
    complete_match = None
    if expected is not None:
        complete_match = tuple(image) == expected
        if not complete_match:
            changed = [
                index for index in range(MAIN_ROWS) if image[index] != expected[index]
            ]
            raise ConsoleCompatError(
                "console plan differs from expected post at %s" % changed[:16]
            )
        levels.append("B4")
    losses = [
        "feature/target semantics are producer claims, not independently established",
        "runtime plan rebuild and held-window gates are not serialized",
    ]
    if selected_column_coordinates and effective_rir is None:
        losses.append(
            "RIR rows were not serialized; direct-column collision gate is unresolved"
        )
    if expected is None:
        losses.append("complete intended post-image was not supplied")
    if "ss_override" in features:
        losses.append(
            "SS0/SS1 tuple replay does not establish cold-boot compute throughput"
        )
    validation: dict[str, Any] = {
        "dynamic_iff_boundary": True,
        "dynamic_free_rows": True,
        "typed_plane_separation": True,
        "typed_column_adjacency": True,
        "complete_column_pairs": True,
        "rir_collision_gate": (
            True
            if selected_column_coordinates and effective_rir is not None
            else None
            if not selected_column_coordinates
            else False
        ),
        "rir_valid_records": sum(1 for record in rir_records if record["valid"]),
        "exact_p2p_patch_pair": bool(patch_items),
        "exact_ss_override_tuple": True if "ss_override" in features else None,
        "complete_expected_post_match": complete_match,
        "producer_semantic_authority": False,
        "execution_eligible": False,
    }
    return ConsolePlanIR(
        original=document,
        snapshot=snapshot,
        operations=tuple(operations),
        post_rows=tuple(image),
        required_rchk_columns=tuple(sorted(protected)),
        roundtrip_levels=tuple(levels),
        projection_losses=tuple(losses),
        validation=validation,
        source_bytes=source,
    )


@dataclass(frozen=True)
class ConsoleQueueIR:
    original: Any
    variant: str
    records: Tuple[Mapping[str, Any], ...]
    post_rows: Optional[Tuple[int, ...]]
    fingerprint: Optional[str]
    required_rchk_columns: Tuple[int, ...]
    roundtrip_levels: Tuple[str, ...]
    projection_losses: Tuple[str, ...]
    validation: Mapping[str, Any]
    source_bytes: Optional[bytes] = field(default=None, repr=False)

    def to_source_bytes(self):
        return (
            bytes(self.source_bytes)
            if self.source_bytes is not None
            else _canonical(self.original)
        )


def parse_console_queue(value, variant, snapshot=None, expected_post=None, bdf=None):
    document, source = _document(value, (dict, list))
    if variant not in ("localstorage", "api"):
        raise ConsoleCompatError("unsupported console queue variant")
    if isinstance(document, dict):
        raw_records = document.get("records")
        bdf = bdf or document.get("bdf")
    else:
        raw_records = document
    if not isinstance(raw_records, list):
        raise ConsoleCompatError("console queue records must be a list")
    normalized = []
    post = None
    losses = []
    if variant == "localstorage":
        for index, item in enumerate(raw_records):
            if not isinstance(item, Mapping):
                raise ConsoleCompatError("local queue item %d is not an object" % index)
            required = {"word", "src"}
            if not required <= set(item):
                raise ConsoleCompatError("local queue item %d lacks fields" % index)
            word = _u32(item["word"], "queue word")
            _string(item["src"], "queue src")
            row = item.get("customRow")
            if row is not None:
                row = _bounded(row, MAIN_ROWS - 1, "queue customRow")
            mirror = item.get("mirror", False)
            kind = item.get("kind") or "ff"
            if not isinstance(mirror, bool) or kind not in ("ff", "direct", "iff"):
                raise ConsoleCompatError(
                    "local queue item %d type flags are invalid" % index
                )
            require_not_never_write(row, word, kind)
            normalized.append(
                {
                    "word": word,
                    "src": item["src"],
                    "customRow": row,
                    "mirror": mirror,
                    "kind": kind,
                }
            )
        losses.append(
            "localStorage queue has unresolved allocator rows; no physical replay or B4"
        )
    else:
        if not isinstance(bdf, str) or BDF_RE.fullmatch(bdf) is None:
            raise ConsoleCompatError("API queue requires a canonical BDF")
        for index, item in enumerate(raw_records):
            if not isinstance(item, Mapping):
                raise ConsoleCompatError("API queue item %d is not an object" % index)
            required = {"row", "value"}
            if not required <= set(item):
                raise ConsoleCompatError("API queue item %d lacks fields" % index)
            record = {
                "row": _bounded(item["row"], MAIN_ROWS - 1, "queue row"),
                "value": _u32(item["value"], "queue value"),
                "old": _u32(item.get("old", 0), "queue old"),
                "mirror": item.get("mirror", False),
                "kind": item.get("kind") or "ff",
            }
            if not isinstance(record["mirror"], bool) or record["kind"] not in (
                "ff",
                "direct",
                "iff",
            ):
                raise ConsoleCompatError(
                    "API queue item %d type flags are invalid" % index
                )
            require_not_never_write(record["row"], record["value"], record["kind"])
            normalized.append(record)
        if not normalized:
            raise ConsoleCompatError("API queue is empty")
        kinds = [record["kind"] for record in normalized]
        if "iff" in kinds and any(
            kind != "iff" for kind in kinds[kinds.index("iff") :]
        ):
            raise ConsoleCompatError("API queue has a non-IFF record after IFF begins")
        direct_rows = {
            record["row"] for record in normalized if record["kind"] == "direct"
        }
        iff_rows = {record["row"] for record in normalized if record["kind"] == "iff"}
        if iff_rows and any(
            ({header, header + 1} & iff_rows) not in (set(), {header, header + 1})
            for header in (484, 486)
        ):
            raise ConsoleCompatError(
                "API IFF queue contains a partial header/operand pair"
            )
        protected = set()
        for index, record in enumerate(normalized):
            if (record["value"] & record["old"]) != record["old"]:
                raise ConsoleCompatError("API queue item %d clears an OTP bit" % index)
            if record["kind"] == "ff":
                chain = record["value"] & 0x1F
                if (
                    record["row"] < FF_START
                    or record["value"] & 0x20
                    or chain in (0, 31)
                ):
                    raise ConsoleCompatError(
                        "API FF queue item %d has no conventional FF shape" % index
                    )
            elif record["kind"] == "direct":
                if record["row"] >= FF_START or (record["row"] ^ 1) not in direct_rows:
                    raise ConsoleCompatError("API direct item lacks its physical pair")
                delta = record["value"] & ~record["old"] & 0xFFFFFFFF
                if not delta or delta & 0x1F:
                    raise ConsoleCompatError(
                        "API direct item is not a nonzero option-column delta"
                    )
                for bit in range(32):
                    if not delta >> bit & 1:
                        continue
                    protected.add(record["row"] * 32 + bit)
                    relation = COLUMN_ALLOWLIST.get((record["row"], bit))
                    if relation is None:
                        losses.append(
                            "direct row %d bit %d has no typed adjacent RCHK mapping; "
                            "the producer's generic column^1 rule is not imported as authority"
                            % (record["row"], bit)
                        )
                    elif relation[1] is not None:
                        protected.add(record["row"] * 32 + relation[1])
            else:
                if record["row"] not in (484, 485, 486, 487):
                    raise ConsoleCompatError(
                        "API IFF item is outside the console macro slots"
                    )
                if record["row"] in (484, 486) and not record["value"] & 0x20:
                    raise ConsoleCompatError("API IFF opcode row lacks bit 5")
        snapshot_ir = (
            None
            if snapshot is None
            else (
                snapshot
                if isinstance(snapshot, ConsoleSnapshotIR)
                else parse_console_snapshot(snapshot)
            )
        )
        if snapshot_ir is not None:
            image = list(snapshot_ir.rows)
            claimed_rows = set()
            for index, record in enumerate(normalized):
                rows = [record["row"]]
                if record["mirror"]:
                    rows.append(
                        record["row"] + 1
                        if record["row"] % 2 == 0
                        else record["row"] - 1
                    )
                if any(
                    row < 0 or row >= MAIN_ROWS or row in claimed_rows for row in rows
                ):
                    raise ConsoleCompatError(
                        "API queue repeats or exceeds a physical row"
                    )
                for row in rows:
                    if image[row] != record["old"]:
                        raise ConsoleCompatError(
                            "API queue old value differs from Snapshot at row %d" % row
                        )
                    if (record["value"] & image[row]) != image[row]:
                        raise ConsoleCompatError(
                            "API queue clears an OTP bit at row %d" % row
                        )
                    image[row] = record["value"]
                    claimed_rows.add(row)
                if record["kind"] == "ff":
                    chain = record["value"] & 0x1F
                    block = (record["value"] >> 6) & 0x3FF
                    if (
                        record["row"] < FF_START
                        or record["row"] >= snapshot_ir.physical_iff_start
                        or any(row >= snapshot_ir.physical_iff_start for row in rows)
                        or record["value"] & 0x20
                        or chain in (0, 31)
                        or record["old"] != 0
                    ):
                        raise ConsoleCompatError(
                            "API FF queue item %d is not a supported FF record" % index
                        )
                    later = [
                        row
                        for row in range(
                            record["row"] + 1, snapshot_ir.physical_iff_start
                        )
                        if snapshot_ir.rows[row] not in (0, 0xFFFFFFFF)
                        and not snapshot_ir.rows[row] & 0x20
                        and snapshot_ir.rows[row] & 0x1F == chain
                        and (snapshot_ir.rows[row] >> 6) & 0x3FF == block
                    ]
                    if later:
                        raise ConsoleCompatError(
                            "API FF queue row is before later history for chain/block"
                        )
                elif record["kind"] == "direct":
                    pass
                else:
                    if record["old"] != 0:
                        raise ConsoleCompatError("API IFF macro slot is not blank")
            post = tuple(image)
            _replay_ff(post, iff_boundary(post))
            decode_iff(post, iff_boundary(post))
            expected = _expected_rows(expected_post)
            if expected is not None and post != expected:
                changed = [
                    index
                    for index in range(MAIN_ROWS)
                    if post[index] != expected[index]
                ]
                raise ConsoleCompatError(
                    "API queue replay differs from expected post at %s" % changed[:16]
                )
        elif expected_post is not None:
            raise ConsoleCompatError(
                "API queue B4 requires a complete Snapshot baseline"
            )
        canonical_records = [
            [
                record["row"],
                record["value"],
                record["old"],
                record["kind"],
                1 if record["mirror"] else 0,
            ]
            for record in normalized
        ]
        fingerprint = hashlib.sha256(
            (bdf + "|" + json.dumps(canonical_records, separators=(",", ":"))).encode()
        ).hexdigest()
        levels = ["B1"] + (["B2", "B3"] if post is not None else [])
        if expected_post is not None:
            levels.append("B4")
        if source is not None:
            levels.insert(0, "B0")
        if expected_post is None:
            losses.append("complete intended post-image was not supplied")
        return ConsoleQueueIR(
            document,
            "pico-console-api-queue-vcurrent",
            tuple(normalized),
            post,
            fingerprint,
            tuple(sorted(protected)),
            tuple(levels),
            tuple(dict.fromkeys(losses)),
            {
                "complete_baseline": snapshot_ir is not None,
                "typed_plane_separation": True,
                "typed_adjacent_rchk_only": True,
                "fixed_macro_rows_are_console_specific": True,
                "execution_eligible": False,
            },
            source,
        )
    levels = ["B1"]
    if source is not None:
        levels.insert(0, "B0")
    return ConsoleQueueIR(
        document,
        "pico-console-localstorage-queue-vcurrent",
        tuple(normalized),
        None,
        None,
        (),
        tuple(levels),
        tuple(losses),
        {
            "allocator_resolved": False,
            "execution_eligible": False,
        },
        source,
    )


@dataclass(frozen=True)
class ConsoleJournalIR:
    events: Tuple[Mapping[str, Any], ...]
    plan: Optional[ConsolePlanIR]
    status: str
    completed_rows: Optional[Tuple[int, ...]]
    roundtrip_levels: Tuple[str, ...]
    source_bytes: bytes = field(repr=False)

    def to_source_bytes(self):
        return bytes(self.source_bytes)


def parse_console_journal(data):
    if not isinstance(data, (bytes, str)):
        raise ConsoleCompatError("journal must be JSONL bytes or text")
    source = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    try:
        text = source.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise ConsoleCompatError("journal is not UTF-8") from exc
    events = []
    plan_ir = None
    authorized = False
    stopped = False
    completed = None
    pending: Optional[Tuple[Any, ...]] = None
    phase_index = 0
    phases: list[Tuple[int, str, int, int]] = []
    last_capture = None
    preview_plan = None
    session_terminal = False
    administrative = {
        "session_started",
        "capture_started",
        "capture_options",
        "capture_rows",
        "capture_complete",
        "capture_failed",
        "pci_linux_enable_intent",
        "pci_linux_enable_readback",
        "pci_access",
        "pci_bar_restore_intent",
        "pci_bar_restored",
        "pci_memory_enable_intent",
        "pci_memory_enable_readback",
        "inventory",
        "preview",
        "aborted",
        "session_finished",
        "session_stopped",
    }
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        event = strict_json_loads(line)
        if not isinstance(event, dict):
            raise ConsoleCompatError("journal line %d is not an object" % line_number)
        kind = _string(event.get("event"), "journal event")
        _timestamp(event.get("utc"), "journal utc")
        if session_terminal:
            raise ConsoleCompatError("journal continues after a session terminal event")
        if kind == "authorized":
            if authorized or stopped or completed is not None:
                raise ConsoleCompatError("journal repeats authorization")
            snapshot = parse_console_snapshot(event.get("snapshot"))
            journal_rir = None
            if event.get("rir_rows") is not None:
                journal_rir = _rows(event["rir_rows"], RIR_ROWS, "journal rir_rows")
            plan_ir = parse_console_plan(
                event.get("plan"), snapshot, rir_rows=journal_rir
            )
            if last_capture is not None and (
                snapshot.bdf,
                snapshot.boot_id,
                snapshot.pci_device,
                snapshot.rows,
                snapshot.registers,
            ) != (
                last_capture.bdf,
                last_capture.boot_id,
                last_capture.pci_device,
                last_capture.rows,
                last_capture.registers,
            ):
                raise ConsoleCompatError(
                    "authorized Snapshot state differs from the latest complete capture"
                )
            if (
                preview_plan is not None
                and plan_ir.to_source_document() != preview_plan
            ):
                raise ConsoleCompatError(
                    "authorized Plan differs from the previewed plan"
                )
            authorized = True
            for operation in plan_ir.operations:
                if operation.plane == "ff-append":
                    staged = operation.after & ~0x1F
                    phases.extend(
                        (
                            (operation.row, "stage", staged, staged),
                            (
                                operation.row,
                                "activate",
                                operation.after & 0x1F,
                                operation.after,
                            ),
                        )
                    )
                elif operation.plane == "direct-column":
                    phases.append(
                        (operation.row, "column", operation.delta, operation.after)
                    )
                elif operation.plane == "iff-patch":
                    phases.append(
                        (
                            operation.row,
                            "iff_retarget",
                            operation.delta,
                            operation.after,
                        )
                    )
                elif operation.after == 0:
                    phases.append((operation.row, "iff_blank_operand", 0, 0))
                else:
                    phases.append(
                        (operation.row, "iff", operation.after, operation.after)
                    )
        elif kind == "program_intent":
            if (
                not authorized
                or stopped
                or completed is not None
                or pending is not None
                or phase_index >= len(phases)
            ):
                raise ConsoleCompatError("journal program_intent is out of order")
            expected = phases[phase_index]
            actual = (
                _bounded(event.get("row"), MAIN_ROWS - 1, "intent row"),
                event.get("phase"),
                _u32(event.get("delta"), "intent delta"),
                _u32(event.get("expected"), "intent expected"),
            )
            if actual != expected:
                raise ConsoleCompatError("journal intent differs from typed plan phase")
            pending = actual
        elif kind == "command_may_be_issued":
            pending_phase = pending or ()
            if (event.get("row"), event.get("phase")) != pending_phase[:2]:
                raise ConsoleCompatError(
                    "journal command boundary lacks its exact intent"
                )
            pending = pending_phase + ("command",)
        elif kind == "verified":
            if (
                not authorized
                or stopped
                or completed is not None
                or phase_index >= len(phases)
            ):
                raise ConsoleCompatError("journal verification is out of order")
            expected = phases[phase_index]
            if expected[1] == "iff_blank_operand":
                if (
                    pending is not None
                    or event.get("phase") != expected[1]
                    or event.get("row") != expected[0]
                    or event.get("word") != 0
                    or event.get("no_program_command") is not True
                ):
                    raise ConsoleCompatError(
                        "blank IFF operand verification is malformed"
                    )
            else:
                pending_phase = pending or ()
                if len(pending_phase) != 5 or pending_phase[:4] != expected:
                    raise ConsoleCompatError(
                        "journal verification lacks a durable command boundary"
                    )
                if (
                    event.get("row") != expected[0]
                    or event.get("phase") != expected[1]
                    or _u32(event.get("word"), "verified word") != expected[3]
                ):
                    raise ConsoleCompatError(
                        "journal verification differs from typed plan phase"
                    )
            pending = None
            phase_index += 1
        elif kind == "complete":
            if (
                not authorized
                or stopped
                or completed is not None
                or pending is not None
                or phase_index != len(phases)
            ):
                raise ConsoleCompatError(
                    "journal completes before every typed phase verifies"
                )
            if plan_ir is None:
                raise ConsoleCompatError("journal completion lacks its typed plan")
            rows = _rows(event.get("rows"), MAIN_ROWS, "journal complete rows")
            if rows != plan_ir.post_rows or event.get("rows_sha256") != digest_rows(
                rows
            ):
                raise ConsoleCompatError(
                    "journal complete image/digest differs from the plan"
                )
            completed = rows
        elif kind == "stopped":
            if not authorized or stopped or completed is not None:
                raise ConsoleCompatError("journal stops before authorization")
            stopped = True
        elif kind in administrative:
            if completed is not None and kind != "session_finished":
                raise ConsoleCompatError("only session_finished may follow completion")
            if stopped and kind != "session_stopped":
                raise ConsoleCompatError(
                    "only session_stopped may follow a stopped transaction"
                )
            if kind == "capture_complete":
                capture = event.get("snapshot")
                last_capture = parse_console_snapshot(capture)
            elif kind == "preview":
                if not isinstance(event.get("plan"), Mapping):
                    raise ConsoleCompatError("journal preview lacks a Plan object")
                preview_plan = deepcopy(event["plan"])
            elif kind == "session_finished":
                if pending is not None:
                    raise ConsoleCompatError(
                        "session finishes across an ambiguous command boundary"
                    )
                session_terminal = True
            elif kind == "session_stopped":
                session_terminal = True
        else:
            raise ConsoleCompatError("unknown current-console journal event %r" % kind)
        events.append(event)
    if pending is not None:
        status = "ambiguous-command"
    elif completed is not None:
        status = "complete"
    elif stopped:
        status = "stopped"
    elif authorized:
        status = "incomplete"
    else:
        status = "capture-only"
    return ConsoleJournalIR(
        tuple(events),
        plan_ir,
        status,
        completed,
        ("B0", "B1", "B2", "B3") if completed is not None else ("B0", "B1"),
        source,
    )


def compatibility_schema():
    return {
        "source_revision": CONSOLE_REVISION,
        "snapshot_variant": "pico-console-typed-snapshot-vcurrent",
        "plan_variant": "pico-console-typed-plan-vcurrent",
        "queue_variants": [
            "pico-console-localstorage-queue-vcurrent",
            "pico-console-api-queue-vcurrent",
        ],
        "journal_variant": "pico-console-planner-journal-vcurrent",
        "planes": ["direct-column", "ff-append", "iff-append", "iff-patch"],
        "ss_override": {
            "target_addresses": ["0x0082381c", "0x00823820"],
            "canonical_macro_rows": [484, 485, 486, 487],
            "conditional_exact_tuple_only": True,
            "execution_eligible": False,
        },
        "b4_requires_complete_expected_post": True,
        "fixed_console_macro_rows_are_not_universal_ga100_coordinates": True,
        "authority": {
            "correct": False,
            "reviewed": False,
            "authorized": False,
            "execution_eligible": False,
            "device_access_performed": False,
        },
    }
