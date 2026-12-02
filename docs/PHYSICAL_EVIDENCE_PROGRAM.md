<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Physical evidence qualification program

This is the acceptance protocol for claims software cannot establish. It is a
data-collection specification, not a statement that any item has passed.

## Common evidence envelope

Every experiment must retain immutable raw artifacts and a canonical manifest
binding:

- operator, independent witness, laboratory, UTC interval and campaign ID;
- exact card serial/GPU UUID/board revision, PCI path and all immutable
  identities available before and after the experiment;
- complete double-pass 512-word MAIN, eight-word RIR and relevant register
  captures before, immediately after and after a genuine cold power removal;
- host boot ID, kernel/driver/tool/helper/firmware/VBIOS/SPI hashes;
- adapter, probe, oscilloscope, current probe, VRM and board-profile identity,
  calibration date and raw waveform files;
- signed native intent, detached approvals, kernel journal/attestation and all
  fault-injection events;
- exact power sequence, dwell times and evidence that auxiliary rails were
  removed rather than merely reset;
- SHA-256 manifest closure, no unmanifested files, and an independent copy.

Screenshots, copied terminal text, filenames such as `success`, and a signature
over an intended plan do not replace native pre/post/cold bytes.

## Required campaigns

### Held `2080` glitch specimens

Capture at least two independent complete reads while the Goldilocks state is
held, plus ordinary/partial/link-loss controls. Prove DSOV, CRC, device ID,
controller idle state and complete MAIN/RIR stability in the same device epoch.
Record the full waveform and classify the glitch separately from OTP
eligibility.

### Converted `20b5` specimens

For every card, bind pre-burn, immediate-post and post-cold images to the same
die. Retain exact identity/VBIOS bytes, durable per-command journal and full
80-GiB address/data/ECC validation. Two cards claimed without their native
artifacts remain unverified claims.

### Electrical programming qualification

Measure source voltage/current, command timing, reset and all relevant rails at
the package/VRM points for each board and adapter revision. Establish min/typ/max
envelopes and independent source-low detection. A software timeout or a zero
payload is not electrical qualification.

### Power loss and controller uncertainty

Inject controlled loss at every durable-journal boundary and every command
phase. Prove no automatic retry follows an ambiguous pulse, poison survives
reboot/unbind/hotplug, and recovery never performs cleanup writes while state is
unknown. Preserve each failing raw specimen; do not average it away.

### Plane-specific cold recovery

Qualify FF append, conventional/FPF columns, IFF and SW-IFF independently.
RIR remains non-executable until its polarity, precedence, exhaustion and cold
recovery are isolated. Each plane needs blank/no-op/partial/complete controls
and repeated cold boots.

### Feature A/B isolation

For every uncertain field, compare same-revision cards or repeatable states
that differ only at the intended coordinate. Run the applicable HBM, SM,
PCIe, NVLink, MIG, media, ECC, rate-selector, virtualization or OC workload.
Co-occurrence in a compound burn establishes survivability of the compound set,
not causality of one bit.

### NVLink routing

Map each logical option/control/defect/status bit to a physical link using
training and bidirectional traffic, while recording board bridge/power routing.
Global enable and per-link masks are distinct. A register name or trained count
without traffic does not establish the mapping.

### Independent reproduction

A second team must reproduce from the published manifest, policy, firmware and
waveform profile without receiving private signing keys or mutable state from
the first host. Report negative and partial results with the same artifact
quality as successes.

## Promotion rule

Evidence progresses only

```text
observed -> representable -> plannable -> execution-eligible -> physically validated
```

No stage is inferred from a later-looking filename or a valid signature. A
feature becomes physically validated only when its isolated functional tests,
cold persistence and independent reproduction pass. Until those artifacts
exist, XRAY must report the missing stage and continue to refuse irreversible
execution.
