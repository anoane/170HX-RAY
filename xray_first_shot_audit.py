#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline first-shot and conditioning audit for retained glitch attempt logs.

This module reads a caller-supplied JSONL file. It has no hardware transport,
does not issue a pulse, and does not infer a success rate from a collection of
successful settings. The input's capture scope is a caller claim, not proof
that every attempted pulse was retained.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

RECORD_SCHEMA = "170hx-xray-first-shot-record-v1"
REPORT_SCHEMA = "170hx-xray-first-shot-audit-v1"
CAPTURE_SCOPES = ("complete-attempts", "successful-settings-only", "unknown")
ROLES = ("conditioning", "probe")
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_RECORDS = 100_000
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_FIELDS = frozenset(
    ("schema", "card_id", "boot_id", "shot_index", "role", "settings_id", "outcome")
)


class FirstShotAuditError(ValueError):
    """The retained attempt log is malformed or cannot support an audit."""


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise FirstShotAuditError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise FirstShotAuditError(f"nonfinite JSON value {value!r}")


def _identifier(value: Any, label: str) -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise FirstShotAuditError(f"{label} must be a nonempty ASCII identifier")
    return value


def _record(value: Any, line_number: int) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != _FIELDS:
        raise FirstShotAuditError(f"line {line_number}: wrong record fields")
    if value["schema"] != RECORD_SCHEMA:
        raise FirstShotAuditError(f"line {line_number}: unsupported record schema")
    for field in ("card_id", "boot_id", "settings_id", "outcome"):
        _identifier(value[field], f"line {line_number} {field}")
    shot_index = value["shot_index"]
    if (
        not isinstance(shot_index, int)
        or isinstance(shot_index, bool)
        or not 1 <= shot_index <= MAX_RECORDS
    ):
        raise FirstShotAuditError(
            f"line {line_number}: shot_index must be 1..{MAX_RECORDS}"
        )
    if value["role"] not in ROLES:
        raise FirstShotAuditError(
            f"line {line_number}: role must be conditioning or probe"
        )
    return value


def parse_jsonl(data: bytes | str) -> list[dict[str, Any]]:
    """Parse bounded, strict UTF-8 JSONL without accepting duplicate keys."""
    if isinstance(data, bytes):
        if len(data) > MAX_INPUT_BYTES:
            raise FirstShotAuditError("attempt log exceeds input size limit")
        try:
            data = data.decode("utf-8", "strict")
        except UnicodeError as exc:
            raise FirstShotAuditError("attempt log must be UTF-8") from exc
    elif not isinstance(data, str):
        raise FirstShotAuditError("attempt log must be bytes or text")
    if len(data.encode("utf-8")) > MAX_INPUT_BYTES:
        raise FirstShotAuditError("attempt log exceeds input size limit")
    result: list[dict[str, Any]] = []
    for line_number, line in enumerate(data.splitlines(), 1):
        if not line.strip():
            continue
        if len(result) >= MAX_RECORDS:
            raise FirstShotAuditError("attempt log exceeds record limit")
        try:
            value = json.loads(
                line,
                object_pairs_hook=_unique_pairs,
                parse_constant=_invalid_constant,
            )
        except (json.JSONDecodeError, TypeError) as exc:
            raise FirstShotAuditError(f"line {line_number}: invalid JSON") from exc
        result.append(_record(value, line_number))
    if not result:
        raise FirstShotAuditError("attempt log contains no records")
    return result


