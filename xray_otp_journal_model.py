#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pure state model for sealed-executor journal and power-loss boundaries.

This is a fault-injection model, not an executor.  It contains no hardware or
filesystem mutation and deliberately has no cleanup-and-retry transition after
volatile setup or an ambiguous programming attempt.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class JournalModelError(Exception):
    """Invalid journal order or unsupported recovery transition."""


class JournalRecord(str, Enum):
    SESSION_CREATED = "SESSION_CREATED"
    CAPSULE_VERIFIED = "CAPSULE_VERIFIED"
    PREFLIGHT_VERIFIED = "PREFLIGHT_VERIFIED"
    SETUP_INTENT = "SETUP_INTENT"
    WATCHDOG_ARMED = "WATCHDOG_ARMED"
    SOURCE_ASSERTED = "SOURCE_ASSERTED"
    ATTEMPT_CONSUMED = "ATTEMPT_CONSUMED_COMMAND_MAY_HAVE_ISSUED"
    COMMAND_IDLE = "COMMAND_IDLE"
    SOURCE_LOW = "SOURCE_LOW"
    POST_VERIFIED = "POST_VERIFIED"
    PENDING_COLD = "PENDING_COLD"
    COMPLETE = "COMPLETE"


RECORD_ORDER = tuple(JournalRecord)
SETUP_INDEX = RECORD_ORDER.index(JournalRecord.SETUP_INTENT)
ATTEMPT_INDEX = RECORD_ORDER.index(JournalRecord.ATTEMPT_CONSUMED)
PENDING_COLD_INDEX = RECORD_ORDER.index(JournalRecord.PENDING_COLD)
COMPLETE_INDEX = RECORD_ORDER.index(JournalRecord.COMPLETE)


@dataclass(frozen=True)
class PowerLossDecision:
    """Conservative disposition after power loss at one durable boundary."""

    last_durable_record: str | None
    disposition: str
    poisoned: bool
    attempt_consumed: bool
    same_session_retry_permitted: bool
    fresh_session_permitted: bool
    required_action: str


def _record_index(last_durable_record: JournalRecord | str | None) -> int:
    if last_durable_record is None:
        return -1
    try:
        record = (
            last_durable_record
            if isinstance(last_durable_record, JournalRecord)
            else JournalRecord(last_durable_record)
        )
    except ValueError as exc:
        raise JournalModelError("unknown durable journal record") from exc
    return RECORD_ORDER.index(record)


def validate_durable_prefix(
    records: tuple[JournalRecord | str, ...],
) -> tuple[JournalRecord, ...]:
    """Require an exact, gap-free, append-only prefix of the journal grammar."""
    normalized = []
    for record in records:
        try:
            normalized.append(
                record if isinstance(record, JournalRecord) else JournalRecord(record)
            )
        except ValueError as exc:
            raise JournalModelError("unknown durable journal record") from exc
    expected = RECORD_ORDER[: len(normalized)]
    if tuple(normalized) != expected:
        raise JournalModelError(
            "durable journal is duplicated, reordered, or has a gap"
        )
    return tuple(normalized)


def simulate_unexpected_power_loss(
    last_durable_record: JournalRecord | str | None,
) -> PowerLossDecision:
    """Classify a crash after *last_durable_record* reached stable storage.

    Before SETUP_INTENT, the incomplete session is refused and a fresh session
    may start only after normal validation.  From SETUP_INTENT through
    POST_VERIFIED, uncertainty is terminal poison.  PENDING_COLD explicitly
    authorizes a cold transition, but never a retry.  COMPLETE is already a
    terminal success record.
    """
    index = _record_index(last_durable_record)
    label = None if index < 0 else RECORD_ORDER[index].value
    attempt_consumed = index >= ATTEMPT_INDEX
    if index < SETUP_INDEX:
        return PowerLossDecision(
            label,
            "refused-before-setup",
            False,
            False,
            False,
            True,
            "discard the incomplete session; repeat full load/verify/preflight",
        )
    if index < PENDING_COLD_INDEX:
        return PowerLossDecision(
            label,
            "poisoned-after-setup",
            True,
            attempt_consumed,
            False,
            False,
            "retain durable poison; investigate externally; never retry or clean up",
        )
    if index == PENDING_COLD_INDEX:
        return PowerLossDecision(
            label,
            "pending-cold-recovery",
            False,
            True,
            False,
            False,
            "perform fresh cold capture and exact-current recovery verification",
        )
    if index == COMPLETE_INDEX:
        return PowerLossDecision(
            label,
            "complete",
            False,
            True,
            False,
            False,
            "preserve attestation and begin no implicit follow-on epoch",
        )
    raise JournalModelError("journal boundary is not representable")
