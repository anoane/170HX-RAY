<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Open-question source recheck, 27 December 2026

## Scope and exact revision

Checked current CiMP remote HEAD and all public branch refs, all-state GitHub
issues and pull requests, every comment on issues 1–5, relevant current code,
the existing public XRAY question/answer sheets, and all 134 lines of the
supplied `SW_IFF_6STACK_CHECK.md`. No device, reset, controller command or
cryptographic research was performed.

Remote `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` still has
only `refs/heads/main`, at `5ae5a44484dd4b721f9660a2c71a3113aabe2a2a`.
HEAD is December 26 02:05:48 −06; no commit follows the prior audit. GitHub
has no open issues and no pull requests. The five closed issues were last
updated December 11 or December 21. Their claims are not new December 27
bench results.

CiMP `docs/ALLSPARK.md` did **not** change after `d7a2332` (December 16), but
the retained file is the **December 14 edition**, not merely an unchanged
18–20 November guide. Its current header and commit history establish that
date. Existing answer-sheet statements that its substantive text only dates
to November must be qualified as statements about an older wiki/source
snapshot, not the current pinned CiMP copy.

## Answers that can be refined from already retained source

### MAGIC_D: named later candidate effects, not new verified mapping

At exact current CiMP HEAD, `docs/ALLSPARK.md:492–509` claims:

- Bit 19 in `OPT_PCIE_MAGIC_BITS_D` relates to SR-IOV/ARI capability hiding,
  with an associated hide readout at `0x8871c[0]`.
- Bits 22, 26 and 28 were individually inert for that SR-IOV test.
- MSI-X hiding is separately associated with `0x8841c[29]`; the proposed
  whole block-47 zero target reaches the A100-shaped word and exposes MSI-X.
- Those capability effects are claimed to latch at fundamental reset, and
  the guide says a volatile SW-IFF experiment cannot demonstrate them.

Direct source-presence confidence: **100%**. The excerpt carries no immutable
same-die raw pre/post/cold captures, one-bit isolated MSI-X test matrix,
firmware/driver hashes or PCI capability dumps. Therefore the appropriate
update is **source-claimed candidate attribution**, not an execution-eligible
mapping. The blanket old phrase “no interpretation beyond bit25” is stale;
the claim “all these bits are confirmed” would also be unsupported.

The guide says the effects were isolated one bit at a time, yet its MSI-X
recipe clears an entire block and does not individually assign bits22/26/28.
It also says all planned features should be tested through SW-IFF before
burning, while later saying these capability latches cannot be tested that
way. Those two scopes require explicit separation.

