<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Public source refresh, 12 December 2026

The initial 12 December review fetched the 45 Git references in XRAY's 10
December source watch, checked two additional public branches, and retained
one unavailable historical repository as unverified. Forty-one pinned
references were unchanged and four advanced at that pass. A later targeted
CiMP recheck on 12 December found a newer default-branch commit, recorded
below; this does not add a fifth advanced project. The refresh is source
review and does not change the pinned producer fixtures or establish behavior
on another card.

| Source | Previous pinned commit | Current default-branch commit | Review result |
|---|---|---|---|
| [CiMP](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/commit/b0af266c849d65e129e933f3aedfa16c54a12316) | `ac5d30e912cceeda93278911acbbc1ca9b7b99c1` | `b0af266c849d65e129e933f3aedfa16c54a12316` | Initial pass reached `ea2878d`: new hunt UI and SM arithmetic checker, with unchanged firmware/fuse writer trees versus `ac5d30e`. The later `ea2878d → b0af266` commit changes only `tools/cimp/cimp_telemetry.py`, `tools/hunter/trough_hunter.py`, and their two tests: repeated slow `stall_01` handling, td=56/53 and short-dip overlap, and manual-plan telemetry metadata. `docs/FUSES.md`, `docs/ALLSPARK.md`, firmware and the fuse writer are unchanged across that last commit. The stock-strap, paired pre-flash `DEVIDA/DEVIDB` guidance in FUSES was present by 6 December `50adab8`; it conflicts with Allspark's older B-after-flash guidance and is not new physical validation at `b0af266`. |
| [CMP driver study](https://github.com/givisok/cmp-170hx-driver-fuse/commit/e907011fb4d5197ae69ead759f8c5a20ad0b953d) | `5a0899fd2fc8f8622f98925f9aa55452db58618b` | `e907011fb4d5197ae69ead759f8c5a20ad0b953d` | Host kernel and installer documentation changed. This does not isolate a new physical fuse effect. |
| [A100 unlock lite](https://github.com/sayhellotojungle/a100-unlock-lite/commit/8ba9301b4943b3a30178e84bb289bbd93ef23941) | `956e249353ba1e2299c5bbfe033c70c7deada2dd` | `8ba9301b4943b3a30178e84bb289bbd93ef23941` | Kernel, packaging and validation material changed. Its [validation notes](https://github.com/sayhellotojungle/a100-unlock-lite/blob/8ba9301b4943b3a30178e84bb289bbd93ef23941/docs/VALIDATION.md) report bounded memory, link and workload observations. They do not provide a matched native A100 fuse baseline or isolate the native feature fields. |
| [cmpunlocker](https://github.com/amoghmunikote/cmpunlocker/commit/65762126633a679d14e98244feda363fc95afe8f) | `cec3596d8a124c084f055b5d675329e46dff78cd` | `65762126633a679d14e98244feda363fc95afe8f` | HBM power-management logging and tests changed. This adds visibility into runtime behavior, without a new native fuse map. |

The reviewed public Pico console remains at `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`.
Its burnt-result `ABORT` branch [sets the stop flag and ends the
queue](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/service.py#L3075-L3090).
The revised open questions should use this exact result. The pinned ffcalc
[SW-IFF bench routine](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/ffmacro.py#L453-L510)
records an attempt with no observed effect. It contains no later SENSE, so it
cannot settle whether a subsequent reversible operation works.

Two additional diagnostic sources were reviewed. [tehroot's arithmetic
checker](https://gist.github.com/tehroot/f6adc6c23f196fefc4e963c77cb02a2c)
at Git revision `815d9e8ad5de28d8a3297a812d1fb4dc55b7b64d` has SHA-256
`874a224bbb4da4ff4c1d06632dd42049bdfb221e91f86161d692e6b00a63fca4`
for `smcheck.py`. [tehroot's scheduling stress
checker](https://gist.github.com/tehroot/c638ac43da5528c32326e84b0d60f4fd)
at revision `de65553fbcc83de2bb44ee4f613bfe74bf9cefdc` has SHA-256
`a1050e4790d32d278dc54b79fdd55b5d94d6b18e5e2f739617288e047e9f46d1`
for `smstress.py`. Neither gist declares a license. XRAY accepts reviewed
local files as external inputs and records their hashes. A successful stress
run establishes scheduling progress over observed SM IDs. Arithmetic results
require a separate checker and a coverage audit. The new
[CiMP checker](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ea2878da973e41f5e5006a3214693eb108fc13f9/tools/diag/sm_health_check.cu)
assumes a dense `[0,N)` ID set. [NVIDIA's PTX specification](https://docs.nvidia.com/cuda/parallel-thread-execution/index.html#special-registers-smid)
allows sparse SM IDs, so a failed dense coverage check can be an ID-layout
false positive.
The arithmetic checker's pinned header says only FP32 and F16 MMA had a live
GA100 run as of 16 November. Its other six suites passed selftest and ptxas,
so a first hardware disagreement can indicate a checker defect.

The public [Allspark synthesis](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/b0af266c849d65e129e933f3aedfa16c54a12316/docs/ALLSPARK.md)
has a substantive date of 18–20 November. The current CiMP copy adds only an
attribution preface. Allspark proposes that DEVIDB relates to SR-IOV/vGPU and
that MIG can function without it. It labels one Gen4 disable bit in
`PCIE_MAGIC_BITS_D` and names CMP ECC, remapper and DP columns. It gives no
native A100 capture for chain 2 block 81, the physical meaning of
neighboring `MAGIC_D` bits, or isolated ECC/DP column and IFF comparisons.
Its blanket description of its listed columns as “undo bits” conflicts with
the pinned [ffcalc ECC map](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/columnfuses.py#L132-L166),
which identifies ECC bit 28 as data and adjacent bit 29 as control. Allspark
also calls 96 GiB rare in one passage and unavailable on these cards in
another. The native A100 and 96-GiB questions remain open.
Its universal pre-write rule at lines 286–295 asks for a MAIN row of
`0xffffffff`, while the subsequent FF worked example at lines 315–324
requires `0x00000000`; the guide does not scope or reconcile those different
safety goals. Its single-pulse-only claim is likewise a report of one
November campaign, not a population-wide law: the later
[card E push3 report](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/6cd58076c8e44c5baa9253470d5d86ab6814ac7d/docs/PUSH3.md#L18-L45)
describes a successful overlapping shot. These conflicts are reasons to
retain per-card evidence gates rather than to infer a universal procedure.

A separate NVLink provenance check split two observations that older XRAY
wording had compressed. [Kate's November 10 post](https://blog.kate.land/posts/using-voltage-glitching-to-unlock-the-a100/)
shows `NV12` topology on two 8-GB cards and reports that the modified bridge
works, but provides no traffic figure or link counter. The [CMP Wiki NVLink
page](https://cmp.wiki/wiki/NVLink) cites a November 16 trained-link/bandwidth
test report without a numeric result or explicit card variant. The runbook's
90% end-to-end `NV12` claim has therefore been split into a strongly evidenced
topology readout and a lower-confidence functional claim. Neither source
proves a portable per-link fuse map or board path.

Likewise, reports about missing VRM phases and a personal power limit are
board observations. Without a circuit inventory and measured phase currents,
temperatures and stability, they cannot establish a safe board-wide watt limit.
