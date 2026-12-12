<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 3: terminal state before owner handoff — 2026-12-12

## Scope and finding

This is a hardware-inert ownership-model fault test. The policy layer can
transition from `PENDING_COLD` to terminal `COMPLETE` without knowing whether
the fake device owner has released its session, transaction and device locks.
Before this change, `xray_otp_model_unlock()` skipped its pending-cold device
revalidation after that terminal transition. A modeled AER event then left
the policy terminal but clean, and the owner could release the session lock
with an invalidated device snapshot. This is a sequencing weakness in the
model, not evidence that any real OTP command ran.

The new owner guard refuses release with `-EUCLEAN` whenever a terminal
policy began setup and still holds a modeled lock. It preserves lock depth.
The normal source-low, durable-attempt `PENDING_COLD` handoff still works, and
a pre-setup terminal refusal can still release its locks. The model never
interprets a terminal `COMPLETE` claim in the original owner as proof of a
cold reboot or source isolation.

## Regression evidence

- The host test prepares one fake command, advances to `PENDING_COLD`, marks
  the policy `COMPLETE` before handoff, injects a modeled AER event, and
  expects the first owner unlock to refuse without lowering lock depth.
- Compiling the current host test against the previous committed model
  reproduced the defect: the assertion expecting `-EUCLEAN` failed.
- The corrected model passed the Linux host test and GCC AddressSanitizer /
  UndefinedBehaviorSanitizer run. The matching KUnit object compiled against
  Debian `6.12.121+deb13-arm64` headers; the suite was not run.

## Remaining boundary

There is no real PCI owner, authenticated cold witness, persistent poison
journal, trusted root, waveform interlock or electrical qualification here.
The live irreversible ioctl continues to return `EOPNOTSUPP`. A future owner
must make cold completion a separate epoch decision with durable evidence,
not an in-session policy call.
