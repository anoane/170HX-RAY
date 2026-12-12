#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Strict, read-only GA100DMP and signed GA100PLN compatibility.

This module deliberately has no execution surface.  It verifies the public
framed container grammar, content hashes, IDV2 identities and ordered OTP
replay independently of the producer.  A valid Ed25519 signature authenticates
bytes to a supplied public key; it never establishes correctness, review,
authorization, hardware eligibility or permission to execute.
"""

from __future__ import print_function

import datetime
import hashlib
import os
import re
import shutil
import stat
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple


class ArtifactError(Exception):
    """Malformed, ambiguous, unauthenticated or internally inconsistent input."""


HEADER = struct.Struct("<8sII")
FRAME = struct.Struct("<4sI32s")
STEP = struct.Struct("<IIII")
COND = struct.Struct("<III")
U32 = struct.Struct("<I")
MAIN_ROWS = 512
RIR_ROWS = 8
PLAN_SIGNATURE_BYTES = 64
MAX_PUBLIC_KEY_PEM_BYTES = 1024 * 1024
IDV2_DOMAIN = b"GA100-OTP-state-v2\0"
MAX_FRAME_PAYLOAD = 64 * 1024 * 1024
GA100DMP_REGISTER_ADDRESSES = frozenset(
    (0, 0x120060, 0xD65C, 0xD604)
) | frozenset(range(0x820000, 0x826000, 4))
BDF_RE = re.compile(
    r"^[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:(?P<slot>[0-9a-fA-F]{2})\.[0-7]$"
)

# The TTU, ECC and remapper relationships below are reported by a retained
# signed-plan analysis; the original signed bytes are absent from this tree.
# The DP, OpenGL and VGX relationships come from the pinned
# pico-ga100vfi-console ColumnField producer grammar (2a07acca). These are
# format relationships, not independent evidence of a physical fuse effect.
# Never infer a generic ``bit ^ 1`` neighbor. Rows 48/49 bit 5 have no
# asserted adjacent column.
RCHK_TYPED_ADJACENCY = {
    (2, 21): ((2, 20),),
    (3, 21): ((3, 20),),
    (6, 28): ((6, 29),),
    (7, 28): ((7, 29),),
    (6, 27): ((6, 26),),
    (7, 27): ((7, 26),),
    (6, 18): ((6, 19),),
    (7, 18): ((7, 19),),
    (22, 19): ((22, 20),),
    (23, 19): ((23, 20),),
    (48, 5): (),
    (49, 5): (),
}
RCHK_CONSOLE_GRAMMAR_ONLY = frozenset({
    (6, 27), (7, 27), (6, 18), (7, 18), (22, 19), (23, 19),
})

# Only exact, known four-byte tags receive familiar display names. Unknown
# tags are keyed by all four bytes, so trailing spaces/tabs or non-ASCII
# bytes cannot collapse onto each other or onto a known field in JSON.
KNOWN_METADATA_DISPLAY = {
    b"TIME": "TIME", b"BOOT": "BOOT", b"UUID": "UUID", b"HASH": "HASH",
    b"BDF ": "BDF", b"VEND": "VEND", b"DEVI": "DEVI", b"SVID": "SVID",
    b"SDID": "SDID", b"REVI": "REVI", b"CLAS": "CLAS", b"RSRC": "RSRC",
    b"DRVR": "DRVR", b"PCIC": "PCIC", b"IDV1": "IDV1", b"IDV2": "IDV2",
}
KNOWN_DMP_CARD_TAGS = frozenset({
    b"BDF ", b"TIME", b"VEND", b"DEVI", b"SVID", b"SDID", b"REVI", b"CLAS",
    b"RSRC", b"DRVR", b"PCIC", b"REGB", b"ROW0", b"ROW1", b"REGA",
    b"RIR0", b"RIR1", b"IDV1", b"IDV2",
})


def _sha256(data):
    return hashlib.sha256(data).digest()


def _snapshot_artifact(data, label):
    """Freeze caller-owned bytes before validation and any B0 re-emission."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ArtifactError("%s requires a bytes-like input" % label)
    return bytes(data)


def _hex32(value):
    return "0x%08x" % (value & 0xFFFFFFFF)


def _decode_tag(tag):
    try:
        return tag.decode("ascii")
    except UnicodeDecodeError:
        return tag.hex()


def _metadata_display_key(tag):
    return KNOWN_METADATA_DISPLAY.get(tag, "tag:%s" % tag.hex())


def _decode_text(payload, label):
    try:
        value = payload.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise ArtifactError("%s is not valid UTF-8" % label) from exc
    if not value or "\x00" in value:
        raise ArtifactError("%s is empty or contains NUL" % label)
    return value


def _parse_iso8601(value, label):
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ArtifactError("%s is not an ISO-8601 timestamp" % label) from exc
    if parsed.tzinfo is None:
        raise ArtifactError("%s must carry an explicit timezone" % label)
    return value


def _frames(data, label):
    """Return a fully consumed, hash-verified frame stream."""
    offset = 0
    result = []
    while offset < len(data):
        if len(data) - offset < FRAME.size:
            raise ArtifactError(
                "%s has %d trailing byte(s), shorter than a frame header"
                % (label, len(data) - offset)
            )
        tag, size, claimed = FRAME.unpack_from(data, offset)
        offset += FRAME.size
        if size > MAX_FRAME_PAYLOAD:
            raise ArtifactError(
                "%s frame %r exceeds the %d-byte parser limit"
                % (label, tag, MAX_FRAME_PAYLOAD)
            )
        end = offset + size
        if end > len(data):
            raise ArtifactError(
                "%s frame %r declares %d bytes but only %d remain"
                % (label, tag, size, len(data) - offset)
            )
        payload = data[offset:end]
        offset = end
        actual = _sha256(payload)
        if actual != claimed:
            raise ArtifactError(
                "%s frame %r SHA-256 mismatch (claimed %s, computed %s)"
                % (label, tag, claimed.hex(), actual.hex())
            )
        result.append((tag, payload))
    return result


