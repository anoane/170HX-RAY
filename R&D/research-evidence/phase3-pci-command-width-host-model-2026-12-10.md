<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 3: PCI COMMAND width in the hardware-inert owner model

The [Linux PCI register definitions](https://github.com/torvalds/linux/blob/master/include/uapi/linux/pci_regs.h)
define PCI COMMAND at config offset `0x04` as **16 bits**, with memory-space
decode at bit 1. XRAY's fake-owner model stores a synthetic captured command
in a `u32` so tests can inject malformed caller data. The previous initializer
checked only the selected low bits: a mask, expected value or captured command
with bit 16 set could pass, and a later observed high-bit change did not poison
the fake transaction if its selected low bits stayed equal.

A red test added `pci-command-upper` to the pre/post fake-command invariant
matrix and malformed initialization cases. It failed before the fix with
`pre-command invariant pci-command-upper: got 0 expected -89`. The corrected
model rejects any bit above bit 15 in the mask, expected value and initial
capture; every revalidation rejects a newly observed high bit and poisons the
model before or after a fake command as applicable. The complete fake-owner
host test now passes.

On a Linux host with the required development headers, the intended public
host-test target is `make -C kernel otp-model-test`. The December 10 macOS
run used `HOSTCFLAGS='-I/tmp/xray-otp-host-compat -DEUCLEAN=117'` with
unbundled local compatibility headers; that exact invocation is not a
fresh-clone reproduction recipe. This is **hardware-inert** evidence. It does
not show that the real kernel module owns a PCI device, samples PCI config
correctly, holds BAR
resources or safely executes an irreversible command. The real progress
ioctls remain `EOPNOTSUPP`, and Phase 3 remains open/NO-GO.
