<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Upstream reconciliation — 2026-12-02

This is the controlling reconciliation for public changes inspected on
2026-12-02. It supersedes the revision ledger in
`UPSTREAM_RECONCILIATION_2026-11-27.md`; the older document remains a dated
record. Newer code is given priority as a source of *new claims*, but recency
does not turn a claim, signature, passing unit test, or compound burn into
physical proof.

No upstream output is imported as programming authority. In particular:

```text
valid signature != correct plan != independent review
                != authorization != current-card eligibility
```

## Exact revision ledger

| Source | Revision inspected | Commit date | Local disposition |
|---|---|---|---|
| `sayhellotojungle/cmp170hx-ffcalc` | `2a438ba1a09ea310453a2f92233aabcc57a1c7e8` | 2026-12-01 | Worktree fast-forwarded; 173 upstream unit tests pass |
| `dalzyu/pico-ga100vfi` | `f342d996c02b63a09430febb7a725c271ef13591` | 2026-12-01 | Worktree fast-forwarded; delta is README/funding only |
| `portz3r0/pico-ga100vfi-console` | `2a07acca721723a2a29f0f014e54d250db41a9ee` | 2026-12-02 | Force-rewritten upstream retained in a separate detached worktree; the historical evidence worktree was not destroyed |
| JRex286 fuse gist | `0db3baa71954009c4e2269544b6b74a67f1fa08e` | 2026-05-31 | No new revision |
| `scrameta/cmpunlocker_fused` | `8d28f2f88abd8a8c1f8a83958a314b709c5e05ad` | 2026-12-02 | Fresh clean clone and full-history audit |

The supplied `allspark.md` was reread in full: 752 lines, SHA-256
`8fded81fc28a994441c5a776bcad70009e30b57da0dd849f4a7d97ad037cf671`.
The hosted copy differs only by a five-line introduction. `feedback1.txt`
and `feedback2.txt` were reread in full at SHA-256
`9594c952816278623c9bc7e631dd8b3317cfa73153a4e24c25ccca5e869a9c10`
and `a5a10186cbc17bee8f78418704f7e86e5709e5449de33c8cc02bc771d8676b35`.

## RUNBOOK_CORRECTION_2026-11-28 disposition

The correction is useful but is not execution evidence. The accepted
interpretation is:

- the SS0/SS1 IFF words are strongly corroborated:
  `484=0x082381fd`, `485=0x88888888`, `486=0x0823823d`,
  `487=0x00000008`;
- those rows are conditionally usable only when rows 484–487 are blank, the
  live IFF start is 488, the complete retained suffix is valid, and collision
  and replay checks pass;
- this is roughly 95% confidence in the *words and demonstrated conditioned
  placement*, but 0% universal allocation authority;
- rows 2/3 bit 21, 6/7 bit 28 and 48/49 bit 5 have direct names
  `OPT_SM_TTU_EN_CONTROL`, `OPT_ECC_EN` and `OPT_ROW_REMAPPER_EN`.
  Co-occurrence in a compound plan does not make them DEVID fields or prove
  they are required for identity conversion;
- one local specimen supports cold survivability of the six-bit compound
  column set. It does not prove isolated safety, universal population safety,
  ECC correction, scrubbing, counters, injection, or causality for `20b5`;
- two additional cold-persisted cards are reports pending native signed plans,
  same-die pre/immediate-post/post-cold dumps, journals, immutable identities,
  VBIOS bytes and cold-power-cycle attestation.

The current public console still does not supply those native artifacts.

## Current console: useful changes and hard contradictions

