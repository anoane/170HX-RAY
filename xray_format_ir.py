#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Typed, read-only compatibility IR for public GA100 dump and plan formats.

The module has no device access and no execution surface.  It distinguishes
byte/container preservation from physical-state, decoded-state and plan
equivalence.  In particular, a producer-shaped JSON object is never treated as
write authority and a valid record encoding is not treated as proof that the
requested target is safe.

Compatibility levels used here are:

``B0`` byte-identical preservation of an unmodified source artifact;
``B1`` lossless producer container (typed and unknown members preserved);
``B2`` physical-state equivalence, including explicit unknown/failed rows;
``B3`` decoded FF/IFF state equivalence after independently replayed records;
``B4`` complete physical post-image replay against caller-supplied truth for
       the supported operation grammar; target effects are separate;
``P``  projection only, with explicit losses.

The caller must supply a matching baseline for every plan parser.  The optional
``expected_post`` argument is intentionally the only way these generic codecs
claim B4: public plan metadata alone does not establish a complete expected
physical post-state.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from copy import deepcopy
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence, Tuple


def _load_dstoro_policy():
    """Load the adjacent pinned policy when this IR is imported by file path."""
    source = Path(__file__).resolve().with_name("xray_dstoro_plan_policy.py")
    spec = importlib.util.spec_from_file_location(
        "xray_dstoro_plan_policy_runtime", source
    )
    if spec is None or spec.loader is None:
        raise ImportError("cannot load Danylo plan policy")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DANYLO_POLICY = _load_dstoro_policy()


class FormatIRError(ValueError):
    """Input is ambiguous, malformed or internally inconsistent."""


COMPATIBILITY_LEVELS = ("B0", "B1", "B2", "B3", "B4", "P")
FF_FIRST = 222
FF_LAST = 487
MAIN_ROWS = 512
# Refuse pathological numeric tokens before Python's integer conversion limit
# can raise an uncaught ValueError (or consume unbounded parser work).
MAX_NUMERIC_TOKEN_CHARS = 4096
# The current ffcalc producer treats Chain-1 blocks 24..28 as a separate,
# specimen-specific RECONFIG family. Its native simulator re-derives a justified
# clear mask from per-GPC readouts. This generic physical replay does not yet
# implement that check, so such records cannot receive a B4 compatibility claim.
FFCALC_RECONFIG_BLOCKS = frozenset(range(24, 29))

# Exact option names and bit ranges emitted by the pinned public ff_dump.py
# copies. This reproduces their reported decode for compatibility checking;
# it does not establish a GA100 physical field map or authorize a write.
_PUBLIC_FF_OPTION_SPECS = {
    "OPT_FBIO_DISABLE": (1, 83, 106),
    "OPT_FBPA_DISABLE": (1, 107, 130),
    "OPT_GPC_DISABLE": (1, 131, 138),
    "OPT_PES_DISABLE": (1, 251, 274),
    "OPT_FBP_DISABLE": (1, 307, 318),
    "OPT_ROP_L2_DISABLE": (1, 319, 342),
    "OPT_NVLINK_DISABLE": (1, 368, 370),
    "OPT_SYS_PIPE_DISABLE": (1, 372, 379),
    "OPT_PCIE_DEVIDA": (2, 593, 608),
    "OPT_PCIE_DEVIDB": (2, 609, 624),
}
for _public_gpc in range(8):
    _PUBLIC_FF_OPTION_SPECS["OPT_TPC_DISABLE_GPC%d" % _public_gpc] = (
        1,
        187 + 8 * _public_gpc,
        194 + 8 * _public_gpc,
    )


def _no_duplicate_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise FormatIRError("JSON contains duplicate key %r" % key)
        result[key] = value
    return result


def _reject_json_constant(value):
    raise FormatIRError("non-finite JSON value is forbidden: %s" % value)


def _reject_json_float(value):
    raise FormatIRError("floating-point JSON value is forbidden: %s" % value)


def _parse_json_int(value):
    if len(value) > MAX_NUMERIC_TOKEN_CHARS:
        raise FormatIRError("JSON integer token is too long")
    try:
        return int(value)
    except ValueError as exc:
        raise FormatIRError("JSON integer token is invalid") from exc


def strict_json_loads(data):
    """Load UTF-8 JSON while refusing duplicate object keys."""
    if isinstance(data, bytes):
        try:
            data = data.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise FormatIRError("artifact is not valid UTF-8 JSON") from exc
    if not isinstance(data, str):
        raise FormatIRError("JSON input must be bytes or text")
    try:
        return json.loads(
            data,
            object_pairs_hook=_no_duplicate_object,
            parse_int=_parse_json_int,
            parse_float=_reject_json_float,
            parse_constant=_reject_json_constant,
        )
    except (json.JSONDecodeError, ValueError) as exc:
        raise FormatIRError("invalid JSON: %s" % exc) from exc


def _u32(value, label):
    if isinstance(value, bool):
        raise FormatIRError("%s is boolean, not u32" % label)
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str):
        if len(value) > MAX_NUMERIC_TOKEN_CHARS:
            raise FormatIRError("%s numeric token is too long" % label)
        try:
            parsed = int(value, 0)
        except ValueError as exc:
            raise FormatIRError("%s is not an integer: %r" % (label, value)) from exc
    else:
        raise FormatIRError("%s is not an integer: %r" % (label, value))
    if not 0 <= parsed <= 0xFFFFFFFF:
        raise FormatIRError("%s is outside u32 range" % label)
    return parsed


def _ffcalc_u32(value, label):
    """Current ffcalc disk grammar: decimal (including padding) or 0x hex."""
    if isinstance(value, bool):
        raise FormatIRError("%s is boolean, not u32" % label)
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str):
        if len(value) > MAX_NUMERIC_TOKEN_CHARS:
            raise FormatIRError("%s numeric token is too long" % label)
        token = value.strip()
        if re.fullmatch(r"[0-9]+", token):
            try:
                parsed = int(token, 10)
            except ValueError as exc:
                raise FormatIRError("%s is not ffcalc decimal/hex" % label) from exc
        elif re.fullmatch(r"0[xX][0-9a-fA-F]+", token):
            try:
                parsed = int(token, 16)
            except ValueError as exc:
                raise FormatIRError("%s is not ffcalc decimal/hex" % label) from exc
        else:
            raise FormatIRError("%s is not ffcalc decimal/hex: %r" % (label, value))
    else:
        raise FormatIRError("%s is not ffcalc decimal/hex: %r" % (label, value))
    if not 0 <= parsed <= 0xFFFFFFFF:
        raise FormatIRError("%s is outside u32 range" % label)
    return parsed


def _bounded(value, maximum, label):
    parsed = _u32(value, label)
    if parsed > maximum:
        raise FormatIRError("%s exceeds %d" % (label, maximum))
    return parsed


def _ffcalc_bounded(value, maximum, label):
    parsed = _ffcalc_u32(value, label)
    if parsed > maximum:
        raise FormatIRError("%s exceeds %d" % (label, maximum))
    return parsed


def _mapping(value, label):
    if not isinstance(value, Mapping):
        raise FormatIRError("%s must be an object" % label)
    return value


def _row_index(value, label):
    # ffcalc serializes row coordinates as three-digit decimal labels.
    if isinstance(value, str):
        if len(value) > MAX_NUMERIC_TOKEN_CHARS:
            raise FormatIRError("%s numeric token is too long" % label)
        if re.fullmatch(r"[0-9]+", value.strip()):
            try:
                value = int(value.strip(), 10)
            except ValueError as exc:
                raise FormatIRError("%s is not a decimal row index" % label) from exc
    parsed = _bounded(value, MAIN_ROWS - 1, label)
    return parsed


def _ffcalc_row_index(value, label):
    return _ffcalc_bounded(value, MAIN_ROWS - 1, label)


def _normalize_rows(
    value,
    label,
    allow_unknown_values=False,
    *,
    row_parser=_row_index,
    number_parser=_u32,
    allow_identical_aliases=False,
):
    """Normalize list/map rows; unknown sentinels remain explicit and absent."""
    rows: dict[int, int] = {}
    unknown: set[int] = set()
    iterable: Iterable[Tuple[Any, Any]]
    if isinstance(value, Mapping):
        iterable = value.items()
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        iterable = enumerate(value)
    else:
        raise FormatIRError("%s must be a row object or array" % label)
    logical_keys = set()
    for raw_index, raw_value in iterable:
        index = row_parser(raw_index, "%s row" % label)
        if allow_unknown_values and (
            raw_value is None
            or isinstance(raw_value, str)
            and (raw_value == "TIMEOUT" or raw_value.startswith("ERR"))
        ):
            if index in logical_keys:
                raise FormatIRError("%s repeats logical row %d" % (label, index))
            logical_keys.add(index)
            unknown.add(index)
            continue
        parsed = number_parser(raw_value, "%s row %d" % (label, index))
        if index in logical_keys:
            if allow_identical_aliases and rows.get(index) == parsed:
                continue
            raise FormatIRError("%s repeats logical row %d" % (label, index))
        logical_keys.add(index)
        rows[index] = parsed
    return rows, unknown


def _encode_record(chain, block, data):
    return ((data & 0xFFFF) << 16) | ((block & 0x3FF) << 6) | (chain & 0x1F)


def _decode_record(value):
    if value == 0:
        return None
    return {
        "chain": value & 0x1F,
        "iff": (value >> 5) & 1,
        "block": (value >> 6) & 0x3FF,
        "data": (value >> 16) & 0xFFFF,
    }


def replay_ff(rows, start=FF_FIRST, end=FF_LAST):
    """Replay conventional FF records up to the first physical IFF command.

    IFF operands are arbitrary words and must never be decoded as independent
    FF records.  A fully invalidated ``0xffffffff`` row is not a boundary.
    """
    state = {}
    for row in range(start, end + 1):
        if row not in rows:
            continue
        value = rows[row]
        if value == 0xFFFFFFFF:
            continue
        decoded = _decode_record(value)
        if decoded is None:
            continue
        if decoded["iff"]:
            break
        state[(decoded["chain"], decoded["block"])] = decoded["data"]
    return state


