<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Format and plan compatibility contract

## CiMP 10 GB native formats introduced at 5ae5a44

The newer `00ae163` source leaves the format grammar and column coordinates
unchanged. XRAY's 10 GB capability review now adds a complete-image
primary/redundant pair diagnostic for ECC, row remapper and FP64. A missing
or short raw image is not evidence that the pairs match. This diagnostic is
read-only and does not change `B0`–`B4` import meaning or grant execution
authority. See the [29 December audit](../R&D/research-evidence/upstream-refresh-2026-12-29.md).

CLI variants `cimp-10g-intake-json-5ae5a44` and
`cimp-10g-plan-json-5ae5a44` dispatch to `xray_cimp_tengb_format.py`.
Supported native containers are `cmpctl-intake-v2`, `cmpctl-ff-plan-v2`,
`cimp-10g-column-plan-v3`, and the source's combined v2/v3 plans. The parser
retains original bytes, all MAIN/RIR data and unknown members, independently
replays FF/single-bit column deltas, checks field labels, and respects the
intake's IFF boundary. Supplying complete expected POST is required for B4.
No input plan, source policy or full POST grants execution eligibility.

The associated 10 GB route review has named unknowns for absent readouts,
conservative 4 GiB-per-FBP and 2 SM-per-TPC bounds, and manual exclusions.
It is not a native plan exporter or a new row allocator. These are additions
to the existing frozen 8 GB CiMP codec; they do not prove all CiMP live features
or hardware SKUs are supported by XRAY's observation helper.

This document defines what “round trip” means in 170HX-XRAY. A row-preserving
conversion is not automatically a producer-compatible container, and a
producer-shaped JSON object is not a verified plan.

## Guarantee levels

| Level | Guarantee |
|---|---|
| `B0` | Byte-identical preservation after strict validation. No semantic mutation is accepted. |
| `B1` | Lossless producer container: all typed and unknown members, passes, errors and metadata survive; JSON whitespace may change. |
| `B2` | Physical-state equivalence: known/unknown MAIN rows, RIR, registers and failed-read state survive. |
| `B3` | Decoded-state equivalence: dynamic FF/IFF replay and logical fields are equal. |
| `B4` | Representable physical-plan equivalence: complete BASE/POST and ordered operations/conditions/protected columns replay to the same full post image. Feature names and intended effects require a separate validated target registry. |
| `P` | Projection only. The artifact carries an explicit loss report and creates no authority. |

The levels are cumulative only when explicitly stated. A `B2` capture does not
imply `B4`, and a signature does not upgrade any level.

## Current exact guarantees

| Artifact | Current guarantee | Hard boundary |
|---|---|---|
| GA100DMP v1/v2 | Strict frame/hash/image parsing, unique BDF, v2 per-card IDV2 image check and agreement of six sysfs PCI identity fields with the retained type-0 config image; validated unmodified artifacts can be re-emitted at `B0` | Native v2 captures two MAIN passes but no RIR image. The importer now reports `rir_capture_status=NOT_CAPTURED`; equal v1 raw RIR passes do not by themselves prove effective correction semantics. IDV2 hashes MAIN state, not die identity: distinct BDFs may share it; both PCI copies can be altered and rehashed by a producer; v1 `IDV1` is structurally checked but its legacy digest algorithm is not independently established. A syntactically valid IDV2 extension on v1 is labeled `V1_EXTENSION_ONLY` and cannot promote the container to v2 binding |
| GA100PLN v2 | Strict Ed25519/IDV2/BASE/POST/ordered STEP/masked COND/typed RCHK parsing; unmodified signed bytes can be re-emitted at `B0` | Signature validity is provenance, never correctness, review, authorization or eligibility |
| GA100DMP↔GA100PLN | Exact `IDV2` and complete 512-word **v2** DMP MAIN = plan BASE binding; masked `COND` predicates are separately compared with the captured `REGB` and `REGA` register sets | A legacy v1 DMP cannot be upgraded by inserting a computed `IDV2` extension: its `IDV1` grammar remains unverified. The returned grade is `B4-MAIN-image-input-binding` only when typed `RCHK` coverage is complete; an unexplained or missing adjacent protected column downgrades it to `P-MAIN-image-input-binding`, even with a valid signature. Both grades expose RIR capture and effective-state limits. GA100PLN has no RIR BASE, so it cannot bind the effective RIR-corrected fuse state even when raw RIR passes are present. The two register snapshots are historical observations, not a held-state precondition check. Missing register addresses remain unknown rather than zero; a matching base or condition snapshot grants no execution authority |
| Danylo backup directory | Manifest closure, every file digest, exact backup MAIN/RIR hashes, and two equal complete MAIN JSONL passes (`B1/B2`); validated directory re-emission is `B0` | Directory validation is separate from plan-policy validation; neither grants write authority |
| XRAY portable JSON/JSONL/raw/indexed | Row semantics described by each exporter and its loss report | Metadata-free transports cannot preserve container semantics |
| `ffcalc-json`, `xpatrik-json`, `dstoro-projection-json` | `P` | These are actionable producer-shaped projections and require explicit risk acknowledgement |
| Historical `ff_calc.py` `FF-TABLE` text | `B0/P`: exact source bytes and internally consistent claimed FF rows | It contains no complete physical baseline or post image. All 512 MAIN rows remain unknown; printed `reg w` commands are untrusted text and confer no `B3/B4` or write authority |
| CiMP `vfi_snap.py --rows` JSON | `B0/B1/B2` with all 512 typed MAIN rows and affirmative producer two-pass/stability flags | Those flags and card identity are self-reported. No RIR or post image is inferred |
| CiMP `fuseplan_export.js` JSON | `B0/B1`; `B3` for recognized operations with a complete caller-supplied MAIN; physical `B4` only against a complete matching post image | Typed FF and four known column groups are replayed under the pinned producer grammar. Identity, targets, native policy and effects remain unverified; unknown operation members withhold `B3/B4` |

