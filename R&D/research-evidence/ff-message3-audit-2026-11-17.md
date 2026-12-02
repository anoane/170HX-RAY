# `ff_message3.txt` warning and recovery-claim audit

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-17 (Europe/Rome)

## Executive disposition

`ff_message3.txt` contains three narrow warnings that are independently supported by
recovered NVIDIA GA100-era source:

1. the first valid physical fuseless-fuse row with type bit 5 set terminates FF
   replay and starts the IFF suffix;
2. OTP updates are physically one-way, while a logical correction consumes record
   capacity and remains conditional on replay order and parser reachability; and
3. spare FF rows are operationally important, including for re-disabling units that
   prove unusable after an unlock.

The document does **not** establish that its claimed row-303 incident occurred. Its
specific row history, defect state, and recovery narrative have no attached raw
capture, card identity, session identity, or attributable message source, and they
conflict with the retained CMPGlitch reference image in several material respects.

Most importantly, line 13's proposed recovery is rejected. `NV_FUSE_IFF_RECORD`
`START/LAST` is a live interval/control register that can report the active physical-IFF
interval and is also repurposed for a volatile software-IFF RAM window. It is not the
OTP row array. Recovered source does not support treating a register write as a
persistent physical FF/IFF-boundary repair. Writing
`START=488` cannot erase or reclassify a physical early bit-5 row and cannot make
later rows valid persistent FF records. This warning artifact is evidence for layout
caution only; it is not an operational recovery plan.

## 1. Artifact identity and provenance limits

| Property | Value |
|---|---|
| Workspace path | `ff_message3.txt` |
| SHA-256 | `7ca85220d8de760b06d53de7d2c8e19d35fd7c5be4d6e2eda7ca6ecaf2d91833` |
| Size | 2,187 bytes |
| Encoding | UTF-8 text |
| Logical numbered lines | 1--15; the file has no terminal newline, so `wc -l` reports 14 |
| Filesystem modification time | 2026-11-17 02:52:57 +0100 |

The quoted phrases at lines 4, 6, 8, and 10 are not accompanied by an author,
platform, URL, timestamp, message ID, original context, or specimen identity. Exact
phrase searches across the workspace found only this file. Exact-phrase web searches
on the audit date found no relevant attributable public source. Absence from search
does not prove the text was not sent privately, but its author and independence are
presently **unconfirmed**.

The surrounding interpretation uses first-person claims such as "our canary" and
"we did" without binding them to a capture. It must therefore be separated into:

- the unattributed quoted layout advice;
- the file author's interpretation of that advice; and
- alleged experiment-specific facts.

Only the first category's general principles can presently be corroborated.

## 2. Methodology and certainty scale

This audit used the following evidence order:

1. direct GA100 register definitions and the recovered NVIDIA-selected FF/IFF
   encoder/accessor implementation;
2. retained raw rows and register snapshots tied to the CMPGlitch reference card;
3. the canonical runbook's already-reconciled interpretation;
4. one-card prose reports and community statements; and
5. inference only where explicitly labelled.

The audit checked:

- the physical FF record grammar and first-IFF termination rule;
- ordinary append replay versus optional ordered invalidation;
- IFF allocation, invalidation, and suffix decoding;
- `IFF_RECORD`, `EN_SW_OVERRIDE`, and `IFF_SW_FUSING` use;
- GA100 `STATUS_OPT_*` access definitions;
- rows 252, 289, 303, 306, 487, and 488 in the retained raw/reference material;
- retained GPC/FBP defect planes; and
- open versus closed non-burn research paths.

Percentages apply only to the narrow assertion in the same row. They are not the
probability that any programming operation is safe.

Source-path abbreviations used below resolve as follows:

- encoder/accessor files: `private recovered source (location withheld)`;
- direct GA100 fuse header:
  `private recovered source (location withheld)`;
- retained archive files:
  `research-sources/cmpglitch-archive/CMPGlitch/`; and
- CMP hardware-wiki reports:
  `research-sources/Consensus-Protocol-cmp170hx-wiki/`.

`private recovered source (location withheld)`, `private recovered source (location withheld)`, and `private recovered source (location withheld)` are part of the
GA100-selected recovered fuse implementation. `private recovered source (location withheld)` and
`private recovered source (location withheld)` are Ampere-family/GA10x corroboration only; their explicit IFF-RAM
and spare-row comments are not treated as independent proof that every GA10x detail
is identical on GA100. The rejection of the physical-boundary claim does not depend
on GA10x alone: the GA100 header and common Ampere software-IFF accessor establish
the relevant register path.

