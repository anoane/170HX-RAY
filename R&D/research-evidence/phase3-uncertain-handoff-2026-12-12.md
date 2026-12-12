<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Phase 3 fake-owner handoff audit — 2026-12-12

## Scope and finding

This is an offline audit of `kernel/170hx_xray_otp_model.[ch]`, not a physical
OTP transaction. The model has no PCI binding, BAR mapping, controller command,
programming pulse or persistent storage. The live contract remains
`XRAY_OTP_REAL_HW_SUPPORTED=0` and returns `-EOPNOTSUPP` for preflight,
execution and recovery.

The former `xray_otp_model_unlock()` checked only lock order. After
`fake_command_begin()`, it could release the session lock while
`command_window_open=true`; it could also release after `fake_command_end()`
closed the window but the policy remained `COMMAND_UNCERTAIN`. A second owner
could therefore be modeled as entering before idle, source-low and operation
verification. The added host regression first failed against that code at its
assertion expecting a refused session-lock release.

## Corrected model invariant

- Releasing any modeled lock after setup begins and before a valid
  `PENDING_COLD` handoff triggers a terminal fault without decrementing lock
  depth. The handoff requires `source_proven_low`, `journal_durable` and
  `attempt_consumed`, plus a closed command window.
- A poisoned setup cannot release ownership through this model. There is no
  qualified isolation or recovery transition that could make such a handoff
  safe. Adding one needs separately proven electrical behavior and durable
  recovery; this change does not invent it. Retained lock depth is an abstract
  quarantine token, not a recommendation to hold a sleeping kernel mutex
  across power loss.
- A pre-setup lock may still be released in reverse rank order. A fully
  verified `PENDING_COLD` state may also release the locks in reverse order.
- No command retry or controller cleanup is introduced after poison.

The host regression covers release during an open command, after the fake
command returns but before idle/source-low, during dirty setup, and forged
`PENDING_COLD` states lacking source-low, durable-attempt or consumed-attempt
proof. It also covers the normal
`COMMAND_IDLE → SOURCE_LOW → OP_VERIFIED → PENDING_COLD` handoff. A matching
KUnit case covers the open and post-command hazards and the valid handoff.

## Verification

- Before fix: the new host test failed at the open-command unlock assertion;
  the old model returned success.
- After fix: `make otp-model-test` passed in an AArch64 Debian 13-slim Linux
  container with `build-essential` and `linux-libc-dev` installed.
- After fix: `make KDIR=/usr/src/linux-headers-6.12.121+deb13-arm64
  otp-kunit-objects` compiled the KUnit, policy, model and journal objects in
  an isolated copy of `kernel/` inside the same AArch64 container.
- After fix: the same host test passed under Mac Clang with
  `-fsanitize=address,undefined -fno-omit-frame-pointer` and temporary
  Linux-UAPI type shims. `git diff --check` passed.
- KUnit source was extended and compiled, but its suite was **not run** in this
  pass. No real GPU, PCI endpoint or OTP controller was accessed.

This closes a specific state-model bug. It does not create the kernel-owned
executor, a durable poison journal, an electrical qualification, or a safe
physical recovery path.