The Danylo row above describes the directory codec. The separate plan codec
now independently enforces the pinned 2026-11-21 backup/policy/field/defect
grammar before it can claim `B4`. It also replayed the retained `plan.json`
through the producer's `validate_plan()` and reached the same complete
**FF-only planned** post image. The retained later cold image has a separately
changed IFF suffix at rows 488–507; it must not be presented as this plan's
complete post-cold physical result. Native agreement does not make the plan
portable, electrically qualified or authorized.
The [historical FF-TABLE audit](../R&D/research-evidence/phase1-wiki-attachment-ff-table-2026-12-12.md)
also scanned all 38 downloaded Wiki uploads and 520 decompressed members. It
found no original GA100DMP/GA100PLN/public-key artifact in that bounded
corpus. The dated `ff_calc.py` upload is a duplicate of an earlier Discord
attachment, and its text table is imported as claims only.
The [CiMP format review](../R&D/research-evidence/phase1-cimp-fuseplan-format-2026-12-12.md)
adds a separate read-only importer for its native JSON. Its source-specific
row-486 endpoint and redundant, delta-only column emission are kept separate
from ffcalc's rules. The retained CiMP fixture is synthetic; an exact post
image comparison proves replay of constructed physical rows only, not the
declared feature target or the safety of a burn. Seventeen synthetic Green/Red
selections, including media, SYS_PIPE, NVLink and A100 identity shapes,
passed the pinned native exporter and checker against XRAY's typed 512-row
replay. The media cases used synthetic owner-untested sweep metadata, not a
functional engine test. The upstream post-Green fixture builder's nonzero-row
metadata was inconsistent and was recomputed explicitly; XRAY did not accept
the inconsistent input. The native CiMP snapshot has its own strict
`vfi_snap.py --rows` variant; it is not silently parsed as ffcalc's `ff_rows`
schema. Both CiMP variants and the historical text table are exposed through
the read-only `inspect-public-format` CLI, with exact commands in
[USAGE.md](../USAGE.md).
That differential uses the retained research-source checkout adjacent to this
public tree and skips in a standalone public clone without it. XRAY's policy
is an intentionally stricter subset of the pinned native validator: it also
refuses repeated chain/block records and checks the declared resource
prediction. Matching results on the tested synthetic selections do not imply
that every native-accepted JSON has the same acceptance result.

When a GA100PLN public key is supplied, the verifier captures its bounded
regular-file bytes once, verifies against a private copy, and reports the
SHA-256 of those same bytes. The original pathname is a source label only;
its later contents are not the key used by the verifier. Synthetic corruption
sweeps reject sampled GA100DMP envelope mutations and a one-bit (LSB)
mutation at every byte offset in a GA100PLN signed region. The final 64
signature bytes need an actual
public-key verification: structural parsing alone cannot authenticate them.

The GA100DMP/GA100PLN reader snapshots bytes-like caller input before
validation. `B0` re-emits that same captured snapshot, so a caller changing a
mutable buffer after the snapshot cannot turn a verified image into different
output. The parsed JSON summary is a `P` projection, with an explicit list of
raw payloads it omits: for example DMP's 256-byte `PCIC` section, long opaque
extensions, and the PLN signature bytes. `B0` therefore requires the original
binary bytes; rebuilding a signed PLN from its summary would not preserve its
signature. Unknown DMP extension tags use `tag:<eight hex digits>` as summary
keys, and both `unknown_section_tag_hex` and projection omissions retain
their exact four-byte identities. Tags differing only by trailing whitespace
can no longer overwrite each other or a known field. The DMP reader now
refuses impossible PCI slot values above 31.
It also checks the six duplicated sysfs vendor/device/subsystem/revision/class
values against the complete retained type-0 PCI config snapshot before a DMP
can bind to a PLN. The [fully rehashed synthetic regression](../R&D/research-evidence/ga100dmp-pci-internal-consistency-2026-12-10.md)
demonstrates that the old reader accepted contradictory copies. Agreement is
an internal consistency property, not authentication of the physical card or
the capture process.
A deterministic pairwise model checks the linear masked-`COND` conflict
algorithm. A synthetic PLN with steps at rows 500 and 511 proves that the
binary reader does not impose a fixed row-487 FF endpoint; it still labels
those records `ff-or-iff` and makes no burnability or allocation claim.
The signed producer report describes `APPEND_START=222` as its own parser's
row-range rule. XRAY's per-STEP `plane` label retains that convention for
compatibility but now marks `plane_assignment_verified=false`; GA100PLN has
no plane tag or official physical descriptor. The parser also reports
`runtime_condition_values_verified=false`. Internal consistency of masked
conditions is not a check of live register values.

## Current JSON and console compatibility

