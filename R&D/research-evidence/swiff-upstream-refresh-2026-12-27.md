<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# SW-IFF upstream refresh and missed-evidence reconciliation, 27 December 2026

The scan started on local December 27 (UTC December 26, approximately 23:21); exact supplemental query timestamps are retained in the machine JSON files. No hardware, driver, MMIO, reset, voltage, fuse/SW-IFF install or cryptographic-bypass work was performed. Cloned code was read; the one executable experiment used an AST-loaded source module with its unconditional final `main()` call removed and a synthetic in-memory Fuse implementation.

## Exact ref result

All **45** tracked refs matched the December 26 manifest, and all **nine** priority refs matched. No remote errors occurred. The additional cmpctl, repeater HBM and a100-hbm-auto default tips were also unchanged. honzapatCZ/ga100-fuse-db is already in the 45-ref manifest and remains `8e604e8f1961e61865d1f0ccbd4e4e072988c612`.

Machine observations:

- `upstream-tip-check-2026-12-27-swiff-before.json`
- `upstream-priority-check-2026-12-27-swiff-before.json`
- `swiff-extra-branch-refs-2026-12-27.json`
- `swiff-branch-analysis-2026-12-27.json`

| Relevant source | Observed pinned/default tip | Result |
|---|---|---|
| ffcalc | `30f46ff663fe6d631a70b42d0399926aab06b943` | unchanged |
| JRex gist | `0db3baa71954009c4e2269544b6b74a67f1fa08e` | unchanged |
| scrameta/cmpunlocker_fused | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` | unchanged |
| scrameta/cmp170hx-burn-tool | `28e49d3cbae878ab4b15075a6d914bf600408dd0` | unchanged |
| kprinssu/ga100-ff-tools main | `594e83ddd336469aea303d466d0c1d2a1edb2d05` | unchanged |
| matstatman/gpcprobe | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` | unchanged |
| Zagitta/gpu-unlock 3.0.0-beta | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` | unchanged |
| mattbelli/cmpctl | `1991c3b7c1f23ac04840da69c3de640150a34a29` | unchanged |
| repeater HBM | `b6c2b169a58e6f784fd44aeb2b467e1da6e6a70c` | unchanged |
| a100-hbm-auto | `efffb69bfaeb7e9638652840a686ae8c8c881cf3` | unchanged |

CiMP's separate branch/issue audit is owned by the other source reviewer; the broad watch also found its main unchanged at `5ae5a44`.

## Non-default refs are old topic branches, not December 27 progress

The extra scan queried all branch refs on ffcalc, ga100-ff-tools, fused, burn-tool, gpcprobe, Zagitta, fuse-db, cmpctl and the extra HBM/media repositories. Relevant dates:

- **ga100-ff-tools `allspark`**, `0ef0cc98ce7169beebfa2b5d6011b3a638f13c54`, December 2, two commits ahead main: adds DIS_PROGRAM=0 guard, IFF collision rejection when IFF_RECORD is present, armed-gate summary, nonempty-GPC check, RECONFIG residual diagnostic, and PCIe lane reporting. It keeps fixed FF bounds and does not provide SW-IFF activation evidence. Its explicit GFW_BOOT=1 caveat says this alone is not proof of a wedge; check FB training/BAR0 responses.
- **fused `feat/experimental-10gb-80gb-pramin-test`**, `7a7b1c6f6e419bebfc8827f4925b77319dcf05fe`, December 1, six unique commits and eight behind master: volatile staging/PRAMIN diagnostics, a fixed PLM all-ones check, BAR0-window flush/upper-bit preservation and runtime-PM D0 pinning. This is an old experimental branch, not physical proof of 80 GiB on 10 GB HBM. It has no new raw six-stack SW-IFF result.
- **fused `feat/harden-ecc`**, `5217d293d8c3e81c06bb6c3ba1f0de9043df90b5`, November 28: historical alternative ECC reporting/verification code; not a new isolated correction test.
- **burn-tool `feat/web-tui-workflow`**, `d1656012f21d3349e99beaf9e971d5fed12b8dc0`, November 28: workflow/UI branch, not a new physical fuse map.
- Other fused/burn topic branches are merged ancestors, older bug fixes, or operational work; fuse-db extra refs are dependency updates.

Branch presence and unique commit count do not establish that its behavior is newer than the audited main or should be imported.

## The separate iff_apply repository was omitted from the 45-ref watch

[ scrameta/iff_apply ](https://github.com/scrameta/iff_apply) is linked from current fused README. Its observed HEAD is **`41f21d4857c1331923cb58070db970510c865ca0`**, November 24. It has one branch, six historical commits, no public issues. Existing December 5 XRAY research already names this exact revision, so it is newly re-examined here, not a new discovery or new upstream progress.

The README says the uploader is not the author and refers to an external fleet and missing harness/recipe/phase logs. The public tree contains only README and the 156-line `iff_apply.py`; no raw hardware captures, tests, harness, or explicit license file is supplied.

### Two very different paths are both called SW-IFF

Pinned ffcalc `ffcalc/ffmacro.py:451–515` writes a **32-bit FF correction record** into a one-row IFF window, does not preserve/replay the entire stock stream and does not perform an FLR in this routine. It records a failed bench attempt: unchanged row/shadow observations. This remains a real negative observation for that specific attempt.

`iff_apply.py` instead encodes a **two-row MMIO WRITE_DW address/value instruction**, copies all 20 live stock words, optionally places stock before payload, and leaves reset/FLR to the caller. It issues no SENSE. These are not equivalent experiments. A failed one-row FF-record attempt does not disprove a complete instruction-stream/reset protocol; the latter's source code and fleet claims do not prove successful reversible operation on this user's 20c2 either.

### What it actually does, and source defects

Exact source: [iff_apply.py at 41f21d4](https://github.com/scrameta/iff_apply/blob/41f21d4857c1331923cb58070db970510c865ca0/iff_apply.py).

| Lines | Observation |
|---|---|
| 30–34 | Constructor shells out to unvalidated BDF-derived `setpci COMMAND=0x0006`, without preserving command bits or checking success, then writable resource0 mapping. This is not zero-write observation. |
| 36–37 | MMIO store uses `struct.pack_into`; it is not an explicit guaranteed single aligned 32-bit MMIO primitive. Do not copy into XRAY. |
| 39–59 | Polls use wall time. `swwr()` ignores the first `sidle()` failure and the caller ignores returned failures. |
| 52–54 | Every row read writes FUSEADDR and FUSECTRL CMD_READ. No SENSE or explicit CMD_WRITE is in the host path, but the controller is operationally written. |
| 90–102 | `IFF_ALLOW_TRAP=1` skips the PLM precondition based only on an environment assertion; trap profile is not independently verified. Without it only L0 bits of two PLMs are checked, with no immutable identity/DSOV/CRC/EFP/owner admission. |
| 104–108 | Arbitrary caller MMIO targets, unaligned/overflow addresses and masked values are not allowlisted. A universal zero-OTP guarantee does not follow for arbitrary instructions targeting programming controls. No such payload was executed or constructed in this audit. |
| 113–125 | Resets pointer to fixed stock488..507, checks only endpoint words, and uses fixed minimum start301. It does not derive actual free FF/IFF allocation from this complete specimen. |
| 126–139 | Optional STOCK_FIRST changes actual replay order, retaining the EN_SW instruction first. It copies live stock words; code presence is not proof they are semantically valid on every die. |
| 141–144 | Publishes active IFF pointer before buffer is fully populated. No owned transaction protects a concurrent reset/interpreter. |
| 146–153 | Verification failure prints INSTALL=FAILED but returns normally; no rollback/disarm is performed. Success may coexist with ignored SRAM-idle failures. |
| 156 | Unconditional `main()` at import means the module must not be imported normally for offline analysis. |

### Offline reproduction against the actual source

Only the final unconditional main invocation was removed from its AST; actual main/row/swwr logic ran against Fake Fuse methods and local dictionaries. No subprocess, PCI, MMIO or hardware code was invoked. Results in `iff-apply-offline-audit-2026-12-27.json`:

- Eight supplied shadow writes plus leading EN_SW and stock20 words produce **38 words**, start470, pointer **0x01fb01d6**. This independently reproduces the new document's arithmetic.
- Normal fake install reports OK and issues **58 controller READ commands**. This is not evidence that the actual hardware controller never transiently left idle; a hardware trace would be required.
- Forcing `sidle()` to return false still results in INSTALL=OK under the fake write behavior: error return values are discarded.
- Dropping a buffer slot reports INSTALL=FAILED but returns normally, with expanded pointer still armed.
- A deliberately nonzero synthetic row470 is accepted and overlaid; no blank/reserve/collision proof occurs. This is volatile overlay behavior, not a claim that physical OTP was modified by the mock.

These defects prevent treating the raw script as a validated XRAY transport. Useful imports are grammar/order/scope distinctions, bounded independent compilation and explicit read/write classes; not arbitrary MMIO or its unchecked install routine.

## SW_IFF_6STACK_CHECK.md cross-check within this scope

The document's no-SENSE protocol aligns with iff_apply's actual host code and differs from ffcalc's failed FF-record experiment. Its 470..507/38-word example is reproduced by arithmetic. However:

- The source script does not check EFP=0, does not prove a SENSE makes SW-IFF unusable until cold reboot, and itself performs CMD_READ transactions. The strict 'FUSECTRL never left idle' claim needs measured trace or narrower wording.
- The document's eight-shadow necessity, power-cycle recovery, and 20c2 field success are specimen claims without the named campaign scripts, raw before/after/FLR/cold captures, logs or hashes in this source repository.
- Defect shadows set to zero are a volatile experimental layer, not corrected factory defects or permission to permanently unmask defects.
- A topology/readout or alive window does not prove physical HBM presence or full memory integrity. A failed GFW state is not a unique missing-HBM diagnosis.

The other reviewer handles the document's exact pair/mask/address and stage predicates; this source pass does not claim that those hardware observations were reproduced.

## Overlooked historical A30 failure evidence

The public GitHub issues scan used authenticated read-only `gh api` after unauthenticated API queries hit rate limits. No credentials were recorded. No relevant issue updates after December 20 appeared. Most recent substantive ffcalc issue is [#4](https://github.com/sayhellotojungle/cmp170hx-ffcalc/issues/4), December 8, linking [SSS-Sunshine's A30 gist](https://gist.github.com/SSS-Sunshine/edf119ff4a182c3f146be7ab65b2cb77). Gist HEAD **`8aa06c08763ea47f3a7d5ab26810bbcaaaafb4e9`**, December 7, was not found in prior local R&D.

The report claims a complete pre-burn 512-row capture, seven verified append writes, and subsequent failure to enumerate. **The published JSON actually contains only72 nonzero FF rows222..293 plus selected shadows, metadata and planned/reported changes. Factory rows, IFF tail, RIR, raw immediate/cold post dumps, journals and power-cycle traces are absent.** `rows_read=512` is a producer statement, not512 supplied words. A digest over the published words plus declared blank tail in standard u32le did not reproduce the stated digest; encoding is unspecified, so this is not an allegation of alteration.

Independent decoding from the published words confirms all five reported pre/post field values, with the supplied seven appended records:

| Field | Before | Replayed target |
|---|---|---|
| FBP | `0x86d` | `0xc0c` |
| FBIO / FBPA / ROP_L2 | `0xc03cf3` | `0xf000f0` |
| GPC | `0x0f` | `0x0f` |

But child-mask consistency is not complete topology validity. Under the source crossbar pairs used by current CMP planners, baseline0x86d splits no atomic pair, while target0xc0c splits **four**: `{0,3}`, `{2,5}`, `{9,10}`, `{6,11}`. It also mixes enabling FBP0/5/6 and disabling FBP10 in one epoch. These observations prevent accepting the report's conclusion that only physical HBM absence remains once mask arithmetic and encoding agree. Applying the same pair rules to A30 remains source-/architecture-qualified, but alternate routing/topology validity is an unclosed cause. The report's advice to burn individual parent bits before child masks is not imported.

Other known-block data from those72 words: native-reported DEVIDA=`0x20b7`, DEVIDB=`0x20f7` (A+0x40); chain2/block81=`0x0040` at row292 (`0x00401442`). This supports a source-consistent VF-ID interpretation and establishes that0040 is not unique to the retained CMP specimens. It does **not** identify block81, prove native PCIe A10080 behavior, establish this A30's P2P functionality, or resolve causality of DEVIDB.

The author's reply agrees that physical absence/death versus VBIOS/topology rejection cannot be separated from retained data and labels recovery ideas hypotheses. No cold recovery was demonstrated. See `a30-failure-offline-check-2026-12-27.json` for independent replay and atomic/mixed-direction diagnostics.

## Effect on remaining questions

| Question | Updated disposition |
|---|---|
| Did GitHub main/default refs progress after the last refresh? | No,45/45 and9/9 unchanged. |
| Is there a newer public complete SW-IFF success proof? | Not in these sources. The newly supplied6STACK document is a distinct claimed reset-replay experiment, not yet a full artifact bundle. |
| Does ffcalc's failed one-row attempt rule out full SW-IFF? | No; the tested artifact and reset protocol are different. |
| Is no-SENSE/EFP0 now universally established? | No; source absence of SENSE and a specimen note do not prove a universal controller law. |
| Does38-slot470..507 encoding match a real public tool? | Yes, the source algorithm and offline execution match; that is compiler arithmetic, not hardware success. |
| Is block81 a confirmed P2P fuse? | No. Native-reported A30 adds0040, while prior SXM40 gives0020. Functional/descriptor attribution remains absent. |
| Does DEVIDB equal the PF device identity on every SKU? | No such rule. The A30 words give20b7/20f7, consistent with the olderVF-ID reading; causality/order still need isolated evidence. |
| Do coherent masks and verified rows prove a safe capacity plan? | No. The A30 failure is cautionary, incomplete, and its target additionally violates source atomic-pair and mixed-direction guards. |
| Have native A10080 MAIN/RIR, isolated ECC correction, Magic_D meanings or physical NVLink routing been supplied? | Not by this refresh. |

Confidence: **100%** in exact observed refs/queried metadata and direct source behavior (or the explicitly described mock); **99%** in decoded values from supplied words; **0% new physical qualification** from this source-only pass. Source-/board-specific assertions retain their prior evidence stage rather than being promoted by source repetition.