def _sections(data, label, required=(), exact=None):
    result = {}
    order = []
    for tag, payload in _frames(data, label):
        if tag in result:
            raise ArtifactError("%s contains duplicate section %r" % (label, tag))
        result[tag] = payload
        order.append(tag)
    missing = sorted(set(required) - set(result))
    if missing:
        raise ArtifactError(
            "%s is missing required section(s): %s"
            % (label, ", ".join(_decode_tag(tag) for tag in missing))
        )
    if exact is not None and set(result) != set(exact):
        extra = sorted(set(result) - set(exact))
        missing_exact = sorted(set(exact) - set(result))
        raise ArtifactError(
            "%s section set differs from the signed grammar; missing=%s extra=%s"
            % (
                label,
                [_decode_tag(tag) for tag in missing_exact],
                [_decode_tag(tag) for tag in extra],
            )
        )
    return result, order


def _unpack_words(payload, count, label):
    expected = count * 4
    if len(payload) != expected:
        raise ArtifactError(
            "%s must be exactly %d bytes (%d u32), got %d"
            % (label, expected, count, len(payload))
        )
    return list(struct.unpack("<%dI" % count, payload))


def state_id_v2(words):
    if len(words) != MAIN_ROWS or any(
        isinstance(value, bool) or not isinstance(value, int)
        or not 0 <= value <= 0xFFFFFFFF for value in words
    ):
        raise ArtifactError("IDV2 input must be exactly 512 u32 words")
    packed = struct.pack("<%dI" % MAIN_ROWS, *words)
    return _sha256(IDV2_DOMAIN + packed)


def _decode_register_pairs(payload, label):
    if len(payload) % 8:
        raise ArtifactError("%s is not a sequence of <address,value> u32 pairs" % label)
    pairs = []
    seen = set()
    for offset in range(0, len(payload), 8):
        address, value = struct.unpack_from("<II", payload, offset)
        if address in seen:
            raise ArtifactError("%s repeats register %s" % (label, _hex32(address)))
        if address & 3:
            raise ArtifactError("%s contains unaligned register %s" % (label, _hex32(address)))
        seen.add(address)
        pairs.append({"address": _hex32(address), "value": _hex32(value)})
    return pairs


def _register_addresses(payload):
    return {
        struct.unpack_from("<I", payload, offset)[0]
        for offset in range(0, len(payload), 8)
    }


def _pci_sysfs_value(payload, tag, maximum, card_index):
    """Decode the hex text copied from one Linux PCI sysfs identity file."""
    value = payload.strip(b" \t\r\n")
    if len(value) > 64:
        raise ArtifactError(
            "CARD %d PCI sysfs identity %s is implausibly long"
            % (card_index, _decode_tag(tag))
        )
    if re.fullmatch(rb"0[xX][0-9a-fA-F]+", value) is None:
        raise ArtifactError(
            "CARD %d PCI sysfs identity %s is not hexadecimal"
            % (card_index, _decode_tag(tag))
        )
    number = int(value, 16)
    if number > maximum:
        raise ArtifactError(
            "CARD %d PCI sysfs identity %s is out of range"
            % (card_index, _decode_tag(tag))
        )
    return number


def _pci_config_identity(sections, card_index):
    """Cross-check duplicated sysfs identity against raw type-0 PCI config.

    The producer retains the first 256 config bytes and the corresponding
    Linux sysfs identity files. These are separate observations: a conflict
    means this DMP does not carry internally consistent PCI identity fields.
    """
    config = sections[b"PCIC"]
    if config[0x0E] & 0x7F:
        raise ArtifactError(
            "CARD %d PCI config is not an endpoint type-0 header" % card_index
        )
    config_values = {
        b"VEND": struct.unpack_from("<H", config, 0x00)[0],
        b"DEVI": struct.unpack_from("<H", config, 0x02)[0],
        b"SVID": struct.unpack_from("<H", config, 0x2C)[0],
        b"SDID": struct.unpack_from("<H", config, 0x2E)[0],
        b"REVI": config[0x08],
        b"CLAS": int.from_bytes(config[0x09:0x0C], "little"),
    }
    widths = {b"VEND": 4, b"DEVI": 4, b"SVID": 4, b"SDID": 4,
              b"REVI": 2, b"CLAS": 6}
    for tag, actual in config_values.items():
        claimed = _pci_sysfs_value(
            sections[tag], tag, (1 << (4 * widths[tag])) - 1, card_index
        )
        if actual != claimed:
            raise ArtifactError(
                "CARD %d PCI config identity %s disagrees with sysfs section"
                % (card_index, _decode_tag(tag))
            )
    return {
        "vendor": "0x%04x" % config_values[b"VEND"],
        "device": "0x%04x" % config_values[b"DEVI"],
        "subsystem_vendor": "0x%04x" % config_values[b"SVID"],
        "subsystem_device": "0x%04x" % config_values[b"SDID"],
        "revision": "0x%02x" % config_values[b"REVI"],
        "class": "0x%06x" % config_values[b"CLAS"],
    }