def _canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _document_and_bytes(value):
    if isinstance(value, bytes):
        document = strict_json_loads(value)
        source_bytes = bytes(value)
    elif isinstance(value, str):
        source_bytes = value.encode("utf-8")
        document = strict_json_loads(value)
    elif isinstance(value, Mapping):
        document = deepcopy(dict(value))
        # Object input must satisfy the same strict JSON grammar as byte/text
        # input. Otherwise B1 may be awarded to an object whose re-emitted
        # bytes cannot even be imported (for example NaN in CiMP analysis).
        # The equality check also catches JSON's coercion of non-string keys
        # and tuples, which would silently change a producer container.
        try:
            encoded = json.dumps(
                document, sort_keys=True, separators=(",", ":"), allow_nan=False
            )
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            raise FormatIRError(f"object input is not strict JSON: {exc}") from exc
        if strict_json_loads(encoded) != document:
            raise FormatIRError("object input changes when encoded as JSON")
        source_bytes = None
    else:
        raise FormatIRError("artifact must be JSON bytes, text or object")
    if not isinstance(document, dict):
        raise FormatIRError("artifact root must be an object")
    return document, source_bytes


@dataclass(frozen=True)
class DumpIR:
    producer: str
    variant: str
    rows: Mapping[int, int]
    unknown_rows: Tuple[int, ...]
    original: Mapping[str, Any]
    roundtrip_levels: Tuple[str, ...]
    projection_losses: Tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)
    source_bytes: Optional[bytes] = field(default=None, repr=False)
    authorization: Mapping[str, Any] = field(
        default_factory=lambda: {
            "correct": False,
            "reviewed": False,
            "authorized": False,
            "execution_eligible": False,
        }
    )

    def to_source_document(self):
        """Return a lossless B1 copy, including unknown producer members."""
        return deepcopy(dict(self.original))

    def to_source_bytes(self):
        """Return B0 bytes when parsed from bytes/text, else canonical B1 JSON."""
        if self.source_bytes is not None:
            return bytes(self.source_bytes)
        return _canonical_json(self.original)

    @property
    def complete_main(self):
        return len(self.rows) == MAIN_ROWS and not self.unknown_rows


@dataclass(frozen=True)
class PlanRecord:
    row: int
    chain: int
    block: int
    before: Optional[int]
    after: int
    encoded: int
    plane: str = "ff"


@dataclass(frozen=True)
class PlanColumn:
    group: str
    name: str
    row: int
    bit: int
    delta_mask: int
    before: int
    after: int
    plane: str = "fpf"


@dataclass(frozen=True)
class PlanIR:
    producer: str
    variant: str
    records: Tuple[PlanRecord, ...]
    base_rows: Mapping[int, int]
    post_rows: Mapping[int, int]
    original: Mapping[str, Any]
    roundtrip_levels: Tuple[str, ...]
    projection_losses: Tuple[str, ...]
    validation: Mapping[str, Any]
    source_bytes: Optional[bytes] = field(default=None, repr=False)
    column_writes: Tuple[PlanColumn, ...] = ()
    authorization: Mapping[str, Any] = field(
        default_factory=lambda: {
            "signature_valid": False,
            "correct": False,
            "reviewed": False,
            "authorized": False,
            "execution_eligible": False,
        }
    )

    def to_source_document(self):
        return deepcopy(dict(self.original))

    def to_source_bytes(self):
        if self.source_bytes is not None:
            return bytes(self.source_bytes)
        return _canonical_json(self.original)


def _levels(source_bytes, *semantic):
    values = (["B0"] if source_bytes is not None else []) + ["B1"] + list(semantic)
    return tuple(dict.fromkeys(values))


def parse_ffcalc_snapshot(value):
    document, source_bytes = _document_and_bytes(value)
    if document.get("sku", "8gb") not in ("8gb", "10gb"):
        raise FormatIRError("ffcalc sku must be 8gb or 10gb")
    raw_rows = document.get("ff_rows")
    if raw_rows is None:
        raw_rows = {}
    rows, unknown = _normalize_rows(
        _mapping(raw_rows, "ffcalc ff_rows"),
        "ffcalc ff_rows",
        row_parser=_ffcalc_row_index,
        number_parser=_ffcalc_u32,
        allow_identical_aliases=True,
    )
    options = _mapping(document.get("option_words", {}), "ffcalc option_words")
    normalized_options = {
        str(name): _ffcalc_u32(raw, "ffcalc option_words.%s" % name)
        for name, raw in options.items()
        if isinstance(name, str) and name.strip() == name and name
    }
    if len(normalized_options) != len(options):
        raise FormatIRError("ffcalc option_words contains an invalid name")
    info = _mapping(document.get("info", {}), "ffcalc info")
    for name, raw in info.items():
        if raw is None:
            raise FormatIRError(
                "ffcalc info.%s is null, not a producer numeric value" % name
            )
        _ffcalc_u32(raw, "ffcalc info.%s" % name)
    missing = tuple(row for row in range(FF_FIRST, FF_LAST + 1) if row not in rows)
    losses = (
        ()
        if not missing
        else (
            "ffcalc planning interval 222..487 is incomplete (%d missing rows)"
            % len(missing),
        )
    )
    return DumpIR(
        producer="cmp170hx-ffcalc",
        variant="ffcalc-snapshot-vcurrent",
        rows=rows,
        unknown_rows=tuple(sorted(set(unknown) | (set(range(MAIN_ROWS)) - set(rows)))),
        original=document,
        roundtrip_levels=_levels(source_bytes, "B2"),
        projection_losses=losses,
        metadata={
            "sku": document.get("sku", "8gb"),
            "option_words": normalized_options,
            "planning_interval_complete": not missing,
        },
        source_bytes=source_bytes,
    )


def _validate_public_record_claim(raw_record, value, label):
    expected = _decode_record(value)
    if raw_record is None:
        if expected is not None:
            raise FormatIRError("%s record is null for a nonblank word" % label)
        return
    if not isinstance(raw_record, Mapping) or expected is None:
        raise FormatIRError("%s record claim does not match raw word" % label)
    claimed = {
        "chain": _bounded(raw_record.get("chain"), 31, "%s chain" % label),
        "iff": _bounded(raw_record.get("iff"), 1, "%s iff" % label),
        "block": _bounded(raw_record.get("block"), 1023, "%s block" % label),
        "data": _bounded(raw_record.get("data"), 0xFFFF, "%s data" % label),
    }
    if claimed != expected:
        raise FormatIRError("%s decoded record disagrees with raw word" % label)


def _validate_public_inferred_options(claims, replayed):
    """Check every known producer option claim against complete FF replay.

    The producer's extractor treats an absent *chain* as unknown, but an
    absent block inside an existing chain as zero. Match that reporting rule
    only for source-format parity; a result is not a physical fuse assertion.
    """
    chains: dict[int, int] = {}
    for (chain, block), data in replayed.items():
        chains[chain] = chains.get(chain, 0) | (data << (16 * block))
    unrecognized = []
    for name, raw_value in claims.items():
        if not isinstance(name, str):
            raise FormatIRError("inferred_ff_options name must be a string")
        spec = _PUBLIC_FF_OPTION_SPECS.get(name)
        if spec is None:
            unrecognized.append(name)
            continue
        chain, low, high = spec
        if chain not in chains:
            if raw_value is not None:
                raise FormatIRError(
                    "inferred_ff_options.%s claims a value for absent chain %d"
                    % (name, chain)
                )
            continue
        expected = (chains[chain] >> low) & ((1 << (high - low + 1)) - 1)
        claimed = _u32(raw_value, "inferred_ff_options.%s" % name)
        if claimed != expected:
            raise FormatIRError(
                "inferred_ff_options.%s disagrees with known row replay: "
                "got 0x%x expected 0x%x" % (name, claimed, expected)
            )
    return tuple(sorted(unrecognized))


