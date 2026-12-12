<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 3 paired journal/anchor commit model (2026-12-12)

## Scope

The prior journal API deliberately separated `prepare()` and `accept()` and
trusted a caller to flush the record between them. The host tests modeled
individual journal and anchor cuts, but no one function checked the complete
stored prior pair, append, anchor update and readback before in-memory
acceptance. This made a valid *model* result depend on unexamined caller
ordering. It did not expose a live OTP path.

The new hardware-inert `xray_otp_journal_commit_pair_model()` receives a
caller-supplied sink interface. It requires the complete prior pair to replay
to the active context, then calls record-append/flush and anchor-write/flush,
reads the pair again, checks all previous bytes, new record and exact anchor,
and only then accepts the event in memory. Any callback error, stale/malformed
pair or mismatched readback sets local poison. The function has no command
callback, cannot be linked under `XRAY_OTP_ENABLE_REAL_HW`, and is linked only
into host/KUnit test targets. The live OTP contract still returns
`-EOPNOTSUPP` for progress, attestation, recovery and execution.

## Fault cases

The host harness primes a complete six-event prefix through
`SOURCE_ASSERTED`, then attempts `ATTEMPT_CONSUMED`. Eleven injected cuts cover
failed pre-read, append before/after effect, torn append, anchor before/after
effect, failed post-read, stale anchor readback, altered prior/new readback
bytes and a changed prior byte during append. Every case poisons the active
context and a second attempt makes no append. Fresh read-only replay is
`POISON` whether the attempt record landed, the pair split or the earlier
source-asserted prefix survived. Corrupted prior bytes, altered prior anchor
and an excessive caller-supplied floor refuse before a new append. A positive
walk through all twelve normal records reaches a structurally matching
`COMPLETE` pair. A KUnit test adds one modeled append failure and recovery
classification, but was not run on this macOS host.

A later absence check also rejects three one-sided states before the first
record of a new session: an anchor body with its presence marker cleared, a
record body without an anchor, and a present anchor with no records. Each
sets local poison and issues no append. This catches an honestly reported
orphaned store; a callback that hides both stores remains outside the model's
trust boundary.
The post-commit readback buffer now uses a checked allocation; allocation
failure locally poisons before any sink callback. This removes a 2,872-byte
kernel stack-frame warning from the model. The Linux 6.12.116 object build and
host fault test pass without that warning, and the macOS Clang ASan/UBSan
host harness passes. These are build and fault-model results only.

Checks: `make -C kernel otp-durable-model-test` passes with `-std=c11
-Wall -Wextra -Werror -pedantic`; the same host test passes under Clang
AddressSanitizer and UndefinedBehaviorSanitizer. These are software cuts,
not physical power cuts.

## Evidence boundary

The sink callbacks are supplied by the test. They can report false flush
success or read from volatile cache. The model has no trusted high-water
anchor, exclusive kernel PCI owner, hardware source-low witness, real storage
backend or no-reload guarantee. A restored old journal and anchor pair is
undetectable if the independently supplied floor is rolled back with them.
Consequently this work does not advance electrical qualification, durable
poison recovery or OTP execution eligibility.

Sources: `kernel/170hx_xray_otp_durable_model.{h,c}`,
`kernel/170hx_xray_otp_durable_model_host_test.c`, `kernel/Makefile`, and
`kernel/170hx_xray_otp_kunit.c`.