def _metadata_summary(sections, label):
    result = {}
    for tag, payload in sections.items():
        name = _metadata_display_key(tag)
        if name in result:
            raise ArtifactError("%s has a metadata display-key collision" % label)
        if tag in (b"TIME",):
            value = _decode_text(payload, "%s %s" % (label, name))
            result[name] = _parse_iso8601(value, "%s %s" % (label, name))
        elif tag in (b"BDF ", b"BOOT", b"DRVR"):
            result[name] = _decode_text(payload, "%s %s" % (label, name))
        elif tag == b"UUID":
            result[name] = payload.hex()
        else:
            result[name] = {
                "bytes": len(payload),
                "sha256": _sha256(payload).hex(),
                "hex": payload.hex() if len(payload) <= 32 else None,
            }
    return result


def _opaque_summary_omissions(sections, prefix, separately_retained=()):
    """List payloads a parsed JSON summary cannot recreate without B0 bytes."""
    textual = {b"TIME", b"BDF ", b"BOOT", b"DRVR"}
    return [
        {
            "section": "%s.%s" % (prefix, _metadata_display_key(tag)),
            "tag_hex": tag.hex(),
            "reason": "payload length and digest only; original bytes not in summary",
        }
        for tag, payload in sections.items()
        if tag not in textual
        and tag not in separately_retained
        and len(payload) > 32
    ]


