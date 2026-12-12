<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 3: same-context journal initialization fail-stop (2026-12-12)

## Finding

This is a hardware-inert host/KUnit model review. The previous
`xray_otp_journal_init()` unconditionally zeroed its context. A second call
on the *same* object erased an accepted `SESSION_CREATED` event and a
failed-accept poison condition, leaving it ready to prepare another first
record. The new host assertion failed against the earlier code before the
guard was added.

## Correction and boundary

The constructor now accepts only a zero-initialized, never-used context.
It returns `-EALREADY` for active, replayed or invalid objects, preserving
their state. Host and KUnit tests initialize fresh fixtures explicitly and
the KUnit fixture checks same-object reinitialization refusal.

This check is **local to one memory object**. It cannot stop a caller from
zeroing that memory, creating another context, reloading the module, or
restoring an older snapshot. A production no-retry guarantee still requires
an independently persistent, rollback-resistant session/high-water record,
kernel-owned device and journal, qualified flush/anchor ordering, and
power-loss testing. The live OTP module remains `-EOPNOTSUPP` and does not
link this journal model.

Sources: `kernel/170hx_xray_otp_journal.{c,h}`,
`kernel/170hx_xray_otp_journal_host_test.c`,
`kernel/170hx_xray_otp_kunit.c`.

## Checks

`make -C kernel otp-journal-test` passed with strict warnings. The same host
test passed with Clang AddressSanitizer and UndefinedBehaviorSanitizer.
KUnit source was updated but not run on this macOS host; Linux kernel headers
and a KUnit runtime are needed for that check.