def parse_cmpglitch_dump(value, producer="CMPGlitch"):
    document, source_bytes = _document_and_bytes(value)
    if producer not in ("CMPGlitch", "ga100-ff-tools"):
        raise FormatIRError("unsupported shared dump producer %r" % producer)
    rows_value = document.get("rows")
    shadow_only = document.get("shadow_only") is True
    if shadow_only:
        # Both pinned ff_dump.py copies put these members inside the
        # `if not args.shadow_only` branch.  A shadow-only artifact cannot
        # authenticate a physical FF row vector by including one anyway.
        raw_members = {
            "rows",
            "blank_rows",
            "read_errors",
            "chains",
            "inferred_ff_options",
        } & document.keys()
        if raw_members:
            raise FormatIRError(
                "shadow-only FF dump cannot contain raw/decoded row members: %s"
                % sorted(raw_members)
            )
    if rows_value is None:
        if not shadow_only:
            raise FormatIRError("public FF dump lacks rows without shadow_only=true")
        rows_value = []
    if not isinstance(rows_value, list):
        raise FormatIRError("public FF dump rows must be a list")
    rows = {}
    unknown = set()
    observed_errors = set()
    missing_record_claims = set()
    for offset, entry in enumerate(rows_value):
        if not isinstance(entry, Mapping) or "row" not in entry:
            raise FormatIRError("public FF dump row entry %d is malformed" % offset)
        row = _row_index(entry["row"], "public FF row")
        if row in rows or row in unknown:
            raise FormatIRError("public FF dump repeats row %d" % row)
        raw = entry.get("raw")
        if raw is None:
            if not isinstance(entry.get("error"), str) or not entry["error"]:
                raise FormatIRError("row %d is unknown without an error" % row)
            unknown.add(row)
            observed_errors.add(row)
            continue
        parsed = _u32(raw, "public FF row %d raw" % row)
        if "record" in entry:
            _validate_public_record_claim(entry["record"], parsed, "row %d" % row)
        elif parsed:
            # ffcard.load_rows() accepts hand-transcribed raw-only rows, while
            # ff_dump.py emits a decoded record. Preserve the loader subset
            # without fabricating a producer decode claim or a B3 guarantee.
            if producer != "ga100-ff-tools":
                raise FormatIRError("row %d lacks a decoded record claim" % row)
            missing_record_claims.add(row)
        rows[row] = parsed
    blank_rows = document.get("blank_rows", [])
    if not isinstance(blank_rows, list):
        raise FormatIRError("blank_rows must be a list")
    for raw_row in blank_rows:
        row = _row_index(raw_row, "blank row")
        if row in unknown:
            raise FormatIRError("row %d is both blank and unreadable" % row)
        if row not in rows:
            raise FormatIRError(
                "blank_rows claims row %d without a captured raw word" % row
            )
        if rows[row] != 0:
            raise FormatIRError("blank_rows includes nonzero row %d" % row)
    read_errors = document.get("read_errors", [])
    if read_errors is None:
        read_errors = []
    if not isinstance(read_errors, list):
        raise FormatIRError("read_errors must be a list or null")
    declared_errors = {_row_index(row, "read error row") for row in read_errors}
    if observed_errors != declared_errors:
        raise FormatIRError(
            "error row entries and read_errors disagree: entries=%s declared=%s"
            % (sorted(observed_errors), sorted(declared_errors))
        )
    inferred = document.get("inferred_ff_options", {})
    inferred = _mapping(inferred, "inferred_ff_options")
    native_inferred_shape_complete = not shadow_only and set(inferred) == set(
        _PUBLIC_FF_OPTION_SPECS
    )
    # Native build_chains() walks every captured row in acquisition order,
    # including custom --start/--end ranges, and skips IFF-bit rows.
    producer_replayed = {}
    for raw in rows.values():
        decoded = _decode_record(raw)
        if decoded is None or decoded["iff"]:
            continue
        producer_replayed[(decoded["chain"], decoded["block"])] = decoded["data"]
    chains = document.get("chains")
    has_verified_chains = chains is not None
    if chains is not None:
        chains = _mapping(chains, "chains")
        claimed = {}
        seen_chains = set()
        for raw_chain, blocks in chains.items():
            chain = _bounded(raw_chain, 31, "chain key")
            if chain in seen_chains:
                raise FormatIRError(
                    "chains repeats logical chain %d under another key" % chain
                )
            seen_chains.add(chain)
            for raw_block, raw_data in _mapping(blocks, "chain blocks").items():
                block = _bounded(raw_block, 1023, "block key")
                if (chain, block) in claimed:
                    raise FormatIRError(
                        "chains repeats logical chain/block %d/%d under another key"
                        % (chain, block)
                    )
                claimed[(chain, block)] = _bounded(raw_data, 0xFFFF, "chain data")
        if claimed != producer_replayed:
            raise FormatIRError("declared chains disagree with producer row replay")
    # XRAY's physical FF replay is narrower than the producer decoder: it
    # starts at row 222 and stops at the first IFF command. A native chain
    # claim may be valid yet insufficient for B3 modeled FF-state equivalence.
    physical_replay_matches_producer = producer_replayed == replay_ff(
        rows, FF_FIRST, FF_LAST
    )
    # ga100-ff-tools also accepts a loader-only dump without producer chain
    # or inferred-option claims. Its planner replays only the fixed FF pool.
    # Keep this exception specific to that loader grammar; a CMPGlitch dump
    # or a declared inferred option map still needs matching producer replay.
    ga100_loader_only = (
        producer == "ga100-ff-tools" and not has_verified_chains and not inferred
    )
    declared_decode_conflicts_with_physical = (
        not physical_replay_matches_producer and not ga100_loader_only
    )
    missing_default = tuple(
        row
        for row in range(FF_FIRST, FF_LAST + 1)
        if row not in rows and row not in unknown
    )
    complete_default = not missing_default and not observed_errors
    native_occupancy_problem = None
    if producer == "ga100-ff-tools" and complete_default:
        # Native ffcard.occupancy() refuses a blank hole, an empty pool, or
        # any occupied bit-5 row. Generic XRAY replay stops at IFF instead;
        # matching a declared chain under that different rule is not B3.
        try:
            _ga100_ff_tools_fingerprint(rows)
        except FormatIRError as exc:
            native_occupancy_problem = str(exc)
    unmapped_inferred = ()
    inferred_checked = bool(inferred) and (
        complete_default
        and native_occupancy_problem is None
        and (has_verified_chains or not missing_record_claims)
    )
    if inferred_checked:
        unmapped_inferred = _validate_public_inferred_options(
            inferred, producer_replayed
        )
    decoded_state_verified = (
        complete_default
        and (has_verified_chains or not missing_record_claims)
        and native_occupancy_problem is None
        and not unmapped_inferred
        and not declared_decode_conflicts_with_physical
    )
    losses = []
    if shadow_only:
        losses.append("shadow-only capture has no physical FF row image")
    if missing_default:
        losses.append(
            "default producer interval 222..487 is incomplete (%d absent rows)"
            % len(missing_default)
        )
    if missing_record_claims and not has_verified_chains:
        losses.append(
            "%d nonzero row(s) lack producer decoded record/chain claims; "
            "raw rows remain available at B2" % len(missing_record_claims)
        )
    if native_occupancy_problem is not None:
        losses.append(
            "ga100-ff-tools native occupancy refuses this FF pool: %s; "
            "raw rows remain available at B2" % native_occupancy_problem
        )
    if not shadow_only and declared_decode_conflicts_with_physical:
        losses.append(
            "captured rows decode outside or beyond the default "
            "physical FF replay; raw rows remain available at B2"
        )
    if unmapped_inferred:
        losses.append(
            "inferred option claim(s) lack a pinned producer map: %s; "
            "raw rows remain available at B2" % ", ".join(unmapped_inferred)
        )
    if not shadow_only and not native_inferred_shape_complete:
        losses.append(
            "inferred_ff_options does not contain the pinned producer's "
            "complete 18-field map; B3 covers only the decoded claims present"
        )
    return DumpIR(
        producer=producer,
        variant="cmpglitch-ga100-ff-tools-dump-vcurrent",
        rows=rows,
        unknown_rows=tuple(sorted(unknown | set(missing_default))),
        original=document,
        roundtrip_levels=_levels(
            source_bytes,
            *(["B2"] if not shadow_only else []),
            *(["B3"] if decoded_state_verified else []),
        ),
        projection_losses=tuple(losses),
        metadata={
            "shadow_only": shadow_only,
            "default_interval_complete": complete_default,
            "read_error_rows": sorted(observed_errors),
            "missing_decoded_record_rows": sorted(missing_record_claims),
            "native_occupancy_verified": (
                None
                if producer != "ga100-ff-tools" or not complete_default
                else native_occupancy_problem is None
            ),
            "producer_decoded_state_verified": decoded_state_verified,
            "producer_chains_match_physical_ff_replay": (
                physical_replay_matches_producer if has_verified_chains else None
            ),
            "native_inferred_option_shape_complete": (
                native_inferred_shape_complete if not shadow_only else None
            ),
            "checked_inferred_option_claims": sorted(
                name for name in inferred if name in _PUBLIC_FF_OPTION_SPECS
            )
            if inferred_checked
            else [],
            "unmapped_inferred_option_claims": list(unmapped_inferred),
        },
        source_bytes=source_bytes,
    )


def parse_pico_console_dump(value, bound=None):
    document, source_bytes = _document_and_bytes(value)
    inferred_bound = document.get("driver_bound") is True or "passes_agree" in document
    if bound is None:
        bound = inferred_bound
    if bool(bound) != inferred_bound:
        raise FormatIRError(
            "console dump variant disagrees with driver_bound/passes_agree"
        )
    if "rows" not in document:
        raise FormatIRError("console dump has no rows mapping")
    rows, unknown = _normalize_rows(
        document["rows"], "pico console rows", allow_unknown_values=True
    )
    declared_count = document.get("row_count")
    if declared_count is not None and _u32(declared_count, "row_count") != len(
        document["rows"]
    ):
        raise FormatIRError("console row_count disagrees with rows container")
    if bound and document.get("passes_agree") is not True:
        raise FormatIRError("bound console dump does not attest passes_agree=true")
    declared_untrusted = document.get("untrusted_rows")
    if declared_untrusted is not None:
        if not isinstance(declared_untrusted, list):
            raise FormatIRError("console untrusted_rows must be a row list")
        untrusted = {
            _row_index(row, "untrusted_rows") for row in declared_untrusted
        }
        if len(untrusted) != len(declared_untrusted):
            raise FormatIRError("console untrusted_rows repeats a row")
    else:
        untrusted = set()
    if "dsov" in document and document["dsov"] is not None:
        _u32(document["dsov"], "console dsov")
    if "read_stable" in document and not isinstance(
        document["read_stable"], bool
    ):
        raise FormatIRError("console read_stable must be boolean")
    if "read_passes" in document:
        _bounded(document["read_passes"], 0xFFFF, "console read_passes")
    if "rows_note" in document and not isinstance(document["rows_note"], str):
        raise FormatIRError("console rows_note must be text")
    absent = set(range(MAIN_ROWS)) - set(rows) - set(unknown)
    losses = []
    if absent:
        losses.append(
            "%d physical rows were not captured; absent rows remain unknown"
            % len(absent)
        )
    if bound:
        losses.append(
            "passes_agree is a producer claim; only one row vector is serialized"
        )
        missing_context = sorted(
            {"dsov", "untrusted_rows", "rows_note"} - set(document)
        )
        if missing_context:
            losses.append(
                "guarded capture omitted %s; IFF tail trust cannot be reconstructed"
                % ", ".join(missing_context)
            )
    else:
        missing_context = []
    # Current console artifacts serialize just one row vector. Its
    # read_stable/passes_agree fields cannot independently attest the second
    # vector, and guarded.py explicitly permits an unreadable IFF tail when
    # DSOV is nonzero. Keep every raw value for lossless import, but refuse
    # the entire FF/IFF interval as an exact-current planning baseline.
    losses.append(
        "console MAIN rows 222..511 are raw observations, not a certified "
        "exact-current FF/IFF planning baseline"
    )
    planning_unknown = set(range(FF_FIRST, MAIN_ROWS))
    return DumpIR(
        producer="pico-ga100vfi-console",
        variant=(
            "pico-console-bound-dump-vcurrent"
            if bound
            else "pico-console-fusedump-vcurrent"
        ),
        rows=rows,
        unknown_rows=tuple(sorted(unknown | absent | untrusted | planning_unknown)),
        original=document,
        roundtrip_levels=_levels(source_bytes, "B2"),
        projection_losses=tuple(losses),
        metadata={
            "bound": bool(bound),
            "serialized_passes": 1,
            "declared_passes_agree": document.get("passes_agree"),
            "declared_read_stable": document.get("read_stable"),
            "declared_read_passes": document.get("read_passes"),
            "declared_untrusted_rows": sorted(untrusted),
            "missing_guarded_context": missing_context,
            "raw_row_values_preserved": True,
            "exact_current_planning_eligible": False,
        },
        source_bytes=source_bytes,
    )


