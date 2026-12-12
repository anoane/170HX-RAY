<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 3: same-object ownership-model initialization must fail closed

## Finding

The hardware-inert `xray_otp_model_init()` previously cleared its entire
context on every otherwise valid call. Reusing the *same* object while its
fake command window was open erased the command count, lock depth and
observed ownership state. Reusing it after an AER-triggered poison likewise
erased the model's local poison marker. The newly added host regression fails
against the prior committed source at its expected `-EALREADY` assertion.

## Correction

The constructor now requires all-zero, never-used storage and returns
`-EALREADY` before modifying an initialized context. Host and KUnit fixtures
explicitly clear their model storage only when starting an independent test
case. Regressions check that a refused second initialization preserves an
open command window and a poisoned snapshot byte for byte.

This is **local memory-object hardening**, not persistent no-retry safety.
A caller that replaces the object or resets memory can still lose history.
A production executor needs a trusted persistent journal and high-water
anchor, actual PCI ownership, command-boundary checks, electrical proof and
power-loss recovery. The live OTP ioctl remains `EOPNOTSUPP`.

## Verification

- The earlier committed model source fails the new host assertion before the
  fix; the corrected strict-warning host test passes.
- The corrected host test passes with AddressSanitizer and
  UndefinedBehaviorSanitizer on Linux `6.12.116+deb13-amd64`.
- KUnit source and supporting objects compile against that kernel's headers.
  The KUnit suite was not run; object compilation is narrower than a runtime
  KUnit pass. An unrelated durable-model object still reports its existing
  large-frame warning.

Sources: `kernel/170hx_xray_otp_model.{c,h}`,
`kernel/170hx_xray_otp_model_host_test.c`, and
`kernel/170hx_xray_otp_kunit.c`.