## 3. Exact line-by-line claim audit

| Artifact line(s) | Material claim | Disposition and certainty | Reasoning and sources |
|---:|---|---:|---|
| 1--2 | The warning "corroborates our measured model exactly." | **Rejected: 0%** | The file has no attributable source or capture, and its row identities, defect claim, and recovery mechanism conflict with retained evidence. Three general principles agree with source; the narrative does not agree "exactly." |
| 4 | A valid physical row 303 with bit 5 set would make row 303 the first IFF row, provided there is no earlier valid bit-5 row. | **Correct conditionally: 99%** | `private recovered source (location withheld)` defines bit 5 as type. `private recovered source (location withheld)` stops FF at the first valid bit-5 row. `private recovered source (location withheld)` finds the same boundary and decodes every physical row from it as IFF. The percentage is conditional on the alleged raw row actually existing within the descriptor bounds and being the earliest valid type-1 row. |
| 4 | A canary was actually programmed at physical row 303 and set bit 5. | **Unconfirmed: 10%** | No complete before/after raw image, changed-row word, card/session identity, or controller trace is supplied. The retained pre-burn image has row 303 blank, and the retained burn record later uses row 303 as ordinary chain-1/block-16 FF with bit 5 clear. A still-later unretained mutation is possible but not evidence. |
| 4 | The early boundary "zeroed our masks." | **Unconfirmed/overgeneralized: 10%** | An early boundary can prevent later replacements from replaying, but the resulting effective values depend on every earlier record and any default state. "Zero" is not the generic first-IFF behavior. No raw-to-effective replay or option/control/status capture proves the claimed result. |
| 4 | The canary did not brick the card, but broke mask derivation. | **Unconfirmed: 10%** | No enumeration, GSP, serial, MMIO, or cold-boot evidence accompanies this incident. A card remaining partly reachable would not prove the alleged cause. |
| 6 | Rows 306--487 contain 182 rows. | **Confirmed: 100%** | Inclusive arithmetic: `487 - 306 + 1 = 182`. |
| 6 | The stock card had exactly blank rows 306--487 and IFF began at 488. | **Rejected for the retained stock image: 5%** | `tools/ff.json` has blank rows beginning at 293 and continuing through 487. `cmprir/80gb/main-512.txt:187` shows the first observed bit-5 IFF word at row 488 for that capture. Rows 306--487 describe an intermediate/post-write allocation state, not that retained image's stock state. Another specimen is possible but unidentified. |
| 6 | The blank tail was guaranteed "revert space." | **Partly true principle, overstated conclusion: 35%** | Blank rows are unallocated capacity, and the encoders reserve capacity. They do not guarantee recovery: parser reachability, descriptor bounds, intermediate-prefix bootability, access gates, and exact field overlap still matter. |
| 6 | The alleged canary moved all of that space to the IFF side. | **Mechanically correct if the premise is true: 99%; incident itself: 10%** | Once a valid first bit-5 row exists, `private recovered source (location withheld)` treats the physical suffix as IFF. The missing raw evidence prevents applying that rule to this alleged incident. |
| 8 | FF is append/last-record-wins, and OTP cannot be physically undone. | **Confirmed: 99%** | `private recovered source (location withheld)` enforces monotonic encoding and ascending replay; a later same-chain/block record replaces the earlier logical payload. A logical supersession is not physical rollback and consumes capacity. |
| 8 | Ordinary append semantics are the same operation as chain-1-to-31 invalidation. | **Misleading: 30%** | Chain `0x1f` is an invalidated form, but `private recovered source (location withheld)` uses mass invalidation in an optional ordered-record maintenance path. The normal path appends. These mechanisms must not be conflated. |
| 8 | Rows 252 and 289 were changed from chain 1 to chain 31. | **Contradicted for the retained reference: 0--5%** | `tools/ff.json:338-345` decodes row 252 `0xD9ED0582` as chain 2/block 22. Lines 708--715 decode row 289 `0x2AB01342` as chain 2/block 77. No post-event image shows either row becoming invalidated. The claim would require a different or later unidentified image. |
| 8 | A bad burn can only be superseded, never undone, and every supersession consumes rows. | **Physical irreversibility: 99%; universal recoverability by supersession: 0%** | Physical 1-to-0 reversal is unavailable. A later logical record can correct only some errors while the parser, capacity, access state, and boot path remain usable. Boundary corruption, partial writes, or loss of access can remove the supersession option entirely. |
| 10 | Spare rows should remain available to re-disable units that prove bad. | **Confirmed principle: 99%** | `private recovered source (location withheld)` checks spare FF rows before IFF. `private recovered source (location withheld)` includes `GetNumSpareFFRows()` in its collision calculation. This supports reserve capacity, not the artifact's specimen-specific facts. |
| 10 | GPC1 and FBPs 6/11 are defective on the subject card. | **Combined claim unconfirmed: 20%** | The retained snapshot has `OPT_GPC_DEFECTIVE=0` at `snapshots/registers_20261113_153657.json:53-56`, while `OPT_FBP_DEFECTIVE=0x840` at lines 77--80 marks FBP6/11. The text may mix specimens, later empirical failures, or the formal and informal meanings of "defective." |
| 10 | Those units are unmasked and therefore prevent GSP boot. | **Unconfirmed: 15%** | The causal topology is plausible, but no matching disable/defect/control/status planes or GSP logs are supplied. On the retained sequence, the defect-preserving block-19 replacement is at row 301, before a hypothetical row-303 boundary, so that boundary alone does not explain FBP6/11 becoming unmasked. |
| 10 | Physical rows 222--302 are fully occupied, with zero blanks. | **Unconfirmed current state: 25%** | One documented intermediate allocation is compatible with this count, but the artifact provides no current full-row capture. Occupancy cannot be inferred from a prose summary, especially after alleged invalidation and boundary corruption. |
| 13 | Writing `IFF_RECORD.start=488` restores the physical FF/IFF boundary. | **Rejected for persistent recovery: 0%** | All four owner cards now read `START=488,LAST=507` with override/fusing inactive, which is 95% evidence the live register can report the active interval. `private recovered source (location withheld)` also repurposes it for software IFF after enabling override; `:250-258` clears it before hardware fusing, and `private recovered source (location withheld)` manipulates it during raw reads. None of those roles makes a register write an OTP-row reclassifier. |
| 13 | That write reopens rows 306--487 as legitimate persistent FF space. | **Rejected: 0%** | A physical early bit-5 row remains programmed and is encountered again on physical replay. A volatile software-IFF window does not erase it. Nominal FF records at or after the first physical IFF row would not replay as FF. |
| 13 | The correct next operation is to place replacement chain-1 block-8 and block-19 records in that space. | **Rejected as a plan: 0%** | The proposed rows are beyond the alleged physical boundary. In addition, block 8 overlaps FBPA/GPC and block 19 overlaps FBP/ROP-L2/unknown neighbors; see the runbook's field map at lines 584--621. No payload, placement, or field target is justified by this artifact. |
| 15 | Every tested non-burn route is closed. | **Not auditable from the artifact: 10% as a comprehensive conclusion** | No test matrix or logs are attached. `Consensus-Protocol-cmp170hx-wiki/Frontier-Open-Questions.md:561-579` still records untested NVGI and GSP/RM/GR-shadow candidates. Individual reported attempts may have failed, but the landscape is not exhausted. |
| 15 | A glitch-window `STATUS_OPT` write is the one remaining volatile path. | **Viability unsupported: 2%** | GA100 headers mark the relevant `STATUS_OPT_*` registers read-only: `private recovered source (location withheld)`. The local open-questions report says high-secure `STATUS_OPT_GPC` writes bounced. The exact fault-timed variant is untested, but no evidence shows that a glitch creates a write port. |
| 15 | The file is merely noting evidence and is not proposing burns. | **Stated intent accepted; safety effect: none** | Line 13 nevertheless gives an explicit sequence and target blocks. The disclaimer does not convert an unsupported recovery proposal into evidence. |