def parse_dump(value, variant):
    if variant == "ffcalc-snapshot-vcurrent":
        return parse_ffcalc_snapshot(value)
    if variant == "cmpglitch-ff-dump-vcurrent":
        return parse_cmpglitch_dump(value, "CMPGlitch")
    if variant == "ga100-ff-tools-dump-vcurrent":
        return parse_cmpglitch_dump(value, "ga100-ff-tools")
    if variant == "pico-console-fusedump-vcurrent":
        return parse_pico_console_dump(value, bound=False)
    if variant == "pico-console-bound-dump-vcurrent":
        return parse_pico_console_dump(value, bound=True)
    raise FormatIRError("unsupported dump variant %r" % variant)


def _require_baseline(baseline, first=FF_FIRST, last=FF_LAST):
    if not isinstance(baseline, DumpIR):
        raise FormatIRError("plan validation requires a typed DumpIR baseline")
    missing = [
        row
        for row in range(first, last + 1)
        if row not in baseline.rows or row in baseline.unknown_rows
    ]
    if missing:
        raise FormatIRError(
            "plan baseline lacks exact rows %d..%d (%d missing; first=%d)"
            % (first, last, len(missing), missing[0])
        )
    return dict(baseline.rows)


def _expected_post_rows(expected_post):
    if expected_post is None:
        return None
    if isinstance(expected_post, DumpIR):
        if not expected_post.complete_main:
            raise FormatIRError("expected post DumpIR is not a complete MAIN image")
        return dict(expected_post.rows)
    rows, unknown = _normalize_rows(expected_post, "expected post")
    if unknown or len(rows) != MAIN_ROWS:
        raise FormatIRError("expected post must contain exact rows 0..511")
    return rows


def _normalize_plan_record(entry, style, label):
    if not isinstance(entry, Mapping):
        raise FormatIRError("%s must be an object" % label)
    row_parser = _ffcalc_row_index if style == "ffcalc" else _row_index
    bounded = _ffcalc_bounded if style == "ffcalc" else _bounded
    word_parser = _ffcalc_u32 if style == "ffcalc" else _u32
    row = row_parser(entry.get("row"), "%s row" % label)
    chain = bounded(entry.get("chain"), 31, "%s chain" % label)
    block = bounded(entry.get("block"), 1023, "%s block" % label)
    if style == "ffcalc":
        before_raw = entry.get("old")
        after_raw = entry.get("new")
        encoded_raw = entry.get("record")
    elif style in ("cmpglitch", "ga100-ff-tools"):
        before_raw = entry.get("old_data")
        after_raw = entry.get("new_data")
        encoded_raw = entry.get("encoded")
    elif style == "dstoro":
        before_raw = entry.get("old")
        after_raw = entry.get("new")
        encoded_raw = entry.get("record")
    else:
        raise FormatIRError("unknown record style")
    before = (
        None if before_raw is None else bounded(before_raw, 0xFFFF, "%s old" % label)
    )
    after = bounded(after_raw, 0xFFFF, "%s new" % label)
    encoded = word_parser(encoded_raw, "%s encoded" % label)
    expected = _encode_record(chain, block, after)
    if encoded != expected:
        raise FormatIRError(
            "%s encoding mismatch: got 0x%08x expected 0x%08x"
            % (label, encoded, expected)
        )
    return PlanRecord(row, chain, block, before, after, encoded)


def _replay_plan_records(base_rows, records, first=FF_FIRST, last=FF_LAST):
    post = dict(base_rows)
    baseline_state = replay_ff(base_rows, first, last)
    physical_end = next(
        (
            row
            for row in range(first, last + 1)
            if base_rows.get(row, 0) != 0xFFFFFFFF and base_rows.get(row, 0) & 0x20
        ),
        last + 1,
    )
    seen = set()
    previous_row = first - 1
    for record in records:
        if not first <= record.row < physical_end:
            raise FormatIRError(
                "plan row %d is outside the physical FF interval %d..%d"
                % (record.row, first, physical_end - 1)
            )
        if record.row in seen:
            raise FormatIRError("plan repeats target row %d" % record.row)
        seen.add(record.row)
        if record.row <= previous_row:
            raise FormatIRError(
                "plan FF rows are not in ascending physical replay order"
            )
        previous_row = record.row
        if base_rows.get(record.row) != 0:
            raise FormatIRError("plan target row %d is not blank" % record.row)
        current = baseline_state.get((record.chain, record.block), 0)
        if record.before is not None and record.before != current:
            raise FormatIRError(
                "row %d planned old 0x%04x differs from replayed 0x%04x"
                % (record.row, record.before, current)
            )
        post[record.row] = record.encoded
        baseline_state[(record.chain, record.block)] = record.after
    return post


_FFCALC_COLUMN_SPECS = {
    # Producer-format coordinates at ffcalc 30f46ff. These describe what its
    # plan encodes; parsing them does not establish physical safety or authority.
    "col_fp64": ("OPT_SM_SPEED_SELECT_DP_CONTROL", (6, 7), 27),
    "col_ecc": ("OPT_ECC_EN", (6, 7), 28),
    "col_row_remap": ("OPT_ROW_REMAPPER_EN", (48, 49), 5),
}


# Producer-format field positions pinned to cmp170hx-ffcalc 30f46ff663fe6d6.
# This table describes that producer's declared target grammar, not a GA100
# physical qualification or an authorization to change these fields.
_FFCALC_TARGET_FIELDS = {
    "fbio_disable": (1, 83, 24),
    "fbpa_disable": (1, 107, 24),
    "gpc_disable": (1, 131, 8),
    "pes_disable": (1, 251, 24),
    "fbp_disable": (1, 307, 12),
    "rop_l2_disable": (1, 319, 24),
    "nvlink_disable": (1, 368, 3),
    "sys_pipe_disable": (1, 372, 8),
    "nvdec_disable": (1, 139, 5),
    "nvjpg_ofa_disable_bit146": (1, 146, 1),
    "nvjpg_ofa_disable_bit371": (1, 371, 1),
    "pcie_devida": (2, 593, 16),
    "pcie_devidb": (2, 609, 16),
    "disable_gen3_speed_bit1": (2, 625, 1),
    "disable_gen3_speed_bit9": (2, 633, 1),
    "pcie_magic_gen4_dis": (2, 755, 1),
    "pcie_boot_gen23_dis": (2, 790, 1),
    "pcie_boot_gen3_dis": (2, 791, 1),
    "magic_d": (2, 730, 32),
    "rate_select": (2, 1248, 24),
}
for _ffcalc_gpc in range(8):
    _FFCALC_TARGET_FIELDS["tpc_gpc%d_disable" % _ffcalc_gpc] = (
        1,
        187 + 8 * _ffcalc_gpc,
        8,
    )
    _FFCALC_TARGET_FIELDS["tpc_reconfig_gpc%d" % _ffcalc_gpc] = (
        1,
        392 + 8 * _ffcalc_gpc,
        8,
    )


_FFCALC_OPT_IN_FIELDS = frozenset(
    {
        *("tpc_reconfig_gpc%d" % index for index in range(8)),
        "nvdec_disable",
        "nvjpg_ofa_disable_bit146",
        "nvjpg_ofa_disable_bit371",
        "pcie_devida",
        "pcie_devidb",
        "magic_d",
        "rate_select",
    }
)


def _ffcalc_fb_disable_consistent(decoded):
    """Mirror the pinned producer's four-word FBP-disable shape check."""
    reference = decoded["fbp_disable"] & 0xFFF
    for name in ("fbpa_disable", "fbio_disable", "rop_l2_disable"):
        word = decoded[name]
        folded = 0
        half = 0
        for fbp in range(12):
            pair = (word >> (2 * fbp)) & 3
            if pair == 3:
                folded |= 1 << fbp
            elif pair in (1, 2):
                half |= 1 << fbp
        if folded != reference or half:
            return False
    return True


