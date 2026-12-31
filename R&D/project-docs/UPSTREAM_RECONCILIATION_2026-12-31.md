<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Console 2.1 source reconciliation — 31 December 2026

Source: [portz3r0/pico-ga100vfi-console commit `18d36920e896ccbff45aea7e720834c9bfede17f`](https://github.com/portz3r0/pico-ga100vfi-console/commit/18d36920e896ccbff45aea7e720834c9bfede17f), authored 31 December 2026 17:58:48 +1100. This is one commit after the previously reviewed `160ae9a518e1b96299ed14c429a21f5ecf0de369`. The commit labels itself release 2.1.0. XRAY reviewed the source diff and did not treat release notes as hardware evidence.

## Changed surface and disposition

| Upstream change | XRAY disposition | Evidence limit |
|---|---|---|
| OpenCL HBM memory and FP64 load tests with a running sensor panel | Add an opt-in, exact-card, bounded diagnostic with sampled power and explicit test coverage. Retain XRAY's independent HBM anti-alias and per-SM tests. | Source has no same-die post-unlock coverage or independent outcome trace. Its FP64 consensus is an agreement test, not a proof of correct FP64 arithmetic on every SM. |
| Multi-boot journal/syslog filter, Xid/AER diagnostics and wider support bundle | Add a bounded, read-only host-log snapshot and backup inventory. Keep raw host logs and personally identifying text out of bundles unless explicitly selected. | Log text and state files can contain secrets; masking known tokens alone cannot make arbitrary host logs safe to publish. |
| Driver VBIOS ROM override choice of 300, 325 or 350 W | Add typed offline record derivation and checks of the exact ROM image, sequential checksums and driver-option length. A separate experimental stage requires exact-card slot/ROM evidence, a fresh double NVFlash backup, a journal, and byte-checked initramfs reconstruction; post-load verification checks the exact option and NVML range. | The source record is an after-image. In the exact pinned ROM, two identical VBIOS image copies begin at raw `0x5e00` and `0x65e00`; all six virtual record offsets map into each with zero-sum checksums after records 1, 3 and 5. This establishes byte-level mapping. The stage cannot prove UUID while the driver is unbound, which initrd the bootloader selects, the loaded driver image, board VRM capacity, cooling or long-run stability. |
| Higher clock after a new NVML offset | Stage the clock at the currently reported maximum, apply the offset, re-read NVML maximum, then request the final clock only if the new value is admitted. | Live GPU frequency and stability remain untested; a failed second read leaves a journaled partial volatile profile. |
| Expanded graphical layout and guide text | Reconcile commands, limitations and examples in XRAY documentation. XRAY's authenticated loopback console remains a separate interface with explicit hardware-access gates. | Visual similarity is not a functional equivalence claim. |

The 2.1 commit does **not** change the upstream fuse map, FF/IFF planner, OTP executor, Pico firmware, glitch transport or InfoROM patcher. The existing [Console 2.0 reconciliation](UPSTREAM_RECONCILIATION_2026-12-30.md) remains the relevant source audit for those paths. No new fuse coordinate, physical descriptor, Goldilocks waveform or cold-persisted A100 specimen was added by this commit.

XRAY's existing source-bound glitch and OTP manifests retain the reviewed
`160ae9a` code pin because these subsystems did not change. The latest
upstream-watch pin is `18d3692`; advancing a watch pin does not silently
rewrite a previously signed operation's source identity.

## Source cautions retained during integration

- The new stress sensor thread catches a narrow error class; a sensor failure may not reliably abort the workload. Its startup waits four seconds without requiring a valid first sample. XRAY therefore requires telemetry presence before a passing verdict and records minimum, maximum and average power with the active limit.
- The source memory test leaves a 384 MiB reserve while trying to allocate most free VRAM. A free-byte snapshot is not an exclusive owner lock. XRAY requires an explicit owner preflight and operator selection for full-capacity work.
- Source FP64 consensus compares workgroups against a majority of the first three. Correlated wrong answers can agree. XRAY describes this as consistency coverage and retains operation-class and per-SM health checks separately.
- Source support archives may include computer names, user names, card serials, system messages and state files. A best-effort masker does not prove complete redaction. XRAY exposes summary-first collection and explicit handling of sensitive logs.
- The ROM override option is capped at 1024 characters by the upstream. With its current record naming, four cards fit and five do not. XRAY checks the actual encoded option length rather than assuming a card count.

The table records **software integration state**, not an electrically qualified unlock. Features without a validated target image, representative live capture, or relevant hardware test stay review-only.
