<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# a100-hbm-auto source review, 27 December 2026

Source: [luannanxian/a100-hbm-auto](https://github.com/luannanxian/a100-hbm-auto),
HEAD [`efffb69bfaeb7e9638652840a686ae8c8c881cf3`](https://github.com/luannanxian/a100-hbm-auto/commit/efffb69bfaeb7e9638652840a686ae8c8c881cf3).
Two commits exist: December 13 initial implementation and December 14 policy,
window and hotspot-cache additions. This source is newly examined here; its
publication predates the December 26 XRAY refresh. C code is unchanged by the
second commit. Its README declares GPL-2.0-only and the C files carry GPL SPDX
headers. No upstream implementation was copied into XRAY.

## Scope and useful behavior

This is runtime clock/power management for NVIDIA GA100 device `10de:20b5`,
intended for fuse-converted CMP 170HX cards with A100-80GB PCIe identity. It
does not match stock `20c2`, stock 10 GB `2082`, or A100-40GB `20f1`. It does
not provide a new fuse map, fuse allocator, glitch search, InfoROM correction,
VRM profile map, or physical capacity unlock.

The load path normally boosts 1512 to 1728 MHz in 54 MHz steps, then the
worker supports nominal 756 MHz PLL-only idle (`stop_fb=0`) and restoration
to the captured busy profile. The optional `stop_fb=1` route uses framebuffer
stop/bypass and a lower nominal clock; the author reports a hang and advises
against that route. These are control targets and author observations, not
new XRAY electrical operating limits.

The useful ideas are: retain resident model memory while reducing HBM clock;
hold the busy policy through model loading; shorten the idle window only for
a ready model; preserve original profile and first fault diagnostics; and
reduce repeated thermal-selector discovery while still reading live values.
Each needs independent ownership, identity, activity-veto and recovery checks.

## Defines and certainty

Percentages below are evidence assessments of source interpretation, not a
physical success probability. No GPU or installed module was exercised.

| Source coordinate / value | Meaning and evidence | Certainty |
|---|---|---|
| `FBPA_BASE=0x00900000`, stride `0x4000`, CFG1 `+0x204` | Source discovers readable nonzero controllers, up to 24. This does not independently prove every physically active controller was found. | 100% source arithmetic; topology completeness unproven |
| PLL config `+0x3c90`, coefficient `+0x3c98`, permission `+0x3c7c` | Existing GA100 HBM runtime recipe, also represented in earlier source lineages. | 95%, several source paths agree; no new electrical readback |
| Refresh `+0x2a0`, PLM `+0x168`, software refresh `+0x310` | Existing runtime transition observations; stateful writes are not passive acquisition. | 95% source role; sequence safety unqualified |
| `0x0098bc98`, `0x001211fc` | Broadcast coefficient and PRI fence used by the loader. | 95% source role; ownership/recovery not qualified |
| TRAP31 PLM `0x0012277c` | Loader requires the permission word already equal to `0xffffffff` before its trap-based PLM operation. It does not open TRAP31 itself. | 100% source precondition; independent access/liveness not attested |
| `0x00821030 != 0` | Loader heuristic for converted-versus-native `20b5`; not an immutable provenance or board-identity proof. | 100% code predicate; 0% authority as authenticated conversion identity |
| Nominal `MHz = 27 × NDIV / MDIV / PLDIV` | Default source profiles use NDIV 56/64/28 for 1512/1728/756 with compatible divisors. Preserving another MDIV changes the actual arithmetic. | 100% source calculation; frequency readback/physical stability still required |
| Poll 20 ms; kernel default quiet interval 30,000 ms | Installer/daemon use 2,000 ms, and ready-window script requests 100 ms. Poll interval does not establish a hard 20 ms wake deadline. | 100% code values |
| NVAPI thermal interface `0x65fe3aad`, selector value index 9 | Source-specific hotspot interpretation and cached mask, not a validated map of every GA100 temperature sensor. | 85% source interpretation; board/driver mapping and read side effects unproven |

The broad `registers.h` contains many engine and architecture definitions
unused by this module. Their presence is not new GA100 discovery or a reason
to add them to a safe-read allowlist. The six MP2888B vendor profile words
remain undecoded; this project supplies no additional bitfields for them.

## Concrete mismatches and defects

1. **Load-time ownership gap.** `prepare_gpu()` directly maps BAR0 and changes
   permissions/clocks before worker ownership checks and notifiers are set up.
   It has no matching driver/device-lock/runtime-PM admission covering those
   writes. The worker's later checks do not protect the earlier transaction.
2. **Incomplete controller admission.** Unreadable/zero CFG1 controllers are
   skipped and a nonempty mask is sufficient. There is no independent exact
   FBP/FBPA topology agreement proving the reported active set is complete.
3. **Restoration is attempted, not guaranteed.** The preload rollback ignores
   the verification result; worker removal can warn that restore was deferred
   and then free its state. Module exit still logs that all GPUs were restored.
4. **Divider/range admission gap.** With supported option `busy_mhz=0`, a mocked
   profile `0x13802` (MDIV 2) is accepted, and NDIV 28 produces `0x11c02`, or
   nominal 378 MHz, rather than advertised 756 MHz. This is a pure source/MMIO
   simulation, not physical qualification. Current related source contains an
   idle-clock range check absent here.
5. **Quiet counters are insufficient evidence.** Current cmpunlocker
   `6576212` documents long PMU-silent intervals on busy/resident/P2P workloads
   and uses a fresh per-card userspace utilization/peer veto. This project has
   only model-readiness toggles plus counter quiet, with no equivalent renewable
   per-card lease. Model API readiness does not mean HBM is idle.
6. **Unknown read becomes OFF.** The policy daemon returns false on any AUTO
   read error. A subsequent request to disable AUTO then skips its write,
   because the guessed false value appears to equal the desired false value.
   Offline mocks reproduce zero restoration writes on this path.
7. **Cleanup and existing-state gaps.** Unhandled loop/setup exceptions bypass
   normal cleanup, and a preloaded module is not revalidated for busy target,
   governor or stop mode. A global setting is not a same-card health attestation.
8. **Window ownership can go stale.** `window.py` writes its ownership marker
   before changing the delay. A failed delay write leaves the marker behind;
   daemon restart trusts its presence alone. Offline fault injection reproduced
   this state. Marker updates need validated readback and transaction semantics.
9. **Cache identity is incomplete.** Selector cache keys use numeric bus and
   monotonic age, without full PCI domain/device/function, GPU UUID, boot,
   driver epoch or sensor-layout binding. Cached sampling still invokes NVAPI,
   plus initialization/enumeration/unload and NVIDIA-SMI queries; it is not a
   demonstrated zero-write GPU path.
10. **Deployment is rig-specific.** Four UUIDs, model-service names, API port
    and paths are hard-coded. README installation does not deploy the window
    script, hotspot collector, drop-in or independent expiry timer. The drop-in
    refers to an external absolute application path. Copying install commands
    alone does not reproduce the advertised combined policy.

Full source lines and offline reproduction details are retained in the
[kernel audit](https://github.com/anoane/170HX-RAY/blob/main/R%26D/research-evidence/a100-hbm-auto-kernel-audit-2026-12-27.md)
and [policy audit](https://github.com/anoane/170HX-RAY/blob/main/R%26D/research-evidence/a100-hbm-auto-policy-audit-2026-12-27.md).

## Reported power results and their limits

The author reports four converted cards with approximately 79 GB resident per
card, a 150 W power limit, and 1728/756 MHz policy. Reported sustained totals
are 135.80 W at 2 s quiet versus 112.56 W with a 100 ms window and selector
cache: 23.24 W, approximately 17.1%, across different sample windows. A separate
diagnostics-off figure is 112.72 W, a 23.08 W / approximately 17.0% reduction.
These are author-reported averages, without retained raw min/max/sample traces
or independently reproduced numerical integrity, ECC injection or long-term
stability. Confidence in faithful reporting of the table: 100%; confidence as
portable population behavior: not established.

## XRAY follow-up requirements

Useful first additions are passive inventory of actual module parameters,
per-card worker/fault/coverage/quiet-state evidence when exposed, and report
labels distinguishing requested frequency from PLL-derived and measured clocks.
Benchmark comparisons must retain power limit and sampled min/max/mean,
throughput/latency/accuracy, clock and thermal distributions, ECC/Xid deltas,
resident-memory extent, and repeated wake/load behavior.

A future governor experiment needs one owner for clock/refresh/trap resources,
an exact board/driver/profile binding, independent topology admission, a fresh
per-card activity/peer veto, verified divider/range constraints, fault poisoning
and honest restoration results. Sensor caching should cache only a validated
selector, with full card/driver/boot binding and fresh temperatures. Those
requirements are recorded as research work; no live power-control path was
imported or installed by this audit.