Source:
[pinned ALLSPARK capability section](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/5ae5a44484dd4b721f9660a2c71a3113aabe2a2a/docs/ALLSPARK.md#L492-L509).

### DEVIDB ordering remains conflicting

The December14 ALLSPARK edition still says B is for VF/vGPU behavior and
comes after flashing (`:486–490`). The same repository's FUSES guide
(`:266–271`) instead claims the stock schematic/strap selects A and proposes
A+B before flashing. The newer 10GB actual code requires its own separate
Pass1/flash/Pass2 route. No new isolated same-die A-only/A+B boot experiment
was supplied here. The old HULK identity comparison remains evidence that B
can be an identity-match input, not a proof of an exclusive VF role.

Source-presence confidence: **100%**; portable required order and exclusive
B semantics remain unproven. Do not combine source recipes into one global
ordering rule.

### Chain2/block81 and native PCIe80 images remain open

No new descriptor, source field or current CiMP artifact connects block81
to P2P. The separate ALLSPARK `NV_P2P` IFF-retarget claim does not identify
that FF block. No new same-die native PCIe80 complete MAIN/RIR/shadow/IFF
capture was found in the CiMP commits or issue material checked here. The
previous native SXM40 MAIN and PCIe80-shadow specimens still cannot be merged.

### ECC/DP and RIR: code-policy refinements, not new physical isolation

Current column preflight and all-column post-A100 Pass2 rules were already
audited at the same HEAD. ALLSPARK still mixes source-level claims of working
ECC with combined column/VBIOS/InfoROM prerequisites; no new error-injection,
correction, isolated DP throughput or electrical waveform artifact is added.
The direct RIR row0 strategy versus original cmpctl aliases is still an
operational source disagreement, not a proven universal failure-safe path.

## New supplied SW-IFF six-stack narrative and protocol distinctions

The supplied 134-line document describes a **different protocol** from the
old ffcalc one-row failed trial: complete encoded reset-replay records,
preserved stock IFF, eight HBM option/defect shadow targets, no SENSE, and a
GPU-only FLR before observation. Its one reported `all12` test failed early
boot and reportedly returned to the burned baseline after a cold cycle.

This changes the answer from “there is no described glitched-20c2 mechanism”
to “a concrete no-SENSE protocol and a negative sixth-pair outcome are now
reported.” It does not establish a successful 96-GiB card, prove physical
stack population, establish full memory health, or give a complete raw
same-card apply/restore artifact bundle.

The old statement “the ffcalc attempt had no subsequent SENSE” should remain
historical context. It must **not** become a recommendation to add SENSE to
this distinct protocol: the new source explicitly requires EFP=0 and claims
SENSE arms programming and invalidates its SW-IFF state. That causal rule
is currently a specimen/protocol claim, not a universal hardware theorem.
The frozen ALLSPARK guide's arm/SENSE-first instructions and one-row SW-IFF
snippet cannot be spliced into this no-SENSE reset-replay method.

The proposed IFF start470 is arithmetically explained by eight two-word
WRITE_DW records plus one two-word EN_SW override (18 added words) before
the stated stock20-word interval488–507: total38 words. It is not a universal
allocation constant. Other stock IFF bounds, word content, FF occupancy,
earlier prepends and reserved space still need exact-current checking.

Clearing four DEFECTIVE **shadows** for a diagnostic does not clear factory
defects or make those units eligible for a permanent defect-preserving plan.
The crossbar atomic-pair list must not be relabelled as a physically proven
six-stack wiring map. Firmware accepting12 FBPs is a narrower observation
than six physically populated healthy HBM stacks.

### Pinned CiMP has a separate eleven-register candidate probe

Current `tools/ten_gb/probe48g.py` was added in `b0f5056` on December21.
Its source docstring explicitly discusses `20c2` 80/96-GiB target masks as
well as the 10GB48-GiB case, but this is code/proposal support rather than
new physical success evidence.

It lists11 FBP-family option targets (`:26–39`), adding CP shadows
`0x820234`, `0x820454`, `0x8202e4` to the supplied document's eight. Its live
path (`:424–445`) directly changes EN_SW, IFF_RECORD and option shadows,
also forces ECC/remapper shadows off, and conditionally resets the GPU.
It does not stage the same complete stock-first encoded stream as
`iff_apply`. These are distinct mechanisms and must be separate reviewer
protocols. Its status/count-aware PRAMIN classifier is useful but a small
PRAMIN sweep does not prove full48/96-GiB address/data/ECC health.

Source:
[probe48g at pinned HEAD](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/5ae5a44484dd4b721f9660a2c71a3113aabe2a2a/tools/ten_gb/probe48g.py).

#### Concrete classifier overclaims reproduced offline

The original pure `classify_pramin_result()` function was extracted with
Python AST and executed without importing its hardware modules. Two
synthetic calls returned `eligible_target=true`, recommended96GiB and a
“full ECC” note:

1. `GFW=0x3ff`, one tested word, zero errors, no supplied status/count.
2. `GFW=0xffffffff`, one tested word, zero errors, supplied target status0
   and count12.

The first demonstrates that absent topology observations are not a refusal
in the standalone classifier; the second demonstrates all-ones GFW is
accepted by its low-byte check. Neither a one-word sweep nor missing/error
readouts proves capacity or working ECC. The normal live wrapper attempts
additional status/count gating, so this is not proof that every normal live
call reaches the same false positive.

Separately, `run_volatile_probe():475–507` retains `pramin_exit` but does not
pass it into classification; positive parsed word counts and zero bad words
are evaluated independently of a nonzero helper exit. This is a source-side
failure-propagation gap. The outer report still labels the operation diagnostic
and explicitly denies unlock authority (`:509–513`), which must be preserved.
XRAY should not copy the full-ECC/eligible labels from this prototype.

## Closed issues: useful retained evidence and limits

### Issue1 corrects the simple “instant digital no-op” account

The initial issue reported immediate IDLE and no changed row. The reporter
later supplied a short FSM read sequence showing PROGRAM and other states
over roughly44us, still with zero row readback. A later same-bench good-card
comparison reportedly programmed16 rows while sharing E0=`0xffffff8f`,
F4/F8/FC=`0xffffffff`, DFP=0 and RESENSE_DISABLE=`1` with the failing die.
Source claim/excerpt confidence: **100%**. The material does not supply a
complete immutable raw trace/capture bundle or a physical VPP waveform.

Consequences:

- E0=`0xffffffff` is not shown to be a universal OTP programming prerequisite.
  The cited reportedly working card had E0=`0xffffff8f`. This says nothing
  by itself about the stricter PLM preconditions of a different SW-IFF path.
- EFP=1/DFP=0 and readable PLMs are not sufficient evidence of a retained OTP
  change. FSM timing is also not a measurement of programming voltage.
- The analog VPP/pump/cell-retention interpretation is a plausible operator
  diagnosis, not a proven exclusion of every hidden digital or electrical
  mechanism. The reply's numeric per-bit timing formula remains a source
  claim, not a portable electrical qualification in XRAY.

Sources:
[FSM excerpt](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/issues/1#issuecomment-7606659794),
[good/bad comparison](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/issues/1#issuecomment-7609110822).
Card serials in the public comment are deliberately omitted here.

### Issues2–5 are already closed and reflected in current source

- Issue2's warm-overlap replay bug was fixed in `b6ff1c1`; current
  `adaptive_sampler.py:230–244` preserves the explicit flag and infers actual
  timing overlap. XRAY's pinned numerical source already includes it.
- Issue3's remote backup staging/import bug and issue4's undefined SSH helper
  were fixed in `b0f5056`. Current A100 helper uses the described fallback and
  shared bench environment. These are operational fixes, not fuse discoveries.
- Issue5 reports an EPYC/ACS interaction turning attempted shutdown into warm
  reset after PEX_RST; `b0f5056` added a platform note. Its relevance is the
  need to **observe real cold power loss**, not to infer cold state from an OS
  shutdown command. Do not universally disable AER/ACS based on this report.

All comments are December21 or older:
[issue2](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/issues/2#issuecomment-7908488854),
[issue3](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/issues/3#issuecomment-7908489771),
[issue4](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/issues/4#issuecomment-7908490595),
[issue5](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/issues/5#issuecomment-7908491490).

## Recommended question-sheet and XRAY changes

1. Correct the current ALLSPARK edition/date and acknowledge its D19/SR-IOV
   and whole-block MSI-X candidate answers while asking for actual isolated
   captures. Keep individual D22/D26/D28 meanings unresolved.
2. Replace any implication that SENSE is the missing universal SW-IFF step
   with explicitly distinct protocol descriptions and preconditions.
3. Add evidence stages for no-SENSE glitched-20c2 narrative, negative sixth-
   pair boot result, successful reduced-topology controls, full memory health,
   and post-cold matched restoration. Do not collapse those into PASS.
4. Model four-mask defect-preserving HBM review, eight-shadow diagnostic and
   CiMP eleven-shadow direct-option probe as different schemas/protocols.
   Diagnostic shadow suppression never changes the permanent defect ceiling.
5. Add missing exact-current word-layout/overlap checks and variable IFF
   allocation requirements;470 is derived for one declared38-word layout.
6. Preserve open status for chain2/block81, native PCIe80 MAIN/RIR, isolated
   DEVIDB necessity/order, electrical programming/recovery qualification,
   ECC correction and board-specific NVLink routing.

This recheck supplies more precise answers from already available text and
the new user document. It does not claim a new physical unlock or a new
universal burn sequence.
