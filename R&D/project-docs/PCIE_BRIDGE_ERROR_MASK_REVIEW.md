<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# PCIe ancestor error-mask review

Console's PCIe hunt helper proposes changing PCIe error reporting on **every
ancestor bridge** of the GPU. Its current implementation at
[`6afdf815`, `bar0.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/bar0.py)
uses `0x0400` as a PCI Command SERR# mask. The
[Linux PCI register definitions](https://github.com/torvalds/linux/blob/master/include/uapi/linux/pci_regs.h)
assign **SERR# to `0x0100`** and **INTx Disable to `0x0400`**. Thus that
source change clears a different bit from the one its text names. Its other
2.1.2 widens the proposed targets to Bridge Control, all PCIe Device Control
error-reporting bits, Root Control, Root Error Command, and broad AER masks.
These can affect other devices below a shared bridge and can hide hardware
errors. XRAY's offline delta model still covers the earlier narrow proposal;
its output is **not** a complete 2.1.2 mask plan.

XRAY supplies an **independent read-only snapshot and offline review**:

```text
python3 xray_pcie_bridge_error_review.py capture \
  --bdf 0000:01:00.0 \
  --out /private/new-bridge-snapshot.json

python3 xray_pcie_bridge_error_review.py review \
  --snapshot /private/new-bridge-snapshot.json \
  --out /private/new-bridge-review.json
```

`capture` resolves the endpoint's real sysfs path, records each exact ancestor
bridge from root toward the GPU, and reads up to 4,096 PCI configuration bytes
per bridge with `O_RDONLY`. Before reading endpoint config, it refuses when a
reporting-capable ancestor says its DLL link is down. Missing DLL reporting is
inconclusive, and a link can drop after the check. The offline review labels
each captured bridge as `active`, `down`, `not-reported`, or `unavailable` as
applicable; a reported-down bridge cannot enter a fresh capture. It records
the entire captured image, byte count,
SHA-256, PCI identity, physical sysfs path and endpoint identity. A 256-byte
config capture cannot establish whether an AER extended capability exists;
the review labels it unavailable. A missing capability is never turned into
an invented zero-valued register. `review` uses only the saved JSON and does
not access hardware.

For each present target register, the report gives its offset, width, original
value, clear/set masks, proposed value, whether a change would be needed, and
the **original bits within the affected mask** for a possible masked rollback.
It does not produce a write command or an executable transaction. Its output
always says `execution_authorized: false`. The review refuses malformed or
cyclic capability lists, a non-bridge ancestor, an inconsistent physical chain,
and changed snapshot hashes. Keep snapshots private because they contain exact
host topology and raw configuration bytes.

## Rollback and recovery blockers

- Ancestor bridges can be shared by unrelated PCIe devices. A GPU scoped
  maintenance lock cannot own all traffic or error handling on that bridge.
- The saved register values can change between capture and any later manual
  action. A whole-word restore could overwrite independent changes; even a
  masked restore needs a fresh read and a bridge owner.
- During a reset, hotplug event, or fatal link failure, config space may be
  unavailable and rollback may be impossible. A reboot is not proof that
  every bridge returned to its prior state.
- Suppressing fatal reporting or masking AER errors can conceal a fault that
  deserves host-level diagnosis. There is no host-specific recovery or
  fault-injection qualification for this proposal.

The focused tests use synthetic 256-byte and 4-KiB bridge images. They verify
the corrected SERR# mask preserves INTx Disable, ancestor order, masked
rollback values, missing AER handling, hash binding, malformed capability
refusal, and a reported-down link being refused before endpoint config access.
No bridge error-mask write has been integrated into XRAY.