def parse_ga100dmp(data):
    """Parse a complete GA100DMP v1/v2 artifact without device access."""
    data = _snapshot_artifact(data, "GA100DMP")
    if len(data) < HEADER.size:
        raise ArtifactError("GA100DMP is shorter than its 16-byte header")
    magic, version, reserved = HEADER.unpack_from(data)
    if magic != b"GA100DMP":
        raise ArtifactError("not a GA100DMP artifact")
    if version not in (1, 2):
        raise ArtifactError("unsupported GA100DMP version %d" % version)
    if reserved != 0:
        raise ArtifactError("GA100DMP reserved header word must be zero")
    outer = _frames(data[HEADER.size:], "GA100DMP top level")
    if len(outer) < 3 or outer[0][0] != b"META" or outer[-1][0] != b"DONE":
        raise ArtifactError("GA100DMP must be META, one or more CARD frames, then DONE")
    if any(tag != b"CARD" for tag, _ in outer[1:-1]):
        raise ArtifactError("GA100DMP contains a non-CARD frame between META and DONE")
    meta, meta_order = _sections(
        outer[0][1], "GA100DMP META",
        required=(b"TIME", b"BOOT", b"UUID", b"HASH"),
    )
    _parse_iso8601(
        _decode_text(meta[b"TIME"], "GA100DMP META TIME"),
        "GA100DMP META TIME",
    )
    _decode_text(meta[b"BOOT"], "GA100DMP META BOOT")
    if len(meta[b"UUID"]) != 16 or len(meta[b"HASH"]) != 32:
        raise ArtifactError("GA100DMP META UUID and HASH must be 16 and 32 bytes")
    if len(outer[-1][1]) != 8:
        raise ArtifactError("GA100DMP DONE must contain exactly two u32 values")
    declared_total, declared_complete = struct.unpack("<II", outer[-1][1])
    card_payloads = outer[1:-1]
    if declared_total != len(card_payloads) or declared_complete != len(card_payloads):
        raise ArtifactError(
            "GA100DMP DONE count mismatch: total=%d complete=%d parsed=%d"
            % (declared_total, declared_complete, len(card_payloads))
        )

    cards = []
    summary_omissions = _opaque_summary_omissions(meta, "META")
    bdfs = set()
    for index, (_, payload) in enumerate(card_payloads):
        required = (
            b"BDF ", b"TIME", b"VEND", b"DEVI", b"SVID", b"SDID",
            b"REVI", b"CLAS", b"RSRC", b"DRVR", b"PCIC", b"REGB",
            b"ROW0", b"ROW1", b"REGA",
        ) + ((b"IDV2",) if version == 2 else (b"RIR0", b"RIR1", b"IDV1"))
        sections, order = _sections(payload, "GA100DMP CARD %d" % index, required)
        rows0 = _unpack_words(sections[b"ROW0"], MAIN_ROWS, "CARD %d ROW0" % index)
        rows1 = _unpack_words(sections[b"ROW1"], MAIN_ROWS, "CARD %d ROW1" % index)
        bdf = _decode_text(sections[b"BDF "], "CARD %d BDF" % index)
        bdf_match = BDF_RE.fullmatch(bdf)
        if bdf_match is None or int(bdf_match.group("slot"), 16) > 31:
            raise ArtifactError("GA100DMP CARD %d BDF is not canonical" % index)
        canonical_bdf = bdf.lower()
        if canonical_bdf in bdfs:
            raise ArtifactError("GA100DMP repeats one CARD BDF")
        bdfs.add(canonical_bdf)
        timestamp = _parse_iso8601(
            _decode_text(sections[b"TIME"], "CARD %d TIME" % index),
            "CARD %d TIME" % index,
        )
        idv2 = sections.get(b"IDV2")
        computed0 = state_id_v2(rows0)
        computed1 = state_id_v2(rows1)
        if idv2 is not None and len(idv2) != 32:
            raise ArtifactError("GA100DMP CARD %d IDV2 must be 32 bytes" % index)
        if rows0 != rows1:
            raise ArtifactError("GA100DMP CARD %d MAIN passes disagree" % index)
        if idv2 is not None and (idv2 != computed0 or idv2 != computed1):
            raise ArtifactError("GA100DMP CARD %d IDV2 does not match both MAIN passes" % index)
        rir_passes = []
        for tag in (b"RIR0", b"RIR1"):
            if tag in sections:
                rir_passes.append(_unpack_words(
                    sections[tag], RIR_ROWS,
                    "CARD %d %s" % (index, _decode_tag(tag)),
                ))
        if version == 1 and len(rir_passes) != 2:
            raise ArtifactError("GA100DMP v1 CARD %d requires RIR0 and RIR1" % index)
        if (b"RIR0" in sections) != (b"RIR1" in sections):
            raise ArtifactError("GA100DMP CARD %d has only one RIR pass" % index)
        if len(rir_passes) == 2 and rir_passes[0] != rir_passes[1]:
            raise ArtifactError("GA100DMP CARD %d RIR passes disagree" % index)
        if b"IDV1" in sections and len(sections[b"IDV1"]) != 32:
            raise ArtifactError("GA100DMP CARD %d IDV1 must be 32 bytes" % index)
        if len(sections[b"PCIC"]) != 256:
            raise ArtifactError("GA100DMP CARD %d PCIC must be 256 bytes" % index)
        pci_identity = _pci_config_identity(sections, index)

        registers = {}
        for tag in (b"REGB", b"REGA"):
            registers[_decode_tag(tag)] = _decode_register_pairs(
                sections[tag], "CARD %d %s" % (index, _decode_tag(tag))
            )
            addresses = _register_addresses(sections[tag])
            if addresses != GA100DMP_REGISTER_ADDRESSES:
                missing = sorted(GA100DMP_REGISTER_ADDRESSES - addresses)
                extra = sorted(addresses - GA100DMP_REGISTER_ADDRESSES)
                raise ArtifactError(
                    "GA100DMP CARD %d %s register set is incomplete; missing=%d extra=%d"
                    % (index, _decode_tag(tag), len(missing), len(extra))
                )
        card = {
            "index": index,
            "bdf": bdf,
            "time": timestamp,
            "section_order": [_decode_tag(tag) for tag in order],
            "main_passes": [rows0, rows1],
            "main_passes_match": rows0 == rows1,
            "main_pass_sha256": [
                _sha256(sections[b"ROW0"]).hex(),
                _sha256(sections[b"ROW1"]).hex(),
            ],
            "idv2": idv2.hex() if idv2 is not None else None,
            "idv2_format_role": (
                "V2_NATIVE" if version == 2 else
                "V1_EXTENSION_ONLY" if idv2 is not None else "NOT_CAPTURED"
            ),
            "idv2_matches_passes": [
                idv2 == computed0 if idv2 is not None else None,
                idv2 == computed1 if idv2 is not None else None,
            ],
            "rir_passes": rir_passes,
            "rir_passes_match": (
                len(rir_passes) == 2 and rir_passes[0] == rir_passes[1]
            ) if rir_passes else None,
            "rir_capture_status": (
                "TWO_EQUAL_RAW_PASSES" if len(rir_passes) == 2
                else "NOT_CAPTURED"
            ),
            "rir_effective_state_verified": False,
            "register_snapshots": registers,
            "pci_config_identity": pci_identity,
            "pci_identity_consistent": True,
            "metadata": _metadata_summary({
                tag: value for tag, value in sections.items()
                if tag not in (b"ROW0", b"ROW1", b"RIR0", b"RIR1", b"REGB", b"REGA")
            }, "CARD %d" % index),
            "unknown_sections": [
                _decode_tag(tag) for tag in order
                if tag not in KNOWN_DMP_CARD_TAGS
            ],
            "unknown_section_tag_hex": [
                tag.hex() for tag in order
                if tag not in KNOWN_DMP_CARD_TAGS
            ],
        }
        summary_omissions.extend(_opaque_summary_omissions(
            sections,
            "CARD[%d]" % index,
            separately_retained=(b"ROW0", b"ROW1", b"RIR0", b"RIR1", b"REGB", b"REGA"),
        ))
        cards.append(card)
    return {
        "artifact": "GA100DMP",
        "version": version,
        "sha256": _sha256(data).hex(),
        "meta_section_order": [_decode_tag(tag) for tag in meta_order],
        "metadata": _metadata_summary(meta, "GA100DMP META"),
        "declared_total": declared_total,
        "declared_complete": declared_complete,
        "cards": cards,
        "summary_projection": {
            "level": "P",
            "reconstructible_without_original": False,
            "b0_requires_original_bytes": True,
            "omitted_original_payloads": summary_omissions,
        },
        "container_integrity_verified": True,
        "device_access_performed": False,
        "execution_authorized": False,
    }


def _condition_analysis(payload, card_index):
    if len(payload) % COND.size:
        raise ArtifactError("CARD %d COND size is not a multiple of 12" % card_index)
    conditions = []
    # One accumulated constraint per bit is equivalent to comparing each
    # condition with all earlier conditions, without quadratic work for a
    # malformed artifact containing many repeated same-address entries.
    by_address: Dict[int, Tuple[int, int]] = {}
    duplicate_count = 0
    seen_exact = set()
    for order, (address, expected, mask) in enumerate(COND.iter_unpack(payload)):
        if address & 3:
            raise ArtifactError("CARD %d COND %d has unaligned address" % (card_index, order))
        if mask == 0:
            raise ArtifactError("CARD %d COND %d has an empty mask" % (card_index, order))
        exact = (address, expected, mask)
        if exact in seen_exact:
            duplicate_count += 1
        seen_exact.add(exact)
        constrained_value, constrained_mask = by_address.get(address, (0, 0))
        overlap = mask & constrained_mask
        if overlap and ((expected ^ constrained_value) & overlap):
            raise ArtifactError(
                "CARD %d COND entries conflict at %s mask %s"
                % (card_index, _hex32(address), _hex32(overlap))
            )
        by_address[address] = (
            (constrained_value & ~mask) | (expected & mask),
            constrained_mask | mask,
        )
        item = {
            "order": order,
            "address": _hex32(address),
            "expected": _hex32(expected),
            "mask": _hex32(mask),
            "expected_outside_mask": _hex32(expected & ~mask),
        }
        conditions.append(item)
    return conditions, duplicate_count


