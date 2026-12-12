<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 3: bind fake-owner policy generation and epoch to the device

**Scope:** hardware-inert transaction model only. The live OTP module still
returns `EOPNOTSUPP` for progress and execution and has no qualified command
path. No GPU, BAR, voltage controller or fuse was accessed.

## Reproduced gap

At public base `0beaabf`, `xray_otp_model_revalidate()` compared the observed
PCI/device generation and epoch with the expected device snapshot, but did not
compare the policy context's `probe_generation` and `device_epoch` with that
snapshot. A policy context for a different generation could therefore reach
the **fake** command boundary if the two device snapshots matched each other.
The host regression was added first. On the unmodified model it failed at
`xray_otp_model_fake_command_begin()` because the call returned success where
the regression required a durable fail-stop. This is a model bug, not evidence
that the contract-only live module can issue a command.

The model now refuses mismatched policy/device generations at initialization.
At both pre-command and post-command revalidation it also compares the policy
generation and epoch with the immutable expected snapshot. A mismatch before
the fake boundary prevents the command count from advancing and poisons an
already dirty session. A mismatch after the boundary leaves the command
window open and poisons the session, preserving uncertainty and forbidding
retry. Existing negative initialization tests now bind their policy fields to
the valid fixture so they continue to test their intended PCI-command and
identity conditions instead of passing for an unrelated zero policy epoch.

The [host regression](../../kernel/170hx_xray_otp_model_host_test.c) covers
wrong generation and epoch at initialization, generation change before the
fake boundary and epoch change after it. The [KUnit test](../../kernel/170hx_xray_otp_kunit.c)
mirrors these cases. `make -C kernel otp-model-test` passes in a Debian 13
arm64 container with `-Wall -Wextra -Werror`; an ASan/UBSan build of the same
test also passes. The KUnit object and its three dependency objects compiled
against Debian `linux-headers-6.12.121+deb13-arm64`; module `MODPOST` could
not complete because those distro headers did not export KUnit assertion
symbols (`__kunit_do_failed_assertion`, `__kunit_abort` and formatters). KUnit
runtime execution remains unverified on a KUnit-enabled kernel.

**Confidence:** 100% in the bounded pre-fix fake-model acceptance and the
post-fix Linux host-test results; 95% that the KUnit source compiles on the
tested headers, with runtime unverified. This does not establish a real PCI
owner, fresh config/BAR reads, a persistent poison journal, kernel-held trust,
electrical qualification, or permission to write. Those Phase-3 gates remain
open.
