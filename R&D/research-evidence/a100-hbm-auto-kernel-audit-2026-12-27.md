<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# a100-hbm-auto kernel audit, 27 December 2026

## Source, date and scope

Audited [luannanxian/a100-hbm-auto](https://github.com/luannanxian/a100-hbm-auto)
at `efffb69bfaeb7e9638652840a686ae8c8c881cf3`, dated **14 December 2026
09:19:56 +08:00**. Its only parent is initial commit
`389cfb983830fd65da3920c93f67beb02ad354dc`, dated 13 December. The second commit
changes scripts/systemd/README; the three C files and two headers are unchanged
since the initial commit. This is newly inspected material, not newly authored
December 27 hardware evidence.

All three C files, both headers, Makefile, Kbuild and both commits were read.
No module was installed or loaded, no GPU was accessed and no driver, clock,
trap, PLM, PMBus, VBIOS, InfoROM or fuse operation was issued. A userspace stub
test compiled and exercised the actual `hbm.c` policy against a byte array.
That verifies code behavior only.

The source declares GPL-2.0-only through SPDX and README; no separate complete
LICENSE text or test/CI suite is present. Original source facts may inform
original XRAY decoders. Do not copy GPL-2.0-only driver code into AGPL-only
files or claim it was independently electrically qualified.

## What this module actually targets

`a100_hbm_auto_main.c:291` enumerates **only `10de:20b5`**, then `:221–231`
requires GA100 boot identity and nonzero readable `0x821030`. It does not
support a stock `20c2` 8 GB card, `2082` 10 GB card or `20f1` 40 GB A100 route.
The nonzero security readout is an author heuristic for converted identity,
not an authenticated conversion history or immutable card/board identity.
The module contains no fuse planner or fuse writer and adds no HBM capacity
unlock mechanism. It changes already exposed memory clocks and refresh policy.

Default `busy_mhz=1728` is applied in the constructor, before workers start
(`main.c:15–17,280–305`). `hbm_auto=0` prevents automatic idle; it does **not**
make insertion read-only. `hbm_governor=0` returns no worker (`hbm_work.c:339–340`)
after constructor preparation has already run, so that parameter does not
disable load-time PLM/PLL writes either. `busy_mhz=0` skips only the frequency
step; permission preparation can still write.

## Register and map comparison

The entire `registers.h` is byte-identical to current audited
[Zagitta 3.0.0-beta `9c121fc`](https://github.com/Zagitta/gpu-unlock/blob/9c121fc27ff3f1df7f624fba2abf4d2bb7048e49/kernel/gpu_unlock/registers.h):
SHA-256 `6d8308da1171a8b2d499b7d38e2ba413cf897427553a30b5a8a877a916e0e0d3`.
The local Zagitta checkout worktree happened to be older `50c30a3`; the
comparison above used **`git show 9c121fc:...`**, not that older worktree.
The broad copied header contains unused GA102/Turing and firmware constants;
its presence cannot validate every macro as a GA100 read or write coordinate.

| Actual path / register | Source location | Meaning and evidence limit |
|---|---|---|
| FBPA base `0x900000`, stride `0x4000`, 24 possible slots | `main.c:34–40`; `hbm.c:11–20` | Existing GA100 source layout, not a discovery of 24 physically populated controllers. |
| Per-FBPA `+0x204` | `main.c:234–243`; `hbm.c:127–142` | Nonzero readable CFG1 is used as the active-controller test; invalid reads are skipped. |
| Per-FBPA `+0x168`, `+0x3c7c` | `hbm.c:14,18,133–154` | Refresh/PLL privilege-level masks. `0xffffffff` can be a legitimate open PLM and must not be universally rejected. |
| Per-FBPA `+0x2a0`, mask `0x7ff8`, interval field shifted 3 | `hbm.c:15–16,165–185` | Source refresh interval; no portable nanosecond timing map or VHBM profile is established. |
| Per-FBPA `+0x310` | `hbm.c:17,333–337` | Software refresh **write** in FB-start path, not a passive observation to auto-add. |
| Per-FBPA `+0x3c90/+0x3c98` | `hbm.c:19–25` | PLL config/coefficient; MDIV low8, NDIV bits15:8, PLDIV bits21:16; source formula is `27 MHz*N/M/P`. |
| MC2 `0x98bc90/0x98bc98`, `0x1211fc` | `hbm.c:26–28,190–197` | Existing multicast PLL and fence path; source writes, not safe-default reads/setters. |
| FB stop request/ACK `0x10a7c0/0x10a7c4` | `hbm.c:29–30` | Already in XRAY `hbm-static`; SET/CLEAR `0x10a7e0/0x10a7e4` remain writes. |
| PMU banks `0x10be40/80/c0`, control `0x10bfc0`, threshold `0x10be00`, count `0x10bf80`, 16 slots at `+4*slot` | `hbm.c:38–42,456–506` | Existing PMU map. Source borrows already configured counters and never programs them. |
| Required mask coverage `0x00380081/0x00700000/0x7`, control=2, count mask `0x7fffffff` | `hbm.c:34,42,468–505` | Source policy for GR/CE/FB coverage; not proof that quiet counters mean every workload/peer is idle. |
| `0x821030` | `main.c:24,227–231` | Conversion admission heuristic, not a newly discovered factory fuse coordinate or general A100 classifier. |
| Trap31 match/mask/data1/data2/action/config/PLM `0x0012247c`, `0x001224fc`, `0x0012257c`, `0x001225fc`, `0x0012267c`, `0x001226fc`, `0x0012277c` | `main.c:26–32,102–146` | Permission preparation writes. Existing trap family, not a passive or OTP operation. |

Exact-source values above have **100% source-literal confidence**. Their
physical applicability is conditional on the board, firmware and capture;
shared copied lineage is not independent physical corroboration. Existing
XRAY confidence values should not be raised merely because this derivative
repeats them. No new fuse coordinates, InfoROM fields or VRM profile bitfields
were established by this kernel delta.

## Concrete findings

1. **Constructor lacks the worker's ownership/runtime checks.**
   `main.c:206–270` does raw `ioremap`, reads and permission/PLL writes without
   the PCI device lock, runtime-PM hold, D0/MEM-decode revalidation or NVIDIA
   bind check implemented later by `hbm_work.c:87–107,234–258`. Its initial
   boot0 read is not ownership across a later transition. Linux's device lock
   also does not by itself serialize arbitrary RM-internal memory transitions.
   This is a concrete missing gate; no live reset race was reproduced here.

2. **Permitted keep-current profile can violate the advertised idle clock.**
   The wrapper allows `busy_mhz=0`. `hbm.c:151` only requires nonzero MDIV/
   PLDIV, and `idle_coeff():116–119` preserves MDIV while replacing NDIV=28,
   PLDIV=1. MDIV=2 therefore produces **378 MHz**, not 756 MHz. The current
   Zagitta `9c121fc` `hbm.c:97–112,142–143` has an additional
   `idle_clock_supported` MDIV/range check absent here. A host stub using
   actual `hbm.c` confirmed successful profile capture and idle transition
   `0x13802 -> 0x11c02`, `faulted=0`, source-computed 378 MHz. The normal
   default-boost path restricts its initial coefficient to MDIV=1/PLDIV=1
   (`main.c:157–158`); the defect is specifically the allowed keep-current
   path, not proof the default fixture used MDIV=2 or experienced a failure.

3. **Restoration failures are not propagated through teardown.**
   `restore_locked():hbm_work.c:261–281` warns/defer-returns no status when
   restore/access fails. `gu_hbm_remove():387–403` then unmaps/frees saved
   context. `main.c:338` unconditionally reports restored all GPUs.
   README's automatic restore claim (`:12`) therefore describes best effort,
   not a proved postcondition. `step_hbm_clock():main.c:190–195` also ignores
   the result of its rollback wait; `set_clock():hbm.c:265–278` writes rollback
   without a final completion check. Source has fault latching after polling
   failures, but that cannot prove teardown restoration or constructor undo.

4. **Load failure/retry is not a transaction.**
   `prepare_gpu` may already have opened PLMs and boosted a card when a later
   check, worker allocation, or later GPU fails. `main.c:322–328` tears down
   registered workers but retains no per-card pre-insertion clock/PLM journal
   and does not undo the current failed preparation. `scripts/load_1728.sh:8–11`
   automatically retries a failed insertion after two seconds, even if the
   first attempt left uncertain hardware. Do not port that retry policy.

5. **The 20/20 controller headline is not an admission invariant.**
   `main.c:234–246` and `hbm.c:127–144` skip zero **and unreadable** CFG1
   values and require only a nonempty selected mask. Constructor validation
   reads initial PLL coefficient/config only at the first selected controller;
   it does not first retain and prove identical profiles for all physical
   active controllers before broadcasting the first change. Post-write polls
   cover only the selected set. Missing readout must not mean absent hardware.

6. **Quiet counter admission is weaker than a tracked comparison tool.**
   `hbm.c:479–585` checks borrowed counter coverage/configuration and elapsed
   quiet time but has no renewable utilization/peer lease. The readiness
   daemon toggles AUTO after serving startup; readiness is not per-card
   idleness. Current [cmpunlocker `6576212` HBM-PM.md:25–31,137–159](https://github.com/sayhellotojungle/cmpunlocker/blob/65762126633a679d14e98244feda363fc95afe8f/docs/HBM-PM.md)
   specifically reports counters silent for seconds on saturated/resident
   cards and uses an expiring userspace utilization/power/peer policy as
   admission. Both claims are field reports; this new repo does not supply
   an A/B experiment resolving the disagreement. The source difference is
   real and should be represented explicitly in XRAY review.

7. **A 20-ms scheduled poll is not a wake deadline.**
   `hbm_work.c:258` queues a delay after the work completes on a freezable
   shared workqueue. Device lock contention skips samples; suspension pauses
   work; fault latching stops requeue. Each selected FBPA can incur 200,000
   MMIO poll iterations (`main.c:84`, `hbm.c:210`) and those are iteration
   bounds rather than a wall-clock deadline. README `:11`'s within-20-ms
   claim is not guaranteed by this implementation.

8. **Sleep/hotplug/reset coverage remains conditional.**
   PCI bound/unbind and PM notifications are implemented, and polling uses
   `device_trylock`; however PM notifier `hbm_work.c:314,321` takes a blocking
   PCI lock. The separately tracked a100-unlock-lite `8ba9301`
   `runtime/hbm.c:537–552` explicitly avoids blocking that lock in PM
   callbacks, using trylock/defer. This is a source-identified deadlock risk,
   not a reproduced kernel deadlock. There is no complete PCI hot-add/remove,
   error-state or reset-generation transaction protocol. Constructor enumerates
   devices once. Retaining `pci_dev` references does not prove BAR liveness.

9. **PLM all-ones is ambiguous, not universally an error.**
   `plm_open():main.c:64–67` accepts all-ones; TRAP31's expected fully-open
   value is explicitly all-ones at `:109`. That is legitimate permission
   syntax. The missing defense is fresh independent PCI/BAR liveness and
   state validation surrounding permission/PLL operations, not a blanket
   all-ones rejection that would reject legitimate open PLMs.

## Positive safeguards worth retaining

- Runtime workers hold device access and avoid waking suspended cards
  (`hbm_work.c:87–113`); work uses trylock so unbind cancellation cannot wait
  behind that same lock (`:234–298`).
- Counter masks/control/threshold are sampled before and after the count,
  full required coverage is checked, and gaps/configuration changes restore
  the busy profile (`hbm.c:456–589`).
- Idle threshold is range checked, first hard failure is retained, a failed
  transition latches, and the fault stops automatic worker requeue
  (`hbm.c:49–57,592–618`; `hbm_work.c:71–75`).
- FB-stop mode checks ownership before clearing another owner's request and
  records request-clear/ACK progress (`hbm.c:298–359`). Source itself warns
  that `stop_fb=1` has hung its fixture; zero-stop PLL mode avoids that exact
  handshake but is still a live-clock change, not electrical proof of safety.

## Useful XRAY additions, without porting the writer

1. Offline coefficient decoder retaining MDIV/NDIV/PLDIV and exact rational
   MHz, all-controller geometry/read errors and profile mismatch. Never
   equate NDIV28 with 756 MHz unless the captured divisors justify it.
2. Per-source governor admission model: policy/default/module parameters,
   current kernel/driver/VBIOS/card identity and loaded-source hash,
   missing lease/peer information, actual threshold and fault/restore state.
3. Offline counter coverage/configuration/wrap/gap review with missing values
   explicit. Quiet counters remain an observation, not permission to downclock.
4. Read-only sysfs parameter inventory and supplied pre/post clock/thermal/
   ECC/power comparison. Published 4-card averages are author observations;
   XRAY's benchmark records still require each card's sampled limit/min/max/
   average power, latency, throughput, ECC and workload results.
5. Keep trap setup, PLL/refresh writes, FB SET/CLEAR, module insertion and
   automatic retry outside safe read levels. No new PMBus/VRM map is implied.

## Validation record

- No repository-native C/host tests or CI are present.
- Actual `hbm.c` was compiled with temporary Linux-type/MMIO/delay stubs using
  `cc -std=gnu11 -Wall -Wextra -Werror`: **passed, no compiler errors**.
- A byte-array MMIO test reproduced the MDIV2/378-MHz source-policy edge case.
  Harness/binary are retained locally under `/tmp/a100hbm-host-audit/`; this
  is not a kernel build, GPU validation, PM race test or electrical result.
- No Linux kernel module build was attempted on this macOS host. No claims
  of KASAN/KCSAN/lockdep, stress, suspend, cold recovery or memory integrity
  validation are made.
