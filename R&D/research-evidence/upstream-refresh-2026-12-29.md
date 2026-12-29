<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# GitHub source refresh, 29 December 2026

## Exact-ref result

The read-only watch queried all 45 tracked Git refs: **43 unchanged, two
advanced, zero transport errors**. The nine priority refs gave **eight
unchanged, one advanced, zero errors**. Machine results are retained in
[`upstream-tip-check-2026-12-29-before.json`](../../evidence/public/upstream-tip-check-2026-12-29-before.json)
and [`upstream-priority-check-2026-12-29-before.json`](../../evidence/public/upstream-priority-check-2026-12-29-before.json).
The older December 10 checkout commitments remain separate baseline pins.
After pin review, the same watchers returned **45/45** and **9/9** current,
with no remote errors: [broad result](../../evidence/public/upstream-tip-check-2026-12-29-after.json)
and [priority result](../../evidence/public/upstream-priority-check-2026-12-29-after.json).

| Source | Reviewed previous ref | Observed ref | Relevance |
|---|---|---|---|
| [CiMP](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/commit/00ae163296bfd2f23e58e493fc73ee523fb99a0b) | `5ae5a44484dd4b721f9660a2c71a3113aabe2a2a` | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` | One commit, 31 changed paths; interrupted-burn, hunt/hold, observer, setup and 10 GB intake diagnostics |
| [Anemone](https://github.com/anoane/anemone/commit/2824d611b5c4f37a2a6e25b81deabc1c529ad2b5) | `3790476a340b559de921315be6abbaa222224166` | `2824d611b5c4f37a2a6e25b81deabc1c529ad2b5` | Inference serving and FITQ2; no XRAY fuse/glitch behavior |

The current dalzyu Pico, portz3r0 console, ffcalc, ga100-ff-tools, gpcprobe,
Zagitta beta, Kate, repeaterdroid, RIR and fused tips match their reviewed
pins. Their available branch refs were also checked where relevant. An older
local ffcalc checkout is **not** evidence of a new upstream commit: its remote
tip still matches the December 26 pin `30f46ff`.

### Nine priority pins after review

| URL | Ref | Commit |
|---|---|---|
| `https://github.com/sayhellotojungle/cmp170hx-ffcalc.git` | `HEAD` | `30f46ff663fe6d631a70b42d0399926aab06b943` |
| `https://github.com/dalzyu/pico-ga100vfi.git` | `HEAD` | `f342d996c02b63a09430febb7a725c271ef13591` |
| `https://github.com/portz3r0/pico-ga100vfi-console.git` | `HEAD` | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` |
| `https://gist.github.com/0480d2b2b35ad594e57b6543952be307.git` | `HEAD` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` |
| `https://github.com/scrameta/cmpunlocker_fused.git` | `HEAD` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` |
| `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` | `HEAD` | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` |
| `https://github.com/kprinssu/ga100-ff-tools.git` | `HEAD` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| `https://github.com/matstatman/gpcprobe.git` | `HEAD` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` |
| `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` |

## CiMP delta and evidence limits

CiMP `00ae163` is one commit authored 26 December at 21:17 −06:00. Its diff
does not touch `tools/burn/`, `tools/fuseplan/`, firmware, the 8 GB fuse map or
the physical target coordinates. No new OTP waveform, VRM bitfield map,
per-card burn sequence or independent raw specimen bundle is published by
that commit. Existing eight-card conversion and ECC/media outcomes remain
author-reported; the commit does not add the complete row images, journals,
power-cycle records or workload receipts needed to reproduce them here.

The useful source changes are narrower:

1. `tools/cimp/cimp_plan.py` classifies a fault, lost SSH connection, signal
   termination or pending burn as an ambiguous transaction and asks the owner
   to preserve power and inspect the journal before cold cycling. This is a
   prudent **uncertainty policy**, not proof of any particular partial-row
   physics. CiMP's `cimp cycle` still permits an ordinary interactive cycle
   after printing the warning, so the warning is not a hard interlock.
2. `tools/ten_gb/intake.py` compares the raw primary/redundant FP64 and row
   remapper bits before calling a converted 10 GB state finished. Its
   `len(rows) < 512 or ...` shortcut treats a missing raw image as parity OK;
   that fallback must not be copied. An unfinished prior-burn recovery record
   is another source-specific completion blocker.
3. The hunter reports explicit stop causes and supports discarding a verified
   unburned hold, but it does not change Pico firmware, waveform generation or
   the physical Goldilocks predicate. XRAY's offline campaign model already
   stops on partial, timeout, link loss and controller uncertainty; no live
   adapter behavior is inferred from this UI change.
4. The observer now separates actual snapshot SMs from planned SMs and decodes
   its own raw temperature unit. XRAY already separates projected current and
   target SM counts; its temperature sources have different explicit units.
   Copying CiMP's raw divide-by-ten rule would be incorrect here.

## XRAY reconciliation

XRAY's append backend and offline recovery guidance distinguish a successful
verified terminal from an ambiguous one. The latter is quarantined: no retry,
cleanup or automatic cold cycle; preserve the journal and powered state when
electrically safe until independent review. This strengthens the UI boundary
without treating a journal gap as a measurement of a physical row.

The read-only 10 GB review exposes raw ECC, row-remapper and FP64
primary/redundant symmetry from a **complete 512-word image**. A one-sided
pair blocks XRAY's review from treating finished-state as established. This is source-coordinate diagnosis,
not evidence that ECC correction, remapping or FP64 function is enabled.
Source-native plan imports remain non-executable. No new 8 GB fuse target,
glitch parameter, programming primitive or physical approval is promoted.

Confidence is 100% for the exact Git diff and the specified XRAY source
checks, 0% for any claim that this refresh independently proves the physical
burn outcome or universal hardware safety. No GPU operation ran in this
refresh.