def _count(records: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    return dict(sorted(Counter(str(row["outcome"]) for row in records).items()))


# A single bounded aggregation keeps the boot, role and settings tallies aligned.
# pylint: disable-next=too-many-locals,too-many-branches,too-many-statements
def audit_records(
    records: Sequence[Mapping[str, Any]], *, capture_scope: str = "unknown"
) -> dict[str, Any]:
    """Summarize observed attempts without converting a tally to hit probability."""
    if capture_scope not in CAPTURE_SCOPES:
        raise FirstShotAuditError("unsupported capture scope")
    if not records or len(records) > MAX_RECORDS:
        raise FirstShotAuditError("record count is outside 1..100000")
    by_boot: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    all_records: list[dict[str, Any]] = []
    for index, value in enumerate(records, 1):
        if not isinstance(value, Mapping):
            raise FirstShotAuditError(f"record {index} must be an object")
        row = _record(dict(value), index)
        key = (row["card_id"], row["boot_id"])
        if by_boot[key] and row["shot_index"] <= by_boot[key][-1]["shot_index"]:
            raise FirstShotAuditError(
                f"card {key[0]} boot {key[1]} shot indexes are not strictly increasing"
            )
        by_boot[key].append(row)
        all_records.append(row)

    missing_first: list[dict[str, str]] = []
    missing_intermediate: list[dict[str, Any]] = []
    first_as_conditioning: list[dict[str, str]] = []
    conditioning_before_probe: list[dict[str, str]] = []
    first: list[dict[str, Any]] = []
    later: list[dict[str, Any]] = []
    boots: list[dict[str, Any]] = []
    for (card_id, boot_id), rows in sorted(by_boot.items()):
        indexes = [row["shot_index"] for row in rows]
        identity = {"card_id": card_id, "boot_id": boot_id}
        if indexes[0] != 1:
            missing_first.append(identity)
        for before, after in zip(indexes, indexes[1:]):  # noqa: RUF007 - Python 3.9
            if after != before + 1:
                missing_intermediate.append(
                    {**identity, "missing_after": before, "next_observed": after}
                )
        first_row = next((row for row in rows if row["shot_index"] == 1), None)
        if first_row is not None:
            first.append(first_row)
            if first_row["role"] == "conditioning":
                first_as_conditioning.append(identity)
        later.extend(row for row in rows if row["shot_index"] > 1)
        first_probe = next(
            (row["shot_index"] for row in rows if row["role"] == "probe"), None
        )
        if first_probe is not None and any(
            row["role"] == "conditioning" and row["shot_index"] < first_probe
            for row in rows
        ):
            conditioning_before_probe.append(identity)
        boots.append(
            {
                **identity,
                "observed_shots": len(rows),
                "first_observed_index": indexes[0],
                "last_observed_index": indexes[-1],
                "first_shot_observed": first_row is not None,
                "first_shot_role": first_row["role"] if first_row else None,
                "outcome_counts": _count(rows),
            }
        )

    by_role = {
        role: _count([row for row in all_records if row["role"] == role])
        for role in ROLES
    }
    settings_ids = sorted({row["settings_id"] for row in all_records})
    by_settings = {
        setting: _count([row for row in all_records if row["settings_id"] == setting])
        for setting in settings_ids
    }
    flags = []
    if missing_first:
        flags.append("missing-first-shot")
    if missing_intermediate:
        flags.append("missing-intermediate-shot")
    if first_as_conditioning:
        flags.append("first-shot-used-for-conditioning")
    if conditioning_before_probe:
        flags.append("probe-after-conditioning")
    if any(row["role"] == "conditioning" for row in all_records):
        flags.append("conditioning-present-separate-from-probe")
    if capture_scope != "complete-attempts":
        flags.append("incomplete-or-unattested-attempt-denominator")
    if capture_scope == "successful-settings-only":
        flags.append("success-selected-corpus")
    return {
        "schema": REPORT_SCHEMA,
        "capture_scope": capture_scope,
        "capture_scope_is_caller_claim": True,
        "records_observed": len(all_records),
        "boots_observed": len(boots),
        "cards_observed": len({row["card_id"] for row in all_records}),
        "settings_observed": len(settings_ids),
        "outcome_counts": _count(all_records),
        "first_shot_outcome_counts": _count(first),
        "later_shot_outcome_counts": _count(later),
        "outcome_counts_by_role": by_role,
        "outcome_counts_by_settings": by_settings,
        "boots": boots,
        "missing_first_shot_boots": missing_first,
        "missing_intermediate_shots": missing_intermediate,
        "first_shot_conditioning_boots": first_as_conditioning,
        "conditioning_before_first_probe_boots": conditioning_before_probe,
        "flags": flags,
        "hit_rate": None,
        "hit_rate_reason": (
            "Observed or success-selected settings do not independently establish "
            "a complete attempted-pulse denominator or population success rate."
        ),
        "hardware_transport_present": False,
        "pulses_issued": 0,
        "writes_performed": 0,
    }


def _read_regular_file(path: Path) -> bytes:
    if path.is_symlink():
        raise FirstShotAuditError("input symlink is not accepted")
    try:
        flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as source:
            metadata = os.fstat(source.fileno())
            if not stat.S_ISREG(metadata.st_mode):
                raise FirstShotAuditError("input must be a regular file")
            if metadata.st_size > MAX_INPUT_BYTES:
                raise FirstShotAuditError("attempt log exceeds input size limit")
            data = source.read(MAX_INPUT_BYTES + 1)
            if len(data) > MAX_INPUT_BYTES:
                raise FirstShotAuditError("attempt log exceeds input size limit")
            return data
    except OSError as exc:
        raise FirstShotAuditError(f"cannot read input: {exc}") from exc


def main(argv: Sequence[str] | None = None) -> int:
    """Print a bound, hardware-inert JSON audit of a regular JSONL file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", required=True, type=Path, help="retained JSONL attempt log"
    )
    parser.add_argument(
        "--capture-scope",
        choices=CAPTURE_SCOPES,
        default="unknown",
        help="caller claim about whether failed attempts were also retained",
    )
    args = parser.parse_args(argv)
    try:
        raw = _read_regular_file(args.input)
        result = audit_records(parse_jsonl(raw), capture_scope=args.capture_scope)
    except FirstShotAuditError as exc:
        parser.exit(2, f"first-shot audit: {exc}\n")
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    json.dump(result, sys.stdout, sort_keys=True, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