The reviewed current source is
[`portz3r0/pico-ga100vfi-console` at `2a07acca`](https://github.com/portz3r0/pico-ga100vfi-console/tree/2a07acca721723a2a29f0f014e54d250db41a9ee).
Useful new work
includes a live-IFF/physical-boundary comparison, operand-aware IFF parsing,
complete retained-suffix replay in the standalone planner, a typed column
allowlist, strict one-bit additions, fresh full-image checks, and Pico ADC
waveform telemetry.

These improvements do not make the web burn path equivalent to the typed
planner:

1. `host/ga100vfi/console/service.py:268` still defines rows 222–487 as a
   universal region. At `:1428-1433`, a read exception is converted to
   absence. Known-value placement at `:1554-1567` bypasses reserves that are
   applied only to the fallback path at `:1568-1587`.
2. The fixed SS0/SS1 path at `service.py:1600-1646` does not require live IFF
   start 488, validate the complete suffix, prove opcode/operand alignment, or
   replay the resulting stream.
3. The generic direct path at `service.py:1604-1622` permits arbitrary rows
   below 222 and arbitrary additions. Its RCHK rule at `:1676-1700` adds
   `column ^ 1`, which happens to match TTU 20/21 and ECC 28/29 but falsely
   invents a row-remapper neighbor for bit 5. Typed adjacency must be a field
   relation, never a generic arithmetic rule.
4. The web “Master burn plan” in `gui.py:2874-3057` is separate JavaScript
   logic using the older service field table. It zeroes “non-field” bits and
   includes blocks 8, 9, 23, 26 and 27. The newer typed planner maps media,
   PCI, security, layout, OFA, SYS_PIPE and per-link neighbors in blocks 8, 9
   and 23 (`ga100_ff.py:117-161`); blocks 26/27 remain unknown. The two
   planning layers therefore produce materially different targets.
5. `service.py:2044-2047` converts a failed defect read to zero. That is the
   forbidden missing-to-zero behavior.
6. The standalone planner labels media mappings inferred/unverified
   (`ga100_ff.py:676-699`) yet can execute them; P2P retarget says hardware
   validation is required (`:529-555`) yet remains part of standalone `all`
   (`:930-944`). Evidence labels are not enforcement stages.
7. The executor retains userspace `resource0` ownership, lacks a kernel-sealed
   device generation, permits cleanup MMIO after ambiguity, and has no
   two-person authorization or revocation model.
8. Commit `a2c4dc5` removed the tracked evidence, tests, tools, plans and task
   records while current source and docs still cite them. Public claims are no
   longer reproducible from the public tree alone.

Consequently the console is a source of mechanisms and hypotheses, not an
authoritative planner or executor.

## Current ffcalc: useful changes and retained defects

The 2026-12-01 revision adds:

- a 16-bit RIR decoder for the proposed
  `(absolute_bit << 2) | (value << 1) | enable` encoding while correctly
  retaining uncertainty about half-slot ordering (`ffcalc/rir.py`);
- hard-row and four-representation FB geometry checks
  (`ffcalc/hardrows.py`, `ffcalc/generate.py:187-223,286-315`);
- empirical `FBP_DEFECTIVE` at row 26 bits 16–27;
- a masked 24-bit rate-selector span across chain 2 blocks 78 and 79 while
  retaining block 79's die-private high byte (`ffcalc/optionmap.py:177-196`);
- media candidates: NVDEC at chain 1 bits 139–143 and an unresolved
  NVJPG/OFA pair at bits 146 and 371;
- competing identity targets DEVIDA `0x20b5`, DEVIDB/VF `0x20f5`.

The claimed rows 335/336 rate-record burn and `FEAT_READOUT_1=0x40` result are
corroborating prose only: no immutable same-die pre/post/cold artifact set is
included. The varying block-79 high words reinforce that literal public rate
records are not portable.

Retained blockers:

- FF/IFF is still globally fixed to 222–487/488–507; an IFF beginning at 484
  cannot be represented by its FF decoder;
- missing blocks are repeatedly replaced with zero;
- allocation has no recovery, revert-tail, correction or SM reserve and sorts
  by lexical chain/block order;
- final armed FF words are single-shot rather than independently reviewed
  inert-then-arm transactions;
- the generic JSON executor has no signed complete image, reviewer, durable
  transaction, kernel ownership or poison recovery;
- timeout paths still restore controller registers after uncertainty;
- `STATUS_OPT == OPT_DISABLE` cannot prove that a defect is absent when OPT is
  already all ones, so the media defect proof is invalid;
- media clearing is now a default even though individual NVJPG/OFA attribution
  remains unresolved;
- `MAGIC_BITS_D=0x00200000` remains an untested whole-word guess included in
  the A100 route;
- PCIe still clears disputed block-39 bits 1 and 9 together.

XRAY adopts the geometry consistency and hard-floor *concepts*, not these
execution policies. `20b5/20f5`, `20b5/20b5`, and DEVIDA-only remain distinct
route hypotheses until exact card/VBIOS evidence settles them.

## pico and JRex gist

The new dalzyu commit changes documentation and funding metadata only. No
firmware, protocol, waveform, adapter or campaign strategy changed. The JRex
gist has no new revision. Its register observations remain useful, but its
mostly 10-GB/mixed-Ampere population is not GA100 physical-row allocation or
OTP safety evidence.

## `cmpunlocker_fused` reconciliation

This GPL-2.0 project is a useful software-only SW-IFF/driver continuation, not
a permanent-plan or executor superset. It has no GA100PLN/IDV2/Ed25519/RCHK
support, no FF/FPF/IFF OTP transaction, no signed manifest/journal, no glitch
adapter and no permanent storage-plane grammar.

Useful observations:

- it reads defects, synthesizes a volatile WRITE_DW stream, performs FLR and
  applies PCIe/PLM/SS/P2P runtime state;
- its 20c2 arithmetic corroborates 8 GiB per coherent FBP and an LMR derived
  from full FBPs;
- the experimental 10-GB branch supplies useful address-alias, dense/sparse
  and retention test ideas;
- its P2P trap/PLM sequence is representable as volatile register evidence.

Retained defects and contradictions:

- stock IFF rows 488–507 and pointer `0x01fb01e8` are hard-coded; only first
  and last suffix words are checked, with no live grammar/hash/collision or
  recovery reserve proof;
- one-shot state is BDF-only and unsynchronized; raw BAR ownership, FLR and
  sleeps lack per-command identity/generation/D0/BAR revalidation;
- the TPC target omits PES-parent closure, so advertised SM counts can include
  TPCs under defective PES parents;
- the HBM coherence gate omits ROP/L2 dependencies;
- SS0/SS1, reconfig and PLM writes are broad and partially best-effort;
- master ECC support is reporting spoof: it forces successful RM calls,
  fabricates InfoROM ECC 6.16, marks units enabled/supported/scrubbed and
  overwrites status. It is not ECC correction evidence. The unmerged hardened
  branch improves observation but still lacks injection/correction proof;
- userspace `resource0`, cleanup after uncertainty, unpinned helper/source
  downloads and mutable CI actions remain supply-chain and transaction gaps.

Master's local suite produced 42 passes, 15 failures and 3 skips on this macOS
host; 14 failures require unavailable Linux headers/shellcheck and one assumes
GNU Bash `mapfile`. Python compilation and shell syntax checks pass. No result
is physical validation.

## ALLSPARK and author feedback

ALLSPARK is a dated Nov-18–20 secondary synthesis and explicitly says its full
end-to-end process was not reproduced. Its fixed controller words, regions,
timings, whole-record examples, VBIOS route, ECC/MIG claims and recovery advice
remain hypotheses unless independently corroborated. Notable contradictions
include mutually inconsistent 96-GiB statements, guessed SW-IFF replacement,
no inert-then-arm transaction, incomplete topology closure and no isolated ECC
or NVLink qualification.

The two feedback files strongly corroborate XRAY's poison state,
prove-idle-before-restore rule, per-transaction identity/BAR/D0 revalidation,
complete two-pass images, sparse/export gates, sibling invalidation, release
hashes and diagnostics. The suggestion that kernel ownership is unnecessary
is rejected: the public userspace paths retain the exact `resource0`
bind/remove/hotplug race the roadmap requires the kernel to close.

## Implemented in XRAY during this reconciliation

The new read-only `xray_ga100_artifacts.py` compatibility layer and
`inspect-ga100-artifact` command now provide:

- strict GA100DMP v1/v2 framing, per-frame SHA-256, exact META/CARD/DONE
  order/counts, complete register address census, two complete equal MAIN
  passes, IDV2 verification, and v1 RIR equality;
- GA100DMP import through `analyze-rows`, `convert-dump` and the existing
  format pipeline;
- strict GA100PLN v2 framing, exact section sets, BASE/IDV2 verification,
  ordered monotonic STEP replay, POST verification, masked-COND conflict
  checking and direct-delta RCHK coverage;
- typed RCHK adjacency for TTU rows 2/3 bits 20/21 and ECC rows 6/7 bits
  28/29, without inventing a generic adjacent bit for row-remapper bit 5;
- optional independent Ed25519 verification using a caller-supplied public
  PEM and OpenSSL;
- exact public-key bindings for binary `--reference-plan` inputs in `plan`
  and `full-dump`, with an optional fail-closed all-signatures-required gate;
- exact GA100DMP-to-GA100PLN joins requiring both verified IDV2 equality and
  equality of the complete 512-word DMP MAIN image with plan BASE;
- B0-only GA100DMP/GA100PLN re-emission: validated bytes are copied unchanged,
  while semantic rewriting is deliberately unsupported because it would
  invalidate frame hashes/signatures;
- an immutable authority boundary: signature validity never sets plan
  correctness, review, authorization or execution eligibility;
- a typed compatibility IR distinguishing B0 byte preservation, B1 container
  preservation, B2 physical-state equivalence, B3 decoded-state equivalence,
  B4 complete intended-post equivalence, and lossy projection `P`;
- exact source-container preservation and baseline-bound record replay for
  current ffcalc, CMPGlitch/ga100-ff-tools, pico-console and Danylo JSON
  variants. B4 is emitted only with a caller-supplied complete 512-row expected
  post image; record syntax alone is never promoted to policy correctness;
- directory-level Danylo bundle verification: manifest closure, every file
  digest, exact backup MAIN/RIR hashes and two equal complete MAIN JSONL
  passes. The retained before, immediate-post and post-cold directories all
  pass this independent checker;
- native current fixtures cross-checked through their own loaders: ffcalc's
  `blog_card_example.json` is accepted by current `ffcalc.dump.load_dump`
  (266 FF rows, 35 option words), and the retained CMPGlitch `tools/ff.json`
  is accepted by current ga100-ff-tools `ffcard.load_rows/occupancy/fingerprint`
  (266 rows, last occupied 292, fingerprint `89cf1e9192b2b679`);
- row/decode differential fixtures for GA100DMP, ffcalc,
  xPatrik/ga100-ff-tools, console and public-capture shapes; these are B2/B3
  tests, explicitly not producer-policy or plan-equivalence proof;
- signed-plan tamper, wrong-key, missing-RCHK, typed-adjacency and conflicting
  masked-condition tests.

No supplied native GA100PLN file or matching public key exists in the
workspace, so no historical two-card signature/execution claim was promoted.
The implementation is tested with independently generated synthetic Ed25519
fixtures only.

## Ordered roadmap status

| Phase | State after this pass | Next acceptance condition |
|---:|---|---|
| 1. Format/plan compatibility | **Implemented for the available corpus; external fixture closure open** | GA100DMP/GA100PLN, ffcalc, xPatrik/CMPGlitch, Danylo, ga100-ff-tools and all four current console planes/queues/journals have strict codecs, native-loader checks where a loader exists, B0/B1 preservation and complete-baseline replay. The unavailable correction-author DMP/PLN/key corpus and same-target topology/PCIe/NVLink fixtures across every producer remain evidence gaps and cannot be synthesized. |
| 2. Authenticated native plan generation | **Offline v1 and typed-v2 foundations plus both capsule bridges implemented; not execution-integrated** | V1 retains its blank-row FF bytes. Domain-separated v2 adds disjoint FF/FPF/IFF/SW-IFF/RIR-review/VBIOS grammars with complete-image replay, typed-result hashes and pair/RCHK/suffix/epoch gates. Both use detached author/reviewer Ed25519 approvals, an external root pin, validity/revocation/rollback checks and exact card/helper/waveform bindings; private keys stay off-host. The separate v2 bridge compiles every supported typed plane except refused RIR into the shared 13-section outer envelope and independently replays it. Kernel v2 semantic/trust consumption, threshold root rotation, persistent highest-seen epoch and live eligibility remain open. |
| 3. Kernel irreversible executor | **Hardware-inert parser/owner/fault model implemented; no executor capability** | The optional refusing module now has kernel SHA-256 capsule/section verification primitives plus an exact identity/generation/D0/BAR ownership model with lock-order, before/after fake-command, lifecycle and power-loss tests. GCC, Clang, Sparse, ABI, host-fault and KUnit-object builds pass. `LOAD_CAPSULE` invokes the strict byte/hash/capsule parser and was exercised through real sealed memfds in a GPU-free QEMU guest; it stops at `CAPSULE_LOADED` with no verdict. The module maps no BAR and registers no PCI ID. Every well-formed progress request returns `EOPNOTSUPP`; malformed/unreadable/ABI-invalid requests fail earlier with typed errors. Ed25519/trust parsing, persistent journal, real PCI ownership, electrical qualification and every physical gate remain open. |
| 4. Complete glitch bench | **Hardware-inert model and DSOV qualification implemented; live adapters open** | Typed Pico 2/Pico/ESP32/PMBus bindings, fixed/adaptive-3D/reset-overlap compilation, hash-chained chronological telemetry and mandatory stop semantics are tested. A separate DSOV evaluator requires a complete bound held-state double capture and keeps Goldilocks, held DSOV and burn eligibility separate. No transport or pulse path exists; scope-qualified live adapters and physical qualification remain open. |
| 5. Typed storage planes | **Strict hardware-inert contracts and SW-IFF sandbox implemented; execution not qualified** | Separate FF, FPF, IFF, SW-IFF and RIR grammars bind complete images/interval words, exact suffixes and hard reserves. Adjacent FPF coordinates do not inherit guessed undo polarity; stale IFF epochs, replacement of a nonempty factory stream, FF-row consumption, SW-IFF digest-only saves and repeated observation IDs are refused. The transcript-only SW-IFF sandbox models save/apply/readback/restore and deterministic recovery faults without a live write surface. No transport or executor exists; RIR remains review-only and all physical qualification is open. |
| 6. Planner coverage | **Strict offline engine and frontend integration implemented; physical stages open** | All 22 requested feature families use one non-skippable model. A shared adapter now emits and independently recomputes per-profile, per-card, per-route and per-specimen matrices in plan/full-dump/full-report. Profile names create no evidence, direct-register inventory remains review-only, unknown coordinates cannot become plannable, and all execution/physical authority stays false pending explicit higher-stage evidence. |
| 7. Multi-epoch routes | **Offline signed advancement and functional gate implemented; execution integration open** | Fixed retain-20c2/convert-20b5 graphs accept only exact prior-state receipts plus independent fresh complete captures, then enter `validation_pending`. A later request is impossible until the exact epoch has a canonical, content-closed, all-pass Phase-8 bundle chained to the prior validation. Cold rebases, monotonic MAIN, unchanged RIR, VBIOS board/digest binding and SPI recovery remain enforced; physical truth and execution stay external. |
| 8. Functional validation | **Strict offline evidence contract implemented; physical runs open** | Twenty-two typed families cover HBM, SM operations, PCIe/P2P, GDS, NVLink, MIG, media, ECC, envelopes, stability and cold boots with content closure and sampled power statistics. It runs no workload and keeps physical validation false pending calibrated experiments and independent reproduction. |
| 9. Operational UX | **Hardware-inert foundation plus offline artifact admission implemented; execution parity intentionally absent** | Authenticated loopback web/API, typed offline preflight and stop-first recovery, private no-overwrite history, read-only VBIOS inventory and closed support bundles are tested. Candidate plans are admitted only as non-authoritative envelopes; complete report trees receive two independent descriptor-relative captures, exact manifest closure and recomputed status. The API can list admitted records but cannot generate, promote or execute them. Driver/rail/adapter/VBIOS control and all irreversible execution remain unavailable. |
| 10. Missing physical evidence | **Machine-checkable intake implemented; physical campaigns remain externally blocked** | Eight content-closed campaign grammars cover native held-2080, converted-20b5, electrical waveforms, power loss, plane-specific cold recovery, isolated feature A/B, per-link NVLink routing and independent reproduction. They authenticate declared bytes and chronology, not laboratory truth; real evidence remains absent. |

Irreversible execution remains outside the authority of this reconciliation.
