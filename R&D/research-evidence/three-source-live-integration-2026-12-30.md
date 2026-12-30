<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Three-source live-path reconciliation, 30 December 2026

## Source identity and date

| Source | Exact reviewed commit | Commit time in UTC | Main contribution |
|---|---|---|---|
| [portz3r0 console](https://github.com/portz3r0/pico-ga100vfi-console) | `160ae9a518e1b96299ed14c429a21f5ecf0de369` | 2026-12-30 14:16:42 | Console Pico, typed queue, InfoROM/VBIOS, BAR1 and clocks |
| [dalzyu Pico](https://github.com/dalzyu/pico-ga100vfi) | `f342d996c02b63a09430febb7a725c271ef13591` | 2026-12-01 12:02:08 | Original RP2350 line protocol, firmware and host campaign |
| [darkmaniac7 CiMP](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools) | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` | 2026-12-27 03:17:13 | Guarded UF2, live 8 GB burn draft, multi-mode hunter and A100 workflow |

These are source dates, not dates of physical validation. This review used a
fresh CiMP checkout: an older local copy lacked the current `cimp_pico.py`
and burn wrapper, which would have understated its live surface.

## Direct findings that changed XRAY

1. The console/CiMP Pico unlock reply can contain an initial `unlock CML`
   line and a later verified `unlock MATCH wp=00 cfg=1229` line. Reading only
   the first line breaks message framing and makes a real preflight fail. The
   live adapter must consume and validate the final readback line.
2. The pinned dalzyu firmware does not print the console's `fw=` marker or
   `timing i=` telemetry. A common debug-firmware parser would incorrectly
   reject every real dalzyu attempt. Source dialects must stay separate; a
   missing rail witness is never treated as measured safety.
   CiMP push3 also replaces the console's timed reset-release action with
   an alarm-driven `release_at` line; its parser must not demand the removed
   action. The released board and build identifiers must match the reviewed
   Pico profile.
3. Console and CiMP do not share an OTP pulse procedure or operation order.
   The console queue orders direct columns, FF, then IFF and uses a GPIO19
   strobe. CiMP's local burn draft orders ordinary FF, columns, then selected
   red FF. A source plan cannot be silently reinterpreted as the other
   source's executable sequence. Complete-image rebasing, row trust, explicit
   per-plane grammar and independent approval remain necessary.
4. A mutable UF2 path between digest approval and flashing creates a
   time-of-check/time-of-use gap. The flash bridge must operate on an
   immutable, digest-checked private copy of the exact selected UF2 and a
   pinned source checkout with isolated Python imports.
   A dangling same-boot shot intent or aborted/partial GPU outcome is a
   stop condition. Bare `w` hand-back is not the CiMP stock-held park
   sequence and is not issued after such an outcome.
5. The vendored NVFlash 5.867 syntax uses `--save NAME.ifr` for InfoROM and
   `--save NAME.rom` for VBIOS; older builds may have `--saveinfo`. A suffix
   alone is not evidence. The InfoROM route checks the native InfoROM banner
   and parses the binary flat export before accepting pre-backup or readback.
   Its exact device selector is one token, `--pcisegbus=<full-bdf>`; a
   two-argument spelling in the initial adapter was corrected across backup
   and flash routes before release.
6. [PCIe Resizable BAR Control](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux.git/+/master/include/uapi/linux/pci_regs.h)
   encodes the number of entries in bits 7:5 (`NBAR_MASK=0xE0`, shift 5)
   and selected size in bits 12:8. An initial XRAY review incorrectly used
   bits 5:3; independent review caught and corrected it before this release.
   Post-rescan resource verification must inspect
   BAR0 and BAR1 and the requested BAR1 span; BAR3 is not a substitute.
   Inventory must refuse on an unreadable PCI vendor rather than silently
   skipping a possibly driver-bound NVIDIA function.
7. Loading an operator-selected NVML library from its original mutable path
   after a digest check permits replacement between check and `dlopen`.
   The maintenance route now copies approved bytes into a private, rehashed
   file before loading. This binds the selected library bytes, not its
   transitive system dependencies or a unique GA100 die.
8. A Pico `shot-intent` is a safety record only when it is durably synced
   before the serial command. The first adapter wrote the ledger and run
   journal without `fsync`; the final version fsyncs the ledger before
   writing the run journal, then fsyncs the run journal. Parent, state and
   per-run output directories are synced when created. A failed second write
   leaves the first durable record and prevents a silent same-boot retry.
9. The CiMP UF2 bridge originally verified `HEAD` then archived `HEAD`, a
   checkout-change race. It now archives literal reviewed commit
   `00ae163296bfd2f23e58e493fc73ee523fb99a0b`. The sealed UF2 image
   remains separately SHA-256 bound.
10. Console's `overclock.py` explicitly treats all-ones PLL lock as open; a
    generic all-ones poison rule would incorrectly reject that source state.
    The offline PLL review retains that rule but still rejects all-ones CFG
    or coefficient and never authorizes a live write. CiMP's E1 source reports
    a whole-host halt after one register write and a historical transient
    zero store from Python's `struct.pack_into`; neither memory PLL nor E1/Gen4
    BAR writes can be promoted until exclusive driver coordination and
    recovery are proven.
11. CiMP's stock-held park and Console/CiMP typed OTP procedures were added
    as distinct paths, not merged into one source-neutral queue. Console
    direct/blank-FF/SS IFF pulses are mock-tested; CiMP mixed FF plans are
    review-only. Typed cold closure now rechecks held and cold images, two
    Ed25519 signatures, exact journal grammar and power attestation; it
    cannot establish feature functionality or electrical pulse safety.
12. XRAY's Pico, typed OTP and maintenance CLIs now share
    `/run/lock/170hx-xray-live.lock`; external software is not excluded.
    `revert=1` returns the rail to PWM-VID before a logical Goldilocks
    classification, so `held` does not mean PMBus stock-held rail control.
13. An independent cold-evidence review found that a held `DSOV=0` image
    could masquerade as post-cold evidence when its MAIN rows already matched
    the target. Both typed and v3 blank-FF receipt paths now require native
    root/card capture timestamps after the attested power-on and reject a
    held DSOV state for a post-cold `20c2`. Receipt revalidation repeats the
    same checks. This still depends on truthful operator attestation, not
    instrumented power telemetry. The typed read-only OTP preflight also
    takes the shared host lock, so it cannot overlap XRAY's Pico shots.

## Release boundary

Version 4.8.0 adds source-pinned, opt-in live transport and maintenance
commands with synthetic fault tests. They have not been run on a connected
Pico, GPU, VRM, fuse controller or SPI flash during this release. Controller
ACK, fresh readback and signed approval are separate observations; none is a
cold-boot functional proof. The project still needs measured rail and OTP
waveforms, same-die post-cold evidence, driver-coordinated kernel ownership,
and long-duration feature tests before claiming physically qualified unlocks.
The exact command and gap inventory is in
[the live source integration matrix](../../docs/LIVE_UPSTREAM_INTEGRATION_2026-12-30.md).