The original common-FF fixture used the older pins below. Its former synthetic
Danylo member had no native change ledger and was invalid; that B4 claim was
removed rather than retained as apparent five-way parity.
Additional December 10 tests now exercise ffcalc
`30f46ff663fe6d631a70b42d0399926aab06b943` against its native
`simulate` behavior for FF-plus-column plans and console
`5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` for its unchanged typed
plan dataclasses. The console's new `/api/hbm` output is telemetry, not a fuse
snapshot. The [dated reconciliation](UPSTREAM_RECONCILIATION_2026-12-10.md)
and [roadmap](ROADMAP_COMPLETION_2026-12-10.md) retain the wider producer-native
target-semantics gate beyond `B4` and the original binary-artifact gate.

| Producer | Revision used by the tests |
|---|---|
| `cmp170hx-ffcalc` | `2a438ba1a09ea310453a2f92233aabcc57a1c7e8` common FF; `30f46ff663fe6d631a70b42d0399926aab06b943` FF + columns |
| `pico-ga100vfi-console` | `2a07acca721723a2a29f0f014e54d250db41a9ee` common FF; `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` typed plan and HBM telemetry |
| `ga100-ff-tools` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| Danylo tool/bundle | 2026-11-21 validator with the retained 2026-11-17 bundle |
| xPatrik/CMPGlitch | retained `CMPGlitch.zip` source, not a Git commit |

`xray_format_ir.py` provides the conventional-FF compatibility IR. The
separate read-only `xray_console_compat.py` is intentional: flattening a
direct column, conventional FF append, IFF append and in-place IFF patch into
one `PlanRecord` would erase their different baselines, ordering and safety
conditions.

The hardware-inert standalone frontend is
`tools/170hx_console_compat.py`. It exposes only validation, reporting and
byte-identical B0 re-emission:

```bash
python3 tools/170hx_console_compat.py schema
python3 tools/170hx_console_compat.py snapshot snapshot.json \
  --output snapshot.report.json --reemit snapshot.preserved.json
python3 tools/170hx_console_compat.py plan plan.json --snapshot snapshot.json \
  --expected-post post-512.json --output plan.report.json
python3 tools/170hx_console_compat.py queue queue.json --variant api \
  --snapshot snapshot.json --expected-post post-512.json
python3 tools/170hx_console_compat.py queue localStorage.json \
  --variant localstorage --reemit localStorage.preserved.json
python3 tools/170hx_console_compat.py journal journal.jsonl \
  --output journal.report.json --reemit journal.preserved.jsonl
```

It creates reports/copies only when explicitly asked, refuses overwrites, and
has no GPU, MMIO, programming, semantic rewrite or execution command.

| Artifact | Implemented guarantee | Important limit |
|---|---|---|
| ffcalc snapshot/plan | Unknown JSON members and source bytes survive at `B0/B1`; all uncaptured rows remain unknown at `B2`; conventional FF replay reaches `B3`; the current three opt-in redundant column groups are also applied to the physical post image, which can reach `B4` only with a caller-supplied complete match and empty `incomplete`. A pinned 36-field registry separately checks declared target values and changed-bit record attributions | The current native ffcalc replay rejects any IFF-bit word in rows 222–487, including `0xffffffff`; XRAY refuses such plans rather than reporting false `B4` parity. Chain-1 RECONFIG blocks 24–28 remain inspect-only because native card-specific eligibility is not independently re-derived. Unknown, pending or misattributed declarations are named losses; a contradicted changed target is refused as a native simulation error. Physical `B4` and feature effects remain separate |
| xPatrik/CMPGlitch dump/plan | Unknowns/source survive; timeout rows remain unknown; conventional records are independently decoded/replayed; complete expected post can reach `B4` | The retained tool has no standalone strict plan-loader API; its native replay helper is exercised, and mode-specific targets remain a declared loss |
| ga100-ff-tools dump/plan | Native occupancy/fingerprint is independently recomputed; complete raw-only rows import at `B2`, while any occupied bit-5 word in rows 222–487 (including all-ones) withholds `B3` regardless of a matching generic replay claim. Plan mode/order, forbidden device-ID blocks, mode-specific coordinate and mask grammar, exact PCIe tuple sequence, contiguous rows and noop shape (including an existing chain-1 block-7 operand) are checked before complete-post `B4`. Declared SM/HBM and NVLink `expect_fields`, three `unchanged_fields`, `sets_bits`, and pinned PCIe expected-register literals are independently checked when supplied | Missing declarations remain explicit losses; native `load_rows()` also accepts sparse hand-transcribed rows completed by `blank_rows`, which XRAY refuses at physical `B2`. `B4` proves a caller-supplied physical post image, not defect-mask provenance, runtime register effects, feature effects or write eligibility |
| Danylo backup/plan | Pinned map hash and complete backup, exact selected fields/change coordinates, record masks, defect/identity invariants, independent replay and complete-post `B4`; retained real plan also passes native `validate_plan()` | The 2026-11-21 fixed policy and 80-GiB geometry ceiling are specimen/revision specific; native differential needs an external retained fixture; no physical feature or burn proof follows |
| Console typed `Snapshot` | Exact 512 MAIN and optional eight RIR words, dynamic physical/live IFF geometry, operand-aware IFF decoding, FF replay, `B0`–`B3` | Named option readouts are preserved but their hardware meaning is not re-proven by the codec |
| Console typed `Plan` | Four distinct planes, exact executor order, dynamic free interval, complete IFF suffix preservation, sequential multi-bit rows, complete primary/redundant column pairs, typed adjacent RCHK columns, RIR collision refusal when rows are supplied, exact paired P2P retarget and optional complete-post `B4` | Feature/target names are producer claims; live held-window and runtime rebuild gates are not serialized. A missing RIR image remains an explicit unresolved loss |
| Console localStorage queue | Exact `B0/B1`, including the current omission of JavaScript `undefined` members | Rows are unresolved; it cannot reach physical replay or `B4` |
| Console API queue | Direct/FF/IFF kinds, exact queue fingerprint, complete-baseline replay, typed known RCHK adjacency and optional `B4` | Rows 484–487 are only the current console macro format. Unknown direct fields remain explicitly untyped; the service's generic `column ^ 1` rule is not imported as authority |
| Console planner journal | Exact JSONL bytes, typed plan binding, ordered intent/durable-command/verification phases, blank-IFF-operand handling, ambiguity classification and complete-image digest | A journal records an attempted transaction; it does not authorize another one |

