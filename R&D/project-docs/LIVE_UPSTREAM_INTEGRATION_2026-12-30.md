<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Live source integration and evidence boundary

This document tracks the requested live paths from three independently pinned
projects. It distinguishes a callable transport from a qualified physical
operation. The executable command must enforce its documented PCI/image
identity, a retained pre-state, explicit operator confirmation, and
stop-on-uncertainty. Where die-ID or controller ownership is unavailable,
that remains an explicit limitation. A test with a fake serial port or
temporary sysfs tree establishes software behavior only.

| Source | Reviewed head | Relevant live surfaces |
|---|---|---|
| [portz3r0/pico-ga100vfi-console](https://github.com/portz3r0/pico-ga100vfi-console) | `160ae9a518e1b96299ed14c429a21f5ecf0de369` | Pico shot/Hunt, fuse queue, InfoROM/VBIOS, BAR resize, clocks, authenticated local console |
| [dalzyu/pico-ga100vfi](https://github.com/dalzyu/pico-ga100vfi) | `f342d996c02b63a09430febb7a725c271ef13591` | Pico firmware and serial protocol, baseline/classify, attempt/campaign, adaptive search, revert and telemetry |
| [darkmaniac7/cmp170hx-8gb-vfi-tools](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools) | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` | CiMP config/watch/hunt, Pico UF2 management, guarded burn, A100 conversion, snapshots, 10 GB route and PCIe runtime tools |

The console and CiMP root licenses are MIT. The console's
`host/tools/patch_inforom.py` identifies itself as GPL-2.0-only, so XRAY's
AGPL implementation must be independently written. The exact upstream file
and license boundaries remain recorded in the source audit.

## Required acceptance for each live surface

1. Retain the source commit, protocol/firmware and board/VRM profile identity.
2. Verify the exact PCI BDF and source image before the first action and
   again after any reset, rebind or PCI remove/rescan. Pico and OTP paths
   also bind physical die-ID rows; current InfoROM/VBIOS/BAR/clock maintenance
   binds a PCI function and image, not a unique GA100 die.
3. Keep a durable, append-only transaction record before every command that
   can change hardware state. A missing reply or ambiguous readback poisons the
   session and prevents an automatic retry.
4. Separate controller ACK, observed glitch phenotype, and eligibility for an
   irreversible command. None implies another.
5. Require a reviewed, typed target and explicit TTY confirmation for
   irreversible actions. A source plan or valid signature alone is not consent.
6. Preserve backups before flash or BAR/clock maintenance and compare the
   complete post-state. Stop on mismatched identity or unexplained bytes.
7. Test transport and recovery behavior with fault injection, then record the
   remaining physical qualification separately. No fake-transport test is a
   measured NVVDD or OTP result.

## Integration inventory

This table is the coverage checklist for the requested live paths. Each
command has its own source and authority boundary; a missing prerequisite
is a refusal, not an instruction to fall back to another source's sequence.

| Area | Source paths to reconcile | XRAY acceptance target |
|---|---|---|
| Pico firmware and controller | Console/dalzyu RP2350 firmware, CiMP `cimp_pico.py` UF2 workflow and push3 patch, VRM profile save/restore and PMBus bridge | Exact UF2 digest and running marker, USB serial and board/VRM profile, bounded serial commands and qualified firmware flashing |
| Glitch campaign | Console shot/Hunt; dalzyu attempt/campaign/adaptive; CiMP park/runner/hunt, dither and reset overlap | Source-pinned serial exchange, timing and rail receipts, persistent boot caps, park and poison stops, exact-card capture |
| Read/classify/telemetry | Console and dalzyu baseline/classify/revert/share; CiMP watch/ladder/classify/snapshot/die ID | Poison-first zero-write capture, retained shot receipts, source-format import, explicit sharing consent and card identity |
| Planning and SW-IFF | Console master planner/queue; CiMP 8/10 GB plans; XRAY typed planner and SW-IFF review | Complete-image replay, explicit row trust/free-row reserves, source comparison and a separately qualified reversible sandbox |
| Fuse programming | Console typed direct/FF/IFF queue; CiMP `cimp_burn.py` guarded burn; XRAY v3 blank-FF append | Typed per-plane grammar and sealed card-bound execution, readback and durable uncertainty handling |
| InfoROM | Console provisioning/identity/flash; CiMP 10 GB InfoROM; XRAY byte-level reviewers | Independent candidate patcher, complete backup, exact-image flash and post-flash comparison |
| VBIOS and driver | Console/CiMP A100 conversion, nvflash and driver paths; XRAY ROM binding and report | Digest-bound full-SPI backup/flash, exact model/board binding, cold recovery and driver-continuation validation |
| BAR and PCIe | Console resize; CiMP Gen switch/retrain and endpoint/root-port sequences; XRAY BAR/P2P observer | Exclusive device ownership, endpoint/root-port checks, exact BDF and post-rescan rebinding |
| Clocks and power | Console A100 clock and power controls; CiMP profile/thermal bounds | Explicit device/model profile, sampled pre/post values, bounded write and recovery |
| Validation and operational UI | Console benchmark/web GUI; CiMP runner/host guard; XRAY diagnostics and offline web UX | Full post-action validation with separate CLI and UI authority, never automatic promotion from one benchmark |

See [the console v2 reconciliation](UPSTREAM_RECONCILIATION_2026-12-30.md)
for the already integrated offline compatibility checks and the source
contradictions that live paths must not inherit.

## Version 4.8.0 implemented surface and remaining gaps

| Source feature | Release disposition |
|---|---|
| Console debug Pico shot, CiMP push3 shot | Separate source-specific serial/timing parsers and exact-card `glitch-read` capture. Explicit CiMP stock-held park uses voltage/mode checks before PCI access. Uncertain outcomes stop before further PCI access. Adaptive hunt and fast `revert=0` remain unqualified. No hardware run. |
| Dalzyu `f342d99` native Pico firmware | Manifest inspection only. Its current firmware lacks the marker and timing/rail evidence required by this live gate; `run` refuses before serial or GPU I/O. |
| CiMP UF2 flashing | Literal reviewed `00ae163` commit archive, isolated Python, sealed UF2 image and guarded BOOTSEL workflow. No physical flash run or cryptographic running-firmware attestation. |
| Console/CiMP burn plans | Source-shaped typed operation/order review, not full CiMP plan-policy parity. CiMP column-only direct-delta and Console GPIO19 direct/FF/SS IFF have separate, signed, two-person, TTY-gated experimental paths. CiMP mixed FF/columns/red FF, Console DEVID identity FF, unknown FF blocks, IFF retarget and remapper remain refused. A separate [typed cold verifier](LIVE_TYPED_OTP_COLD.md) checks row persistence only. See [OTP import](LIVE_OTP_IMPORT.md). No hardware run. |
| InfoROM candidate and flash | Independent flat-format patcher plus fresh double backup and exact readback. The console's GPL-2.0-only patcher is not copied. No live SPI run. |
| A100 VBIOS | Exact known ROM digest and PCIR, fresh backup, external SPI recovery record and byte-identical readback. No live SPI run or cold boot proof. |
| BAR and clocks | Experimental BAR1 resize and NVML core/power/offset apply with separate identity, journal and TTY gates. Exact source-mapped, [offline memory PLL/E1/Gen4 reviews](CLOCK_PCIE_SOURCE_PLANS.md) are included. Direct PLL, E1/Gen4, bridge-window and startup policy writes are not executable in this release. |
| Full source UX/validation | XRAY retains its report/benchmark and existing offline web surfaces. Console/CiMP live UI orchestration, adaptive hunting, automatic multi-epoch burn, and complete post-unlock functional closure are not imported as executable workflows. |

XRAY live CLI write paths and typed OTP read preflight cooperate on one host
lock before their per-route locks. External tools do not; the userspace BAR
ownership race remains. A
`revert=1` shot automatically hands the rail back to GPU PWM-VID; a Goldilocks
logical state does not imply PMBus stock-held rail control.

The live command code has synthetic tests and static checks. Electrical
qualification, same-die cold captures, power-loss fault injection on hardware,
and independent reproduction remain separate release gates.