## 4. Direct conflicts with retained evidence

| Topic | `ff_message3.txt` | Retained evidence | Disposition |
|---|---|---|---|
| Row 303 | A bit-5 canary starts IFF there. | `cmp_burn.md:132-141` records row 303 as `0x00000401`, chain 1/block 16/type 0. `tools/ff.json:798-800` shows it blank before that documented burn. | Different/later state is possible, but the claimed event is not present in the retained image. |
| Stock blank tail | Exactly rows 306--487. | `tools/ff.json` lists blank rows from 293 through 487; `cmp_burn.md:98-141` then consumes rows in passes. | The artifact calls an intermediate allocation "stock." |
| Rows 252/289 | Chain 1 was changed to invalid chain 31. | `tools/ff.json:338-345,708-715` identifies both as chain 2 in the retained image. | Contradicted unless an unprovided different/later capture exists. |
| GPC defect | GPC1 is defective. | `snapshots/registers_20261113_153657.json:53-56` and `cmp_burn.md:85-96` report no formal GPC defect bits. | Unconfirmed and likely mixed with another state or an empirical-failure label. |
| FBP defect | FBP6/11 are defective. | The same snapshot reports `0x840`; `cmp_burn.md:85-96` agrees. | Corroborated only for the retained reference card. It does not authenticate the rest of the narrative. |
| First retained IFF | Row 488. | `cmprir/80gb/main-512.txt:187-192` begins the observed nonzero IFF suffix at 488; `tools/ff.json:1718-1720` has row 487 blank. | Strong evidence for that captured image, not a universal descriptor bound. |
| Remaining capacity | Claimed 306--487, then no effective pre-303 rows. | `cmp_burn.md:225-232` reports final documented burns through 312 and blanks 313--487. | Confirms capacity changes with operation history and cannot be asserted without a current capture. |