A [pinned CMPGlitch native-mode differential](../R&D/research-evidence/phase1-cmpglitch-native-mode-boundary-2026-12-12.md)
also checks its producer's `noop` and `unlock` branches on a complete
synthetic 512-row baseline. Invented modes and multi-record or non-C1/B7
`noop` plans can no longer earn a false `B4` native-format claim. The check
does not validate the full unlock policy or live card effects.

The current ffcalc target registry is pinned to 36 fields from its retained
`optionmap` implementation. XRAY independently extracts each declared target
from the replayed FF state and checks that every named burn attribution
intersects a changed bit in its declared field. Unknown field names, target
values still pending in the plan, and record attributions without a changed
bit become explicit losses. This overlap check is one-way: an omitted second
field can still be native-simulator accepted, so
`emitter_field_list_complete_verified=false` is reported. The pinned
simulator's non-opt-in collateral-field and four-word FBP-geometry refusals
are checked separately before native-plan compatibility is claimed.
A target that changed but still disagrees with its
declaration, or that remains wrong after its named record, is refused as a
native simulation contradiction. The retained native fixture checks matching,
contradicted and pending cases. These declaration checks do not raise a
physical `B4` image match into a feature-effect or hardware-authority claim.

All JSON codecs reject duplicate textual keys, booleans as integers, floats,
non-finite values, out-of-range words and missing complete plan baselines.
The [public JSON extension regression](../R&D/research-evidence/phase1-public-unknown-plan-members-2026-12-12.md)
also withholds decoded-state `B3` and physical `B4` from ffcalc, CMPGlitch,
ga100-ff-tools and CiMP plans with detected unknown top-level, operation-entry,
selected analysis/word-change or nested-baseline members, or a non-string
ga100-ff-tools source label.
Their source members remain losslessly retained and the specific unknown paths
are reported. A matching replay of known operations alone cannot prove that
an unrecognized member has no physical effect; this conservative boundary
does not imply that every extra member is an operation. Deeper dynamic
analysis maps and nested lists are not exhaustively schema-closed.
ffcalc's own numeric grammar accepts padded decimal and `0x` hex, and its
snapshot accepts equal-value logical row aliases while rejecting conflicting
values. An ffcalc snapshot may have no physical rows; all 512 then remain
unknown. A public FF dump's `blank_rows` list cannot manufacture an absent
raw row. No absent row or block is changed to zero.

The console typed codec models adjacent RCHK columns by field relation:

- TTU control/data: bits 21/20 on rows 2/3;
- ECC data/control: bits 28/29 on rows 6/7;
- DP data/control: bits 26/27 on rows 6/7;
- OpenGL data/undo: bits 18/19 on rows 6/7;
- VGX data/undo: bits 19/20 on rows 22/23;
- row-remapper bit 5 on rows 48/49 has no invented adjacent bit.

The GA100PLN reader now recognizes the six DP-control, OpenGL and VGX
row-specific relations from the pinned Console producer grammar too. It
reports that provenance separately from the retained TTU/ECC/remapper
signed-plan analysis. The resulting `typed_adjacent_rchk_complete` flag is a
**producer-format check**, not proof that the original correction-author
signed plan used these coordinates or that the physical columns have the
claimed effect. Synthetic positive and missing-neighbor cases are recorded
in the [dated RCHK regression](../R&D/research-evidence/phase1-rchk-console-adjacency-2026-12-12.md).
An [extra-column regression](../R&D/research-evidence/phase1-binary-corpus-rchk-extra-2026-12-12.md)
now withholds `typed_adjacent_rchk_complete` when an `RCHK` includes an
unknown protected column, even if all known pairs are present. The extra
coordinate remains visible and the signed plan is parsed for review.

## B4 differential result

The test suite constructs complete physical baselines, including an existing
IFF suffix. A one-block fixture and a newer seven-block fixture independently
compare producer-shaped ffcalc, xPatrik/CMPGlitch, ga100-ff-tools and console
plans. The seven-block case covers representative HBM, SM, the producer's exact
four-record PCIe sequence and NVLink **block values**, not independently proven
feature effects or native defect-target derivation. ga100-ff-tools uses three
separately validated mode plans against the same base; XRAY checks their
disjoint row union to obtain the final seven-block image without claiming that
the producer emits one compound plan. Danylo requires its own fixed policy
and complete change ledger, so an arbitrary common synthetic row plan is
refused. Its retained real plan has a separate native-versus-XRAY `B4` check.
Another self-contained fixture compares current ffcalc and console formats on
the same complete synthetic image after paired DP-control and ECC factory
columns. Both reach the same physical post words and refuse an incomplete
redundancy pair; the console also requires its typed adjacent RCHK columns.
This establishes a two-producer **format intersection**, not native-generated
same-target agreement, actual DP/ECC behavior or electrical safety.

