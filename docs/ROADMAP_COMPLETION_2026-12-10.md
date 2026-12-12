<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Extended 170HX-XRAY roadmap: remaining work and acceptance gates

Status: **2026-12-10 software-only checkpoint, with a 2026-12-12 Phase-0
source-capture addendum after the Phase-1/2/3 foundation pass**. This extends the original ordered ten-phase goal with a recurring source-refresh gate and two explicit end-to-end
qualification phases. The status of a tested offline model is never promoted
to a working or safe hardware operation. See the [staged workflow](STAGED_UNLOCK_WORKFLOW.md)
for the per-card two-window sequence.

Phases remain ordered **acceptance gates**. Software for a later phase may be
developed and tested offline while an earlier physical gate is open; this does
not promote that later phase or permit a live irreversible operation.

## Executive status

| Phase | Current state | Main remaining acceptance gate |
|---:|---|---|
| 0. Recurring upstream reconciliation | December 12 refresh checked 45 Git refs, four of which advanced; the full CMP Wiki API capture now covers 418 articles, 38 File pages/uploads and five Cargo tables at exact revisions. All 138 older search pages retain their pinned revisions. A source-template catalog separates 49,707 citation occurrences from 27,302 normalized linked references; targeted newly included confirmation pages add no independent fuse coordinate. The December 10 API-403 polls remain historical failed checks | Review each changed source and attachment against its original report date and raw evidence; verify scheduled watches and real drift/error alerts. Do not equate wiki edit recency, repeated citations or a mutable repo link with independent proof |
| 1. Binary and plan compatibility | Strict codecs and byte-preserving replay; four-producer FF comparison; pinned ffcalc and console **native generators** agree on synthetic FF-plus-FPF, narrow PCIe FF, HBM, SM, rate-select/DP, `(0,0)` ECC/remapper, MIG/SYS_PIPE, NVDEC and paired NVJPG/OFA images. The generators refuse `(1,1)` ECC, while ffcalc alone accepts remapper-only on that grade. Two native identity generators agree on a legacy `20b5/20b5` pair, while ffcalc's default `20b5/20f5` and A-only `20b5/20c2` routes remain distinct. A three-generator intersection adds **global** NVLink FF replay with ga100-ff-tools. Portable pinned-output fixtures replay the new intersections without external repositories; exact-pin native tests require retained upstream checkouts and a separate 20-test zero-skip gate. A public console guard proposes per-link bits 380–391, but physical mapping and feature effects remain unverified. Shadow-only producer dumps no longer receive physical-row `B2/B3` credit; contradictory inferred option claims refuse `B3`, with partial 18-field shape reported separately. Danylo policy, RECONFIG/ffcalc IFF refusal, DMP unknown-tag and six-field PCI consistency, historical GA100PLN `COND` comparison, ffcalc target replay and ga100-ff-tools loss flags are covered | Original correction-author DMP/PLN/key pair and collector, complete per-die RECONFIG readouts, discriminating per-link evidence and broader same-field cross-producer fixtures; producer authentication and physical semantics remain separate |
| 2. Authenticated native planning | Offline v1/v2 plans and detached two-role Ed25519 approvals; v3 cold-intent/held-attestation and bounded XRAYCIB1. The hardware-inert C parser has five-kind result digests and selected outer-v3 checks; an additional 1,995 fully rehashed numeric/Unicode outer-scalar mutations across five typed kinds produced zero C/Python verdict disagreements. A bounded UTC differential then closed Python acceptance of CIB1-invalid pre-1970 creation, capture and validity sources and subsecond validity bounds. A host-only composer joins CIB1, root/keyset and two detached approvals. Host-only continuous admission and optional Python v1/v2 caller-retained epoch/digest/domain checks refuse same-epoch keyset replacement and wrong immediate backlinks; they grant no authority | Full Python-v3 semantic parity, independently reviewed production wire contract, kernel-held Ed25519 root/time/rollback/journal and trust consumption, real cold/held bytes and source provenance, independently held signing keys |
| 3. Kernel-owned executor | Sealed-memory byte admission, fake owner/fault model and hardware-inert journal/anchor cut tests through all normal events; initialized-context and sequence-zero guards, `UNCHECKED` versus read-only pending-cold recovery; fake-owner PCI COMMAND.MSE, 16-bit-width and policy/device-generation gaps closed; progress ioctls refuse | Real PCI ownership, persistent poison journal, trusted policy, electrical interlocks, fault-tested command path and production recovery |
| 4. Glitch adapters | Hardware-inert profiles, campaign models, parsers and fail-stop classifier; an offline retained-reply/normalized-ADC byte checker now verifies supplied bytes and statistics | Live bounded Pico 2/Pico/ESP32/PMBus transports, native scope-to-trace provenance, source-low and board-specific measured qualification |
| 5. Typed storage planes | Offline FF/FPF/IFF/SW-IFF/RIR grammars; experimental userspace blank-FF append. IFF decode now refuses malformed SET_FIELD records and typed target planning refuses an active SET_FIELD with unmapped effects | Live reversible SW-IFF; separate qualified FF/FPF/IFF executors; named SET_FIELD effect mapping before mixed suffix planning; RIR polarity/precedence/recovery proof before any RIR execution |
| 6. Planner feature coverage | Non-skippable 22-feature evidence matrix and 26 candidate profiles; report-side SM ceilings now require GPC/PES/TPC closure and consistent defect/disable/effective masks | Resolve unknown coordinates/relationships with per-die evidence; promote each feature only through explicit stage and functional gates |
| 7. Multi-epoch routes | Signed offline retain-`20c2`/convert-`20b5` state machines and cold-rebase checks | Authoritative receipts, actual cold captures, automatic safe advancement, trust rotation and tested VBIOS/EFI/driver continuation |
| 8. Functional validation | Content-closed 22-family **cold-epoch** verifier, bounded diagnostics, an offline volatile A/B byte-semantic check and one live seven-pattern 64-MiB CUDA-allocatable HBM result | Run full-range/per-SM/media/MIG/ECC/NVLink and live volatile A/B suites with independent evidence |
| 9. Operational UX | Authenticated loopback API/web, offline preflight/history/support, read-only VBIOS inventory and an opt-in query-only HBM owner preflight | Integrate approved read/glitch/SW-IFF/route operations with ownership, recovery and hardware controls; no generic write surface |
| 10. Physical evidence | Nine strict evidence-package grammars, including a volatile SW-IFF A/B envelope with claimed commands and conditional transition log. Two new user-supplied BAR1/ECC field notes are indexed as leads without raw captures or original message metadata | Actual held `2080` and converted `20b5` specimens, electrical/power-loss/plane-cold/feature/NVLink evidence and independent reproduction |
| 11. Reversible qualification route **(extension)** | The order and coverage are specified; offline retained-byte semantic verifier exists; live route is absent | Normal full dump → first Goldilocks → held capture → one SW-IFF hypothesis → feature A/B → physical restore → genuine cold recapture |
| 12. Permanent convergence **(extension)** | Offline planning and experimental userspace blank-FF backend exist | Preapprove cold-rebased plan → second Goldilocks → fresh held attestation → qualified typed operation only if needed → cold functional validation and rebase |

A further December 12 offline check found one CIB1 grammar mismatch: Python
accepted a NUL-containing map key that the C reader refused. The encoder and
reader now both reject it across all five typed kinds. Separately, the fake
OTP owner model previously released its session lock while a command was open
or still uncertain; it now poisons that handoff and retains lock depth. These
are [wire-parity](../R&D/research-evidence/phase2-cib1-nul-key-parity-2026-12-12.md)
and [state-model](../R&D/research-evidence/phase3-uncertain-handoff-2026-12-12.md)
corrections only. Full v3/C parity, a live kernel trust consumer, an electrical
interlock and qualified physical recovery remain open.

## Completion ledger and dependency order

**All 13 phase acceptance gates remain open.** This does not erase the verified
software subresults in the table above: it means no current offline artifact
or normal-state capture proves the whole physical route. Phase 0 is recurring,
so one clean upstream poll is a checkpoint rather than a permanent closure.
The next reviewable products, in dependency order, are:

| Work package | Next concrete exit artifact | Gate that still prevents promotion |
|---|---|---|
| 0–1. Source and format truth | Dated upstream diffs, independently replayed producer-native vectors, exact loss reports and the original signed DMP/PLN/key pair if its author supplies it | Synthetic agreement cannot prove device behavior; absent original bytes cannot be reconstructed by assertion |
| 2. Production plan trust | Frozen binary contract, full Python/C acceptance parity, distinct offline-held signatures, revocation and rollback policy, and negative tests for forged/replayed/wrong-card plans | The host-only models are now composed, but remain unlinked from OTP, use caller-supplied trust inputs, and lack full v3 parity, a trusted kernel root, time, rollback or held-source attestation |
| 3. Device-owned boundary | Fake-device and KUnit fault evidence for PCI ownership, sealed typed policy, persistent poison journal and no-retry recovery, followed by electrical qualification for each command type | The real module still returns `EOPNOTSUPP`; the userspace FF backend does not close the ownership race or prove programming safety |
| 4–5. Measured first-window path | Exact-board waveforms and a real held `2080` capture, then one typed SW-IFF save/apply/readback/restore with a genuine cold return | No qualified live adapter, source-low proof, held specimen or live reversible transport is present |
| 6–9. Feature and operation proof | Per-feature same-die evidence, full-range and per-unit workload receipts, receipt-driven cold rebases, and one shared policy path for CLI/API/web | Candidate coordinates, offline model checks, a `COMPLETE` evidence bundle and UI actions do not establish feature effects or authority |
| 10–12. Independent convergence | Raw same-die evidence package for the reversible route; only if needed, a newly approved cold-rebased second-window typed transaction with power-loss/cold-recovery and post-cold functional proof | No measured programming waveforms, plane-specific interruption recovery, converted `20b5` specimen or independent reproduction exists |

The first three packages and the offline portions of 6–9 can advance without a
glitch. A real first-window experiment starts only after its board-specific
electrical and recovery prerequisites pass. The second window depends on a
separate successful cold restoration, fresh rebase and independent approval;
its irreversible operation stays **NO-GO** until every selected plane and
affected feature has passed its own gate. A missing original artifact or
physical specimen remains explicitly open; a substitute fixture must not be
silently treated as that evidence.

## What remains before the end-to-end route is complete

The software work that can proceed without a glitched card is: close every
representable native producer intersection and the missing original signed
artifact check (Phase 1); obtain full C/Python v3 semantic parity and an
independently reviewed, trust-consumable binary contract (Phase 2); build and
fault-test a device-owned, persistently poisoned kernel boundary while its
command path remains disabled (Phase 3); and finish bounded feature-specific
functional runners, cold-route orchestration and the shared UX policy path
(Phases 6–9). Source reconciliation (Phase 0) remains recurring rather than
being declared permanently finished after one unchanged poll.

The physical gates require same-die evidence: a measured held `2080` state
with source-low proof (Phase 4), one reversible SW-IFF apply/readback/restore
and real cold return to baseline (Phases 5 and 11), plus waveform-qualified
per-plane programming, interruption recovery and repeated cold/feature tests
(Phases 3, 5, 8, 10 and 12). A converted `20b5` specimen is needed to validate
that optional route. Independent reproduction must review raw traces and
captures. No offline test, signature, plan comparison, or UI state can waive
these gates or authorize a pulse.

## Extension of the original ten-phase goal

The original order remains intact. Phase 0 makes upstream changes a recurring,
dated input instead of a one-time refresh. Phases 1–9 retain the compatibility,
authentication, ownership, glitch, storage-plane, planner, route, validation
and UX gates. Phase 10 treats physical observations as a separate evidence
program. Phases 11 and 12 make the requested **two-window experiment** explicit:
one reversible, one conditional. Each phase has a testable acceptance rule
below; a passing model, structural evidence package or signed plan never
promotes a physical stage by itself.

## Phase 0 — keep sources current without losing provenance