def _ffcalc_declared_target_evidence(plan):
    """Independently compare producer declarations with the replayed FF state.

    A target can remain pending in a producer plan, so a mismatch is a named
    loss instead of a claim that the source container is malformed. The
    complete physical post-image and this field-level report stay separate.
    """
    state = replay_ff(plan.post_rows, FF_FIRST, FF_LAST)
    baseline_state = replay_ff(plan.base_rows, FF_FIRST, FF_LAST)
    before_fields = {
        name: _extract_ff_bits(baseline_state, *specification)
        for name, specification in _FFCALC_TARGET_FIELDS.items()
    }
    after_fields = {
        name: _extract_ff_bits(state, *specification)
        for name, specification in _FFCALC_TARGET_FIELDS.items()
    }
    targets = plan.original["targets"]
    reports: dict[str, dict[str, Any]] = {}
    unknown_targets = []
    pending_targets = []
    contradicted_targets = []
    named_by_record = {
        name for entry in plan.original["burn"] for name in entry["fields"]
    }
    for name in sorted(targets):
        specification = _FFCALC_TARGET_FIELDS.get(name)
        if specification is None:
            unknown_targets.append(name)
            reports[name] = {"status": "UNKNOWN_PRODUCER_FIELD"}
            continue
        expected = _ffcalc_u32(targets[name], "ffcalc target %s" % name)
        actual = after_fields[name]
        before = before_fields[name]
        match = actual == expected
        if match:
            target_status = "MATCH"
        elif actual != before or name in named_by_record:
            target_status = "CONTRADICTED"
            contradicted_targets.append(name)
        else:
            target_status = "PENDING"
            pending_targets.append(name)
        reports[name] = {
            "status": target_status,
            "expected": "0x%X" % expected,
            "replayed": "0x%X" % actual,
            "baseline": "0x%X" % before,
            "chain": specification[0],
            "bit": specification[1],
            "width": specification[2],
        }
    if contradicted_targets:
        raise FormatIRError(
            "ffcalc native simulation rejects contradicted declared targets: %s"
            % ", ".join(contradicted_targets)
        )
    collateral = [
        name
        for name in _FFCALC_TARGET_FIELDS
        if name not in _FFCALC_OPT_IN_FIELDS
        and name not in named_by_record
        and name not in targets
        and before_fields[name] != after_fields[name]
    ]
    if collateral:
        raise FormatIRError(
            "ffcalc native simulation rejects collateral field changes: %s"
            % ", ".join(collateral)
        )
    fb_before_consistent = _ffcalc_fb_disable_consistent(before_fields)
    fb_after_consistent = _ffcalc_fb_disable_consistent(after_fields)
    if fb_before_consistent and not fb_after_consistent:
        raise FormatIRError(
            "ffcalc native simulation rejects inconsistent FB disable geometry"
        )
    unbound_attributions = []
    for index, (record, source) in enumerate(zip(plan.records, plan.original["burn"])):
        names = source["fields"]
        if not names:
            unbound_attributions.append("burn[%d]:no field" % index)
        for name in names:
            specification = _FFCALC_TARGET_FIELDS.get(name)
            if specification is None:
                unbound_attributions.append("burn[%d]:%s unknown" % (index, name))
                continue
            chain, bit, width = specification
            touched_mask = sum(
                1 << (position % 16)
                for position in range(bit, bit + width)
                if position // 16 == record.block
            )
            if (
                chain != record.chain
                or not touched_mask
                or not (touched_mask & (record.before ^ record.after))
            ):
                unbound_attributions.append(
                    "burn[%d]:%s has no changed bit" % (index, name)
                )
    losses = []
    if unknown_targets:
        losses.append(
            "ffcalc target names absent from pinned field registry: %s"
            % ", ".join(unknown_targets)
        )
    if pending_targets:
        losses.append(
            "ffcalc declared targets remain pending after FF replay: %s"
            % ", ".join(pending_targets)
        )
    if unbound_attributions:
        losses.append(
            "ffcalc record field attribution is unbound: %s"
            % ", ".join(unbound_attributions)
        )
    validation = {
        "pinned_target_registry_revision": "30f46ff663fe6d631a70b42d0399926aab06b943",
        "declared_target_values_verified": bool(targets)
        and not unknown_targets
        and not pending_targets,
        "declared_record_field_overlap_verified": bool(plan.records)
        and not unbound_attributions,
        "emitter_field_list_complete_verified": False,
        "declared_target_values": reports,
        "unknown_declared_targets": tuple(unknown_targets),
        "pending_declared_targets": tuple(pending_targets),
        "contradicted_declared_targets": (),
        "non_opt_in_collateral_fields": (),
        "fb_disable_consistent_before": fb_before_consistent,
        "fb_disable_consistent_after": fb_after_consistent,
        "unbound_record_fields": tuple(unbound_attributions),
    }
    return validation, tuple(losses)


def _parse_ffcalc_columns(value, base_rows):
    if not isinstance(value, list):
        raise FormatIRError("ffcalc column must be a list")
    writes = []
    state = dict(base_rows)
    groups: dict[str, set[int]] = {}
    for index, entry in enumerate(value):
        label = "ffcalc column[%d]" % index
        if not isinstance(entry, Mapping):
            raise FormatIRError("%s must be an object" % label)
        group = entry.get("group")
        if not isinstance(group, str) or group not in _FFCALC_COLUMN_SPECS:
            raise FormatIRError("%s has unsupported column group %r" % (label, group))
        expected_name, allowed_rows, expected_bit = _FFCALC_COLUMN_SPECS[group]
        row = _ffcalc_row_index(entry.get("row"), "%s row" % label)
        bit = _ffcalc_bounded(entry.get("bit"), 31, "%s bit" % label)
        mask = _ffcalc_u32(entry.get("delta_mask"), "%s delta_mask" % label)
        before = _ffcalc_u32(entry.get("before"), "%s before" % label)
        after = _ffcalc_u32(entry.get("after"), "%s after" % label)
        if (
            row not in allowed_rows
            or bit != expected_bit
            or entry.get("name") != expected_name
        ):
            raise FormatIRError("%s disagrees with known group coordinates" % label)
        if mask != 1 << bit or before & mask or after != before | mask:
            raise FormatIRError("%s is not a single unset-to-set bit delta" % label)
        if row not in state:
            raise FormatIRError("%s lacks a captured factory row" % label)
        if row in groups.setdefault(group, set()):
            raise FormatIRError("%s repeats a redundant column row" % label)
        if state[row] != before:
            raise FormatIRError("%s before differs from prior physical state" % label)
        groups[group].add(row)
        state[row] = after
        writes.append(PlanColumn(group, expected_name, row, bit, mask, before, after))
    for group, written_rows in groups.items():
        _name, allowed_rows, bit = _FFCALC_COLUMN_SPECS[group]
        if any(row not in base_rows for row in allowed_rows):
            raise FormatIRError(
                "ffcalc column group %s lacks a redundant factory row" % group
            )
        original_bits = tuple((base_rows[row] >> bit) & 1 for row in allowed_rows)
        if original_bits != (0, 0) or written_rows != set(allowed_rows):
            raise FormatIRError(
                "ffcalc column group %s is not a complete blank redundancy pair" % group
            )
        if group == "col_fp64" and any(
            ((base_rows[row] >> 26) & 1) == 0 for row in allowed_rows
        ):
            raise FormatIRError("ffcalc col_fp64 lacks its baseline DP select")
        if group == "col_ecc" and any(
            (base_rows[row] >> 29) & 1 for row in allowed_rows
        ):
            raise FormatIRError("ffcalc col_ecc conflicts with ECC control")
    return tuple(writes)


def _finish_plan(
    producer,
    variant,
    document,
    source_bytes,
    records,
    base_rows,
    expected_post,
    losses,
    extra_validation=None,
    *,
    column_writes=(),
    incomplete=(),
    ff_last=FF_LAST,
    unsupported_operation_grammar=False,
    unknown_operation_grammar=False,
):
    post = _replay_plan_records(base_rows, records, FF_FIRST, ff_last)
    for write in column_writes:
        post[write.row] = write.after
    expected = _expected_post_rows(expected_post)
    levels = list(
        _levels(source_bytes, *(() if unknown_operation_grammar else ("B3",)))
    )
    complete_match = None
    if expected is not None:
        missing_base = set(range(MAIN_ROWS)) - set(post)
        if missing_base:
            raise FormatIRError(
                "B4 comparison requires complete baseline MAIN; missing %d rows"
                % len(missing_base)
            )
        complete_match = post == expected
        if not complete_match:
            differing = [row for row in range(MAIN_ROWS) if post[row] != expected[row]]
            raise FormatIRError(
                "independent plan replay differs from expected post image at row(s) %s"
                % differing[:16]
            )
        losses = tuple(
            loss
            for loss in losses
            if loss != "complete expected physical post-image was not supplied"
        )
        if (
            not incomplete
            and not unsupported_operation_grammar
            and not unknown_operation_grammar
        ):
            levels.append("B4")
    validation = {
        "record_encoding": True,
        "unique_blank_rows": True,
        "baseline_old_values": True,
        "ordered_replay": True,
        "complete_expected_post_match": complete_match,
        "producer_declared_incomplete": bool(incomplete),
        "unsupported_operation_grammar": bool(unsupported_operation_grammar),
        "unknown_operation_grammar": bool(unknown_operation_grammar),
        "valid_signature_implies_authority": False,
    }
    if extra_validation:
        validation.update(extra_validation)
    return PlanIR(
        producer=producer,
        variant=variant,
        records=tuple(records),
        base_rows=base_rows,
        post_rows=post,
        original=document,
        roundtrip_levels=tuple(dict.fromkeys(levels)),
        projection_losses=tuple(losses),
        validation=validation,
        source_bytes=source_bytes,
        column_writes=tuple(column_writes),
    )


def _unrecognized_plan_members(document, top_keys, entry_keys, object_keys=None):
    """Find members whose effects are absent from a pinned producer grammar.

    Keep the original container at B0/B1. A future operation can be encoded
    under a new member, so replay of only today's known operations cannot
    establish complete B3 or B4 semantics for that artifact.
    """
    unknown = [str(key) for key in set(document) - set(top_keys)]
    for array_name, allowed in entry_keys.items():
        entries = document.get(array_name)
        if array_name in document and not isinstance(entries, list):
            unknown.append("%s (non-array)" % array_name)
        elif isinstance(entries, list):
            for index, entry in enumerate(entries):
                if isinstance(entry, Mapping):
                    unknown.extend(
                        "%s[%d].%s" % (array_name, index, key)
                        for key in set(entry) - set(allowed)
                    )
    for object_name, allowed in (object_keys or {}).items():
        obj = document
        present = True
        for component in object_name.split("."):
            if not isinstance(obj, Mapping) or component not in obj:
                present = False
                break
            obj = obj[component]
        if present and not isinstance(obj, Mapping):
            unknown.append("%s (non-object)" % object_name)
        elif present:
            unknown.extend(
                "%s.%s" % (object_name, key) for key in set(obj) - set(allowed)
            )
    return tuple(sorted(unknown))


