<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# SW-IFF, six-stack note and open-question recheck, 27 December 2026

## Source freshness

All 45 tracked exact refs and nine priority refs were unchanged at the fresh
check on December 26 23:21 UTC (December 27 local time); no remote query
failed. CiMP remains `5ae5a44`, ffcalc `30f46ff`, console `5575e2d`,
ga100-ff-tools `594e83d`, and JRex `0db3baa`. Extra sources and non-default
branches were also inspected. Old branch/issue content newly noticed by this
audit is explicitly distinguished from newly published progress.

The supplied `SW_IFF_6STACK_CHECK.md` was read in full: 134 lines, SHA-256
`23474694b4e70b5d703ba8ffeb8b8f2b7b90a592956f25539ea71ea852828f0c`.
Its file modification time is December 26 23:44 local, but it contains no
author/date/commit attestation. Its referenced private bench programs and
raw before/after/cold capture bundle were not located in the scanned local files.
The original is retained locally, not published as an executable procedure.

## What the six-stack note gets right

All eight named primary DISABLE/DEFECTIVE shadow addresses match XRAY's
existing fixed-field HBM reviewer. The masks also agree with two-bit expansion:
FBP `0x012` expands to child `0x00030c`, `0x840` to `0xc03000`, and `0x852`
to `0xc0330c`. These are logical/crossbar pair models, not independent proof
that each pair identifies one physically populated HBM package.

Its 38-word example is internally consistent: 20 retained stock IFF words,
two words for the named override write and sixteen words for eight address/
value writes. Ending at row 507 gives start 470. The live stock stream,
suffix validity, boundaries and collision state must determine a real placement;
470 is not universal allocation authority.

The note correctly separates early-boot controller visibility from healthy
96-GiB memory. Its only described actual all-12 case is negative: reported
`GFW_BOOT=1` and zero LMR, followed by claimed cold restoration. The successful
24-window output is hypothetical. No complete 96-GiB allocation/address/data/
ECC workload or native raw capture proves a successful sixth-stack unlock.

## Three experiments that must not be conflated