The December 10 [reconciliation](UPSTREAM_RECONCILIATION_2026-12-10.md)
records recent ffcalc, CiMP, console, driver and wiki claims with exact commit
dates and contradictions. The [repository ledger](../R&D/research-evidence/repository-refresh-ledger-2026-12-10.md)
records fetched origins; the [wiki index](../R&D/research-evidence/cmp-wiki-voltage-search-index-2026-12-10.md)
covers every page returned by the requested search. A fetched tip is not an
audited behavior, and a newer post is not automatically more correct.
The [pinned tip checker](../tools/check_upstream_tips.py) and daily
[workflow](../.github/workflows/upstream-tip-watch.yml) report drift or remote
failure without updating source, planner or execution policy. A
[manual GitHub run](https://github.com/anoane/170HX-RAY/actions/runs/48570107574)
on exact commit `6a38b249903fe6baf2ce19f1e95cbb93353b3d36`
finished with nine current tips and zero changes or transport errors. The
first scheduled run and a real drift/error notification remain to be observed;
the daily watch covers nine priority refs. A separate
[broad checker](../tools/check_all_upstream_tips.py) and
[weekly/manual workflow](../.github/workflows/all-upstream-tip-watch.yml)
cover 45 unique checkable Git URL/refs across 56 ledger aliases, plus one
explicit historical local-only row. Its [dated local observation](../R&D/research-evidence/all-upstream-tip-watch-2026-12-10.md)
found no changed or failed refs. A
[manual hosted broad run](https://github.com/anoane/170HX-RAY/actions/runs/48575326589)
on exact commit `58c0e5d05ba55019f864a11b883397301ea3b9c6`
reported 45 current refs and zero changed/failed queries. The scheduled
trigger and a real drift/error notification remain unobserved. A separate
[read-only Wiki revision checker](../tools/check_cmp_wiki_revisions.py) and
[daily/manual workflow](../.github/workflows/cmp-wiki-revision-watch.yml)
cover the 138 pinned CMP Wiki pages. Its
[local December 10 run](../R&D/research-evidence/cmp-wiki-revision-watch-2026-12-10.md)
found 138/138 current; the first
[hosted manual run](https://github.com/anoane/170HX-RAY/actions/runs/48581950511)
on commit `d3f22c6` also returned `NO_CHANGE` on all 138 pages. Its scheduled
trigger and a real drift/error alert remain unobserved. The Wiki checker
does not discover newly added pages, Discord or nongit material.
A separate [API-search discovery adjunct](../tools/check_cmp_wiki_discovery.py)
pins the exact 31-title/page-ID set returned by a
[hosted bootstrap run](https://github.com/anoane/170HX-RAY/actions/runs/48590242050)
on commit `41f3347`; all 31 were in the 138-page inventory, while 107
inventory pages did not appear in this API query. Its
[scope and local HTTP 403 result](../R&D/research-evidence/cmp-wiki-api-discovery-2026-12-10.md)
are documented. The first
[hosted normal comparison](https://github.com/anoane/170HX-RAY/actions/runs/48591808542)
on commit `3433a88` reported `NO_CHANGE` on all 31 pinned API hits, with zero
new or missing hits; the first scheduled run remains pending. It cannot prove the original
Special:Search result is exhaustive.

A [second local check on December 10](../R&D/research-evidence/upstream-watch-repeat-2026-12-10.md)
again found all 45 Git refs and all nine priority refs unchanged. Both Wiki
API checks returned HTTP 403; zero of the 138 revisions and none of the
31 search hits were verified by those calls. A separate rendered-page
fallback found matching Permanent-link revisions on four named priority
pages only. These observations neither extend that result to the other
134 pages nor import a Wiki claim into planning or execution policy.
A [late read-only poll](../R&D/research-evidence/upstream-watch-late-2026-12-10.md)
at 19:25 UTC again found 45/45 broad and 9/9 priority Git refs unchanged.
Both Wiki APIs returned HTTP 403, so no page revision or discovery-baseline
status was verified in that poll.
A [21:51 UTC repeat with retained JSON](../R&D/research-evidence/phase0-upstream-watch-2026-12-10-2151.md)
again found 9/9 priority and 45/45 broad Git refs unchanged, including CiMP
`ac5d30e`. The Wiki revision API returned 138 HTTP 403 responses; the
discovery result remains unknown. Four rendered priority pages matched
pinned Permanent-link revisions, but the other 134 pages and new-page
discovery were not verified.

A later [complete CMP Wiki inventory](../R&D/research-evidence/cmp-wiki-full-snapshot-2026-12-12.md)
supersedes the December 10 API availability and discovery scope. Its
[scraper and source catalog](CMP_WIKI_SCRAPER.md) captured exact revisions,
all 38 uploaded files and the five Cargo tables with zero errors or drift,
then passed offline integrity verification. All older 138 page revisions
match; the full inventory adds 280 articles and 38 File pages. The 17 newly
included targeted confirmation pages reuse 41 Discord message IDs already
present in the older archive. A new 53-register masked BAR0 upload supplied
a useful comparator, but no new offset, physical MAIN/RIR image or isolated
functional effect. Source dates and wiki edit dates remain separate, and
the Wiki's assertions do not change a physical map or execution allowlist.
An [offline Snowflake chronology pass](../R&D/research-evidence/cmp-wiki-snowflake-chronology-2026-12-12.md)
now derives UTC creation time for 27,118 distinct linked Discord messages
without replacing the wiki's editable cited date or the event date. It flags
24 linked sources whose cited dates differ by more than one UTC day; none is
automatically treated as wrong or as new hardware evidence.
The [456-page metadata-only watch](../tools/check_cmp_wiki_full_inventory.py)
then reported `no_change` across all page revisions and upload metadata in a
retained 52-request local run at `2026-12-12T00:44:43Z`. Its new daily/manual
workflow was still untested at the time of this local run. A real hosted
drift/error alert remains untested.

A subsequent [first public GitHub Actions run](../R&D/research-evidence/phase0-github-full-watch-first-run-2026-12-12.md)
completed successfully on commit `5b69e7a` and returned `no_change` for all
456 pinned pages. This verifies the hosted manual no-change path; the daily
schedule and a real hosted drift/error alert remain untested.

A [second local full-inventory watch](../R&D/research-evidence/phase0-local-wiki-full-watch-2026-12-12.md)
at 03:03 UTC again found no metadata drift across 456 pages and 52 requests;
it adds no new content or physical-field evidence.
A [same-time four-ref review](../R&D/research-evidence/phase0-upstream-delta-2026-12-12-0303.md)
pins CiMP, a100-unlock-lite, the driver-fuse updater and cmpunlocker changes.
The newer CMP/A100 readouts are leads with stated functional gaps; CiMP's new
CUDA SM checker assumes contiguous `%smid` and an unproven physical meaning
for `%warpid & 3`. No new electrical or fuse-map policy was imported.
A [03:52 UTC repeat](../R&D/research-evidence/phase0-upstream-watch-2026-12-12-0352.md)
found the same four changed Git refs, zero remote errors, and no metadata drift
across all 456 pinned Wiki pages and uploads. The scheduled priority Git watch
correctly raised a CiMP drift alarm; the hosted full Wiki no-change run was
manual, so scheduled full-watch behavior remains unverified.
A [04:20 UTC full capture](../R&D/research-evidence/phase0-file-upload-drift-2026-12-12.md)
adds a final `imageinfo` comparison for all 38 File pages, because an upload
can change without a wikitext revision. The 456-page, 38-upload capture made
194 requests and reported no drift; exact page/upload bytes matched the prior
snapshot. The archive verifies saved bytes and two metadata instants, not the
truth of any fuse claim or future upload stability.
The same audit tightened offline verification of manifest-controlled Cargo
and File paths: exact v1 path/token grammar and no-follow regular-file reads
reject lexical escapes and file or parent-directory symlinks. Both retained
456-page captures still verify. This protects local archive interpretation,
not the authenticity of the remote wiki.

Remaining work: rerun on each material upstream change, preserve old revisions,
diff executable code as well as guides, independently reproduce parser/plan
behavior, record negative claims and raw-artifact availability, and update the
planner, generated contract and runbook together. The wider Wiki outbound-root
inventory has not been line-by-line analyzed.

**Acceptance:** one immutable source inventory, dated contradiction matrix,
reproducible tests, and explicit `supported`, `review-only`, or `unverified`
disposition for every imported claim. No source revision silently changes a
physical coordinate or an execution allowlist.

## Phase 1 — finish format and plan compatibility

The [compatibility contract](FORMAT_COMPATIBILITY.md) has strict GA100DMP and
signed GA100PLN parsers, byte-preserving re-emission, source-shaped codecs and
a conventional-FF cross-producer `B4` differential. December 10 tests also
exercise ffcalc's current FF-plus-column format and the console's unchanged
typed plan format. A four-block fixture checks ffcalc, CMPGlitch, console and
three separate ga100-ff-tools mode plans, while Danylo's fixed-policy plan is
validated separately against its retained native implementation. The former
synthetic five-way claim was withdrawn because that Danylo member had no valid
change ledger. A separate ffcalc/console synthetic fixture now compares two
paired direct-column groups and their complete post image, without claiming
native same-target or feature-effect proof. The newer console HBM endpoint is
read telemetry, not a plan or passive fuse snapshot. A duplicate-BDF native
DMP ambiguity and a
state-digest-versus-die-identity conflation, plus a public-FF-dump missing-row
inference and a public-key pathname race, were fixed, but no original correction-
author binary artifact has been supplied.
The [bounded corpus search](../R&D/research-evidence/ga100-native-corpus-audit-2026-12-10.md)
found no original binary/key pair; it cannot establish that none exists
outside the searched material.
Pinned ffcalc `ffrecord.replay` refuses IFF-bit baseline rows; XRAY now
refuses those rows too instead of awarding an empty-plan compatibility verdict.
The native regression was run locally against pinned ffcalc source; the
public-clone test skips when that checkout is absent.
Pinned ffcalc `simulate` also rejects a synthetic Chain-1 RECONFIG block-24
plan that generic row replay could match physically. XRAY now withholds `B4`
for RECONFIG blocks 24–28 until the card-specific eligibility mask is
independently re-derived from complete real readouts.
GA100DMP/PLN parsing now snapshots bytes-like inputs before validation. The
DMP JSON projection retains exact unknown section-tag identity, including
short and long payload collision cases. The ga100-ff-tools importer checks
declared SM/HBM/NVLink targets and unchanged fields against baseline/post
replay, while a separate flag and named loss distinguish equivalent values
from exact producer hex spelling. These checks do not prove defect provenance
or hardware effects.
The DMP importer also checks six retained sysfs PCI identity fields against
its separate 256-byte type-0 config image. A fully rehashed contradictory
image previously passed DMP-to-PLN binding; the
[synthetic negative corpus](../R&D/research-evidence/ga100dmp-pci-internal-consistency-2026-12-10.md)
now refuses it. This duplicate check cannot authenticate a capture producer
or prove a physical card's identity.
GA100PLN masked conditions are now compared with retained DMP `REGB`/`REGA`
snapshots; a missing address stays unknown and a match is not a live
precondition verdict. The signed plan's producer-era row-range plane label is
explicitly unverified. A separate pinned 36-field ffcalc target registry
compares declared values and changed-bit field attributions with replayed FF
state, distinguishing producer-rejected contradictions from pending values.
Its complete-image `B4` result remains independent of hardware effects.
Pinned ffcalc and console **native generators** now independently emit one
identical FF record and six ordered FPF column entries on a complete synthetic
post-ECO baseline. XRAY imports both to the same full 512-row `B4` post image.
Four ffcalc PCIe targets remain pending, and real RIR and live readouts are
missing. This closes only that synthetic format intersection; it does not
establish that NVLink, DP, ECC or remapper works on a card.
A [second native PCIe intersection](../R&D/research-evidence/phase1-native-pcie-intersection-2026-12-10.md)
matches three synthetic FF rows for ffcalc's selected bit-9/Gen4/boot subset
and the console's `pcie` selection. Its adjacent bit 1 remains pending in
ffcalc; selecting it creates a different row-241 post value and XRAY refuses
to equate the plans. Neither result proves PCIe Gen4 training.
A [native HBM intersection](../R&D/research-evidence/phase1-native-hbm-intersection-2026-12-10.md)
matches four FF records and all 512 post words from independently run, pinned
ffcalc and console generators. ffcalc's four selected HBM values match while
four unrelated PCIe declarations remain pending. The older CMPGlitch
generator reports `verified=true` for a narrower target table but omits the
ROP/L2 change and yields a different HBM post image; its result is not a
third same-target match. The synthetic zero-defect input cannot establish
populated HBM geometry, working 80/96 GiB, or burn eligibility.
A [native SM intersection](../R&D/research-evidence/phase1-native-sm-intersection-2026-12-10.md)
matches one TPC FF record and the complete 512-word synthetic post image
between the same pinned generators. ffcalc's printed 128-SM result is a
synthetic ceiling with `reconfig.read=false` and no observed `sm_now` value;
the actual card's defects, RECONFIG state and per-SM health remain untested.
Four unrelated PCIe declarations also remain pending. The format match is
not a validated physical core count or a write plan.
A [third native-producer global NVLink intersection](../R&D/research-evidence/phase1-native-three-way-global-nvlink-2026-12-10.md)
matches the exact one-row C1/B23 FF append emitted by pinned ffcalc, console
and ga100-ff-tools generators. XRAY independently replays all three to the
same 512-word synthetic MAIN post image. The ffcalc and ga100-ff-tools formats
omit RIR, all plans remain execution-ineligible, and this result establishes
neither the 12-bit per-link mapping nor a trained physical link.
Portable pinned-output fixtures now make this global NVLink check, a
[three-case media/MIG native differential](../R&D/research-evidence/phase1-native-media-mig-intersections-2026-12-10.md)
and a [three-route identity differential](../R&D/research-evidence/phase1-native-identity-route-divergence-2026-12-10.md)
replayable in a fresh public clone without upstream checkouts. The optional
exact-pin tests rerun producer-native generators and compare their complete
outputs after normalizing only ffcalc's transient input pathname. Media/MIG
matches cover SYS_PIPE, NVDEC and the unordered NVJPG/OFA bit pair. ffcalc
requires status-key presence but does not prove a zero defect mask when an
OPT disable mask is all ones; the matching NVJPG/OFA pair does not resolve
per-engine bit attribution. Identity matches the legacy `20b5/20b5` pair,
while ffcalc's default `20b5/20f5` and A-only `20b5/20c2` routes yield
different complete post images and cannot be substituted for each other.
These are synthetic format results only. They do not authenticate a card,
establish a working media engine or approve an identity burn.
The [native speed/DP comparison](../R&D/research-evidence/phase1-native-speed-dp-intersection-2026-12-10.md)
matches two FF selector records and two adjacent DP-control column bits on
one complete synthetic post image. It does not determine individual
instruction-rate assignments or measured FP64 throughput. The
[ECC/remapper policy matrix](../R&D/research-evidence/phase1-native-ecc-policy-divergence-2026-12-10.md)
finds that both pinned generators emit the same four columns for a synthetic
`(0,0)` grade and refuse an ECC bundle on `(1,1)` or mixed redundant rows.
ffcalc separately emits remapper-only columns on `(1,1)`; current CiMP
reports a failure for that situation, so XRAY keeps it review-only. Neither
the policy match nor the reported failure establishes physical causality.

A current console read-only guard proposes chain-1 bits 380–391 for the
12-bit per-link NVLink option. The
[source audit](../R&D/research-evidence/phase1-nvlink-perlink-source-candidate-2026-12-10.md)
rates that physical mapping at 35%: four retained zero-versus-zero samples
cannot discriminate it. It remains review-only with no executable per-link
target. A [pinned native synthetic guard test](../R&D/research-evidence/phase1-native-perlink-guard-2026-12-10.md)
confirms that the console accepts a nonzero `0x12a` when both FF blocks exist,
but its `blocks.get(..., 0)` also accepts a missing B24 as zero. XRAY's
nested read-only candidate keeps that missing-block value unknown and the
top-level field unlocated; no physical mapping is proven.
The [expanded source search](../R&D/research-evidence/phase1-ga100dmp-original-source-gap-2026-12-10.md)
also confirms that the correction-author DMP/PLN/key pair and original
collector were absent from the bounded corpus; v1 `IDV1` digest computation
therefore remains unverified.

Fixture replay can pass in a fresh clone while an exact-pin generator test
skips for absent upstream checkouts or Python 3.9's missing
`int.bit_count()`. The [20-test zero-skip gate](../tools/170hx_native_provenance.py)
passes against the owner's exact pinned source checkouts on Python 3.15 and
fails on skipped tests or a missing marked producer test. Its [dated result](../R&D/research-evidence/phase1-native-zero-skip-provenance-gate-2026-12-10.md)
is source provenance for a bounded synthetic corpus, not card provenance or
authorization. A retained fixture hash alone does not supply that proof.
The fresh recursive public clone at `5ee9ae6` passed 1,008 portable tests
with 109 explicit skips, while its 16-test source-native gate correctly
failed with 16 skips because the external pinned trees were absent.
The [shadow-only boundary regression](../R&D/research-evidence/phase1-shadow-only-provenance-boundary-2026-12-10.md)
also closes a false `B2/B3` award: a genuine rowless shadow dump has no
physical FF image, while a purported shadow-only document that includes
raw/decoded row members is refused. Failed rows remain explicit unknowns,
and a shifted IFF boundary still blocks append into an occupied operand.
Another [decoded-chain boundary regression](../R&D/research-evidence/phase1-logical-chain-alias-2026-12-10.md)
closes a false `B3` award: distinct decimal/hex JSON keys for one logical
chain or block can no longer overwrite a contradictory decoded claim. This
is an importer correction, not evidence that an upstream producer emits
aliases or that a physical field value is known.
An [inferred-option boundary regression](../R&D/research-evidence/phase1-inferred-option-claim-boundary-2026-12-10.md)
compares every recognized `inferred_ff_options` claim with independent replay
of the producer's pinned 18-field map. A contradiction now refuses `B3`; an
unknown name retains the raw `B2` image but withholds decoded-state credit.
This is format consistency, not a physical coordinate proof.

A December 12 compatibility pass added three bounded items. The signed-plan
reader recognizes six more Console-described typed `RCHK` neighbor relations
for DP control, OpenGL and VGX, with their producer provenance exposed. A
separate CiMP JSON importer replays its pinned FF and column grammar against a
complete caller-supplied MAIN, while a historical `FF-TABLE` importer retains
claimed rows as a projection with every physical row unknown. The
[RCHK](../R&D/research-evidence/phase1-rchk-console-adjacency-2026-12-12.md),
[CiMP](../R&D/research-evidence/phase1-cimp-fuseplan-format-2026-12-12.md)
and [Wiki attachment](../R&D/research-evidence/phase1-wiki-attachment-ff-table-2026-12-12.md)
notes record the tests and limits. None authenticates a physical card or
promotes a fuse effect. CiMP's snapshot and plan plus the FF-TABLE are exposed
through the read-only
`inspect-public-format` CLI with distinct variants and portable subprocess
tests. The full Wiki attachment scan found no original
correction-author signed DMP/PLN/key pair.

A later exact-source pass expanded CiMP's synthetic differential to 17
Green/Red plans, including media, SYS_PIPE, NVLink and A100 identity shapes;
its media sweep metadata was explicitly owner-untested and gives no engine
proof. The pinned CMPGlitch generator's `noop`/`unlock` grammar exposed a
false `B4` acceptance for invented modes and non-native no-op shapes, now
refused. GA100PLN no longer reports typed-complete `RCHK` when an unexplained
protected column accompanies known pairs. A wider archive search still
found no original signed DMP/PLN/key pair, with one Git history not fully
enumerated. The [CiMP](../R&D/research-evidence/phase1-cimp-fuseplan-format-2026-12-12.md),
[CMPGlitch](../R&D/research-evidence/phase1-cmpglitch-native-mode-boundary-2026-12-12.md)
and [binary-corpus](../R&D/research-evidence/phase1-binary-corpus-rchk-extra-2026-12-12.md)
notes bound those results. No physical or irreversible gate moved.
The next [CiMP/ffcalc PCIe differential](../R&D/research-evidence/phase1-cimp-ffcalc-native-pcie-intersection-2026-12-12.md)
runs both pinned native generators on a 512-row synthetic baseline. Their
three emitted FF records and physical replay match, but ffcalc additionally
declares a bit-1 target with no row and leaves it pending. XRAY records that
loss instead of declaring the complete target sets equivalent. The 21-test
exact-source gate ran with zero skips.
The combined offline suite then passed 1,082 tests with five explicit skips;
the 20-test exact-source gate passed separately with no skips and complete
marker discovery. These counts establish bounded software regression coverage.

A later [object-input round-trip regression](../R&D/research-evidence/phase1-object-json-roundtrip-2026-12-12.md)
closed a false `B1/B4` award: a mutated in-memory CiMP plan containing `NaN`
previously earned compatibility grades even though its emitted bytes failed
the strict importer. Mapping input now passes the same strict JSON encode and
parse boundary as byte input. This preserves format consistency; it does not
validate a physical fuse effect, producer target or write sequence.
A [CMPGlitch custom-range regression](../R&D/research-evidence/phase1-cmpglitch-custom-range-2026-12-12.md)
now accepts the pinned producer's declared chains for all captured non-IFF
rows while withholding the physical FF grade when that producer replay differs
from XRAY's row-222-to-first-IFF replay. The distinguishing extra row was
mocked, not measured on a card.
The [GA100DMP/GA100PLN scope regression](../R&D/research-evidence/phase1-dmp-main-rir-scope-2026-12-12.md)
now names a complete signed input match `B4-MAIN-image-input-binding` only
when typed `RCHK` coverage is complete. Native DMP v2 does not require RIR,
and the plan has no RIR BASE, so an exact MAIN match cannot bind effective
RIR-corrected state. Incomplete protected-column coverage receives only a
projection grade despite a valid signature.

Remaining work: obtain the correction author's native DMP/PLN/public-key pair;
verify `IDV2`, complete `BASE/POST`, ordered `STEP`, masked `COND`, all typed
`RCHK` adjacency and signature independently against original bytes; broaden
the narrow producer-native HBM, SM, PCIe, global NVLink, media/MIG and identity
fixtures; obtain discriminating per-link NVLink evidence and broaden ECC/rate-selector
policy cases; fuzz missing/unknown blocks, shifted
IFF, failed reads, duplicate keys and loss reports. Keep a valid signature
separate from plan correctness and permission.

A December 12 [public-plan extension regression](../R&D/research-evidence/phase1-public-unknown-plan-members-2026-12-12.md)
now withholds `B3/B4` from ffcalc, CMPGlitch, ga100-ff-tools and CiMP JSON
plans that carry detected unknown top-level, operation-entry, selected
analysis/word-change or nested-baseline members; it also catches a non-string
ga100-ff-tools source label. Deeper dynamic metadata remains outside this
bounded schema guard.
The bytes remain preserved for review. This closes a false complete-replay
grade for a future operation member without asserting any new physical
coordinate or native source revision.
A separate [native DMP version regression](../R&D/research-evidence/phase1-ga100dmp-v1-extension-binding-2026-12-12.md)
now prevents a version-1 GA100DMP with an added, correctly rehashed IDV2
extension from earning a version-2 DMP-to-PLN `B4` binding grade. The v1
container remains byte-preservable for inspection; the original correction
author's signed bytes and key remain absent.

**Acceptance:** exact binary round trips and semantic equivalence for every
*representable* producer/plane intersection, with explicit loss for anything
not representable; no missing-to-zero or fixed-FF-window assumption.

## Phase 2 — make native authentication an execution-time fact

Offline [native v2 planning](AUTHENTICATED_NATIVE_PLANS_V2.md) supports
detached author/reviewer signatures and typed storage-plane payloads. Its
capsule bridge does not turn an offline approval into kernel authorization.
An [exact-host hardware-inert probe](../R&D/research-evidence/phase2-ai-ws-kernel-ed25519-probe-2026-12-12.md)
on the running Debian `6.12.116+deb13-amd64` kernel built and loaded an
out-of-tree module, but `crypto_alloc_sig("ed25519", 0, 0)` returned `-ENOENT`.
The probe was unloaded without GPU access. `CONFIG_CRYPTO_SIG=y` and exported
generic symbols therefore do not provide this host with a verified Ed25519
provider. Kernel trust consumption remains fail-closed pending a qualified
exact-byte provider, XRAY root, rollback floor, trusted time and journal.

Remaining work: independently review and freeze the selected production v3
binary contract; implement kernel parsing and Ed25519 verification of its
detached two-role approval with distinct author and reviewer identities;
hold private keys offline or in an HSM; implement key rotation, revocation
and a persistent highest-seen trust epoch;
trusted time or an equivalent bounded-expiry mechanism; exact binding of
complete images, card/PCI identity, tool/helper/firmware and waveform profile;
and a separately checked eligibility verdict for this live device generation.
The older native v1/v2 schema signs a non-null held-capture digest,
telemetry-artifact digest, exact shot parameters and outcome inside its
waveform binding. Its capture-binding list can also include a held-capture
artifact. None of those observed second-window values is available for
preapproval before that window exists. Split a signed cold-baseline intent,
including bounded allowed waveform parameters, from a strictly constrained
runtime held-state attestation; the kernel must check both. The distinct
offline [v3 cold intent](COLD_INTENT_RUNTIME_ATTESTATION_V3.md) separates
some of these inputs, but its trust root, rollback floor, time, cold-capture
bytes and held observations are caller supplied. It supplies no production
authentication or kernel authority; waveform bytes alone do not prove a fresh
trace from this die/session. The
[kernel trust-consumption design](KERNEL_COLD_INTENT_TRUST_V3.md) lists the
representation, trusted-input and power-loss gates before v3 can cross that
boundary; the old v2 capsule bridge explicitly rejects v3 documents.
The earlier fixed binary core remains a review fixture. A separate bounded
XRAYCIB1 offline candidate carries all fields of accepted v3 intents, the
4608-byte image core, typed replay, and detached Ed25519 approvals in a
distinct binary domain. A separate
[C parser](CIB1_C_PARSER_FOUNDATION.md) checks the header, complete images,
a streamed canonical source hash, bounded typed FF/FPF/IFF MAIN-image replay
and the five typed storage-result digests. Its digest verdict is scoped to
those transactions. A later bounded outer-v3 pass added exact selected map,
proof, identity, validity, role and list checks: 4,735 fully rehashed synthetic
mutations across all five typed kinds now agree with Python, as do 30
fractional creation/capture chronology cases. A further 60-case all-five-kind
grammar matrix, a 1,134-case created-timestamp sweep and a separate 700-case
microsecond chronology sweep were retained. The 60-case and 700-case suites
found zero acceptance disagreements. The 1,134-case sweep now has 486
accept-both and 648 reject-both cases with zero mismatch on real Python 3.9
and 3.15 runtimes after shared timestamp normalization.
The initial 737-case FF set had
313 false C acceptances at the earlier baseline; that same 737-case corpus
now has zero.
A [subsequent five-kind plane and relational differential](../R&D/research-evidence/phase2-cib1-plane-outer-pairwise-2026-12-10.md)
found 75 fully rehashed MAIN/RIR encoding or word-count mutations accepted
by C but rejected by Python. The C parser now checks both planes' `u32le`
encoding and exact 512/8 word counts; all 75 reject in both. Another 100
coupled cases agree, including 35 positive products byte-identical to the
native Python encoder. This closes the demonstrated gap only.
A [further outer-scalar differential](../R&D/research-evidence/phase2-cib1-outer-scalar-edge-parity-2026-12-10.md)
mutates numeric boundaries and Unicode/control strings in five typed plans,
fully rehashing the source-intent, fixed core and outer binary each time.
All 1,995 selected C/Python verdicts agree (1,190 accept both, 805 reject
both). This establishes only the finite host-parser corpus, not complete v3
parity or kernel trust.
A [bounded UTC-epoch and precision differential](../R&D/research-evidence/phase2-cib1-utc-epoch-parity-2026-12-10.md)
then found the inverse gap: Python v3 accepted pre-1970 UTC creation/capture
instants that the unsigned CIB1 parser rejected, including a textual 1970
offset that resolves to UTC 1969. Python now refuses these sources after
shape validation. It also refuses pre-1970 validity bounds and subsecond
validity bounds that binary CIB1 cannot represent, while preserving
fractional creation and capture instants. Fully rehashed exact-epoch and
post-epoch controls stay accepted in both parsers. This closes the
demonstrated boundaries only.
This finite corpus does not establish full Python-v3 parity, trusted time or
provenance. A [host-only composition](../R&D/research-evidence/phase2-host-integrated-admission-2026-12-10.md)
now joins the CIB1 structural parser, strict root/keyset parser and detached
two-role Ed25519 approval checker under one call. It derives policy, campaign,
kind, epoch, validity and source expectations from the parsed CIB1 bytes,
selects distinct signer principals from the parsed keyset, and checks both
signatures. Ten focused C/Python tests and five-kind ASan/UBSan pass. The
separate [root/keyset parser](../R&D/research-evidence/phase2-host-trust-doc-parser-2026-12-10.md)
passes nine focused tests, including full-position byte sweeps. It refuses
some Python-valid alternate encodings and keysets. The host caller still
supplies the root pin, clock, rollback floor, callbacks and input buffers;
`previous_keyset_sha256` lacks a retained prior digest check **inside the
original diagnostic composition**. A separate
[host-only continuity gate](../R&D/research-evidence/phase2-trust-rotation-host-gate-2026-12-10.md)
now checks a same-epoch exact digest or one-step epoch advance with exact
backlink against a caller-supplied retained snapshot. A new
[host-only continuous admission](../R&D/research-evidence/phase2-host-continuity-composition-2026-12-10.md)
calls that gate before policy and detached-approval verification; wrong
backlinks, missing prior state, skipped epochs, same-epoch replacement and
rollback fail in the bounded C tests. The original ABI remains available as
a diagnostic. Neither path establishes the retained snapshot's provenance.
The host composition and continuity gate are forbidden from the OTP build
and always report
`execution_authorized=false`. No trusted kernel root/time/rollback state,
live capture provenance or executor eligibility verdict exists. The
[December 12 scope regression](../R&D/research-evidence/phase2-root-transition-scope-2026-12-12.md)
also shows that a separately caller-pinned root can change and lower its
minimum epoch while the same keyset still passes this host continuity check.
The additive host verdict now labels success as keyset continuity only, with
root transition unverified; it grants no authority. The
[December 12 Python keyset-continuity regression](../R&D/research-evidence/phase2-keyset-continuity-2026-12-12.md)
adds an optional exact prior epoch, keyset SHA-256 and trust domain to the v1
trust-status/approval CLI and v1/v2 verifier APIs. An epoch floor alone had
accepted a different, newly root-pinned keyset at the same epoch. With all
three independently retained caller facts supplied, same-epoch replacement,
wrong backlink, skipped epoch and domain change fail; partial facts fail
closed. Python trust root/keyset epoch fields are now bounded to `uint64` to
match the host parser's integer domain. The test only checks supplied facts:
their provenance, root handoff, trusted time and live kernel consumption
remain open, and `execution_authorized` stays false. The
[host UTC-spelling differential](../R&D/research-evidence/phase2-cib1-host-utc-parity-2026-12-12.md)
also removed a raw 25-byte creation-time assumption in composed C admission
and aligned basic `HHMMSS` structural parsing with Python. Five typed kinds
with equivalent signed UTC spellings, a fractional-creation chronology
boundary and 90 direct timestamp cases agree in the bounded C/Python tests,
including Python 3.9/3.15 comparison. Root/keyset and approval timestamp
grammars remain narrower, and full v3/C semantic parity is not established.
An independent 1,500-case CIB1-subset differential found no disagreement,
but exposed a pre-existing Python-only `+HHMMSS` timezone-offset fallback
outside that subset. The v3 binary encoder/decoder now refuses it for all
four signed document times, leaving the broad v1/v2 parser unchanged. This
closes that observed CIB1 source-byte mismatch, not full trust grammar parity.
A [host trust-time differential](../R&D/research-evidence/phase2-trust-zero-offset-parity-2026-12-12.md)
now aligns seven whole-second zero-offset root, keyset and detached-approval
spellings between Python and C. The C host normalizes copied values for
window comparisons while checking signatures and pins over the original
bytes. Broader grammar, kernel-held trust and live authorization remain open.
The [root-transition consistency regression](../R&D/research-evidence/phase2-root-transition-consistency-2026-12-12.md)
refuses a re-signed candidate root that lowers its minimum keyset epoch or
changes its full policy set, even when a one-step keyset rotation and two
approvals otherwise validate. Same-epoch root replacement and fingerprint
changes also refuse; policy-list reorder remains accepted. The check is
host-only and uses caller-retained trust facts, so it authenticates no root
handoff and grants no execution authority.
A [retained-revocation regression](../R&D/research-evidence/phase2-revocation-carry-forward-2026-12-12.md)
also rejects a one-step, fully signed rotation that drops or postpones a
revocation for a retained signing key. An earlier effective time remains
allowed. This is host-only, adjacent-snapshot consistency; a removed key can
still be reintroduced without a durable tombstone, and Python v3 lacks full
retained-keyset parity.
A [signed review-evidence size differential](../R&D/research-evidence/phase2-review-evidence-size-parity-2026-12-12.md)
aligns the Python and C host limits at an inclusive 1-TiB maximum. The five
boundary cases verify metadata admission only; accepted decisions still have
`execution_authorized = 0`.
A [zero-core-digest differential](../R&D/research-evidence/phase2-cib1-zero-core-digest-parity-2026-12-12.md)
closes a v3 JSON/CIB1 mismatch for four fixed binding SHA-256 fields. Twenty
kind-by-field negative cases and changed-nonzero controls agree across v3,
the binary encoder and the C structural reader. Full v3/C semantic parity,
kernel-held trust and real signed specimen admission remain open.
The [typed-IFF full-envelope differential](../R&D/research-evidence/phase2-cib1-iff-set-field-parity-2026-12-12.md)
also closes one C/Python disagreement: an active `SET_FIELD` command without
a named target effect is refused even when the binary image, typed-result
claim and outer hashes are rehashed consistently. The older C parser accepted
such an artifact; neither parser now grants it typed-plan admission. This
does not establish complete v3 parity or the physical meaning of that opcode.
The
[Linux v6.12 API audit](../R&D/research-evidence/phase2-linux-kernel-trust-api-audit-2026-12-10.md)
also finds that generic `crypto_sig` exists without an established upstream
Ed25519 provider; exact Debian capability requires a separate build/runtime
check.

**Acceptance:** forged, revoked, expired, replayed, wrong-card or semantically
changed plans fail before a controller command. A valid signature alone never
sets `execution_authorized`.

## Phase 3 — finish the kernel-owned irreversible boundary

The [kernel contract](KERNEL_SEALED_EXECUTOR.md) admits sealed capsule bytes
only through `CAPSULE_LOADED`; progress and execution ioctls return
`EOPNOTSUPP`. The distinct userspace v3 blank-FF writer is experimental and
does not close the kernel bind/remove race. A new
[96-byte journal record/replay model](KERNEL_JOURNAL_FOUNDATION.md) has host and KUnit fault tests, plus a declared anchor-pair cut matrix for
partial commits and paired rollback. It has no production persistent sink or
rollback-resistant high-water anchor; the live OTP module does not call it.
The model now refuses replay on a dirty or previously failed context, closing
an empty-replay route that could erase a prior invalid flag in the model. A
validated `PENDING_COLD` prefix has its own read-only classification, matching
the offline cold-rebase model; it still cannot authorize a same-session
command or later epoch. It also rejects a CRC-correct sequence-zero forged
record on an uninitialized context and distinguishes `UNCHECKED` from a
verified empty replay. The anchor-pair fault matrix covers exact prefixes
through `COMPLETE` and one-sided cuts through `PENDING_COLD`; no event by
itself proves an actual cold-power-cycle witness.
A [fake-owner PCI audit](../R&D/research-evidence/otp-model-pci-mse-audit-2026-12-10.md)
found that a policy mask could omit PCI COMMAND Memory Space Enable (`0x2`),
allowing a stale derived `memory_decode` flag to hide a raw decode-disable
transition. Model initialization now requires that raw bit in both mask and
expected value and checks the initial command word. The old model fails the
new negative assertion; the corrected offline model passes. A real driver
still has to read fresh configuration space and own the PCI function.
The [16-bit PCI COMMAND regression](../R&D/research-evidence/phase3-pci-command-width-host-model-2026-12-10.md)
also rejects synthetic high bits in the mask, expected or captured word and
poisons on a high-bit observation before or after a fake command. This is a
host-model invariant, not hardware ownership.
A [policy/device-generation regression](../R&D/research-evidence/phase3-policy-device-generation-binding-2026-12-10.md)
now checks the policy's probe generation and device epoch against the
expected device at initialization and both sides of the fake command
boundary. Mismatch poisons the model without retry; host ASan/UBSan tests
pass, while KUnit source compiled but could not link against the available
Debian headers' missing assertion exports. The live executor is unchanged.
The [premature terminal-state owner test](../R&D/research-evidence/phase3-terminal-before-handoff-2026-12-12.md)
also found that marking a setup transaction `COMPLETE` before its real
pending-cold handoff could skip fake-device revalidation and release locks
after a modeled AER event. The model now refuses release and retains its lock
depth. The previous committed model fails the new assertion; the corrected
Linux host ASan/UBSan test passes and the KUnit object compiles. This does not
create a real PCI owner or enable the live ioctl.
A [journal constructor regression](../R&D/research-evidence/phase3-journal-init-fail-stop-2026-12-12.md)
also found that initializing the same context again erased its local accepted
history or poison. Initialization now requires a zeroed, never-used context
and refuses same-object reuse. It cannot stop memory replacement, module
reload or persistent-state rollback; the live OTP ioctl still refuses.
The [paired-sink commit model](../R&D/research-evidence/phase3-paired-sink-commit-model-2026-12-12.md)
now checks a stored prior journal/anchor pair, appends and flushes a record,
updates and flushes the anchor, and re-reads both before accepting the event
in memory. Eleven modeled cuts poison without retry and read-only cold replay
classifies them as poisoned. The sink is a test callback, not trusted durable
storage; this does not establish physical power-loss safety, real PCI
ownership, an electrical sequence or live OTP authority.
The pair model also refuses one-sided residue before a new session: an orphan
anchor body, a record without an anchor, or a present anchor with no records.
All three are locally poisoned without an append. A dishonest callback or a
rolled-back pair still needs a real trusted sink and independent high-water
anchor.

The [owner-model constructor regression](../R&D/research-evidence/phase3-model-reinit-fail-stop-2026-12-12.md)
also refuses same-object reinitialization after a fake command opens or the
model is poisoned. The old model fails the new assertion; strict-warning and
sanitized Linux host tests pass, and KUnit objects compile. This retains only
local memory state: replacing the object or rebooting still requires a
trusted durable journal and high-water anchor.

Remaining work: a per-device PCI owner across bind, hotplug, reset, AER and
runtime-PM; D0/BAR/identity/generation revalidation around each command;
sealed typed-operation policy; persistent journal-before-command and poison
state across reboot; independent source-low watchdog; no retry after an
ambiguous pulse; hardware-free KUnit/fake-PCI, KASAN/KCSAN/lockdep and
power-loss fault campaigns; then electrical qualification for each exact
board/VRM/adapter/plane. Never expose a generic BAR/row writer.

**Acceptance:** only an approved sealed commit group can cross one command
boundary, and every uncertainty halts durably without cleanup writes or
automatic retry. The kernel contract must remain refusing until this passes.

## Phase 4 — qualify real Goldilocks campaigns

The [glitch framework](GLITCH_BENCH.md) implements inert fixed, adaptive-grid
and reset-overlap models and an artifact-only DSOV handoff. No XRAY adapter
currently sends a live pulse.
The [retained raw binding checker](GLITCH_RAW_BINDING.md) independently
reparses supplied public-format reply bytes and checks a normalized ADC CSV
against claimed hashes, time grid and statistics. It cannot authenticate the
physical origin of either file or a native oscilloscope export.
An offline transcript regression found that adapter replay accepted a fully
rehashed ordinary-then-Goldilocks sequence whose second observation time was
equal to or earlier than the first. Replay now enforces the base telemetry
verifier's strictly increasing timestamp rule. This closes a model mismatch,
not an authenticated time source or a live glitch result; see the
[dated regression](../R&D/research-evidence/phase4-transcript-time-order-2026-12-12.md).

Remaining work: exact-board Pico 2/Pico/ESP32/PMBus transports, flashed
firmware identity, boot/device-generation and expiry binding, bounded
electrical parameter profiles, ground/contact and VRM ownership checks, raw
NVVDD/reset/adapter-reply traces rehashed against samples, physical source-low
proof, and stop-on-Goldilocks/partial/timeout/link/controller uncertainty.
Compare CiMP's trough hunter, CRC-guided narrowing, first-shot handling and
Gen1/reset suggestions through measured same-card A/B campaigns before
claiming a faster or safer search.

**Acceptance:** an independently retained real held `2080`/DSOV0/CRC-`0x55`
sample with stable double-pass MAIN/RIR/register capture and scope-qualified
waveform. Goldilocks remains distinct from burn eligibility.

## Phase 5 — complete each storage plane separately

The [typed-plane contracts](TYPED_STORAGE_PLANES.md) represent FF, FPF, IFF,
SW-IFF and RIR independently. The [SW-IFF sandbox](SW_IFF_SANDBOX.md) is
offline and currently names only SS0/SS1; it has no live save/apply/restore.
An [offline IFF suffix regression](../R&D/research-evidence/phase5-iff-set-field-suffix-2026-12-12.md)
closed a false plannable result for malformed SET_FIELD words and now blocks
active valid SET_FIELD effects whose target mapping is unknown. This can
conservatively refuse a real unrelated command; no hardware effect was
inferred from the synthetic case.

Remaining work: typed live SW-IFF transport with exact save/readback/restore,
FLR/driver-rebind witness and cold recovery; separately allocated and
qualified blank-FF append, FPF primary/redundant/control, and IFF operations;
live IFF boundary/suffix and reserve policies; and isolated RIR polarity,
precedence, exhaustion and recovery evidence before any RIR executor. An
inert-then-arm FF strategy remains trace-only until its two irreversible
pulses and interrupted states are independently qualified.

**Acceptance:** each executable plane has its own grammar, allowlist,
allocator where applicable, relevant electrical or reset/transport profile,
journal/fault tests, recovery evidence and independent review. An unresolved
plane such as RIR stays explicitly non-executable until its required physical
properties are proven. A plan for one plane cannot be coerced into another.

## Phase 6 — close feature-level planner uncertainty

The [feature-stage engine](FEATURE_EVIDENCE_STAGES.md) covers HBM, SM,
PCIe, A100 identity, global/per-link NVLink, MIG, NVDEC/NVJPG/OFA, SS0/SS1,
DP, ECC, RECONFIG, speed selectors, remapper, VGX, OpenGL, TTU, SR-IOV and
OC. The matrix is recomputed in plan/full-dump/full-report; many fields remain
review-only and no physical evidence stage is automatically attained. Candidate
route attachment now refuses duplicate profile or route IDs and stale component
metadata, and records missing component IDs as explicit route blockers even
when a different included profile satisfies the same feature floors.
The [SM report parent-closure correction](../R&D/research-evidence/phase6-sm-pes-parent-closure-2026-12-10.md)
withholds a specimen ceiling when PES witnesses are missing or captured
defect, disable and effective layers contradict. It also retains valid
GPC/PES/TPC counts when only RECONFIG is missing. Four historical complete
specimens still report 112, 124, 124 and 126 SM ceilings; those are topology
arithmetic, not per-SM functional proof.

A [December 12 feature-stage regression](../R&D/research-evidence/phase6-explicit-defect-proof-2026-12-12.md)
now requires explicit preserved-defect proof for mapped defect-sensitive
targets before a candidate profile or route receives `plannable`. A mixed
identity/HBM profile cannot inherit a vacuous identity-only success, an
unmapped field blocks profile-wide plannability, and dynamic TPC names are
bounded to GPC0–7. The two backend manifest paths retain their separate
explicit defect and projection checks; their broader preliminary predicate
was not changed. This corrects offline evidence labels only and grants no
execution eligibility.
A further [mixed-coordinate route regression](../R&D/research-evidence/phase6-mixed-coordinate-route-2026-12-12.md)
prevents one known profile from making another included unknown-coordinate
profile plannable for the same feature. The unknown record must be explicitly
superseded at its stage before a merged route may advance.

Remaining work: specimen-specific 64/80/96-GiB HBM and up-to-128-SM ceilings
with defect/disable/RECONFIG and routing constraints; isolate uncertain
columns, media bits, per-link NVLink and A100 DEVID alternatives; encode
PCIe root/endpoint, VBIOS/InfoROM and software continuation dependencies;
make unsupported coordinates explicitly unplannable. Record a 0–100%
certainty and evidence reason for each newly promoted coordinate/claim.

**Acceptance:** every requested feature has an explicit supported or
review-only disposition, complete pre/post images and independent rationale;
no specimen's target becomes portable by pattern matching alone.

## Phase 7 — advance routes from real cold evidence

The [route tracker](MULTI_EPOCH_ROUTES.md) models retain-`20c2` and
convert-`20b5` paths, signed captures and cold rebases. It still relies on
external receipts, measurements and operator-run transitions.
The [December 12 route regression](../R&D/research-evidence/phase7-epoch-chronology-freshness-2026-12-12.md)
now refuses a signed receipt completed before its exact baseline capture and
withholds a new planning-only request if that baseline is future-dated or
older than 900 seconds. CLI `next-plan-request` uses current UTC by default;
its `--now` is an offline replay override, and `inspect` remains archival.
Long validation can age out the baseline. A
[signed same-state refresh](../R&D/research-evidence/phase7-signed-baseline-refresh-2026-12-12.md)
now accepts a newly signed, exact-state live capture that binds the prior
route-state hash, preserves every MAIN/RIR word and boot/power identity, and
has a new transaction and later acquisition time. It refuses pending
validation, changed hardware state or a claimed cold cycle. This reopens an
offline planning-only request without advancing an epoch or granting hardware
authority. The capture attestor and live owner are still external claims.
A [receipt-age regression](../R&D/research-evidence/phase7-receipt-baseline-age-2026-12-12.md)
also closes a gap after planning: a signed receipt completed 901 seconds after
its exact baseline had advanced the offline route if its post-capture was
fresh. Completion must now occur within 900 seconds of that capture. The
bound can reject a legitimately long transaction because receipt v2 lacks a
fresh attested pre-command capture; it proves no physical continuity.

Remaining work: automate only verified epoch advancement from kernel receipts
and fresh cold captures; bind real power removal, external SPI recovery and
exact VBIOS bytes/board compatibility; rebase after topology and PCIe before
optional identity; test EFI/driver continuation, recoverable EFI/driver/VBIOS
checkpoints (without claiming OTP erasure or rollback),
trust-key rotation and a converted-`20b5` specimen. Never make a later epoch
manifest from a prior cold state.

**Acceptance:** no route can skip capture, validation, reapproval or cold
rebase; identity/VBIOS migration happens only on an exact compatible board.

## Phase 8 — produce the actual functional evidence

The [cold-epoch validator](FUNCTIONAL_VALIDATION.md) checks complete external
evidence but runs no workloads. A separate
[SW-IFF A/B verifier](SW_IFF_AB_SEMANTICS.md) now checks retained normalized
images and declared command events at byte/model level; it cannot establish
their physical source or a workload effect. Current diagnostics are bounded
and do not prove whole-HBM or per-SM-ID health.
The [December 12 power-span regression](../R&D/research-evidence/phase8-power-sample-span-2026-12-12.md)
now refuses a PASS package whose declared sample count and interval require
more time than the test lasted. A subsequent [raw-trace regression](../R&D/research-evidence/phase8-power-trace-recomputation-2026-12-12.md)
parses canonical JSONL samples while hashing the same no-follow file,
recomputes count, both extrema and floor-rounded means, and checks sample
timing. A package PASS remains arithmetic and artifact consistency, not
calibrated physical measurement or authenticated sensor provenance.
The [SM health coverage check](../R&D/research-evidence/phase8-sm-health-coverage-gate-2026-12-12.md)
also requires the externally pinned arithmetic checker's CPU-anchor gate and
positive checked-block count for every reported SM before accepting its
claimed PASS. Its partial roster and output provenance still limit the claim
to `pass-observed` on visible units; no hidden-SM health is proven.
An opt-in [CUDA-allocatable HBM integrity runner](../R&D/research-evidence/phase8-hbm-allocatable-integrity-2026-12-12.md)
now holds the requested allocations together and verifies address-marked,
anti-alias and data patterns before releasing them. Offline fake-CUDA fault
tests pass. A [live read-only preflight](../R&D/research-evidence/phase8-cuda-driver-preflight-2026-12-12.md)
bound its exact source bytes, Linux CUDA symbols, PCI identities and query
telemetry while a profiling job occupied every GPU; no CUDA allocation or
copy workload ran **at that preflight**. An [exact-source owner-gate preflight](../R&D/research-evidence/phase8-hbm-owner-gate-2026-12-12.md)
on a busy CMP returned `BLOCKED` before any CUDA context or memory workload.
A later [live seven-pattern test](../R&D/research-evidence/phase8-live-hbm-64m-2026-12-12.md)
passed on 64 MiB of CUDA-allocatable memory on one `20c2` card, twice; the
second run had clear preflight and postflight owner snapshots and 15 sampled
power readings under a 150-W reported cap. Another card's raced owner was
blocked. The two snapshots are not an exclusive lock. This gives a bounded
64-MiB lower bound, not a complete 64/80/96-GiB physical map, ECC correction,
post-unlock stability or OTP eligibility.

Remaining work: physical-source-validated volatile A/B and cold-epoch evidence;
independently reviewed and physically exercised runners for full-range
64/80/96-GiB address/anti-alias/data/retention/ECC tests when a capacity is
reachable; per-SM-ID correctness
and FP/INT/tensor stress; PCIe effective transfer, P2P/GDS integrity;
per-link NVLink traffic; MIG lifecycle; NVDEC/NVJPG/OFA known answers; ECC
injection/counters; clocks, power limits/draw, all available calibrated relevant
thermal sensors, long-duration
stability and repeated genuine cold boots. Record skips/absent engines as
`NOT_SUPPORTED`, not `PASS`; a feature-specific pass need not imply the
universal 22-family suite passed.

**Acceptance:** raw outputs, exact commands/input hashes, device state and
sampled requested/observed power limits and draw close under a typed manifest.
No finite suite proves zero future failures; report bounded coverage.

## Phase 9 — connect UX without bypassing authority

The [local console](OPERATIONAL_UX.md) supports authenticated loopback API,
offline preflight/history/support bundles and read-only VBIOS inventory.
A [query-only HBM owner preflight](../R&D/research-evidence/phase9-readonly-hbm-preflight-api-2026-12-12.md)
can now be enabled explicitly for the loopback API and web page. It uses the
same exact-BDF PCI/power/compute-owner readers as the CLI, requires bearer
authentication and CSRF, serializes requests, and creates no CUDA context or
memory workload. It does not check CUDA free capacity or the requested
reserve. The default remains offline. API tests use mocked readers;
two [live loopback HTTP calls](../R&D/research-evidence/phase9-readonly-hbm-preflight-api-2026-12-12.md#live-loopback-http-smoke)
returned `BLOCKED` on one occupied `20c2` card and `PREFLIGHT_CLEAR` on
another with no visible compute PID. Neither created a CUDA context or
workload. They prove both bounded HTTP/auth/query branches at their observed
instants, not exclusive ownership, capacity readiness or any later workflow.
A [version-bound full-report admission regression](../R&D/research-evidence/phase9-full-report-completeness-2026-12-12.md)
now refuses a handcrafted one-component report that claims `complete`; it
requires the current producer's 17 invariant component IDs and explicit
unsupported/skipped anchors. A generator-produced
`complete-with-explicit-skips` report remains admissible. Its producer
marker is self-declared, so this is structural coverage rather than
authenticated execution or hardware truth.

Remaining work: authorized read capture/report launch, ownership-aware driver
and power management, Pico firmware flashing, glitch campaign history,
physical-evidence intake, SW-IFF recovery wizard, exact-board VBIOS backup/
restore/flash UI, and a separate review interface for each commit group.
Every live action must call the same kernel policy and refuse unsupported
operations; the UI must not invent a second writer.

**Acceptance:** headless and web clients produce the same typed decisions,
with durable tamper-evident audit history and an explicit trust boundary,
tested failure recovery and no privilege bypass. The current filesystem
history is API no-overwrite only; its owner can remove it.

## Phase 10 — obtain and independently review physical evidence

The [evidence intake](PHYSICAL_EVIDENCE_PROGRAM.md) checks canonical bytes,
identities and declared conditions for nine campaign types. Its SW-IFF A/B
envelope now requires apply and restore commands, a complete command
transcript and a transition log when FLR or rebind is claimed. These artifact
contents are retained but unparsed. `REVIEW_READY`
does not establish that the laboratory statement is true.
A [December 12 converted-package regression](../R&D/research-evidence/phase10-converted-declared-chronology-2026-12-12.md)
now refuses `REVIEW_READY` when declared pre, immediate-post and post-cold
capture times are equal or reversed. Independent-review time remains
unconstrained because its phase meaning is not fixed by this schema. The
ordered times are untrusted claims, not power-cycle attestation.

Remaining work: same-die held `2080` and converted `20b5` pre/post/cold native
MAIN/RIR/register artifacts; measured glitch and programming waveforms;
controlled power loss at every transaction boundary; FF/FPF/IFF post-burn
cold persistence and recovery; separate volatile SW-IFF save/apply/readback/
restore and cold baseline restoration; isolated feature A/B and per-link
NVLink mapping; repeated cold
boots; and independent reproduction by another team. Preserve negative and
partial results with the same fidelity as successes.

**Acceptance:** a reviewer can independently rehash raw measurements, match
each stage to the same die and board, reproduce the claims and explain every
failure. This remains an external physical gate, not a software checkbox.

## Phase 11 — new reversible end-to-end route

The [staged workflow](STAGED_UNLOCK_WORKFLOW.md) specifies: exact normal-state
Level-3 full dump and one pre-held typed hypothesis; first qualified
Goldilocks; held-state Level-3 capture; one allowlisted SW-IFF trial; immediate
and post-FLR/rebind readback; one
feature-specific A/B suite; physical restoration; complete cold recapture;
and independent disposition. Repeat with a **new** first-window campaign for
each separate hypothesis. The current software models several of these
artifacts and can check a normalized retained package offline, but cannot
execute this route or prove physical restoration.
A [December 12 offline A/B regression](../R&D/research-evidence/phase11-swiff-save-direction-audit-2026-12-12.md)
now refuses a nominal baseline save event containing any declared write or
control call, even if a read is also present and later image hashes match.
Those direction labels and raw commands remain caller supplied; the result
does not prove an actual read-only save, SW-IFF effect or cold restoration.

**Acceptance:** each tested field has same-die before/applied/restored/cold
bytes, exact workload evidence and an independently reviewable conclusion.
If the reversible result meets the user's goal, permanent programming stops.

## Phase 12 — new permanent convergence route, only if needed

From the post-restore cold baseline, create and independently approve a
specimen-specific, typed plan before the second window. Obtain a fresh
Goldilocks and complete held capture, re-attest every approved precondition,
then execute only the separately qualified plane's sealed commit group.
This sequencing is a design target: native v1/v2 plans presently sign future
shot/capture observations as well as a held-capture digest. They cannot
represent preapproval before the second held capture without a new signed
cold-intent/runtime-attestation
split and trusted kernel checks. No current XRAY path executes this sequence.
Any mismatch or uncertain pulse stops without retry. After complete power
removal, recapture, verify the intended prefix and rebase before another
operation, identity migration or VBIOS change. Run the full affected-feature
suite and independent stability review.

**Acceptance:** the kernel-owned executor, exact electrical profile, durable
journal, cold recovery and all applicable physical evidence from Phases 2–10
pass for the selected operation, plane, specimen and affected feature. The
present experimental userspace v3 FF append path does **not** satisfy this
acceptance condition.

A [December 12 legacy-eligibility audit](PERMANENT_PHASE12_READINESS.md)
separates that backend's existing `execution_eligible=true` structural
admission from Phase 12 readiness. Its sealed manifest and offline trace now
report `qualified_precommand_eligible=false` and
`permanent_route_complete=false` with the missing cold rebase, independent
pre-window approvals, second held capture, kernel ownership, electrical
qualification and terminal post-cold validation named individually. A
resealed attempt to promote the verdict is refused. This is a reviewer-facing
policy correction; no physical gate or irreversible operation passed.

## Immediate work order

1. **Software-only:** extend Phase-1 compatibility beyond the now-tested
   current ffcalc/console shapes; acquire original signed artifacts if available;
   connect the existing offline raw-reply/normalized-ADC and volatile A/B
   byte-semantic verifiers to independently sourced measurements and workload
   receipts; close C/Python typed-plan parity and implement
   full-range/per-SM/media/MIG/ECC/NVLink runners where safe to run on ordinary
   cards.
2. **Before live glitch:** kernel policy/owner/journal foundations; exact
   board/VRM/adapter electrical profiles and calibrated source-low/rail/reset
   measurement; physical experiment and external recovery procedures.
3. **First held specimen:** characterize `2080` read behavior, then qualify one
   typed SW-IFF save/apply/readback/restore path with one isolated feature
   test and a genuine cold restoration.
4. **Only after physical gates:** independently approved cold-rebased plan,
   second Goldilocks, kernel-owned typed operation if still needed, cold
   validation and route advancement.

There is no defensible date or percentage estimate for the hardware-dependent
phases. Their blockers are measured electrical behavior, real same-die
specimens, fault recovery and independent reproduction, not a missing prose
assertion or a passing simulator test.