def parse_ffcalc_plan(value, baseline, expected_post=None):
    document, source_bytes = _document_and_bytes(value)
    records_value = document.get("burn")
    if not isinstance(records_value, list):
        raise FormatIRError("ffcalc plan burn must be a list")
    base_rows = _require_baseline(baseline)
    # ffcalc 30f46ff replays every nonzero word in its complete FF interval
    # through ffrecord.decode(), which rejects bit 5 (including 0xffffffff).
    # The shared XRAY replay stops at an IFF command for other producers, so
    # using it here without this gate could falsely grant ffcalc B4 parity.
    non_ff_rows = [row for row in range(FF_FIRST, FF_LAST + 1) if base_rows[row] & 0x20]
    if non_ff_rows:
        raise FormatIRError(
            "ffcalc native FF replay rejects IFF-bit row(s) in its "
            "222..487 interval: %s" % non_ff_rows[:16]
        )
    bound_identity = {}
    for name in ("uuid", "fingerprint"):
        planned = document.get(name)
        observed = baseline.original.get(name)
        if planned is not None and not isinstance(planned, str):
            raise FormatIRError("ffcalc plan %s must be a string or null" % name)
        if observed is not None and not isinstance(observed, str):
            raise FormatIRError("ffcalc baseline %s must be a string or null" % name)
        if planned and observed and planned != observed:
            raise FormatIRError("ffcalc plan %s does not match baseline" % name)
        bound_identity[name] = bool(planned and observed and planned == observed)
    records = [
        _normalize_plan_record(entry, "ffcalc", "ffcalc burn[%d]" % index)
        for index, entry in enumerate(records_value)
    ]
    if any(record.before is None for record in records):
        raise FormatIRError("ffcalc records require old values")
    if len({(record.chain, record.block) for record in records}) != len(records):
        raise FormatIRError(
            "ffcalc native simulation does not accept a repeated chain/block"
        )
    for index, entry in enumerate(records_value):
        fields = entry.get("fields")
        if not isinstance(fields, list) or any(
            not isinstance(item, str) for item in fields
        ):
            raise FormatIRError("ffcalc burn[%d].fields must be a string list" % index)
    targets = document.get("targets")
    if not isinstance(targets, Mapping):
        raise FormatIRError("ffcalc plan targets must be an object")
    for name, raw in targets.items():
        if not isinstance(name, str) or not name:
            raise FormatIRError("ffcalc target name is invalid")
        _ffcalc_u32(raw, "ffcalc target %s" % name)
    columns = _parse_ffcalc_columns(document.get("column") or [], base_rows)
    incomplete = document.get("incomplete", [])
    if incomplete is None:
        incomplete = []
    if not isinstance(incomplete, list) or any(
        not isinstance(item, str) or not item.strip() for item in incomplete
    ):
        raise FormatIRError("ffcalc incomplete must be a nonblank string list")
    losses = [
        "complete expected physical post-image was not supplied",
        "logical target field registry was not supplied",
    ]
    if not all(bound_identity.values()):
        losses.append("ffcalc uuid/fingerprint are not both bound to the baseline")
    if incomplete:
        losses.append(
            "producer declared incomplete families: %s" % "; ".join(incomplete)
        )
    has_reconfig = any(
        record.chain == 1 and record.block in FFCALC_RECONFIG_BLOCKS
        for record in records
    )
    if has_reconfig:
        losses.append(
            "ffcalc RECONFIG card-specific readout eligibility was not "
            "independently re-derived; physical row replay is inspect-only"
        )
    unrecognized = _unrecognized_plan_members(
        document,
        {
            "sku",
            "source",
            "uuid",
            "fingerprint",
            "burn",
            "column",
            "targets",
            "analysis",
            "warnings",
            "incomplete",
        },
        {
            "burn": {"row", "chain", "block", "old", "new", "record", "fields"},
            "column": {"group", "name", "row", "bit", "delta_mask", "before", "after"},
        },
        {
            "analysis": {
                "usable_fbp",
                "fb_gib",
                "fb_declared_fbp",
                "fb_phantom_fbp",
                "fb_words",
                "sm_count",
                "sm_per_gpc",
                "media",
                "reconfig",
                "nvlink_ok",
                "pcie_gen4_ok",
                "hard",
            },
            "analysis.fb_words": {
                "consistent",
                "disagrees",
                "mismatch",
                "missing",
                "reference",
                "sets",
            },
            "analysis.hard": {
                "beyond",
                "ceiling_fbp",
                "ceiling_gib",
                "dead",
                "ff_headroom_gib",
                "located",
                "read",
                "records",
                "rir",
            },
            "analysis.hard.dead": {
                "anomalous",
                "consistent",
                "list",
                "mask",
                "mismatch",
                "sources",
            },
            "analysis.hard.rir": {"free", "known", "text"},
            "analysis.media": {"display", "engines", "mig", "sw_override"},
            "analysis.media.display": {"disp_head", "read", "status"},
            "analysis.media.mig": {"after", "defective", "now", "read"},
            "analysis.media.sw_override": {"dead", "dsov", "en", "read"},
            "analysis.reconfig": {
                "asked",
                "blocks",
                "closes",
                "counts",
                "gpc",
                "gpc_off_after",
                "gpc_off_now",
                "keys",
                "override_armed",
                "read",
                "reason",
                "sm_after",
                "sm_gain",
                "sm_now",
                "sm_partial",
                "unassigned",
                "window",
            },
        },
    )
    if unrecognized:
        losses.append("unrecognized ffcalc plan members: %s" % ", ".join(unrecognized))
    result = _finish_plan(
        "cmp170hx-ffcalc",
        "ffcalc-plan-vcurrent",
        document,
        source_bytes,
        records,
        base_rows,
        expected_post,
        tuple(losses),
        {
            "identity_binding": all(bound_identity.values()),
            "targets_syntax": True,
            "column_static": True,
            "column_pair_complete": True,
            "reconfig_record_present": has_reconfig,
            "reconfig_card_specific_eligibility_checked": False,
            "unrecognized_plan_members": unrecognized,
        },
        column_writes=columns,
        incomplete=tuple(incomplete),
        unsupported_operation_grammar=has_reconfig or bool(unrecognized),
        unknown_operation_grammar=bool(unrecognized),
    )
    target_validation, target_losses = _ffcalc_declared_target_evidence(result)
    return replace(
        result,
        validation={**result.validation, **target_validation},
        projection_losses=result.projection_losses + target_losses,
    )


def parse_cmpglitch_plan(value, baseline, expected_post=None):
    document, source_bytes = _document_and_bytes(value)
    mode = document.get("mode")
    if not isinstance(mode, str) or not mode:
        raise FormatIRError("CMPGlitch plan mode must be a nonempty string")
    records_value = document.get("records")
    if not isinstance(records_value, list):
        raise FormatIRError("CMPGlitch plan records must be a list")
    base_rows = _require_baseline(baseline)
    records = [
        _normalize_plan_record(entry, "cmpglitch", "CMPGlitch records[%d]" % index)
        for index, entry in enumerate(records_value)
    ]
    if mode != "noop" and any(record.before is None for record in records):
        raise FormatIRError("non-noop CMPGlitch records require old_data")
    # A no-op record may omit old_data, but its after value must equal replay.
    state = replay_ff(base_rows)
    for record in records:
        current = state.get((record.chain, record.block), 0)
        if record.before is None and mode == "noop" and record.after != current:
            raise FormatIRError("CMPGlitch no-op record changes decoded state")
        state[(record.chain, record.block)] = record.after
    unrecognized = _unrecognized_plan_members(
        document,
        {"mode", "verified", "defects_source", "word_changes", "records"},
        {
            "records": {
                "row",
                "chain",
                "block",
                "old_data",
                "new_data",
                "encoded",
                "noop",
            },
            "word_changes": {"word", "chain", "bits", "current", "target"},
        },
    )
    losses = [
        "complete expected physical post-image was not supplied",
        "mode-specific logical targets were not independently supplied",
    ]
    if unrecognized:
        losses.append(
            "unrecognized CMPGlitch plan members: %s" % ", ".join(unrecognized)
        )
    result = _finish_plan(
        "CMPGlitch",
        "cmpglitch-plan-v1",
        document,
        source_bytes,
        records,
        base_rows,
        expected_post,
        tuple(losses),
        {"mode": mode, "unrecognized_plan_members": unrecognized},
        unsupported_operation_grammar=bool(unrecognized),
        unknown_operation_grammar=bool(unrecognized),
    )
    # The pinned ff_derive.py producer has only --noop and ordinary unlock
    # output.  Defer this producer-shape check until after physical replay so
    # malformed baselines and occupied/IFF target rows keep their more precise
    # refusal diagnostics.  A matching synthetic post image must not make an
    # invented mode or a multi-record mechanism test look native.
    if mode not in ("noop", "unlock"):
        raise FormatIRError("unsupported CMPGlitch native mode %r" % mode)
    if mode == "noop" and (
        len(records) != 1 or (records[0].chain, records[0].block) != (1, 7)
    ):
        raise FormatIRError("CMPGlitch native noop requires one Chain-1 Block-7 record")
    return result


def _ga100_ff_tools_fingerprint(rows):
    used = [row for row in range(FF_FIRST, FF_LAST + 1) if rows[row]]
    if not used:
        raise FormatIRError("ga100-ff-tools baseline has no FF records")
    last = used[-1]
    holes = [row for row in range(FF_FIRST, last) if rows[row] == 0]
    if holes:
        raise FormatIRError("ga100-ff-tools baseline has holes before last record")
    iff = [row for row in used if rows[row] & 0x20]
    if iff:
        raise FormatIRError("ga100-ff-tools baseline contains IFF rows")
    text = ",".join("0x%08X" % rows[row] for row in range(FF_FIRST, last + 1))
    return last, hashlib.sha256(text.encode("ascii")).hexdigest()[:16]


GA100_FF_TOOLS_MODE_ORDER = {
    # planner/ffcard.py at 594e83d: PLAN_ORDER and derive() assignments.
    "noop": 0,
    "sm_hbm": 1,
    "pcie_gen3_gen4": 2,
    "nvlink": 3,
}

# These are producer grammar constraints from pinned ffcard.py, not a GA100
# field map or evidence that the requested feature effect will occur.
GA100_FF_TOOLS_FORBIDDEN = frozenset({(2, 37), (2, 38)})
GA100_FF_TOOLS_SM_HBM_FIELDS = (
    ("OPT_FBIO_DISABLE", 1, 83, 106),
    ("OPT_FBPA_DISABLE", 1, 107, 130),
    ("OPT_GPC_DISABLE", 1, 131, 138),
    ("OPT_PES_DISABLE", 1, 251, 274),
    ("OPT_FBP_DISABLE", 1, 307, 318),
    ("OPT_ROP_L2_DISABLE", 1, 319, 342),
) + tuple(
    ("OPT_TPC_DISABLE_GPC%d" % index, 1, 187 + 8 * index, 194 + 8 * index)
    for index in range(8)
)
GA100_FF_TOOLS_NVLINK_FIELDS = (("OPT_NVLINK_DISABLE", 1, 368, 370),)
GA100_FF_TOOLS_UNCHANGED_FIELDS = (
    ("OPT_SYS_PIPE_DISABLE", 1, 372, 379),
    ("OPT_PCIE_DEVIDA", 2, 593, 608),
    ("OPT_PCIE_DEVIDB", 2, 609, 624),
)
GA100_FF_TOOLS_SM_HBM_RANGES = tuple(
    (lo, hi) for _, _, lo, hi in GA100_FF_TOOLS_SM_HBM_FIELDS
)
GA100_FF_TOOLS_NVLINK_RANGES = tuple(
    (lo, hi) for _, _, lo, hi in GA100_FF_TOOLS_NVLINK_FIELDS
)
GA100_FF_TOOLS_PCIE = (
    (2, 39, 0x0782, 0x0580),
    (2, 49, 0x00E4, 0x0024),
    (2, 47, 0x0059, 0x0000),
    (2, 46, 0xA000, 0x8000),
)
GA100_FF_TOOLS_PCIE_EXPECT_REGISTERS = {
    "DISABLE_GEN3_SPEED 0x820250": "0x00000000",
    "BOOT_GEN23_DISABLE 0x82057C": "0x00000000",
    "BOOT_GEN3_DISABLE 0x820580": "0x00000000",
    "PCIE_MAGIC_BITS_D 0x820520": "0x00200000",
}


