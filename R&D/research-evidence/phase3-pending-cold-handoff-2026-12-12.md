<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Phase 3 pending-cold handoff and journal replay audit — 2026-12-12

## Reproduced model defect

The first ownership guard stopped release during dirty setup and an uncertain
command. It still allowed `xray_otp_model_unlock(SESSION)` at a valid
`PENDING_COLD` state without a final device revalidation. A probe-generation,
identity or BAR change after post-command revalidation could therefore be
modeled as a clean handoff. A new host test followed the real policy sequence
through `COMMAND_IDLE`, `SOURCE_LOW`, `OP_VERIFIED` and `PENDING_COLD`, changed
the observed probe generation, and failed against the old model: unlock
returned success instead of poison.

The first fix revalidated at the first handoff step, while all three modeled
locks were still held. A second regression then changed board identity between
the session-lock and transaction-lock releases. That intermediate release also
passed in the first fix. The final model revalidates the complete captured
device and policy generation/epoch before **every** handoff unlock while the
remaining modeled locks are held. It prevents relocking midway through or
after a completed handoff; a later epoch needs a new model/session. A mismatch
poisons the session and leaves lock depth unchanged.
Direct `xray_otp_model_revalidate()` now also refuses an already poisoned or
terminal policy; an unchanged PCI snapshot cannot rehabilitate a failed
transaction. Host and KUnit tests cover both cases.

This remains a single-threaded, hardware-inert model. It does not prove that
a future PCI driver holds the required locks against real hotplug or that a
physical controller is de-energized. The retained model lock depth represents
quarantine, not an instruction to hold a sleeping Linux mutex across power
loss. No production recovery path was added.

## Journal checks and bounded result

The version-1 journal grammar permits one `ATTEMPT_CONSUMED` event and no
retry. A duplicate attempt record fails CRC-chain/sequence validation and
leaves the replay or active context invalid; a further command-stage record
cannot be prepared. The new host regression exercises both duplicate replay
and duplicate active-context acceptance. No fail-open transition was found
in that narrow grammar.

The record API still cannot itself prove a durable flush. Unanchored replay
can classify the bytes in an intact old prefix, but cannot detect rollback of
both journal and anchor without an independent trusted high-water value.
`PENDING_COLD` and `COMPLETE` from such replay are read-only descriptions of
the supplied bytes, not authorization for a new epoch or a controller command.
No live sink, anchor or trust-consumption path was added. The live contract
keeps `XRAY_OTP_REAL_HW_SUPPORTED=0` and returns `-EOPNOTSUPP` for preflight,
execution and recovery.

## Verification

- The first handoff regression failed on the old model at the expected session
  unlock assertion. The next regression failed on the intermediate transaction
  unlock after the first fix. Both pass after per-step revalidation.
- `make otp-model-test otp-journal-test` passed in an AArch64 Debian 13-slim
  Linux container using an isolated copy of `kernel/`.
- KUnit, policy, model and journal objects compiled against Debian
  `6.12.121+deb13-arm64` headers. The KUnit suite was **not run**.
- The model host test passed under Mac Clang ASan/UBSan. No GPU or PCI device
  was accessed.