A second [pinned FF-plus-column differential](../R&D/research-evidence/ffcalc-console-native-bundle-2026-12-10.md)
checks the pinned ffcalc `plan(..., only=['nvlink_disable'], column='all')`
generator's `burn`, `column`, `targets` and `incomplete` sections: one NVLink
FF record and six paired DP-control, ECC and
row-remapper column entries. Its native simulator reports no errors but four
PCIe targets remain pending. A source-shaped console typed plan and the
ffcalc plan replay to the same complete 512-row post image across the FF and
FPF planes, with the console's known adjacent RCHK columns. The optional
source check confirms the current console column allowlist, **not** that the
console's native `make_plan` would generate this compound plan. Removing RIR
bytes leaves a named collision-gate loss even though the physical image still
matches at `B4`. The common NVLink declared value is only a producer-format
intersection. No NVLink, FP64, ECC or remapper runtime effect, electrical
safety or write authority follows.

A [second pinned native-to-native differential](../R&D/research-evidence/ffcalc-console-two-native-generators-2026-12-10.md)
now invokes both producers' actual generators on one synthetic post-ECO
512-row baseline. ffcalc's native `plan()` and `simulate()` emit one FF record
and six DP/ECC/remapper column entries with no simulation error. The console's
native `Snapshot.validate()` and `make_plan()` independently emit the same
ordered physical deltas when `nvlink`, `sm_speed` and `ecc` are selected. XRAY
imports both native outputs to the same complete `B4` post image. Both
generators execute from temporary `git archive` exports of their pinned
commits, so a dirty local checkout cannot alter the test's source identity.
The console readouts in this fixture are algebraically derived from its synthetic rows;
this is generator/format agreement, not independent card observation or proof
that the two producers' feature names have identical runtime meaning. Four
ffcalc PCIe targets remain pending, and this result establishes no physical
effect, RIR safety on a real card or execution authority.

A separate [pinned PCIe native-generator differential](../R&D/research-evidence/phase1-native-pcie-intersection-2026-12-10.md)
compares ffcalc's selected bit-9/Gen4/boot targets with the console's native
`pcie` selection. Both independently emit the same three FF records at rows
241–243 and replay the same complete synthetic `B4` post image. ffcalc still
reports adjacent bit 1 as pending, so its declared target values remain
unverified. When bit 1 is also selected, ffcalc emits a different row-241
value; XRAY refuses to equate that broader plan with the console output. This
is a narrow physical-format intersection, not a proven Gen4 link outcome,
real-card RIR clearance or execution permission.