def _ga100_ff_tools_extract(chains, chain, lo, hi):
    """Reproduce pinned ffcard.extract() for a bounded declared field."""
    value = 0
    for offset, position in enumerate(range(lo, hi + 1)):
        value |= (
            (chains.get((chain, position // 16), 0) >> (position % 16)) & 1
        ) << offset
    return value


def _ga100_ff_tools_field_masks(ranges):
    masks: dict[int, int] = {}
    for first, last in ranges:
        for bit_index in range(first, last + 1):
            block, bit = divmod(bit_index, 16)
            masks[block] = masks.get(block, 0) | (1 << bit)
    return masks


GA100_FF_TOOLS_SM_HBM_MASKS = _ga100_ff_tools_field_masks(GA100_FF_TOOLS_SM_HBM_RANGES)
GA100_FF_TOOLS_NVLINK_MASKS = _ga100_ff_tools_field_masks(GA100_FF_TOOLS_NVLINK_RANGES)


def _validate_ga100_ff_tools_mode_shape(mode, records):
    if any(
        (record.chain, record.block) in GA100_FF_TOOLS_FORBIDDEN for record in records
    ):
        raise FormatIRError(
            "ga100-ff-tools producer forbids device-ID blocks 2/37 and 2/38"
        )
    if mode == "noop":
        return
    if mode == "pcie_gen3_gen4":
        actual = tuple(
            (record.chain, record.block, record.before, record.after)
            for record in records
        )
        if actual != GA100_FF_TOOLS_PCIE:
            raise FormatIRError(
                "ga100-ff-tools PCIe mode differs from pinned four-record sequence"
            )
        return
    masks = (
        GA100_FF_TOOLS_SM_HBM_MASKS if mode == "sm_hbm" else GA100_FF_TOOLS_NVLINK_MASKS
    )
    previous_block = -1
    for record in records:
        mask = masks.get(record.block, 0) if record.chain == 1 else 0
        if mask == 0:
            raise FormatIRError(
                "ga100-ff-tools %s mode has non-native chain/block %d/%d"
                % (mode, record.chain, record.block)
            )
        if record.block <= previous_block:
            raise FormatIRError(
                "ga100-ff-tools %s mode blocks are not unique and ascending" % mode
            )
        if record.before == record.after or (record.before ^ record.after) & ~mask:
            raise FormatIRError(
                "ga100-ff-tools %s mode changes no field or bits outside its field"
                % mode
            )
        previous_block = record.block


def parse_ga100_ff_tools_plan(value, baseline, expected_post=None):
    document, source_bytes = _document_and_bytes(value)
    records_value = document.get("records")
    if not isinstance(records_value, list):
        raise FormatIRError("ga100-ff-tools plan records must be a list")
    base_rows = _require_baseline(baseline)
    baseline_claim = _mapping(document.get("baseline"), "ga100-ff-tools baseline")
    last, fingerprint = _ga100_ff_tools_fingerprint(base_rows)
    if _u32(baseline_claim.get("last_row"), "baseline.last_row") != last:
        raise FormatIRError("ga100-ff-tools baseline last_row mismatch")
    if baseline_claim.get("fingerprint") != fingerprint:
        raise FormatIRError("ga100-ff-tools baseline fingerprint mismatch")
    order = _u32(document.get("order"), "ga100-ff-tools order")
    mode = document.get("mode")
    if (
        not isinstance(mode, str)
        or mode not in GA100_FF_TOOLS_MODE_ORDER
        or order != GA100_FF_TOOLS_MODE_ORDER[mode]
    ):
        raise FormatIRError("ga100-ff-tools mode/order differs from pinned producer")
    records = [
        _normalize_plan_record(
            entry, "ga100-ff-tools", "ga100-ff-tools records[%d]" % index
        )
        for index, entry in enumerate(records_value)
    ]
    if not records:
        raise FormatIRError("ga100-ff-tools producer omits empty mode plans")
    if [record.row for record in records] != list(
        range(records[0].row, records[0].row + len(records))
    ):
        raise FormatIRError("ga100-ff-tools producer assigns contiguous rows per mode")
    if any(record.before is None for record in records):
        raise FormatIRError("ga100-ff-tools records require old_data")
    if mode == "noop" and (
        len(records) != 1
        or (records[0].chain, records[0].block) != (1, 7)
        or records[0].before != records[0].after
    ):
        raise FormatIRError("ga100-ff-tools noop must repeat chain 1 block 7 unchanged")
    if mode == "noop" and (1, 7) not in replay_ff(base_rows):
        # Native derive() reads chains[1][7] when constructing its noop.
        # An absent block is not equivalent to a present block holding zero.
        raise FormatIRError("ga100-ff-tools noop requires an existing chain 1 block 7")
    _validate_ga100_ff_tools_mode_shape(mode, records)
    if any(record.row <= last for record in records):
        raise FormatIRError(
            "ga100-ff-tools plan record is not after the occupied prefix"
        )
    base_chains = replay_ff(base_rows)
    post_chains = dict(base_chains)
    for record in records:
        post_chains[(record.chain, record.block)] = record.after

    losses = [
        "complete expected physical post-image was not supplied",
        "native defect targets and feature effects were not independently validated",
    ]
    declared_encoding_exact = True
    unchanged = _mapping(document.get("unchanged_fields", {}), "unchanged_fields")
    unchanged_spec = {
        name: (chain, lo, hi) for name, chain, lo, hi in GA100_FF_TOOLS_UNCHANGED_FIELDS
    }
    for name, raw in unchanged.items():
        if name not in unchanged_spec:
            raise FormatIRError("ga100-ff-tools has unknown unchanged field %s" % name)
        chain, lo, hi = unchanged_spec[name]
        actual = _ga100_ff_tools_extract(base_chains, chain, lo, hi)
        if _u32(raw, "unchanged field %s" % name) != actual:
            raise FormatIRError(
                "ga100-ff-tools unchanged field %s differs from baseline" % name
            )
        if type(raw) is not str or raw != "0x%X" % actual:
            declared_encoding_exact = False
    unchanged_complete = set(unchanged) == set(unchanged_spec)
    if not unchanged_complete:
        losses.append("native unchanged_fields declaration is incomplete")

    expected_fields_complete = False
    if mode in ("sm_hbm", "nvlink"):
        field_spec = {
            name: (chain, lo, hi)
            for name, chain, lo, hi in (
                GA100_FF_TOOLS_SM_HBM_FIELDS
                if mode == "sm_hbm"
                else GA100_FF_TOOLS_NVLINK_FIELDS
            )
        }
        claims = _mapping(document.get("expect_fields", {}), "expect_fields")
        for name, raw in claims.items():
            if name not in field_spec:
                raise FormatIRError(
                    "ga100-ff-tools has unknown expected field %s" % name
                )
            chain, lo, hi = field_spec[name]
            actual = _ga100_ff_tools_extract(post_chains, chain, lo, hi)
            if _u32(raw, "expected field %s" % name) != actual:
                raise FormatIRError(
                    "ga100-ff-tools expected field %s differs from post-state" % name
                )
            if type(raw) is not str or raw != "0x%X" % actual:
                declared_encoding_exact = False
        expected_fields_complete = set(claims) == set(field_spec)
        if not expected_fields_complete:
            losses.append("native expect_fields declaration is incomplete")
    elif "expect_fields" in document:
        raise FormatIRError("ga100-ff-tools mode has no native expect_fields")

    expected_pcie_literals = False
    if mode == "pcie_gen3_gen4":
        if "expect_registers" in document:
            claimed_registers = _mapping(
                document["expect_registers"], "expect_registers"
            )
            if dict(claimed_registers) != GA100_FF_TOOLS_PCIE_EXPECT_REGISTERS:
                raise FormatIRError(
                    "ga100-ff-tools PCIe expected-register declaration differs "
                    "from pinned producer"
                )
            expected_pcie_literals = True
        else:
            losses.append("native expect_registers declaration is absent")
    elif "expect_registers" in document:
        raise FormatIRError("ga100-ff-tools mode has no native expect_registers")

    sets_bits_complete = True
    for index, (entry, record) in enumerate(zip(records_value, records)):
        expected_set = record.after & ~record.before
        if "sets_bits" in entry:
            raw_set = entry["sets_bits"]
            if (
                not expected_set
                or _u32(raw_set, "records[%d].sets_bits" % index) != expected_set
            ):
                raise FormatIRError(
                    "ga100-ff-tools records[%d].sets_bits differs from bit delta"
                    % index
                )
            if type(raw_set) is not str or raw_set != "0x%04X" % expected_set:
                declared_encoding_exact = False
        elif expected_set:
            sets_bits_complete = False
    if not sets_bits_complete:
        losses.append("native sets_bits declaration is incomplete")
    if not unchanged_complete or not sets_bits_complete:
        declared_encoding_exact = False
    if mode in ("sm_hbm", "nvlink") and not expected_fields_complete:
        declared_encoding_exact = False
    if mode == "pcie_gen3_gen4" and not expected_pcie_literals:
        declared_encoding_exact = False
    if not declared_encoding_exact:
        losses.append(
            "native expect/unchanged/sets_bits declaration encoding or coverage "
            "is not exact to the pinned emitter"
        )
    unrecognized = _unrecognized_plan_members(
        document,
        {
            "mode",
            "records",
            "card",
            "order",
            "source_dump",
            "source_defects",
            "baseline",
            "unchanged_fields",
            "expect_fields",
            "expect_registers",
        },
        {
            "records": {
                "row",
                "chain",
                "block",
                "old_data",
                "new_data",
                "encoded",
                "note",
                "sets_bits",
            }
        },
        {"baseline": {"last_row", "fingerprint"}},
    )
    non_string_labels = tuple(
        "%s (non-string)" % key
        for key in ("card", "source_dump", "source_defects")
        if key in document and type(document[key]) is not str
    )
    unrecognized = tuple(sorted((*unrecognized, *non_string_labels)))
    if unrecognized:
        losses.append(
            "unrecognized ga100-ff-tools plan members: %s" % ", ".join(unrecognized)
        )

    return _finish_plan(
        "ga100-ff-tools",
        "ga100-ff-tools-plan-vcurrent",
        document,
        source_bytes,
        records,
        base_rows,
        expected_post,
        tuple(losses),
        {
            "baseline_fingerprint": True,
            "order": order,
            "mode": mode,
            "native_mode_shape_verified": True,
            "native_derivation_targets_verified": False,
            "native_declared_fields_replay_verified": expected_fields_complete,
            "native_unchanged_fields_replay_verified": unchanged_complete,
            "native_expected_pcie_literals_verified": expected_pcie_literals,
            "native_sets_bits_shape_verified": sets_bits_complete,
            "native_declared_encoding_verified": declared_encoding_exact,
            "declared_expectations_syntax": True,
            "unrecognized_plan_members": unrecognized,
        },
        unsupported_operation_grammar=bool(unrecognized),
        unknown_operation_grammar=bool(unrecognized),
    )


def _danylo_baseline(value):
    document, _ = _document_and_bytes(value)
    rows, unknown = _normalize_rows(document.get("main"), "Danylo backup main")
    if unknown or len(rows) != MAIN_ROWS:
        raise FormatIRError("Danylo backup must contain complete 512-word main")
    return document, DumpIR(
        producer="dstoro-ga100-unlock-tools",
        variant="dstoro-backup-v1",
        rows=rows,
        unknown_rows=(),
        original=document,
        roundtrip_levels=("B1", "B2"),
        metadata={"identity": document.get("identity")},
    )


def _extract_ff_bits(state, chain, bit, width):
    value = 0
    for offset in range(width):
        location, shift = divmod(bit + offset, 16)
        value |= ((state.get((chain, location), 0) >> shift) & 1) << offset
    return value


def _validate_danylo_declared_changes(changes, base_rows, post_rows, records):
    if not changes:
        raise FormatIRError("Danylo plan has no declared target changes")
    # This producer's declared FF pool ends at 486. Row 487 may carry an
    # IFF operand whose payload happens to decode as a conventional record.
    before_state = replay_ff(base_rows, FF_FIRST, FF_LAST - 1)
    after_state = replay_ff(post_rows, FF_FIRST, FF_LAST - 1)
    names = set()
    masks: dict[tuple[int, int], int] = {}
    for index, entry in enumerate(changes):
        label = "Danylo changes[%d]" % index
        if not isinstance(entry, Mapping):
            raise FormatIRError("%s is not an object" % label)
        name = entry.get("name")
        if not isinstance(name, str) or not name or name in names:
            raise FormatIRError("%s name is absent or repeated" % label)
        names.add(name)
        chain = _bounded(entry.get("chain"), 31, "%s chain" % label)
        bit = _bounded(entry.get("bit"), 16383, "%s bit" % label)
        width = _bounded(entry.get("width"), 32, "%s width" % label)
        if width == 0 or bit + width > 16384:
            raise FormatIRError("%s bit range is invalid" % label)
        ceiling = (1 << width) - 1
        before = _bounded(entry.get("before"), ceiling, "%s before" % label)
        after = _bounded(entry.get("after"), ceiling, "%s after" % label)
        if _extract_ff_bits(before_state, chain, bit, width) != before:
            raise FormatIRError("%s before differs from complete FF replay" % label)
        if _extract_ff_bits(after_state, chain, bit, width) != after:
            raise FormatIRError("%s target after is not reached" % label)
        for offset in range(width):
            block, shift = divmod(bit + offset, 16)
            loc = (chain, block)
            flag = 1 << shift
            if masks.get(loc, 0) & flag:
                raise FormatIRError("%s overlaps another declared change" % label)
            masks[loc] = masks.get(loc, 0) | flag
    for record in records:
        location = (record.chain, record.block)
        if (record.before ^ record.after) & ~masks.get(location, 0):
            raise FormatIRError("Danylo record changes an undeclared field bit")
    for location in set(before_state) | set(after_state):
        if (before_state.get(location, 0) ^ after_state.get(location, 0)) & ~masks.get(
            location, 0
        ):
            raise FormatIRError("Danylo plan has a collateral chain change")
    return {"declared_targets_reached": True, "declared_masks_cover_changes": True}


def parse_dstoro_plan(value, backup, expected_post=None):
    document, source_bytes = _document_and_bytes(value)
    backup_document, baseline = _danylo_baseline(backup)
    if document.get("schema") != 1 or isinstance(document.get("schema"), bool):
        raise FormatIRError("Danylo plan schema must be integer 1")
    if (
        document.get("backup_hash")
        != hashlib.sha256(_canonical_json(backup_document)).hexdigest()
    ):
        raise FormatIRError("Danylo plan backup_hash mismatch")
    if document.get("identity") != backup_document.get("identity"):
        raise FormatIRError("Danylo plan identity mismatch")
    if document.get("policy") != backup_document.get("policy"):
        raise FormatIRError("Danylo plan policy mismatch")
    records_value = document.get("records")
    if not isinstance(records_value, list):
        raise FormatIRError("Danylo plan records must be a list")
    records = [
        _normalize_plan_record(entry, "dstoro", "Danylo records[%d]" % index)
        for index, entry in enumerate(records_value)
    ]
    # This pinned producer's own FF window stops at row 486; row 487 may be
    # part of a separately described IFF boundary and is not append history.
    used = [row for row in range(FF_FIRST, FF_LAST) if baseline.rows[row]]
    if not used:
        raise FormatIRError("Danylo backup has no existing FF history")
    last_used = max(used)
    if any(record.before is None for record in records):
        raise FormatIRError("Danylo records require old values")
    if any(record.row <= last_used for record in records):
        raise FormatIRError("Danylo plan record is not after the existing FF history")
    features = document.get("features")
    if (
        not isinstance(features, list)
        or not features
        or not all(type(name) is str for name in features)
        or features != sorted(set(features))
    ):
        raise FormatIRError(
            "Danylo plan features must be a sorted unique nonempty list"
        )
    changes = document.get("changes")
    if not isinstance(changes, list):
        raise FormatIRError("Danylo plan changes must be a list")
    post_preview = _replay_plan_records(
        dict(baseline.rows), records, FF_FIRST, FF_LAST - 1
    )
    declared_validation = _validate_danylo_declared_changes(
        changes, dict(baseline.rows), post_preview, records
    )
    try:
        native_policy = DANYLO_POLICY.validate_danylo_plan(backup_document, document)
    except DANYLO_POLICY.DanyloPolicyError as exc:
        raise FormatIRError(
            "Danylo pinned native-plan policy is not satisfied: %s" % exc
        ) from exc
    if native_policy["post_rows"] != [post_preview[row] for row in range(MAIN_ROWS)]:
        raise FormatIRError("Danylo independent and generic FF replays disagree")
    return _finish_plan(
        "dstoro-ga100-unlock-tools",
        "dstoro-plan-v1",
        document,
        source_bytes,
        records,
        dict(baseline.rows),
        expected_post,
        (
            "complete expected physical post-image was not supplied",
            "physical feature effects and electrical safety remain unverified",
        ),
        {
            "backup_hash": True,
            "identity_binding": True,
            "policy_binding": True,
            "append_after_history": True,
            "pinned_native_policy": True,
            "pinned_map_hash": native_policy["map_hash"],
            "source_sha256": native_policy["source_sha256"],
            **declared_validation,
        },
        ff_last=FF_LAST - 1,
    )


def parse_plan(value, variant, baseline, expected_post=None):
    if variant == "ffcalc-plan-vcurrent":
        return parse_ffcalc_plan(value, baseline, expected_post)
    if variant == "cmpglitch-plan-v1":
        return parse_cmpglitch_plan(value, baseline, expected_post)
    if variant == "ga100-ff-tools-plan-vcurrent":
        return parse_ga100_ff_tools_plan(value, baseline, expected_post)
    if variant == "dstoro-plan-v1":
        return parse_dstoro_plan(value, baseline, expected_post)
    raise FormatIRError("unsupported plan variant %r" % variant)


def compatibility_schema():
    return {
        "levels": {
            "B0": "byte-identical unmodified artifact preservation",
            "B1": "lossless producer container preservation",
            "B2": "physical-state equivalence including explicit unknown rows",
            "B3": "independently replayed decoded-state equivalence",
            "B4": (
                "complete physical post-image replay for supported operations; "
                "feature-target effects need separate validation"
            ),
            "P": "projection only with enumerated losses",
        },
        "dump_variants": [
            "ffcalc-snapshot-vcurrent",
            "cmpglitch-ff-dump-vcurrent",
            "ga100-ff-tools-dump-vcurrent",
            "pico-console-fusedump-vcurrent",
            "pico-console-bound-dump-vcurrent",
        ],
        "plan_variants": [
            "ffcalc-plan-vcurrent",
            "cmpglitch-plan-v1",
            "ga100-ff-tools-plan-vcurrent",
            "dstoro-plan-v1",
        ],
        "separate_typed_codecs": {
            "module": "xray_console_compat",
            "reason": (
                "console direct-column, FF append, IFF append and IFF patch "
                "operations cannot be flattened into the FF-only PlanIR"
            ),
            "standalone_frontend": "tools/170hx_console_compat.py",
            "cli_dispatch_integrated": False,
        },
        "coordinate_scope": (
            "222..487 is validated only where it is part of the named public "
            "producer contract; console typed Snapshot/Plan uses its live and "
            "physical IFF boundaries and does not make it universal"
        ),
        "authority": (
            "all codecs are read-only; compatibility, signatures and successful "
            "replay never grant correctness, review, authorization or "
            "execution eligibility"
        ),
    }