The conflicts do not prove that no destructive post-archive experiment happened.
They prove that the warning cannot be merged into the reference archive without a
new evidence identity and complete post-event capture.

## 5. Why the proposed boundary recovery is rejected

The warning conflates two different mechanisms.

### 5.1 Physical record classification

The recovered decoder scans the descriptor-supplied fuseless range in physical order.
It skips an all-one invalidated row and stops FF decoding at the first other row with
bit 5 set:

- `private recovered source (location withheld)` implements the FF-side stop;
- `private recovered source (location withheld)` independently finds the first valid IFF row and decodes
  the physical suffix as IFF; and
- `private recovered source (location withheld)` allocates IFF from the physical end backward and performs
  physical collision/reserve checks.

If an alleged row 303 truly became that first valid physical IFF row, ordinary FF
records physically after it are not made reachable by choosing a later software
window.

### 5.2 Volatile software-IFF RAM selection

`NV_FUSE_IFF_RECORD` is writable and contains nine-bit `START` and `LAST` fields in
`private recovered source (location withheld)`. Context determines what those fields do:

- `private recovered source (location withheld)`, `private recovered source (location withheld)`, enables
  software override, chooses an IFF window, writes data through
  `IFF_SW_FUSING`, and reads the software-loaded rows back;
- `SetupHwFusing`, lines 250--258, disables software override and clears both
  indices before normal hardware fusing; and
- `private recovered source (location withheld)`, `private recovered source (location withheld)`, temporarily
  makes start greater than last specifically to disable reading from IFF RAM, then
  restores the saved software indices.

This is direct evidence that the register selects/redirection-controls software IFF
RAM. It is not evidence that the register permanently rewrites the physical parser
boundary. Even if a volatile write is accepted and read back, the physical OTP row
remains unchanged and will be encountered again on a cold physical replay.

### 5.3 Field overlap makes the proposed targets independently unsafe

The artifact also jumps from alleged bad units directly to whole FF blocks:

- chain 1/block 8 contains GPC-disable bits and overlapping FBPA data;
- chain 1/block 19 contains FBP-disable bits, the start of ROP/L2 disable, and
  unresolved neighboring bits.

The current runbook documents these overlaps at lines 584--621. A whole-block value
must preserve every known and unknown neighbor, be derived from the exact card's
effective replay, and appear at a physically replayable location. The artifact
establishes none of those conditions.

## 6. Narrow truths worth preserving

