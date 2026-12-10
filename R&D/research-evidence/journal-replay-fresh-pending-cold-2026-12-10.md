<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Hardware-inert journal replay hardening, 2026-12-10

## Reproduced model gap

The C replay entry point previously required only a nonzero next sequence
and an unreplayed context. If `xray_otp_journal_accept()` had already marked a
context invalid, calling replay with no records and minimum sequence zero
overwrote `invalid` with false and returned `NO_RECORD`. Replay on an active
writer was also admitted. A second independent review found that direct
`accept()` admitted a CRC-correct sequence-zero `SESSION_CREATED` record on a
zeroed context: the record had zero generation, epoch, capsule and nonce,
and CRC32C `0xabdd606a`. A freshly initialized context also reported
`NO_RECORD` before any storage lookup. These were internal fault-model errors, not an
observed GPU or storage-device behavior. The ordinary OTP module does not
link this journal model or expose an execution command.

Replay now requires a fresh initialized context with sequence one, no prior
event, no previous CRC, nonzero bound identity and no invalid/replayed flag.
An active, failed or forged sequence-one context is marked invalid and
returns `-EPERM`; a zero-sequence context is rejected with `-EINVAL` and
classified as poison. Neither can clear a previous failure. `prepare()` and
`accept()` require initialized nonzero bindings;
the exact forged record is a regression fixture. `UNCHECKED` is distinct
from an empty replay's `NO_RECORD` result; a zeroed/uninitialized context is
classified as poison. Host and
KUnit regression cases cover active-writer replay, failed-accept replay and
refusal of any later record. The anchor-pair replay helper applies the same
fresh-context check and poisons an active context rather than leaving it
available for a later append.

The C recovery classifier also previously grouped a valid `PENDING_COLD`
prefix with ambiguous setup states. It now reports a distinct read-only
`PENDING_COLD` state, matching the offline Python decision model's pause
boundary. This classification does not permit a same-session retry, an
automatic next epoch, or an OTP command. A genuine cold capture and a new
reviewed rebase are still required.
The host anchor-pair cut matrix now checks all exact prefixes through
`COMPLETE` and both one-sided partial commits through `PENDING_COLD`.
The modeled final event itself carries no cold-capture witness.

## Verification and limits

- `make -C kernel otp-journal-test HOSTCC=clang
  HOSTCFLAGS='-fsanitize=address,undefined -fno-omit-frame-pointer'` passed.
- The Debian 13 ARM64 Linux 6.12.118 Kbuild container compiled both
  `170hx_xray_otp_journal.o` and `170hx_xray_otp_kunit.o` with `W=1
  KCFLAGS=-Werror`. This is a compile gate; KUnit was not executed in a
  configured kernel.
- `python3 -B -m unittest -q tests.test_sealed_capsule` passed 19 tests with
  three explicit skips. The Python model was not changed.
- The changed C/H files pass the pinned Linux v6.12 clang-format policy with
  SHA-256 `32679a26a81ca0346045382f17c1e3af78922cc7f09ae0a65914a5958f55da44`.

This remains a process-crash/replay model. CRC32C is not authentication;
`fsync()` in its host test is not a measured power-loss guarantee. No
persistent sink, rollback-resistant anchor, exact device owner, electrical
source-low proof or qualified fuse-write path was added. All irreversible
execution remains **NO-GO**.