def _compare_conditions_to_snapshot(conditions, register_pairs):
    """Compare a plan's masked COND predicates to one retained DMP snapshot.

    This is a historical readout comparison, never live precondition
    revalidation. A plan may intentionally target a later held state, so a
    mismatch here does not make the binary malformed; an absent address must
    never be treated as register zero.
    """
    values = {int(pair["address"], 16): int(pair["value"], 16)
              for pair in register_pairs}
    entries = []
    counts = {"MATCH": 0, "MISMATCH": 0, "NOT_CAPTURED": 0}
    for condition in conditions:
        address = int(condition["address"], 16)
        expected = int(condition["expected"], 16)
        mask = int(condition["mask"], 16)
        observed = values.get(address)
        if observed is None:
            result = "NOT_CAPTURED"
        elif (observed & mask) == (expected & mask):
            result = "MATCH"
        else:
            result = "MISMATCH"
        counts[result] += 1
        entries.append({
            "order": condition["order"],
            "address": condition["address"],
            "expected_masked": _hex32(expected & mask),
            "mask": condition["mask"],
            "observed": _hex32(observed) if observed is not None else None,
            "observed_masked": (
                _hex32(observed & mask) if observed is not None else None
            ),
            "status": result,
        })
    if not conditions:
        status = "NO_CONDITIONS"
    elif counts["MISMATCH"] and counts["NOT_CAPTURED"]:
        status = "MISMATCH_AND_INCOMPLETE"
    elif counts["MISMATCH"]:
        status = "MISMATCH"
    elif counts["NOT_CAPTURED"]:
        status = "INCOMPLETE"
    else:
        status = "MATCH"
    return {
        "status": status,
        "counts": counts,
        "entries": entries,
        "snapshot_not_live_precondition": True,
        "missing_register_is_not_zero": True,
    }