A second [pinned PCIe differential with CiMP's native exporter](../R&D/research-evidence/phase1-cimp-ffcalc-native-pcie-intersection-2026-12-12.md)
uses CiMP's synthetic 512-row snapshot and an explicit four-field bridge to
ffcalc. Both independent generators emit exactly rows 251–253 with the same
three FF words and replay the same complete `B4` physical image. ffcalc also
declares `disable_gen3_speed_bit1=0` without a corresponding operation;
native simulation leaves it pending and XRAY records that target loss.
Therefore the selected four-field intersection is exact, while the complete
declared target sets are not equivalent. The 21-test exact-source gate
includes this new no-skip comparison. Neither synthetic comparison proves
the PCIe link's physical behavior.

A [pinned HBM native-generator differential](../R&D/research-evidence/phase1-native-hbm-intersection-2026-12-10.md)
matches four FF records and all 512 post words from independently run ffcalc
and console generators. ffcalc's selected FBIO, FBPA, FBP and ROP/L2 targets
match replay; four unrelated PCIe declarations remain pending. The older
CMPGlitch generator reports `verified=true` under a narrower target table,
omits the ROP/L2 change and uses earlier blank holes. It therefore does not
produce the same HBM plan. The zero-defect synthetic input's calculated
96-GiB ceiling is not evidence that a physical card has the required
populated, healthy HBM geometry or that an irreversible operation is safe.

A [pinned SM native-generator differential](../R&D/research-evidence/phase1-native-sm-intersection-2026-12-10.md)
matches a one-TPC FF change and all 512 synthetic post words. ffcalc prints
128 SMs for the zero-defect fixture but also says `reconfig.read=false` and
has no observed `sm_now`; no physical core ceiling or per-SM health result
follows. Four unrelated PCIe declarations remain pending. The optional
source-native HBM and SM tests require the exact pinned upstream checkouts
outside this public tree and skip in a fresh clone until supplied.

A [global NVLink three-generator differential](../R&D/research-evidence/phase1-native-three-way-global-nvlink-2026-12-10.md)
matches one FF record and all 512 post words from pinned ffcalc, console and
ga100-ff-tools native generators. A retained 44,994-byte synthetic fixture
allows public-clone importer replay without those checkouts; an optional
exact-pin test regenerates and compares every normalized producer output.
It covers the global disable field only, not per-link mapping or link traffic.

A [media/MIG differential](../R&D/research-evidence/phase1-native-media-mig-intersections-2026-12-10.md)
does the same for SYS_PIPE, NVDEC and the unordered NVJPG/OFA pair from pinned
ffcalc and console generators. Its retained fixture supports public-clone
replay. ffcalc's status-key gate checks **presence**, not equality or
zero-defect provenance; all-ones disable masks can hide any physical defect
mask in a STATUS=OPT observation. No individual NVJPG/OFA bit attribution,
working engine or MIG lifecycle follows from the equal row images.

An [identity-route differential](../R&D/research-evidence/phase1-native-identity-route-divergence-2026-12-10.md)
matches ffcalc and console on the explicitly selected legacy
`DEVIDA/DEVIDB=20b5/20b5` pair. ffcalc's default A100 table instead emits
`20b5/20f5`, while an A-only selection leaves B at `20c2`. The three full
post images differ and crossed plan/image pairs are refused. A retained
fixture and exact-pin rerun make this distinction reproducible in a public
clone. None of the three routes is a qualified physical identity conversion
or a permission to flash a VBIOS.
Fixture-import tests can pass when optional pinned-generator tests skip on a
fresh clone or Python 3.9. A source-provenance claim therefore requires a
separate zero-skip run against the exact upstream pins; the fixture hash is
only an integrity check for bytes already retained in this tree.

A [native rate-select/DP differential](../R&D/research-evidence/phase1-native-speed-dp-intersection-2026-12-10.md)
adds two conventional FF selector records and rows 6/7 bit-27 adjacent
DP-control columns. Both pinned generators produce the same complete
synthetic 512-word post image, but this does not verify per-operation rates
or FP64 function. An [ECC/remapper policy matrix](../R&D/research-evidence/phase1-native-ecc-policy-divergence-2026-12-10.md)
adds the four-column `(0,0)` intersection and refusal cases for `(1,1)`
and mixed ECC grades. ffcalc separately accepts remapper-only on `(1,1)`;
the console ECC bundle refuses it and CiMP reports a failure there. XRAY
does not convert this divergent policy into an executable plan. The
[twenty-test source-native provenance gate](../tools/170hx_native_provenance.py)
requires every selected exact-pin test to run with zero skips and the exact
expected test IDs; an independent marker scan detects newly marked producer
tests omitted from the fixed list. Portable fixture replay is a separate
claim.

The [shadow-only FF-dump boundary](../R&D/research-evidence/phase1-shadow-only-provenance-boundary-2026-12-10.md)
was corrected after running two byte-identical pinned producers. Both omit
physical row members in shadow-only mode. XRAY now keeps a genuine rowless
shadow artifact at `B1`, refuses raw/decoded row members mislabeled as
shadow-only, and never turns failed physical row reads into known blank
targets. A shifted IFF boundary still prevents a physical append into an
occupied operand.
A [normalized-key adversarial regression](../R&D/research-evidence/phase1-logical-chain-alias-2026-12-10.md)
also closes a decoded-claim ambiguity in CMPGlitch/ga100-ff-tools dumps:
`"0x1"` and `"1"` are distinct JSON keys but the same logical chain, and
likewise for block keys. XRAY now refuses either alias pair before awarding
`B3`, including when the values happen to agree. A canonical single-key
dump still receives the same replay level.
The [inferred-option claim regression](../R&D/research-evidence/phase1-inferred-option-claim-boundary-2026-12-10.md)
checks recognized values against the pinned producers' 18-field extraction
map. Contradictions now refuse `B3`, while an unknown name preserves `B2`
without decoded credit. A separate shape flag and loss report distinguish
independent replay of the claims present (`B3`) from a complete native
18-field `inferred_ff_options` container. Neither result proves the physical
meaning of those source-defined bit ranges.

The current console also proposes chain-1 bits 380–391 as a **read-only
per-link NVLink mapping guard**. The [source audit](../R&D/research-evidence/phase1-nvlink-perlink-source-candidate-2026-12-10.md)
finds only nondiscriminating zero-valued retained cards, while ffcalc has no
per-link target and scrameta refuses bit 380 as unmapped. This is a
review-only coordinate candidate, not an accepted common producer target.
A [native console guard differential](../R&D/research-evidence/phase1-native-perlink-guard-2026-12-10.md)
confirms a synthetic nonzero `0x12a` when C1/B23 and B24 exist. The console
defaults an absent B24 to zero, whereas XRAY reports its nested candidate
incomplete and keeps the top-level field unlocated/null. This is a deliberate
missing-data boundary, not a physical field-map disagreement proved on silicon.
The [original-binary source search](../R&D/research-evidence/phase1-ga100dmp-original-source-gap-2026-12-10.md)
found no correction-author GA100DMP/GA100PLN/key pair or public collector;
v1 `IDV1` remains structurally parsed but algorithmically unverified.
A [larger archive and history search](../R&D/research-evidence/phase1-binary-corpus-rchk-extra-2026-12-12.md)
also found no original pair. One local Git history could not be enumerated,
so this is a bounded negative result rather than proof of global absence.

This common intersection is deliberately small:

| Intended change | ffcalc | xPatrik/CMPGlitch | ga100-ff-tools | Danylo | console typed |
|---|---:|---:|---:|---:|---:|
| Conventional FF append with complete base/post | `B4` | `B4` | `B4` per mode | `B4` only under pinned native policy; separate real fixture | `B4` |
| Direct conventional/FPF column | current ffcalc has typed opt-in FP64/ECC/remapper pairs; outside the common FF intersection | unrepresentable | unrepresentable | unrepresentable | typed |
| Dynamic IFF append | unrepresentable | unrepresentable | unrepresentable | unrepresentable | typed |
| In-place allowlisted IFF patch | unrepresentable | unrepresentable | unrepresentable | unrepresentable | typed |
| Typed adjacent RCHK condition | unrepresentable | unrepresentable | unrepresentable | unrepresentable | typed known fields only |

“Unrepresentable” is not silently projected into an FF record. A valid common
row delta also does not prove that differently named producer feature targets
are semantically identical; each codec retains that as a loss unless an
independent target registry is supplied.

The generic FF replay now stops at the first physical IFF command and consumes
no IFF operand as an FF record. Plan rows at or beyond that captured boundary
are refused. Constants `222..487` remain the named public producers' declared
intervals only; the console typed path derives its usable endpoint from the
complete image and live descriptor.

Current ffcalc adds an ordered `column` array with single-bit before/after
deltas for FP64 control (rows 6/7 bit 27), ECC enable (rows 6/7 bit 28) and row
remapper (rows 48/49 bit 5). XRAY independently checks the static group/name/
coordinate, complete redundant pair, source baseline, sequential row state,
DP/ECC guard and complete post image. It refuses a half pair, stale entry or
unknown group. This proves format replay against a synthetic native-simulated
vector only. A nonempty producer `incomplete` marker is retained as a loss and
prevents `B4`, since an omitted family can make `sim` pass a short plan. The
`identity_binding` verdict is true only when both UUID and fingerprint are
present and equal to the baseline; absent identifiers remain an explicit loss.
The physical FF model permits later same-block supersession, but the **ffcalc
native plan parser rejects repeated chain/block entries** because its own
simulator checks every `old` against the original baseline. The independent
physical replay rule is not mislabelled as native-plan acceptance.

## Signed-plan use

`inspect-ga100-artifact` verifies a GA100PLN directly. `plan` and `full-dump`
can bind an exact public key to each binary reference:

```bash
python3 170HX-XRAY.py plan capture.json \
  --reference-plan plan.ga100pln \
  --reference-plan-public-key plan.ga100pln=reviewer-public.pem \
  --require-valid-reference-signatures \
  --output plan-review.json
```

Even on success, the imported reference has
`imported_as_authority=false` and `used_to_construct_operations=false`.

Bind a collector image to a signed plan independently:

```bash
python3 170HX-XRAY.py bind-ga100-plan capture.ga100dmp plan.ga100pln \
  --public-key reviewer-public.pem --require-valid-signature \
  --output binding.json
```

This requires a v2 DMP IDV2 and byte-semantic equality of all 512 BASE words.
Because GA100PLN CARD does not carry a BDF, this binds a state image to the
selected capture, not the signer's intent to a unique physical die. A DMP
containing two cards with the same IDV2 requires BDF or index selection; an
IDV2-only selector correctly refuses the ambiguity.
The binding also gives a separate `condition_snapshot_comparison` for `REGB`
and `REGA`: each masked predicate is `MATCH`, `MISMATCH`, or `NOT_CAPTURED`,
and the aggregate is `NO_CONDITIONS`, `INCOMPLETE`, `MISMATCH`,
`MISMATCH_AND_INCOMPLETE`, or `MATCH`.
An absent address is never inferred to read zero. Both snapshots are
historical, potentially from a different runtime state than the planned
held window, so even `MATCH` leaves `execution_preconditions_verified=false`.
The synthetic [masked-snapshot regression](../R&D/research-evidence/ga100pln-cond-snapshot-2026-12-10.md)
documents the exact test boundary.

## XRAYCIB1 Python/C map-key boundary

The binary cold-intent map grammar refuses embedded NUL bytes in keys, at
both Python encode and decode. The C structural scanner already refused
them. Before this correction, a nested `target.card.availability` key
containing NUL was accepted by Python and rejected by C even when the source,
fixed-core and envelope hashes were rebuilt correctly. A [five-kind synthetic
regression](../R&D/research-evidence/phase2-cib1-nul-key-parity-2026-12-12.md)
now checks matching refusal for FF, FPF, IFF prefix, IFF retarget and IFF
empty initialization. This is a bounded wire verdict, not full v3 semantic
parity, trusted plan admission or execution authority.
A [seeded nested string/key differential](../R&D/research-evidence/phase2-cib1-nested-string-key-differential-2026-12-12.md)
then checked 835 fully rehashed artifacts over the same five kinds. It
covered ASCII control and boundary keys, Unicode and 4,096-byte values,
64-key maps, wire depth 20 and paired expected-identity maps. Both parsers
accepted 825 and refused 10, with zero disagreements in this finite corpus.

## Byte-preserving re-emission

Binary and directory B0 commands do not provide editors. That is deliberate:
changing any signed plan byte invalidates its signature, and reconstructing a
backup from unrelated rows would invent authority-bearing metadata.

```bash
python3 170HX-XRAY.py reemit-ga100-artifact plan.ga100pln \
  --public-key reviewer-public.pem --require-valid-signature \
  --output preserved.ga100pln --report preserved.report.json

python3 170HX-XRAY.py inspect-dstoro-bundle backup-dir --output inspection.json
python3 170HX-XRAY.py reemit-dstoro-bundle backup-dir preserved-backup \
  --output preserved-backup.report.json
```

## Remaining compatibility work

- Typed console inspection is available through the standalone read-only
  frontend above. It is intentionally not duplicated in the busy main CLI
  dispatcher; this is not a claim that all Phase-1 producer formats or
  physical semantics are complete.
- No correction-author native GA100DMP/GA100PLN file/public-key pair was
  supplied. A [bounded local corpus audit](../R&D/research-evidence/ga100-native-corpus-audit-2026-12-10.md)
  found none in its searched standalone files and archive members. Original
  byte/signature parity and those historical execution claims remain untested.
- Cross-producer `B4` is proven only for the four-producer conventional FF
  intersection, with ga100-ff-tools represented as separate mode plans.
  Danylo's strict-policy `B4` is separately established on its retained real
  plan; the former synthetic five-way claim was withdrawn.
  Direct columns and IFF remain outside this common FF intersection; the
  three FF-only producers cannot represent them, while current ffcalc has
  its own limited typed column extension. Topology/HBM, PCIe and NVLink still
  need real producer-native fixtures whose target registries describe the
  same intended state.
- The earlier ffcalc FF-plus-column fixture reaches ffcalc-native `B4`
  and shares a complete physical post image with a separately constructed
  console typed plan. A separate pinned synthetic test now also shows both
  native generators producing the same physical FF-plus-FPF delta, without
  qualifying a physical feature. The new
  console HBM endpoint is read telemetry using FBPA `DATA`; it is not imported
  as a passive fuse snapshot or used to expand a write plan.
- The pinned ffcalc replay rejects any IFF-bit row in its complete FF interval;
  a synthetic IFF command and an all-ones word both make native replay fail.
  XRAY's shared replay has different boundary handling for other producers,
  so the ffcalc plan importer now enforces this producer-specific gate before
  any `B3` or `B4` claim. The [dated differential evidence](../R&D/research-evidence/ffcalc-native-iff-boundary-2026-12-10.md)
  records the exact source revision and regression.
- The pinned `ga100-ff-tools` producer emits four fixed mode/order pairs and
  assigns each nonempty mode plan consecutive rows. The prior codec could
  label a synthetic `mode="bogus", order=777` plan `B4` if its physical post
  matched. It now rejects non-native mode/order, empty, gapped and false-noop
  plans, including a noop whose chain-1 block 7 does not exist in the baseline.
  It also rejects forbidden device-ID blocks 2/37–38, non-native
  SM/HBM or NVLink coordinates, out-of-field bits and altered PCIe tuples.
  Its native loader accepts a hand-transcribed raw-only dump with no per-row
  `record` objects; XRAY imports that subset at `B2` when every raw row is
  present and requires both a
  complete decoded claim and native occupancy before `B3`. In particular,
  native occupancy refuses a bit-5 word or all-ones in rows 222–487, even
  when XRAY's generic IFF-stop replay agrees with an empty chain claim.
  Native `load_rows()` also fills omitted rows from `blank_rows`, but XRAY
  does not treat an asserted blank as a physically captured zero. Such a
  sparse hand-transcribed dump is preserved outside the typed physical
  importer until its missing raw rows are independently captured.
  The parser now independently extracts each declared SM/HBM or NVLink field
  from the planned chain post-state and each declared unchanged field from the
  baseline. It refuses contradictions, unknown field names, mismatched
  `sets_bits`, and altered PCIe expected-register literals. Missing
  declarations remain named losses, and a matching declaration remains
  self-reported: no defect-register source or runtime register outcome is
  authenticated. Equivalent integer or differently padded hex declarations
  retain semantic replay and physical `B4` but set
  `native_declared_encoding_verified=false` with a named loss; the pinned
  producer emits `0x%X` for field declarations and `0x%04X` for bit-set
  notices. This flag covers those declarations only, not the full emitter
  JSON shape of record values, notes or source paths. A pinned native
  `derive()` differential emits the same two
  synthetic SM/HBM and NVLink plans, including all 14 SM/HBM field labels,
  three unchanged labels and bit-set notices. The
  [dated declared-field comparison](../R&D/research-evidence/ga100-ff-tools-declared-fields-2026-12-10.md)
  records the exact source pin and test scope.
  The [dated native-code
  comparison](../R&D/research-evidence/ga100-ff-tools-mode-raw-2026-12-10.md)
  records exact source references and tests.
- A separate fixture feeds a synthetic Chain-1 block-24 RECONFIG record to
  pinned ffcalc `30f46ff` and XRAY. Native `simulate` refuses it because the
  snapshot lacks the per-GPC RECONFIG readouts. XRAY can still show the exact
  caller-supplied physical post image, but withholds `B4` and records an
  explicit unsupported-grammar loss for every Chain-1 block 24–28 record.
  The remaining work is an independent card-specific mask derivation and
  producer-native differential on complete real readouts.
- The current web queue accepts arbitrary direct columns and uses generic
  adjacency internally. XRAY preserves such queue bytes, but cannot upgrade
  an unknown field to typed RCHK or execution eligibility.

Until a codec's producer validator and complete-baseline replay pass, its
corresponding output remains `P`, regardless of filename or JSON shape.

## December 20 CiMP producer-policy boundary

A synthetic plan generated by CiMP `d7a2332` with 21 FF records and six
factory-column entries round-trips through XRAY's CiMP importer at `B3`, and
at `B4` when given an independently reconstructed complete post image. The
physical rows and group/order grammar did not change from the prior pinned
CiMP format. The importer now adds
`cimp_d7a2332_column_policy_compatible` and an exact list of column-policy
refusals. They compare the baseline rows and selected groups with CiMP's
December 16 ECC, remapper, FP64 and OpenGL column preflight. They are
**source-policy diagnostics**: older byte-identical artifacts still import
for review even if current CiMP would refuse to produce them, and `B4`
continues to mean only complete physical post-image equality.

CiMP's own checker also validates every FF `fields` label against the changed
bits. XRAY still preserves those strings without proving them;
`producer_targets_verified=false` and `native_producer_policy_verified=false`
remain. A synthetic label mutation is accepted as physical `B3` by XRAY but
rejected by CiMP. That is a documented producer-policy parity gap, not an
authorization gap: imported plans cannot execute. See the [dated source
review](../R&D/research-evidence/upstream-refresh-2026-12-20.md).
