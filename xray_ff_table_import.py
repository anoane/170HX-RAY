# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only import of the historical ``ff_calc.py`` FF-TABLE text format.

This is a lossless parser for a producer's *claims*, not a fuse-plan codec.
The table does not contain a complete physical baseline, a post-image, or
authorization.  Command lines outside the table are retained only as
untrusted text; command lines inside it make the artifact ambiguous.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MAIN_ROW_COUNT = 512
# These are this historical ff_calc.py producer's hard-coded output bounds.
# They are not a universal GA100 FF/IFF boundary or an allocation authority.
PRODUCER_FF_FIRST = 222
PRODUCER_FF_LAST = 487


class FFTableError(ValueError):
    """The historical table is absent, malformed, or ambiguous."""


_BEGIN = re.compile(
    r"^## FF-TABLE-BEGIN serial=(\S+) recipe=(smspeed|memory|shaders|pcie|"
    r"nvlink|devid|all)\s+\(data rows: col1=FUSEADDR row, "
    r"col2=FUSEWDATA record\)\s*$"
)
_END = "## FF-TABLE-END"
_HEADER = re.compile(
    r"^\s*row\s+record\s+chain\s+offset\s+data\s+supersedes\s+fields\s*$"
)
_ROW = re.compile(
    r"^\s*(0x[0-9A-Fa-f]{1,3})\s+(0x[0-9A-Fa-f]{8})\s+"
    r"([0-9]{1,2})\s+(0x[0-9A-Fa-f]{3})\s+(0x[0-9A-Fa-f]{4})\s+"
    r"(\(new\)|row 0x[0-9A-Fa-f]{3})\s+([A-Za-z0-9_,]+)"
    r"(?:\s+preserves\s+0x[0-9A-Fa-f]{4})?\s*$"
)
_SUMMARY = re.compile(
    r"^\s*([0-9]+) record\(s\), rows (0x[0-9A-Fa-f]{1,3})-"
    r"(0x[0-9A-Fa-f]{1,3})\s+\(([0-9]+) carry preserved live data\)\s*$"
)
_COMMAND = re.compile(r"^\s*reg\s+[wr]\b", re.IGNORECASE)


@dataclass(frozen=True)
class ClaimedFFRow:
    """One printed row/value pair, with no assertion about physical state."""

    row: int
    word: int
    chain: int
    offset: int
    data: int
    raw_line: str


@dataclass(frozen=True)
class HistoricalFFTable:
    """A B0 text artifact whose row values are untrusted producer claims."""

    source_bytes: bytes = field(repr=False)
    serial: str
    recipe: str
    claimed_rows: tuple[ClaimedFFRow, ...]
    untrusted_command_lines: tuple[str, ...]
    unknown_physical_rows: tuple[int, ...] = tuple(range(MAIN_ROW_COUNT))
    compatibility: tuple[str, ...] = ("B0", "P")
    execution_eligible: bool = False
    complete_post_image: bool = False

    def to_source_bytes(self) -> bytes:
        """Return the unmodified producer artifact, including BOM and newlines."""

        return self.source_bytes


def parse_ff_table(source) -> HistoricalFFTable:
    """Parse one historical FF table without interpreting command text.

    A row is a claimed FF write operand only.  Every physical row remains
    unknown until independently captured from the matching die.  Even an
    internally consistent table does not establish a safe target or B4 state.
    """

    if isinstance(source, bytes):
        source_bytes = source
    elif isinstance(source, str):
        source_bytes = source.encode("utf-8")
    else:
        raise FFTableError("FF table input must be bytes or text")
    try:
        text = source_bytes.decode("utf-8-sig", errors="strict")
    except UnicodeError as exc:
        raise FFTableError("FF table is not UTF-8") from exc

    lines = text.splitlines()
    begins = [
        index
        for index, line in enumerate(lines)
        if line.startswith("## FF-TABLE-BEGIN")
    ]
    ends = [
        index for index, line in enumerate(lines) if line.startswith("## FF-TABLE-END")
    ]
    if len(begins) != 1 or len(ends) != 1 or begins[0] >= ends[0]:
        raise FFTableError("exactly one ordered FF-TABLE marker pair is required")
    begin, end = begins[0], ends[0]
    marker = _BEGIN.fullmatch(lines[begin])
    if marker is None:
        raise FFTableError("malformed FF-TABLE-BEGIN marker")
    if lines[end].strip() != _END:
        raise FFTableError("malformed FF-TABLE-END marker")
    serial, recipe = marker.groups()
    outside = lines[:begin] + lines[end + 1 :]
    commands = tuple(line for line in outside if _COMMAND.match(line))

    rows: list[ClaimedFFRow] = []
    seen = set()
    saw_title = saw_header = saw_empty = False
    summary = None
    for line_number in range(begin + 1, end):
        line = lines[line_number]
        stripped = line.strip()
        if not stripped:
            continue
        if stripped == "Final Calculated FF Table":
            if saw_title:
                raise FFTableError("duplicate FF table title")
            saw_title = True
            continue
        if _HEADER.fullmatch(line):
            if saw_header:
                raise FFTableError("duplicate FF table header")
            saw_header = True
            continue
        if re.fullmatch(r"-{10,}", stripped):
            continue
        if stripped == "No records needed — target already satisfied.":
            saw_empty = True
            continue
        match = _ROW.fullmatch(line)
        if match is not None:
            if not saw_title or not saw_header or saw_empty or summary is not None:
                raise FFTableError("FF row appears outside the table body")
            raw_row, raw_word, raw_chain, raw_offset, raw_data = match.groups()[:5]
            row, word = int(raw_row, 16), int(raw_word, 16)
            chain, offset, data = int(raw_chain), int(raw_offset, 16), int(raw_data, 16)
            if not PRODUCER_FF_FIRST <= row <= PRODUCER_FF_LAST:
                raise FFTableError(
                    "FF row is outside this producer's 222..487 output range"
                )
            if row in seen:
                raise FFTableError(f"duplicate FF row {row}")
            if rows and row <= rows[-1].row:
                raise FFTableError("FF rows are not strictly ordered")
            if not 1 <= chain <= 31 or offset > 0x3FF or (word >> 5) & 1:
                raise FFTableError(f"row {row} is not an ordinary FF record")
            if (word & 31, (word >> 6) & 0x3FF, word >> 16) != (chain, offset, data):
                raise FFTableError(f"row {row} printed columns disagree with record")
            seen.add(row)
            rows.append(ClaimedFFRow(row, word, chain, offset, data, line))
            continue
        match = _SUMMARY.fullmatch(line)
        if match is not None:
            if summary is not None:
                raise FFTableError("duplicate FF table summary")
            count, first, last, preserved = match.groups()
            summary = (int(count), int(first, 16), int(last, 16), int(preserved))
            continue
        # In particular, never accept `reg w` as a table row or instruction.
        raise FFTableError(
            f"unrecognized content inside FF table: line {line_number + 1}"
        )

    if not saw_title:
        raise FFTableError("FF table title is missing")
    if rows:
        preserved_count = sum(" preserves 0x" in row.raw_line for row in rows)
        if not saw_header or summary != (
            len(rows),
            rows[0].row,
            rows[-1].row,
            preserved_count,
        ):
            raise FFTableError("FF table header or row summary is inconsistent")
    elif not saw_empty or saw_header or summary is not None:
        raise FFTableError("empty FF table lacks the producer's empty marker")

    return HistoricalFFTable(source_bytes, serial, recipe, tuple(rows), commands)