| Narrow assertion | Certainty | Evidence and limitation |
|---|---:|---|
| FF record type is physical word bit 5. | **100%** | `private recovered source (location withheld)`. |
| The first valid physical bit-5 row terminates FF and starts the IFF suffix. | **99%** | Direct FF and IFF decoder source. Exact descriptor bounds remain missing for GA100. |
| Later same-chain/block FF records replace earlier logical payloads. | **99%** | `private recovered source (location withheld)`. This does not guarantee that a later record can be placed or reached. |
| OTP physical changes are monotonic and logical correction consumes capacity. | **99%** | Encoder rejects 1-to-0 physical transitions at `private recovered source (location withheld)`. |
| Chain `0x1f` and physical `0xffffffff` are invalidated/spent forms. | **99%** | `private recovered source (location withheld)`; decoder skips the all-one form and ignores invalid chain IDs. |
| Ordered invalidation is not ordinary GA100 append behavior. | **95%** | Separate optional logic in `private recovered source (location withheld)`; the normal encoder path appends. |
| Spare FF capacity is a real encoder safety requirement. | **99%** | `private recovered source (location withheld)`; `private recovered source (location withheld)`. The exact reserve for this GA100 descriptor remains unknown. |
| Row 488 is the first observed IFF row in the retained reference capture. | **100% for that image; not universal** | Raw row 488 has type bit 5 set, row 487 is blank. Missing `ga100_f.json` prevents a universal bound. |
| `IFF_RECORD.START/LAST` is live interval/control metadata and is used for software-IFF RAM selection/redirection. | **99% software role; 95% physical-interval reporting role** | Direct accessor use plus four owner cards reading `488..507` with software controls inactive. |
| Writing `IFF_RECORD.START=488` repairs physical OTP classification. | **0% established** | No implementation or experiment supports it; recovered accessor behavior contradicts this interpretation. |
| Ordinary writes to the relevant `STATUS_OPT_*` registers provide an unmask path. | **0--2%** | GA100 headers mark them read-only, and reported high-secure writes bounced. Fault-altered behavior is untested, not evidenced. |

## 7. Required stop conditions and evidence gate

If a future capture shows an unexpectedly early valid physical bit-5 row:

1. stop the session without a guessed retry or nominal FF append;
2. preserve state and power only where electrically safe;
3. do not program any nominal FF record at or after the newly observed first-IFF row;
4. do not interpret an accepted `IFF_RECORD.START/LAST` write or readback as reclaimed
   physical FF capacity;
5. collect the full physical 512-row image twice, with matching digests;
6. bind the capture to the card identity, boot/session ID, VBIOS digest, controller
   state, `EN_SW_OVERRIDE`, `IFF_RECORD`, CRC status, RWL, EFP/DFP/DSOV/SBFE, PLMs,
   and all relevant option/defect/control/status planes;
7. identify every changed physical row from a separately retained before image and
   prove that each change is monotonic;
8. decode the complete alleged FF prefix and complete physical IFF suffix, including
   multi-row IFF boundaries, rather than stopping at the first suspicious row;
9. simulate every intermediate physical prefix and expected cold replay before
   considering any persistent operation; and
10. reject specimen-specific defect or target-block claims that lack raw per-card
    defect and effective-plane evidence.

Any physical invalidation concept is **forensic only and 0% established as a safe
recovery for this alleged state**. The source decoder's ability to skip an all-one
row merely explains a record form. It is not authorization to create that form, does
not establish electrical programmability or intermediate boot safety, and does not
show that later rows form a valid FF/IFF image. No physical invalidation payload,
target, or sequence is approved or derived here.

Similarly, a "glitch-window STATUS write" must not be promoted to a remaining plan.
The named GA100 status registers are read-only in direct headers. A fault-timed path
would require affirmative, reversible evidence of altered semantics; lack of a test
is not evidence of feasibility.

## 8. Conclusion

Preserve `ff_message3.txt` as a warning artifact with a negative disposition. It
usefully reinforces the need to protect the physical IFF boundary, preserve reserve
capacity, and treat all OTP corrections as conditional. It does not authenticate the
claimed row-303 incident, does not match the retained reference image, and does not
support its stated recovery.

The current defensible state is:

- **confirmed principle:** an early valid physical bit-5 row is a severe parser and
  capacity event;
- **unconfirmed incident:** no supplied raw evidence shows that this happened at row
  303 on an identified card;
- **rejected recovery:** `IFF_RECORD.START=488` does not restore a persistent physical
  boundary or reopen later OTP rows for FF; and
- **mandatory response:** freeze, capture, identify, and replay offline. Do not infer
  or execute block-8/block-19 repairs from this prose.
