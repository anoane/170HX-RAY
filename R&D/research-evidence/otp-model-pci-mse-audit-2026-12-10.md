<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Hardware-inert OTP model: PCI memory-decode invariant

Audited 2026-12-10. This finding concerns the fake PCI ownership model. The
production OTP contract still owns no PCI device, maps no BAR, issues no fuse
command, and returns `EOPNOTSUPP` for execution. This test is **not** an
electrical qualification or an execution approval.

## Reproduced gap

At prior public commit `0e7a64d02296cc1c14a267f2f37b1db69e97e119`,
`xray_otp_model_init` accepted `pci_command_mask=0` and
`pci_command_expected=0` while a separately supplied `memory_decode` Boolean
was true. `xray_otp_model_revalidate` compared only masked raw PCI COMMAND
bits. A later raw Memory Space Enable (`MSE`, bit 1) transition from `1` to
`0` could therefore be hidden if the Boolean were stale true. The same issue
affected any mask that omitted bit 1.

The new negative regression rejects missing MSE coverage, an expected MSE
value of zero, and an initial raw PCI COMMAND word inconsistent with the
declared masked expectation. Compiling the prior model against that regression
fails at its first missing-mask assertion; the corrected model passes it.
The fix is in [the fake owner model](../../kernel/170hx_xray_otp_model.c),
with cases in [the host fault test](../../kernel/170hx_xray_otp_model_host_test.c).
The model now requires MSE in the mask and expected value and checks that the
initial raw command word matches the declared expectation.

## Verification and limits

- The corrected model host test passed under Linux GCC with AddressSanitizer
  and UndefinedBehaviorSanitizer. The prior model failed the new negative
  regression with assertion exit 134.
- The journal host fault test passed under Apple Clang with AddressSanitizer
  and UndefinedBehaviorSanitizer. The journal was not changed.
- `git diff --check` passed on the changed C files.

This establishes a stricter invariant **inside the offline model only**. It
does not prove a future kernel driver reads a fresh PCI COMMAND value, that a
derived decode flag is trustworthy, that BAR ownership is exclusive, or that
the physical device remains stable while a command runs. A real device owner,
trusted journal, independent source-low proof and electrically measured
command path are still required before any irreversible action can be
considered.