def _rchk_analysis(rchk_values, direct_delta_coordinates):
    rchk_set = set(rchk_values)
    required_primary = set()
    required_adjacent = set()
    unknown_direct = set()
    typed = []
    for row, bit in direct_delta_coordinates:
        coordinate = row * 32 + bit
        required_primary.add(coordinate)
        related = RCHK_TYPED_ADJACENCY.get((row, bit))
        if related is None:
            unknown_direct.add((row, bit))
            related = ()
        for related_row, related_bit in related:
            required_adjacent.add(related_row * 32 + related_bit)
        typed.append({
            "delta": {"row": row, "bit": bit, "column": coordinate},
            "typed_relation_known": (row, bit) in RCHK_TYPED_ADJACENCY,
            "typed_relation_source": (
                "pico-ga100vfi-console ColumnField producer grammar at 2a07acca"
                if (row, bit) in RCHK_CONSOLE_GRAMMAR_ONLY
                else "retained signed-plan analysis; original bytes unavailable"
                if (row, bit) in RCHK_TYPED_ADJACENCY
                else None
            ),
            "required_adjacent": [
                {
                    "row": related_row,
                    "bit": related_bit,
                    "column": related_row * 32 + related_bit,
                }
                for related_row, related_bit in related
            ],
        })
    missing_primary = sorted(required_primary - rchk_set)
    missing_adjacent = sorted(required_adjacent - rchk_set)
    recognized = required_primary | required_adjacent
    extra = sorted(rchk_set - recognized)
    return {
        "entries": [
            {"column": value, "row": value // 32, "bit": value % 32}
            for value in rchk_values
        ],
        "typed_delta_relations": typed,
        "missing_primary_columns": missing_primary,
        "missing_typed_adjacent_columns": missing_adjacent,
        "unknown_direct_delta_coordinates": [
            {"row": row, "bit": bit, "column": row * 32 + bit}
            for row, bit in sorted(unknown_direct)
        ],
        "extra_protected_columns": extra,
        "typed_complete": (
            not missing_primary
            and not missing_adjacent
            and not unknown_direct
            and not extra
        ),
        "policy": (
            "typed coordinates only; no generic neighboring-bit inference is permitted"
        ),
    }


def _verify_ed25519(message, signature, public_key, openssl="openssl"):
    key_path = Path(public_key)
    try:
        descriptor = os.open(
            key_path,
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0),
        )
    except OSError as exc:
        raise ArtifactError("Ed25519 public key is unreadable: %s" % key_path) from exc
    with os.fdopen(descriptor, "rb") as key_stream:
        key_stat = os.fstat(key_stream.fileno())
        if not stat.S_ISREG(key_stat.st_mode):
            raise ArtifactError("Ed25519 public key must be a regular file")
        if not 0 < key_stat.st_size <= MAX_PUBLIC_KEY_PEM_BYTES:
            raise ArtifactError("Ed25519 public key is empty or exceeds 1 MiB")
        key_bytes = key_stream.read(MAX_PUBLIC_KEY_PEM_BYTES + 1)
        if (
            len(key_bytes) != key_stat.st_size
            or os.fstat(key_stream.fileno()).st_size != key_stat.st_size
        ):
            raise ArtifactError("Ed25519 public key changed size during capture")
    executable = shutil.which(openssl) if os.path.sep not in openssl else openssl
    if not executable or not Path(executable).is_file():
        raise ArtifactError("OpenSSL executable is unavailable: %s" % openssl)
    with tempfile.TemporaryDirectory(prefix="xray-ed25519-") as directory:
        message_path = Path(directory) / "message.bin"
        signature_path = Path(directory) / "signature.bin"
        key_copy_path = Path(directory) / "public.pem"
        message_path.write_bytes(message)
        signature_path.write_bytes(signature)
        key_copy_path.write_bytes(key_bytes)
        key_copy_path.chmod(0o600)
        try:
            completed = subprocess.run(
                [
                    executable, "pkeyutl", "-verify", "-pubin", "-rawin",
                    "-inkey", str(key_copy_path), "-in", str(message_path),
                    "-sigfile", str(signature_path),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15.0,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ArtifactError("OpenSSL Ed25519 verification failed to run: %s" % exc) from exc
    return {
        "attempted": True,
        "verified": completed.returncode == 0,
        "returncode": completed.returncode,
        "public_key": str(key_path),
        "public_key_sha256": hashlib.sha256(key_bytes).hexdigest(),
        "public_key_source_label_only": True,
        "openssl": str(executable),
        "diagnostic": completed.stderr.decode("utf-8", errors="replace").strip()[:1000],
    }


def parse_ga100pln(data, public_key=None, require_valid_signature=False, openssl="openssl"):
    """Parse, replay and optionally authenticate one GA100PLN v2 artifact."""
    data = _snapshot_artifact(data, "GA100PLN")
    if len(data) < HEADER.size + PLAN_SIGNATURE_BYTES:
        raise ArtifactError("GA100PLN is shorter than header plus signature")
    magic, version, payload_size = HEADER.unpack_from(data)
    if magic != b"GA100PLN":
        raise ArtifactError("not a GA100PLN artifact")
    if version != 2:
        raise ArtifactError(
            "GA100PLN version %d is not IDV2-safe; only version 2 is accepted" % version
        )
    signed_size = HEADER.size + payload_size
    if signed_size + PLAN_SIGNATURE_BYTES != len(data):
        raise ArtifactError(
            "GA100PLN length mismatch: header declares %d payload bytes, total is %d"
            % (payload_size, len(data))
        )
    signed = data[:signed_size]
    payload = data[HEADER.size:signed_size]
    signature = data[signed_size:]
    outer = _frames(payload, "GA100PLN payload")
    if len(outer) < 2 or outer[0][0] != b"META" or any(
        tag != b"CARD" for tag, _ in outer[1:]
    ):
        raise ArtifactError("GA100PLN payload must be META followed by CARD frame(s)")
    meta, meta_order = _sections(
        outer[0][1], "GA100PLN META", required=(b"UUID", b"TIME"),
        exact=(b"UUID", b"TIME"),
    )
    _parse_iso8601(_decode_text(meta[b"TIME"], "GA100PLN META TIME"), "GA100PLN META TIME")
    if len(meta[b"UUID"]) != 16:
        raise ArtifactError("GA100PLN META UUID must be exactly 16 bytes")

    cards = []
    seen_idv2 = set()
    exact_card_sections = (b"IDV2", b"BASE", b"RCHK", b"COND", b"STEP", b"POST")
    for card_index, (_, card_payload) in enumerate(outer[1:]):
        sections, section_order = _sections(
            card_payload, "GA100PLN CARD %d" % card_index,
            required=exact_card_sections, exact=exact_card_sections,
        )
        if len(sections[b"IDV2"]) != 32 or len(sections[b"POST"]) != 32:
            raise ArtifactError("CARD %d IDV2 and POST must each be 32 bytes" % card_index)
        if sections[b"IDV2"] in seen_idv2:
            raise ArtifactError("GA100PLN repeats one IDV2 target")
        seen_idv2.add(sections[b"IDV2"])
        base = _unpack_words(sections[b"BASE"], MAIN_ROWS, "CARD %d BASE" % card_index)
        computed_base = state_id_v2(base)
        if computed_base != sections[b"IDV2"]:
            raise ArtifactError("CARD %d BASE does not hash to IDV2" % card_index)
        if len(sections[b"RCHK"]) % 4:
            raise ArtifactError("CARD %d RCHK size is not a multiple of four" % card_index)
        rchk = [value[0] for value in U32.iter_unpack(sections[b"RCHK"])]
        if len(set(rchk)) != len(rchk):
            raise ArtifactError("CARD %d RCHK contains duplicate columns" % card_index)
        if any(value >= MAIN_ROWS * 32 for value in rchk):
            raise ArtifactError("CARD %d RCHK contains an out-of-range column" % card_index)
        conditions, duplicate_conditions = _condition_analysis(
            sections[b"COND"], card_index
        )
        if len(sections[b"STEP"]) % STEP.size:
            raise ArtifactError("CARD %d STEP size is not a multiple of 16" % card_index)
        image = list(base)
        steps = []
        direct_delta_coordinates: List[Tuple[int, int]] = []
        for order, (row, before, delta, after) in enumerate(
            STEP.iter_unpack(sections[b"STEP"])
        ):
            if row >= MAIN_ROWS:
                raise ArtifactError("CARD %d STEP %d row is out of range" % (card_index, order))
            if delta == 0:
                raise ArtifactError("CARD %d STEP %d has zero delta" % (card_index, order))
            if image[row] != before:
                raise ArtifactError(
                    "CARD %d STEP %d before mismatch at row %d"
                    % (card_index, order, row)
                )
            if delta & before:
                raise ArtifactError(
                    "CARD %d STEP %d delta includes already-set OTP bits"
                    % (card_index, order)
                )
            if (before | delta) != after or (before & ~after):
                raise ArtifactError(
                    "CARD %d STEP %d is not a strict monotonic OTP addition"
                    % (card_index, order)
                )
            image[row] = after
            bits = [bit for bit in range(32) if delta & (1 << bit)]
            if row < 222:
                direct_delta_coordinates.extend((row, bit) for bit in bits)
            steps.append({
                "order": order,
                "row": row,
                "before": _hex32(before),
                "delta": _hex32(delta),
                "after": _hex32(after),
                "delta_bits": bits,
                "plane": "direct-fpf" if row < 222 else "ff-or-iff",
                "plane_assignment_verified": False,
                "plane_assignment_basis": (
                    "signed-producer APPEND_START=222 row-range heuristic; "
                    "GA100PLN has no plane tag or physical descriptor"
                ),
            })
        computed_post = state_id_v2(image)
        if computed_post != sections[b"POST"]:
            raise ArtifactError("CARD %d ordered STEP replay does not hash to POST" % card_index)
        rchk_analysis = _rchk_analysis(rchk, direct_delta_coordinates)
        if rchk_analysis["missing_primary_columns"]:
            raise ArtifactError(
                "CARD %d RCHK omits direct delta column(s): %s"
                % (card_index, rchk_analysis["missing_primary_columns"])
            )
        cards.append({
            "index": card_index,
            "section_order": [_decode_tag(tag) for tag in section_order],
            "idv2": sections[b"IDV2"].hex(),
            "base_sha256": _sha256(sections[b"BASE"]).hex(),
            "post_idv2": sections[b"POST"].hex(),
            "base_rows": [_hex32(value) for value in base],
            "post_rows": [_hex32(value) for value in image],
            "conditions": conditions,
            "condition_duplicate_count": duplicate_conditions,
            "steps": steps,
            "rchk": rchk_analysis,
            "ordered_replay_verified": True,
            "typed_rchk_complete": rchk_analysis["typed_complete"],
        })

    signature_result = {
        "present": True,
        "bytes": len(signature),
        "sha256": _sha256(signature).hex(),
        "attempted": False,
        "verified": None,
        "public_key": None,
        "public_key_sha256": None,
    }
    if public_key is not None:
        signature_result.update(_verify_ed25519(signed, signature, public_key, openssl))
    if require_valid_signature and signature_result.get("verified") is not True:
        raise ArtifactError(
            "a valid Ed25519 signature is required; provide the matching public key"
        )
    typed_complete = all(card["typed_rchk_complete"] for card in cards)
    return {
        "artifact": "GA100PLN",
        "version": version,
        "sha256": _sha256(data).hex(),
        "signed_region_sha256": _sha256(signed).hex(),
        "payload_bytes": payload_size,
        "metadata": {
            "uuid": meta[b"UUID"].hex(),
            "time": _decode_text(meta[b"TIME"], "GA100PLN META TIME"),
            "section_order": [_decode_tag(tag) for tag in meta_order],
        },
        "cards": cards,
        "signature": signature_result,
        "summary_projection": {
            "level": "P",
            "reconstructible_without_original": False,
            "b0_requires_original_bytes": True,
            "omitted_original_payloads": [
                {
                    "section": "SIGNATURE",
                    "reason": "signature digest only; raw 64 bytes not in summary",
                }
            ],
        },
        "verification": {
            "frame_hashes": True,
            "idv2_base": True,
            "ordered_step_replay": True,
            "post_idv2": True,
            "masked_condition_consistency": True,
            "runtime_condition_values_verified": False,
            "direct_delta_rchk": True,
            "typed_adjacent_rchk_complete": typed_complete,
            "physical_plane_descriptor_verified": False,
        },
        "authority": {
            "signature_valid": signature_result.get("verified") is True,
            "plan_correct": False,
            "independently_reviewed": False,
            "authorized": False,
            "execution_eligible": False,
            "reason": (
                "signature validity authenticates bytes to the supplied key only; "
                "it does not establish semantics, reviewer approval, current-card "
                "binding, physical safety or permission to execute"
            ),
        },
        "device_access_performed": False,
    }


def parse_artifact(data, artifact_type="auto", public_key=None,
                   require_valid_signature=False, openssl="openssl"):
    data = _snapshot_artifact(data, "GA100 artifact")
    if artifact_type not in ("auto", "ga100dmp", "ga100pln"):
        raise ArtifactError("unsupported GA100 artifact type: %s" % artifact_type)
    if artifact_type == "auto":
        if data.startswith(b"GA100DMP"):
            artifact_type = "ga100dmp"
        elif data.startswith(b"GA100PLN"):
            artifact_type = "ga100pln"
        else:
            raise ArtifactError("input is neither GA100DMP nor GA100PLN")
    if artifact_type == "ga100dmp":
        if public_key is not None or require_valid_signature:
            raise ArtifactError("GA100DMP is not a signed GA100PLN artifact")
        return parse_ga100dmp(data)
    return parse_ga100pln(
        data, public_key=public_key,
        require_valid_signature=require_valid_signature,
        openssl=openssl,
    )


def reemit_unmodified_artifact(data, artifact_type="auto", public_key=None,
                               require_valid_signature=False,
                               openssl="openssl"):
    """Validate and return an artifact byte-for-byte unchanged.

    This is the only B0 serializer.  It deliberately accepts no mutations:
    changing even one semantic field would invalidate frame hashes and, for a
    GA100PLN, its detached Ed25519 signature.  Canonical reconstruction is a
    different operation and must never carry an old signature forward.
    """
    captured = _snapshot_artifact(data, "GA100 artifact")
    parsed = parse_artifact(
        captured,
        artifact_type=artifact_type,
        public_key=public_key,
        require_valid_signature=require_valid_signature,
        openssl=openssl,
    )
    return captured, {
        "artifact": parsed["artifact"],
        "sha256": parsed["sha256"],
        "roundtrip_level": "B0",
        "byte_identical": True,
        "semantic_mutation_allowed": False,
        "authority_created": False,
    }


def _select_dmp_card_for_binding(dump, selector):
    cards = dump.get("cards", [])
    if selector is None:
        if len(cards) != 1:
            raise ArtifactError(
                "GA100DMP/GA100PLN binding requires an exact DMP card selector"
            )
        return cards[0]
    matches = []
    selector_text = str(selector)
    for card in cards:
        if selector_text in {
            str(card.get("index")), card.get("bdf"), card.get("idv2")
        }:
            matches.append(card)
    if len(matches) != 1:
        raise ArtifactError(
            "DMP card selector %r matched %d cards" % (selector, len(matches))
        )
    return matches[0]


def bind_ga100dmp_to_ga100pln(dump_data, plan_data, dump_card=None,
                              plan_card=0, public_key=None,
                              require_valid_signature=False,
                              openssl="openssl"):
    """Independently bind a complete DMP MAIN image to one signed-plan target.

    The join is intentionally stronger than matching IDV2 text: both DMP MAIN
    passes must already have passed the strict parser, IDV2 must match, and the
    plan's complete 512-word BASE image must equal the selected DMP image.
    Signature validity remains authentication only and never grants authority.
    """
    dump = parse_ga100dmp(dump_data)
    plan = parse_ga100pln(
        plan_data,
        public_key=public_key,
        require_valid_signature=require_valid_signature,
        openssl=openssl,
    )
    # A v1 capture is RIR-bound by its original IDV1 grammar. An extra,
    # rehashed IDV2 section is parseable as preserved extension data, but it
    # cannot promote that legacy container to the native v2 input-binding
    # grade: the original v1 IDV1 algorithm is not independently verified.
    if dump["version"] != 2:
        raise ArtifactError(
            "GA100DMP/GA100PLN input binding requires a GA100DMP v2 capture"
        )
    selected_dump = _select_dmp_card_for_binding(dump, dump_card)
    if isinstance(plan_card, bool) or not isinstance(plan_card, int):
        raise ArtifactError("plan card selector must be an integer index")
    if not 0 <= plan_card < len(plan["cards"]):
        raise ArtifactError("plan card index %d is out of range" % plan_card)
    selected_plan = plan["cards"][plan_card]
    if selected_dump.get("idv2") is None:
        raise ArtifactError(
            "selected GA100DMP card has no verified IDV2 (legacy v1 identity is insufficient)"
        )
    if selected_dump["idv2"] != selected_plan["idv2"]:
        raise ArtifactError("GA100DMP IDV2 does not match GA100PLN target IDV2")
    plan_base = [int(value, 0) for value in selected_plan["base_rows"]]
    if selected_dump["main_passes"][0] != plan_base:
        raise ArtifactError(
            "GA100PLN BASE differs from the complete selected GA100DMP MAIN image"
        )
    snapshot_conditions = {
        name: _compare_conditions_to_snapshot(
            selected_plan["conditions"], selected_dump["register_snapshots"][name]
        )
        for name in ("REGB", "REGA")
    }
    return {
        "dump_sha256": dump["sha256"],
        "plan_sha256": plan["sha256"],
        "dump_card": {
            "index": selected_dump["index"],
            "bdf": selected_dump["bdf"],
            "idv2": selected_dump["idv2"],
            "pci_config_identity": selected_dump["pci_config_identity"],
            "pci_identity_consistent": selected_dump["pci_identity_consistent"],
        },
        "plan_card": {
            "index": selected_plan["index"],
            "idv2": selected_plan["idv2"],
            "post_idv2": selected_plan["post_idv2"],
        },
        "idv2_equal": True,
        "complete_base_equal": True,
        "condition_snapshot_comparison": {
            "scope": (
                "historical DMP REGB/REGA masked comparison only; not a fresh "
                "held-state or execution precondition verdict"
            ),
            "snapshots": snapshot_conditions,
            "execution_preconditions_verified": False,
        },
        "signature": plan["signature"],
        "verification": plan["verification"],
        "roundtrip_level": (
            "B4-MAIN-image-input-binding"
            if selected_plan["typed_rchk_complete"]
            else "P-MAIN-image-input-binding"
        ),
        "binding_scope": {
            "main_image": "complete 512-row DMP MAIN equals GA100PLN BASE",
            "typed_rchk_complete": selected_plan["typed_rchk_complete"],
            "typed_main_plan_binding_complete": selected_plan["typed_rchk_complete"],
            "rir_capture_status": selected_dump["rir_capture_status"],
            "rir_raw_passes_equal": selected_dump["rir_passes_match"],
            "rir_effective_state_verified": False,
            "plan_contains_rir_base": False,
            "effective_fuse_state_bound": False,
            "reason": (
                "GA100PLN BASE/POST bind physical MAIN rows only; GA100DMP v2 "
                "does not require RIR and neither artifact proves effective "
                "RIR-corrected state"
            ),
        },
        "authority": {
            "signature_valid": plan["authority"]["signature_valid"],
            "plan_correct": False,
            "independently_reviewed": False,
            "authorized": False,
            "execution_eligible": False,
        },
    }