| Source | Representation / activation being tested | Evidence limit |
|---|---|---|
| ffcalc `30f46ff`, `ffmacro.py:451–515` | One 32-bit FF-style burn record placed in a one-row SW-IFF window; immediate readback/shadows, no complete stock stream or reset activation | The author's negative observation applies to this path, not every SW-IFF mechanism. A later SENSE is not an inferred repair. |
| [`scrameta/iff_apply` `41f21d4`](https://github.com/scrameta/iff_apply/tree/41f21d4857c1331923cb58070db970510c865ca0) | Two-word MMIO instruction/data stream with retained stock IFF and caller-controlled reset; stock-first is optional | This source is from November 24 and was already examined earlier. It is not a new December 27 hardware result. |
| CiMP `5ae5a44`, `tools/ten_gb/probe48g.py` | Direct option-shadow updates with a different temporary IFF setup; eleven fields including three CP mirrors; 10 GB diagnostic path | Different SKU/protocol. Not independent corroboration of the supplied 8 GB encoded stream. |

The shared term SW-IFF does not establish protocol equivalence. Successful
installation/readback, state surviving FLR, cold restoration, memory geometry
and actual data integrity are separate evidence stages.

## Contradictions and unsupported generalizations

1. **Idle snapshots are not an idle-only transaction trace.** If the intended
   installer is public `iff_apply@41f21d4`, it issues controller READ commands.
   An offline mock of the exact source's stock-first eight-shadow case counted
   58 READ commands. Its absence of WRITE/SENSE commands does not mean FUSECTRL
   never left idle. An unspecified private fork could differ; its exact bytes
   are needed before attributing this mismatch to the reported bench run.
2. **No-SENSE is protocol-specific.** The new note reports a no-SENSE/EFP-zero
   prerequisite. Public iff_apply uses no SENSE, but does not check EFP itself.
   Neither source inspection nor the old failed ffcalc attempt proves that
   SENSE always enables programming or blocks every SW-IFF path until cold reset.
3. **Installer success is weak.** In mocks, a failed idle wait still printed
   INSTALL=OK; a dropped slot printed INSTALL=FAILED yet returned normally.
   The pointer was armed before a complete buffer and a nonblank lower slot
   was accepted. Source uses non-scalar MMIO packing and weak stock sentinels.
   No such writer was imported into XRAY.
4. **Eight fields are not a universal proof of completeness.** CiMP's distinct
   probe additionally handles FBP_CP `0x820234`, FBPA_CP `0x820454` and
   ROP_L2_CP `0x8202e4`. XRAY already represents those addresses, plus
   FBIO_CP `0x820460`. Their need/precedence must be measured per protocol;
   this is a capture question, not permission to zero additional fields.
5. **Early boot failure is not a physical diagnosis.** GFW=1 can identify an
   incomplete experiment, but cannot distinguish absent HBM, real defects,
   geometry rejection, incorrect replay or another boot-stage failure alone.
6. **Crossbar pairs and physical stacks differ.** CiMP's atomic-pair and
   physical-stack tables are not identical. Pair arithmetic can be correct
   while physical package attribution remains unproven.
7. **Historical pair labels conflict.** The retained second-attempt report
   swaps descriptions for pairs `{7,8}` and `{9,10}`. Correct logical masks
   are `0x180/0x03c000` and `0x600/0x3c0000`, respectively. Its prose cannot
   identify a failed physical package without corresponding raw captures.
8. **Current XRAY scope is narrower.** Its v1 reviewer deliberately accepts
   one fixed-pair experiment on a stock-like baseline with DEFECTIVE a subset
   of DISABLE. A reported already-modified baseline violating that invariant,
   or all-six from a four-stack baseline, needs an explicit new experimental
   schema. The stock guard was not silently weakened.
9. **Diagnostic labels can overstate testing.** CiMP's distinct pure PRAMIN
   classifier can return eligible/full-ECC/96-GiB labels for one tested word
   with missing topology evidence, or an all-ones firmware status. Its wrapper
   supplies some additional checks but does not propagate a nonzero helper
   exit into that classification. Offline reproduction confirms these source
   behaviors, not successful HBM or ECC. The source's own diagnostic-only
   flags limit authorization but do not make those labels accurate.

## Answers refined by old source material

The current retained Allspark copy is the December 14 edition, committed by
CiMP on December 16 (`d7a2332`). Earlier QA incorrectly characterized all its
substantive text as November-only. Its new claims include D19 for SR-IOV/ARI
with mirror `0x8871c[0]`, a full block-47 target for MSI-X with mirror
`0x8841c[29]`, and fundamental-reset latch behavior. These are proposed
author attributions without a retained isolated raw experiment bundle. They
are now acknowledged; they are not added as qualified permanent targets.

Allspark's B-after-flash advice still conflicts with CiMP's A+B-before-flash
plans. The native shadow A/B differentials remain stronger evidence of observed
values than either guide's exclusive role or ordering assertions. Chain2/block81
has a cross-SKU value differential, but no proven P2P identity or portable target.
No new native PCIe-80GB full MAIN/RIR/cold bundle closes these gaps.

Closed CiMP issue #1 also contains older same-author claims that a successful
card burned with E0=`0xffffff8f`, not all ones, and the same resense setting as
a failing card. This prevents a universal all-ones E0 prerequisite for every
OTP protocol; it does not relax the different SW-IFF note's stated preflight.
FSM state duration is not a measurement of electrical programming voltage.

The older ga100-ff-tools `allspark` branch (December 2) adds some read/program
guards, but is not new progress after the last refresh. Its warning that
GFW=1 alone is not proof of a wedge supports retaining an incomplete-boot
classification rather than a physical-stack diagnosis.

An old [A30 issue](https://github.com/sayhellotojungle/cmp170hx-ffcalc/issues/4)
and [gist](https://gist.github.com/SSS-Sunshine/edf119ff4a182c3f146be7ab65b2cb77)
(revision `8aa06c08763ea47f3a7d5ab26810bbcaaaafb4e9`, December 7)
also report a self-consistent FF expansion followed by
loss of enumeration after cold boot. The published material contains only
72 FF rows, not a complete MAIN/RIR/native-A100 capture. Its target splits
several pairs under the CMP source's pairing model and mixes enable/disable
directions. Applying that model to A30 itself requires separate justification,
so this is an unresolved topology hypothesis, not proof of the failure cause.
It also cannot establish that encoding consistency leaves only absent memory
as a possible explanation.

That reported native A30 fragment contributes a narrower useful datum:
DEVIDA/DEVIDB are `20b7/20f7`, and row 292 `0x00401442` decodes to
chain2/block81/data `0x0040`. Therefore `0x0040` is not exclusive to the retained
CMP fragments; the simple A100-vs-CMP differential cannot by itself identify
this block as P2P. The fragment has no matching functional P2P evidence and
does not identify the logical field. Its A+0x40 identity pair adds another
reported specimen to that observed pattern without proving DEVIDB's only role
or a required conversion sequence.

## Confidence and remaining evidence

| Claim | Confidence / scope |
|---|---|
| Exact unchanged refs, quoted code paths and eight address/mask arithmetic | 100%, direct ref/source comparison and offline mocks |
| 38-word / start-470 example for the specified 20-word stock stream | 100% arithmetic only; 0% universal row-placement authority |
| New note is a complete raw same-die experiment record | 0%: required program bytes, capture bundle and transaction trace are absent |
| D19/MSI-X proposed meanings are present in December 14 Allspark | 100% source presence; independent physical attribution remains unverified |
| All-12 boot failure identifies an unpopulated/defective package | 0% diagnostic authority from that observation alone |
| Healthy 96-GiB memory or a safe permanent recovery target is established | 0% qualification from this supplied material |

The next decisive evidence is exact program/tool hashes and a same-card capture
set separating physical MAIN/RIR from the visible SRAM image, original/live IFF
intervals, all primary/CP/defect/status readouts, per-controller responses and
transaction classes, followed by actual driver geometry/address coverage and
post-cold restoration. Successful register readback alone cannot close those
questions. No hardware reset, SW-IFF execution or fuse operation was performed.
