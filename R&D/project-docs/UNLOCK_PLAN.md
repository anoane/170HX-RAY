<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# 170HX-XRAY unlock-plan contract

<!-- XRAY-PLAN-CONTRACT-SHA256: ea7656cb7335a1d87d0f914bbd01f7ee1d1203b346052f04ddc564225111317e -->

This document is the code-level contract for XRAY planning. It describes what
the software actually represents, which coordinates it uses, which ordering it
enforces, which formats preserve plan semantics, and which research targets are
still deliberately non-executable. It is not a generic fuse-burning guide and
does not turn an offline candidate into hardware authorization.

The digest above is recomputed by `tests/test_unlock_plan_doc.py` from the
frontend goal/catalog tables, candidate profiles and formats, compiler
allowlists, and the backend's independent runtime allowlists. A code change to
any of those objects must update this document and digest together.
The appendix also binds every auxiliary 10 GB coordinate and the complete
`xray_cimp_tengb_format.py` implementation hash, so its parser, target and
sequence logic cannot drift without changing this document.

The December 29 source refresh adds complete-image raw primary/redundant
column-pair review for the 10 GB CiMP model. ECC, FP64 and row-remapper
pair mismatches block XRAY's finished-state review; no column target or 8 GB
burn sequence changed. An interrupted experimental append is conservatively
quarantined until independent review, and its journal cannot establish the
physical row state by itself. See the [dated source audit](R&D/research-evidence/upstream-refresh-2026-12-29.md).

## Status vocabulary and exact counts

The December 26 auxiliary `cimp-10g-review` model is implemented in
`xray_cimp_tengb_format.py`, with source-derived target coordinates and
keep-CMP/A100-40GB routes. It preserves defects and manual exclusions, represents
missing registers explicitly, and emits no allocated burn operations. This is
distinct from the seven existing 8 GB sealed classes in the contract below.
`inspect-public-format` independently replays the native 10 GB FF/column plans;
byte/POST parity does not qualify the source's physical semantics or authorize
execution. Its newer all-column post-A100 Pass-2 gate supersedes its stale
standard-CMP/FP64 docstring. The new InfoROM review checks version-bounded EEN/IMG
metadata and physical ECC enable/control prerequisites; it has no flash path.

- **Observation goal**: a `170HX-XRAY.py plan` checklist. It emits no physical
  operations.
- **Candidate profile**: an offline, specimen-bound model from
  `tools/170hx_candidate_plan.py`. Every candidate artifact has
  `execution_authorized=false` and `executable=false`, even when it contains
  encoded append operations.
- **Review-only profile**: a first-class candidate entry with exactly zero
  physical operations. It records an unresolved plane, coordinate, value, or
  hardware-population question without inventing a recipe.
- **Manifest-eligible profile**: one of the compiler's seven exact profile
  allowlists. Eligibility means only that a sealed experimental manifest can be
  compiled after all exact-current checks; it is not electrical qualification
  or permission to burn.
- **Runtime-eligible profile**: the same seven profiles independently repeated
  by the backend. The runtime does not trust the compiler's table.
- **Unsupported**: no defensible physical target exists. No output format or
  confirmation prompt upgrades an unsupported target.

Current inventory: 11 observation goals, 26 candidate profiles, fourteen of them
zero-operation review-only profiles, and seven compiler/runtime-eligible
profiles. The frontend is version `4.10.0`; the candidate planner is version
`0.6.3`, the compiler is version `0.6.1`, and the backend is version `1.1.2`. Its allowlist
reduction is a safety policy and changes its source hash even though the backend
ID remains `ga100-vfi-ff-append-v1`. The current sealed schema is
`170hx-xray-otp-sealed-manifest-v3`; v2 is retired rather than silently
reinterpreted.

Console 2.1.1 adds a categorical import and dispatch floor: rows 0/1 are
never physical targets; an FF word with bit 5 set is refused; IFF WRITE_DW
headers targeting `0x823824` or `0x823808` are refused. XRAY applies this to
typed console plans, both queue imports, and the experimental typed OTP
dispatch. A direct option-column bit 5 remains permitted only through its
separate paired-field allowlist. These checks do not enlarge the seven
manifest/runtime profiles and do not authorize any remaining word.

## Three planning layers

| Layer | Entry point | Result | Can contain physical rows? | Can authorize hardware? |
|---|---|---|---:|---:|
| Goal/checklist | `170HX-XRAY.py plan` | evidence, unknowns and checks | No | No |
| Candidate planner | `tools/170hx_candidate_plan.py` | complete old/new 512-row MAIN images, eight-word RIR preservation, prefix replay and recovery model | Yes, but always non-executable | No |
| Sealed append compiler/runtime | `tools/170hx_vfi_append_manifest.py` and `otp_vfi_append.py` | independently allowlisted blank-FF append manifest and receipt | Yes, for seven profiles only | Not by compilation alone |

These layers must not be described as interchangeable. In particular, the
presence of a field in the frontend catalog, a row dump, or a candidate profile
does not imply that the v3 compiler accepts it.

The current capture certificate records two complete passes serialized inside
one helper ioctl transaction. It must explicitly bind
`two_passes_in_one_helper_serialized_ioctl_transaction=true` and
`hardware_atomic_snapshot=false`; helper serialization is not a hardware-atomic
snapshot. After arming, the two complete 512-row images must exactly equal the
held-state image, including the FF prefix, IFF header/payload and tail. The live
transport still uses userspace `resource0` mmap, so its ownership sentinel,
resource-inode binding and immediate pre-command re-attestation narrow but do
not atomically close the PCI bind/remove TOCTOU. The offline
`inert-then-arm-experimental-trace-only` two-pulse model is not an executable
strategy and cannot reach authorization or live command issue.

## Input and output formats

### Row observations

The frontend dump importer accepts `auto`, `json`, `jsonl`, `indexed-text`,
`raw-u32le`, and strict `ga100dmp`. The row exporter supports `xray-json`, `xray-jsonl`,
`indexed-text`, `raw-u32le`, `ffcalc-json`, `xpatrik-json`,
`ga100-fuse-re-json`, `dstoro-projection-json`, and `dstoro-jsonl`.

Those formats describe observations or row projections. The public-shaped
formats can lose structure, provenance, IFF/RIR boundaries, or certainty. They
are not semantic fuse-plan formats and are never accepted as burn authority.

### Public binary artifacts

`inspect-ga100-artifact` independently parses GA100DMP v1/v2 and GA100PLN v2.
GA100DMP requires hash-valid nested frames, complete META/CARD/DONE counts, the
full register address set, two equal 512-row MAIN images and matching IDV2; v1
also requires two equal eight-word RIR images. It can enter the observation
conversion pipeline, but not candidate/current-card certification.

GA100PLN requires exact `IDV2`, `BASE`, `RCHK`, `COND`, `STEP` and `POST`
sections. XRAY recomputes IDV2, replays each ordered strict 0→1 addition,
recomputes POST, rejects conflicting masked conditions, requires every direct
delta column in RCHK, and separately checks typed control/undo adjacency. TTU
uses rows 2/3 bits 20/21 and ECC uses rows 6/7 bits 28/29; no generic
neighboring-bit rule is allowed, and row-remapper bit 5 has no asserted
adjacent column.

An optional public PEM verifies the detached 64-byte Ed25519 signature over the
exact header and payload. Signature validity authenticates those bytes to that
key only. It never sets plan correctness, independent review, authorization,
current-card eligibility or execution eligibility. `--reference-plan` can
replay the structure without a key, records the signature as unverified, and
never imports operations. An exact `--reference-plan-public-key PLAN=PEM`
binding verifies the signature in the normal `plan`/`full-dump` path without
changing that authority boundary.

`bind-ga100-plan` additionally requires the plan IDV2 and every one of its 512
BASE words to match the selected strict GA100DMP card. `reemit-ga100-artifact`
is B0-only: it validates and copies unchanged bytes, and cannot retain an old
signature after any rewrite.

Public JSON compatibility uses explicit B0/B1/B2/B3/B4/P levels. Baseline-bound
record replay can establish B3 for current ffcalc, CMPGlitch, ga100-ff-tools
and Danylo shapes. B4 requires a separately supplied complete expected post
image; target names, valid encodings and producer signatures are insufficient.
The Danylo directory verifier also checks manifest closure and both full MAIN
passes rather than treating `backup.json` alone as a complete producer bundle.

### Candidate-plan inputs

The candidate planner has two distinct input roles:

- Physical MAIN/RIR: `auto` or `xray-native-level3-json` only. The validator
  requires a native certified transaction, supported helper ABI, complete row
  counts, restored controller/address/debug state, full-domain identity and
  coherent transaction counters.
- Separate live register context: `auto` or `xray-level2-json` only.
  `--same-capture-context` instead binds stable ordinary registers from the same
  native Level-3 artifact; supplying `--live-input-format` in that mode is an
  error.

Format declarations are enforced against the immutable on-disk schema and tool
identity before compatibility normalization. `auto` may detect and explicitly
record `legacy-ray-native-level3-json` or `legacy-ray-level2-json`, including
`legacy_normalization_applied=true`; an explicit current-format label rejects
those legacy envelopes. Every physical/live source binding records its declared
and detected format. The flags are therefore validation constraints, not
decorative CLI metadata.

There is intentionally no candidate-plan input adapter for FFCalc, xPatrik,
`ga100-fuse-re`, dstoro projections, arbitrary JSONL, indexed text, or raw row
bytes. Those containers do not carry the exact transaction and register
binding required by the planner.

### Candidate-plan outputs

`--output-format` accepts four lossless representations of the same semantic
document:

| Label | Representation | Round-trip rule |
|---|---|---|
| `json` | sorted, indented UTF-8 JSON plus newline | decodes to the complete plan object |
| `jsonl` | exactly one canonical JSON object and newline | more than one record is rejected |
| `text` | human header plus a marked, complete JSON object | missing markers and duplicate keys are rejected |
| `canonical-json-bin` | canonical ASCII JSON bytes, no newline | **not** an OTP image, row image or command stream |

JSON remains the default for backward compatibility. `--export-all-dir`
creates all four files with create-only semantics, mode `0600`, in a real
non-symlink directory forced to mode `0700`. Every format is round-trip tested
for semantic parity.

The built-in checklist planner and sealed manifest compiler still emit JSON.
There is no honest representation of a semantic plan in `ffcalc-json`,
`xpatrik-json`, `ga100-fuse-re-json`, or dstoro row formats, so XRAY does not
pretend otherwise.

## Frontend observation goals

| Goal ID | What the goal does | What it does not establish |
|---|---|---|
| `persistent_dsov0` | Tracks DSOV/EN_SW/reset-domain observations | cold persistence or a permanent bypass mechanism |
| `fuse_write_eligibility` | Classifies observed controller, privilege and program gates | electrical readiness or exclusive ownership |
| `80gb_hbm` | Checks per-die FBP/FBPA/FBIO/ROP-L2 closure | a universal 80-GiB target |
| `more_sms` | Checks GPC/TPC/PES/ROP-L2 topology | post-VBIOS software floorsweep policy or silicon health |
| `pcie_gen4_x16` | Inventories speed and lane gates | signal integrity, equalization or a universal MAGIC_D word |
| `nvlink` | Inventories global and per-link option/defect/status | a physical per-link fuse map or board links |
| `ecc` | Inventories ECC enable/control and runtime domains | a complete conventional-fuse recipe |
| `mig` | Inventories SYS_PIPE/GPC/memory/firmware dependencies | complete MIG sufficiency |
| `nvdec_nvjpg` | Inventories NVDEC, NVJPG, OFA and NVENC evidence, including NVENC option/CP/control/defect/status plus PTOP instance count | individual bits 146/371 attribution or NVENC population; PTOP count is inventory only |
| `a100_identity_vbios` | Records both device-ID fields, the selected identity hypothesis, signed ROM and recovery | that equal ID fields match a native A100 pair or that an A100 ROM unlocks CMP speed/floorsweep policy |
| `oc_frequencies` | Inventories bins, Vmin, clocks and speed selectors | portable or reliability-qualified permanent targets |

The selectable planning models `evidence-only`, `public-model`,
`cross-checked-theory`, and `compare` affect explanation and comparison, not
execution eligibility.

## Exact-current arithmetic and invariants

### HBM ceiling

For the qualified CMP `20c2/1585` 8-GiB-per-FBP population:

```text
usable_fbps = 12 - popcount(FBP_DEFECTIVE & 0x0fff)
defect_preserving_hbm_gib = usable_fbps * 8
```

The result is admitted only when the 24-bit FBPA, FBIO and ROP/L2 defect planes
match the two-bits-per-FBP expansion and the decoder's HALF_FBPA/density
invariants. The exact supported classes for this package are 64, 80 and 96 GiB.
An A100 `20b5` device ID alone does not distinguish package density; converted
or native A100 input needs an explicit specimen-qualified density.

This is the **defect-preserving permanent candidate**, not an absolute bound
on a reversible experiment. A [December 6 owner report](https://cmp.wiki/wiki/Fuses_and_floorsweep_maps)
describes one `0x852` defect-marked card reaching 80 GiB after volatile SW-IFF
overrode both disable and defective HBM fields, followed by FLR and extensive
memory testing. The raw capture is not independently retained here. XRAY does
not promote that override to an OTP target or claim that all `0x852` dies are
healthy. It should be investigated as a separate, restorable SW-IFF hypothesis.

A later [December 15 field-report audit](R&D/research-evidence/upstream-and-field-refresh-2026-12-15.md)
records a claimed **post-cold** 80-GiB result on a die said to retain
`FBP_DEFECTIVE=0x852` after `DISABLE`-only FF records. If its same-die raw
captures are confirmed, the defect mask is not an absolute physical capacity
bound under every sensing path. This formula remains XRAY's conservative
**permanent plan policy** until full pre/post/cold images, transaction logs,
memory-health evidence and an independent repeat establish a safe exception.
No executable target below a defect mask follows from the prose report.

The paired-bit expansion above maps each FBP to its two FBPA/FBIO/ROP-L2
subpartitions. It does **not** establish physical crossbar-pair routing. A
[December 8 card report](https://cmp.wiki/wiki/Voltage-glitch_unlock_(GA100VFI))
warns against activating one member of reported FBP pairs `(0,3)`, `(2,5)`,
`(7,8)` and `(9,10)` without a volatile topology trial. Those pairs are
specimen-reported and incomplete as a global map. XRAY now surfaces the
distinction in its HBM projection limitations, while retaining the existing
defect-preserving arithmetic and exact companion-plane checks.

### SM ceiling

```text
for each GPC n, iterate to a fixed point:
  normalized_tpc_defect[n] = raw_tpc_defect[n]
                             OR expand_3_3_2(raw_pes_defect[n])
                             OR (0xff if raw_gpc_defect[n] else 0)
  a fully disabled 3/3/2 TPC group closes its PES parent
  all three PES groups or all eight TPCs close the GPC parent

defect_preserving_sm =
  sum(8 - popcount(normalized_tpc_defect[n]) for n in 0..7) * 2
```

The fixed-point parent/child closure means a PES defect is never ignored and a
disabled descendant group cannot leave an impossible enabled parent. The
planner also requires the shared ROP/L2 dependency. The architecture maximum
is 128 SMs. This is a defect-preserving
topology ceiling, not a health guarantee. A100 VBIOS/GSP policy or a driver/EFI
floorsweep may still expose fewer SMs, so software follow-up must remain within
that ceiling and be measured after each identity/ROM stage.
The read-side report now withholds a numeric specimen SM ceiling unless its
GPC/PES/TPC defect, disable and effective witnesses close coherently. A
captured defect mask outside either disable or effective status is an
invariant violation; the planner already refuses such a candidate. Missing
RECONFIG readings leave current boot-policy counts unknown while preserving
a separately witnessed defect ceiling. See the
[bounded parent-closure regression](R&D/research-evidence/phase6-sm-pes-parent-closure-2026-12-10.md).

### Target rules

- A `disable_mask` target is the normalized topology target when available;
  otherwise it is the same die's direct defect mask, width-masked.
- The NVJPG/OFA paired candidates target zero only when both direct defect bits
  are zero. Either defect bit causes a hard refusal because individual
  attribution is unknown.
- The legacy `specimen-a100-20b5-identity` profile targets both fields at
  `0x20b5` for artifact compatibility. This numeric pair is not equivalent to
  the comparative native A100 PCIe 80-GB `A=0x20b5/B=0x20f5` report. The
  A-only and reported native-table alternatives are zero-operation review
  profiles, with no row targets or compiler/runtime authority.
- The four isolated PCIe gate bits target zero.
- Raw whole-word targets are admitted only by the offline profiles that declare
  exact expected old values. They are not in the v3 execution allowlist.

### FF record and allocation rules

An FF record is encoded as:

```text
word = (logical_data_16 << 16) | (logical_block_10 << 6) | chain_5
```

Chain zero, chain 31+, block 1024+, data wider than 16 bits, or a word colliding
with the IFF type bit is rejected. The shared physical scan uses empirical
`S=222` and physical end `E=511`; these are not an official descriptor. For
each specimen, `B` is the measured first active IFF record and `F` is the first
row after the last occupied/spent FF row below `B`. `gap=B-F` is observed
capacity, not blanket authorization.

Operations allocate first-fit contiguous blank MAIN rows from measured `F`, stay
below `B`, quarantine row 487, and preserve at least sixteen unquarantined rows
after append-only recovery records. There are no canary/no-op records. Every
prefix is replayed as a complete 512-row MAIN image and must remain structurally and
GA100-semantically valid, preserve the active IFF signature, preserve all
undeclared bits, and keep the separate eight-u32 RIR vector byte-identical.

Recovery means appending a later record that restores the old logical block.
It does not erase OTP and is not guaranteed reachable after an unbootable
prefix.

### Finite per-card row budget

The candidate does **not** substitute a fixed public row range for a card's
available space. It derives `F` and `B` from two equal complete MAIN passes,
keeps the active IFF suffix and RIR separate, and never reuses a zero hole
before the last occupied FF row. Under the current sealed append policy,
row 487 is quarantined and live operations compare only rows 0–487; thus the
highest usable append row is `min(B-1, 486)`. Every selected row and the
append-only recovery rows must be physically zero. A candidate with too few
rows fails closed or records a reserve blocker; the compiler/runtime must
independently reject an insufficient contiguous stable reserve.

The current minimum is the complete operation sequence, one reserved logical
recovery record for each changed `(chain, block)`, and **sixteen additional
contiguous appendable rows**. This is a conservative software policy, not an
official GA100 capacity specification. A successful single-epoch budget says
nothing about later epochs: topology, PCIe and identity profiles are siblings
computed from one baseline, not a cumulative promise. Each later epoch needs
a fresh cold MAIN/RIR capture, a new `F`/`B`, a recomputed plan and a new
reserve proof before its own review. Imported public plans and signed
`GA100PLN` comparisons may reproduce a POST image without satisfying this
reserve and never become write-eligible from format parity alone.
The [twelve-card historical row-budget audit](R&D/research-evidence/row-budget-audit-2026-12-27.md)
shows why the budget must be per card and distinguishes MAIN-only observations
from native MAIN+RIR evidence.

## Complete catalog-to-plan audit

This is the human review surface for every entry in the live
`LOGICAL_FIELD_CATALOG`, including entries that intentionally generate no
operation. The frontend never authorizes planning from this table: all 36
catalog entries have `planning_allowed=false`. The companion candidate planner
duplicates a subset of coordinates and checks them against the catalog; the v3
compiler and runtime then independently pin a still smaller subset. A catalog
coordinate, a candidate operation, manifest eligibility and authorization are
four different statements.

| Field | Coordinate and certainty | Exact target rule and reason | Current plan disposition |
|---|---|---|---|
| `OPT_FBIO_DISABLE` | C1 bits 83–106, 24 bits, 95% | Normalized/direct `FBIO_DEFECTIVE`; prepare memory I/O before exposing FBPs | Candidate; eligible in HBM/common-topology profiles |
| `OPT_FBPA_DISABLE` | C1 bits 107–130, 24 bits, 95% | Normalized/direct `FBPA_DEFECTIVE`; prepare partition agents before exposing FBPs | Candidate; eligible in HBM/common-topology profiles |
| `OPT_GPC_DISABLE` | C1 bits 131–138, 8 bits, 97% | Fixed-point normalized/direct `GPC_DEFECTIVE`; parent activation occurs after TPC/PES prerequisites | Candidate; eligible in SM/common-topology profiles |
| `OPT_PES_DISABLE` | C1 bits 251–274, 24 bits, 91% | Fixed-point 3/3/2 PES closure; a fully disabled child group closes its parent | Candidate; eligible in SM/common-topology profiles |
| `OPT_FBP_DISABLE` | C1 bits 307–318, 12 bits, 98% | Normalized/direct `FBP_DEFECTIVE`; activate only after FBIO/FBPA/ROP-L2 prerequisites | Candidate; eligible in HBM/common-topology profiles |
| `OPT_ROP_L2_DISABLE` | C1 bits 319–342, 24 bits, 95% | Normalized/direct `ROP_L2_DEFECTIVE`; shared HBM and compute dependency | Candidate; eligible in HBM, SM and common-topology profiles |
| `OPT_NVLINK_DISABLE` | C1 bits 368–370, 3 bits, 94% | Direct `NVLINK_DEFECTIVE` projection for global IOCTRL groups only | Offline `specimen-nvlink-global` crosscheck; compiler/runtime reject it |
| `OPT_SYS_PIPE_DISABLE` | C1 bits 372–379, 8 bits, 94% | Direct `SYS_PIPE_DEFECTIVE`; reported prerequisite but not complete MIG proof | Experimental candidate; eligible only in SYS_PIPE/media profiles |
| `OPT_PCIE_DEVIDA` | C2 bits 593–608, 16 bits, 98% | Legacy profile target `0x20b5`; A-only and comparative native-table branches are review-only | Candidate only in the legacy paired profile |
| `OPT_PCIE_DEVIDB` | C2 bits 609–624, 16 bits, 96% | Legacy profile target `0x20b5`; comparative native-A100 table reports `0x20f5` | Candidate only in the legacy paired profile |
| `OPT_DISABLE_GEN3_SPEED` | C2 block 39 bit 9, 99% | Clear bit 9 only; the 2026-11-19 isolated cold result falsified the older bit-1 interpretation | Candidate; eligible in isolated-PCIe profile |
| `PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE` | C2 block 47 bit 3/direct MAGIC_D bit 25, 97% | Clear the isolated Gen4-disable declaration without importing a whole-word guess | Candidate; eligible in isolated-PCIe profile |
| `OPT_PCIE_BOOT_GEN23_DISABLE` | C2 block 49 bit 6, 96% | Clear this isolated boot-speed gate and preserve co-resident policy | Candidate; eligible in isolated-PCIe profile |
| `OPT_PCIE_BOOT_GEN3_DISABLE` | C2 block 49 bit 7, 96% | Clear this isolated boot-speed gate and preserve co-resident policy | Candidate; eligible in isolated-PCIe profile |
| `FEATURE_OVERRIDE_SM_SPEED_SELECT` | IFF target `0x0082381c`; reported words `0x082381fd,0x88888888`; ~95% words/conditioned placement, 0% universal placement authority | Review the reported SS0 override for IMLA0–3/FMLA/FFMA/DP only when rows 484–487 are blank, live IFF starts at 488 and the complete suffix/collision replay passes | Zero-operation `review-ss0-iff`; execution rejected |
| `FEATURE_OVERRIDE_SM_SPEED_SELECT_1` | IFF target `0x00823820`; reported words `0x0823823d,0x00000008`; ~95% words/conditioned placement, 0% universal placement authority | Review the reported SS1/IMLA4 override; it is not FP64, and row 487 is conditional IFF storage rather than a universal FF endpoint | Zero-operation `review-ss1-iff`; execution rejected |
| `OPT_TPC_GPC0_DISABLE` | C1 bits 187–194, 8 bits, 93% | Fixed-point normalized/direct `TPC_GPC0_DEFECTIVE` | Candidate; eligible in SM/common-topology profiles |
| `OPT_TPC_GPC1_DISABLE` | C1 bits 195–202, 8 bits, 93% | Fixed-point normalized/direct `TPC_GPC1_DEFECTIVE` | Candidate; eligible in SM/common-topology profiles |
| `OPT_TPC_GPC2_DISABLE` | C1 bits 203–210, 8 bits, 93% | Fixed-point normalized/direct `TPC_GPC2_DEFECTIVE` | Candidate; eligible in SM/common-topology profiles |
| `OPT_TPC_GPC3_DISABLE` | C1 bits 211–218, 8 bits, 93% | Fixed-point normalized/direct `TPC_GPC3_DEFECTIVE` | Candidate; eligible in SM/common-topology profiles |
| `OPT_TPC_GPC4_DISABLE` | C1 bits 219–226, 8 bits, 93% | Fixed-point normalized/direct `TPC_GPC4_DEFECTIVE` | Candidate; eligible in SM/common-topology profiles |
| `OPT_TPC_GPC5_DISABLE` | C1 bits 227–234, 8 bits, 93% | Fixed-point normalized/direct `TPC_GPC5_DEFECTIVE` | Candidate; eligible in SM/common-topology profiles |
| `OPT_TPC_GPC6_DISABLE` | C1 bits 235–242, 8 bits, 93% | Fixed-point normalized/direct `TPC_GPC6_DEFECTIVE` | Candidate; eligible in SM/common-topology profiles |
| `OPT_TPC_GPC7_DISABLE` | C1 bits 243–250, 8 bits, 93% | Fixed-point normalized/direct `TPC_GPC7_DEFECTIVE` | Candidate; eligible in SM/common-topology profiles |
| `OPT_PERLINK_DISABLE` | Direct width 12; console `5575e2d` proposes C1 bits 380–391 only as a read-only candidate, 35% source confidence and 0% validated physical coordinate | No target can be encoded; missing FF blocks stay unknown and the three global bits are not a substitute | Zero-operation `review-nvlink-per-link-unsupported`; rejected |
| `OPT_ECC_EN` | Conventional rows 6/7 bit 28, 99% coordinate; 45% complete-feature sufficiency | Preserve the literal primary/redundant alias as evidence; do not infer polarity, RIR, firmware or datapath closure | Zero-operation `review-ecc-conventional`; rejected |
| `OPT_ECC_EN_CONTROL` | Conventional rows 6/7 bit 29, 99% coordinate; semantics incomplete | Review adjacent control with enable; never treat adjacency as complete-enable proof | Zero-operation `review-ecc-conventional`; rejected |
| `OPT_SM_SPEED_SELECT_DP` | Conventional rows 6/7 bit 26/direct `0x00820224`, 99% | Review the one-bit FP64 speed selector independently of SS1/IMLA4 | Zero-operation `review-dp-conventional`; rejected |
| `OPT_SM_SPEED_SELECT_DP_CONTROL` | Conventional rows 6/7 bit 27, 65% proposed undo/control semantics | The name/adjacency is real, but available static specimens and cold tests do not prove undo behavior | Zero-operation `review-dp-conventional`; rejected |
| `OPT_SW_SMC_DISABLE` | Conventional rows 14/15 bit 11, 99% coordinate | MIG evidence input only; no primary/redundant/RIR execution rule or complete MIG sufficiency exists | Frontend-only unsupported hypothesis; no candidate operation |
| `OPT_NVDEC_DISABLE` | C1 bits 139–143, 5 bits, 90% | Direct `OPT_NVDEC_DEFECTIVE`; enable only non-defective decoder instances | Experimental candidate; eligible only in media/MIG profile |
| `NVJPG_OFA_DISABLE_CANDIDATE_BIT146` | C1 bit 146; 88% unordered-set relation, 0% individual attribution | Target zero only with bit 371 and only when both NVJPG/OFA direct defect words are zero | One inseparable logical intent; sequential append with an asymmetric prefix |
| `NVJPG_OFA_DISABLE_CANDIDATE_BIT371` | C1 bit 371; 88% unordered-set relation, 0% individual attribution | Target zero only with bit 146 and only when both NVJPG/OFA direct defect words are zero | One inseparable logical intent; sequential append with an asymmetric prefix |
| `OPT_NVJPG_DISABLE` | Direct width 1; individual physical coordinate 0%; set `{146,371}` 88% | Direct option/defect/status evidence validates the pair but cannot name one bit | Observation alias only; rejected individually |
| `OPT_NVENC_DISABLE` | Direct width 2; physical coordinate and supported target 0% | Inventory option/CP/control/defect/status/PTOP only; production A100 has no NVENC and retained cards show no usable engine | Zero-operation `review-nvenc-unsupported`; rejected |
| `OPT_OFA_DISABLE` | Direct width 1; individual physical coordinate 0%; set `{146,371}` 88% | Direct option/defect/status evidence validates the pair but cannot name one bit | Observation alias only; rejected individually |

Certainty always applies to the narrow statement in its row. For example, the
ECC and SW_SMC row aliases are 99% certain while their complete recipes are
not; the media pair is 88% certain as an unordered set and 0% certain per
individual feature. No target is derived from a missing register by defaulting
it to zero.

### Compiler/runtime component policy

The v3 compiler and runtime keep independent copies of the following physical
decomposition. Components are `(chain, logical block, bit in block, width)` in
least-significant-piece-first order. Exact equality of component list, field
class, direct-register projection and defect requirement is mandatory; a
candidate cannot move a familiar name to a different coordinate.

| Manifest field | Approved components | Class | Required live evidence |
|---|---|---|---|
| `OPT_FBIO_DISABLE` | `(1,5,3,13)`, `(1,6,0,11)` | `disable_mask` | Direct option plus `FBIO_DEFECTIVE` |
| `OPT_FBPA_DISABLE` | `(1,6,11,5)`, `(1,7,0,16)`, `(1,8,0,3)` | `disable_mask` | Direct option plus `FBPA_DEFECTIVE` |
| `OPT_FBP_DISABLE` | `(1,19,3,12)` | `disable_mask` | Direct option plus `FBP_DEFECTIVE` |
| `OPT_ROP_L2_DISABLE` | `(1,19,15,1)`, `(1,20,0,16)`, `(1,21,0,7)` | `disable_mask` | Direct option plus `ROP_L2_DEFECTIVE` |
| `OPT_GPC_DISABLE` | `(1,8,3,8)` | `disable_mask` | Direct option plus `GPC_DEFECTIVE` |
| `OPT_NVDEC_DISABLE` | `(1,8,11,5)` | `disable_mask` | Direct option plus `OPT_NVDEC_DEFECTIVE` |
| `NVJPG_OFA_DISABLE_CANDIDATE_BIT146` | `(1,9,2,1)` | `paired_disable_candidate` | Both direct defects exactly zero and pair membership |
| `OPT_TPC_GPC0_DISABLE` | `(1,11,11,5)`, `(1,12,0,3)` | `disable_mask` | Direct option plus `TPC_GPC0_DEFECTIVE` |
| `OPT_TPC_GPC1_DISABLE` | `(1,12,3,8)` | `disable_mask` | Direct option plus `TPC_GPC1_DEFECTIVE` |
| `OPT_TPC_GPC2_DISABLE` | `(1,12,11,5)`, `(1,13,0,3)` | `disable_mask` | Direct option plus `TPC_GPC2_DEFECTIVE` |
| `OPT_TPC_GPC3_DISABLE` | `(1,13,3,8)` | `disable_mask` | Direct option plus `TPC_GPC3_DEFECTIVE` |
| `OPT_TPC_GPC4_DISABLE` | `(1,13,11,5)`, `(1,14,0,3)` | `disable_mask` | Direct option plus `TPC_GPC4_DEFECTIVE` |
| `OPT_TPC_GPC5_DISABLE` | `(1,14,3,8)` | `disable_mask` | Direct option plus `TPC_GPC5_DEFECTIVE` |
| `OPT_TPC_GPC6_DISABLE` | `(1,14,11,5)`, `(1,15,0,3)` | `disable_mask` | Direct option plus `TPC_GPC6_DEFECTIVE` |
| `OPT_TPC_GPC7_DISABLE` | `(1,15,3,8)` | `disable_mask` | Direct option plus `TPC_GPC7_DEFECTIVE` |
| `OPT_PES_DISABLE` | `(1,15,11,5)`, `(1,16,0,16)`, `(1,17,0,3)` | `disable_mask` | Direct option plus `PES_DEFECTIVE` |
| `NVJPG_OFA_DISABLE_CANDIDATE_BIT371` | `(1,23,3,1)` | `paired_disable_candidate` | Both direct defects exactly zero and pair membership |
| `OPT_SYS_PIPE_DISABLE` | `(1,23,4,8)` | `disable_mask` | Direct option plus `SYS_PIPE_DEFECTIVE` |
| `OPT_PCIE_DEVIDA` | `(2,37,1,15)`, `(2,38,0,1)` | `identity` | Direct ID A; legacy paired target `0x20b5` |
| `OPT_PCIE_DEVIDB` | `(2,38,1,15)`, `(2,39,0,1)` | `identity` | Direct ID B; legacy paired target `0x20b5`, not the reported native pair's `0x20f5` |
| `OPT_DISABLE_GEN3_SPEED` | `(2,39,9,1)` | `disable_bit` | Direct field bit 0 |
| `PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE` | `(2,47,3,1)` | `disable_bit` | Direct MAGIC_D bit 25 |
| `OPT_PCIE_BOOT_GEN23_DISABLE` | `(2,49,6,1)` | `disable_bit` | Direct field bit 0 |
| `OPT_PCIE_BOOT_GEN3_DISABLE` | `(2,49,7,1)` | `disable_bit` | Direct field bit 0 |

The global `OPT_NVLINK_DISABLE` projection `(1,23,0,3)` exists only in the
compiler's non-executable crosscheck table. It is deliberately absent from the
approved field table and the runtime field policy. IFF, conventional and
unknown-coordinate catalog entries are absent from both policies rather than
being represented by placeholder coordinates.

### Supporting observations that never become implicit writes

The plan frontend binds more than the candidate coordinate table. These are
the exact evidence families consumed by each goal and explain why an otherwise
plausible field target can still be blocked. The DSOV observation appears in
both persistence and write-eligibility predicates intentionally; this is one
shared input, not a duplicate coordinate, target or support-plane operation:

| Goal | Bound evidence families |
|---|---|
| `persistent_dsov0` | DSOV and EN_SW state; secure-resense gate; program enable/disable/bypass and secured-burn state; CRC/FUSECTRL; IFF software-fusing/record state; FUSEWDATA/FUSECTRL/OPT privilege masks |
| `fuse_write_eligibility` | FUSECTRL/DEBUGCTRL; program enable/disable/bypass/DSOV; all three write/control privilege masks; secure WDATA/resense and secured-burn gates |
| `80gb_hbm` | FBIO, FBPA, FBP and ROP/L2 option/CP/defect planes; FBIO/FBPA/FBP and FB-config/half-FBPA/half-LTC status |
| `more_sms` | GPC/PES option/CP/defect/status; TPC GPC0–7 option/reconfig/CP/defect/control/reconfig-override/disable-extend/status; TPC/reconfig/floorsweep privilege masks |
| `pcie_gen4_x16` | Four isolated speed gates plus PCIe lane option/CP/control/status |
| `nvlink` | Global option/CP/defect/status, per-link option/control/status, global control, PTOP count, NVLIPT reset-condition/sequence and secure mask/buffer/physical-damage gates |
| `ecc` | Conventional enable/control, FB config, three feature-override/readout domains, override privilege, FBPA ECC control and secure feature/FBPA/SRAM/PLTS ECC gates |
| `mig` | Conventional SW_SMC, SYS_PIPE option/CP/defect/status, GPC planes and FBHUB bottom/middle/boundary memory partitions |
| `nvdec_nvjpg` | NVDEC/NVJPG/NVENC/OFA option/CP/defect/control/status and PTOP inventory where defined; HEVC/VP8-VP9, throttle, HS-disable, ucode-revision, PKC/security and NVDEC FPF versions 1–16 |
| `a100_identity_vbios` | Both fused ID fields, their route-specific target and observed A/B relationship; signed VBIOS compatibility and recovery remain external preconditions |
| `oc_frequencies` | GPC2CLK cap; ATE Vmin; CP/sample/SRAM-Vmin/SPEEDO bins and revisions; FPF overclock info; DP/FFMA/FMLA16/FMLA32/IMLA0–4 selectors; SS0/SS1 override registers |

CP, defect, status, control, privilege, secure and firmware-revision fields are
not inferred physical fuse coordinates. The planner never turns an observation
family into a write merely because another public tool names it or because a
direct MMIO alias exists.

## Candidate field coordinates

Bits below are logical concatenated chain bits; a field may cross 16-bit logical
blocks. “Manifest” means eligible only when selected by one of the seven exact
profile allowlists and all other gates pass.

| Field | Chain | Start bit | Width | Target basis | Manifest status |
|---|---:|---:|---:|---|---|
| `OPT_FBIO_DISABLE` | 1 | 83 | 24 | normalized/direct `FBIO_DEFECTIVE` | eligible |
| `OPT_FBPA_DISABLE` | 1 | 107 | 24 | normalized/direct `FBPA_DEFECTIVE` | eligible |
| `OPT_GPC_DISABLE` | 1 | 131 | 8 | normalized/direct `GPC_DEFECTIVE` | eligible |
| `OPT_NVDEC_DISABLE` | 1 | 139 | 5 | `OPT_NVDEC_DEFECTIVE` | experimental eligible |
| `NVJPG_OFA_DISABLE_CANDIDATE_BIT146` | 1 | 146 | 1 | paired direct defects | experimental, inseparable |
| `OPT_TPC_GPC0_DISABLE` | 1 | 187 | 8 | normalized/direct GPC0 TPC defect | eligible |
| `OPT_TPC_GPC1_DISABLE` | 1 | 195 | 8 | normalized/direct GPC1 TPC defect | eligible |
| `OPT_TPC_GPC2_DISABLE` | 1 | 203 | 8 | normalized/direct GPC2 TPC defect | eligible |
| `OPT_TPC_GPC3_DISABLE` | 1 | 211 | 8 | normalized/direct GPC3 TPC defect | eligible |
| `OPT_TPC_GPC4_DISABLE` | 1 | 219 | 8 | normalized/direct GPC4 TPC defect | eligible |
| `OPT_TPC_GPC5_DISABLE` | 1 | 227 | 8 | normalized/direct GPC5 TPC defect | eligible |
| `OPT_TPC_GPC6_DISABLE` | 1 | 235 | 8 | normalized/direct GPC6 TPC defect | eligible |
| `OPT_TPC_GPC7_DISABLE` | 1 | 243 | 8 | normalized/direct GPC7 TPC defect | eligible |
| `OPT_PES_DISABLE` | 1 | 251 | 24 | normalized/direct `PES_DEFECTIVE` | eligible |
| `OPT_FBP_DISABLE` | 1 | 307 | 12 | normalized/direct `FBP_DEFECTIVE` | eligible |
| `OPT_ROP_L2_DISABLE` | 1 | 319 | 24 | normalized/direct `ROP_L2_DEFECTIVE` | eligible |
| `OPT_NVLINK_DISABLE` | 1 | 368 | 3 | global IOCTRL-group defect projection | **offline crosscheck/candidate only** |
| `NVJPG_OFA_DISABLE_CANDIDATE_BIT371` | 1 | 371 | 1 | paired direct defects | experimental, inseparable |
| `OPT_SYS_PIPE_DISABLE` | 1 | 372 | 8 | `SYS_PIPE_DEFECTIVE` | experimental eligible |
| `OPT_PCIE_DEVIDA` | 2 | 593 | 16 | legacy `0x20b5` | structurally eligible only in the legacy paired profile; physical route unqualified |
| `OPT_PCIE_DEVIDB` | 2 | 609 | 16 | legacy `0x20b5` | structurally eligible only in the legacy paired profile; physical route unqualified |

The compiler retains the `OPT_NVLINK_DISABLE` projection in a separate
non-executable crosscheck table so it can authenticate old exact-current
artifacts. It is absent from both execution field allowlists. Chain-1 bits
368–370 are global IOCTRL group disables; they are not the 12-bit
`OPT_PERLINK_DISABLE` physical map.

On all four retained cards the exact observed register condition was: global
option/status `0x7`, global CP/control/defect `0x0`; per-link
option/control/status `0x0`; and PTOP at `0x0002246c` reports twelve links.
Per-link zero therefore indicates that no
per-link disable change is currently called for. It does **not** prove that any
link is routed, powered, terminated, discoverable by firmware, trained, or able
to carry peer traffic. The global-group target remains offline-only. The newest
community-wiki revision (`NVLink`, oldid 2488) reports a one-trained-link and
power-bridge result, but provides no sealed numeric capture that can authorize
or parameterize a per-card XRAY plan.

### Isolated PCIe gates

| Field | Coordinate | Live projection | Certainty | Manifest status |
|---|---|---|---:|---|
| `OPT_DISABLE_GEN3_SPEED` | chain 2, block 39, bit 9 | option bit 0 | 99% | eligible |
| `PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE` | chain 2, block 47, bit 3 | MAGIC_D bit 25 | 97% | eligible |
| `OPT_PCIE_BOOT_GEN23_DISABLE` | chain 2, block 49, bit 6 | option bit 0 | 96% | eligible |
| `OPT_PCIE_BOOT_GEN3_DISABLE` | chain 2, block 49, bit 7 | option bit 0 | 96% | eligible |

The isolated profile clears only those bits while preserving co-resident bits.
The empirical whole-word transformations block 47 `0x0051→0x0000` and block 46
`0xa000→0x8000` remain offline-only because they contain unmapped/co-resident
policy.

## Candidate profiles and exact stage order

All stage names and order below come directly from `PROFILE_SPECS`.

### Seven manifest/runtime-eligible profiles

1. `specimen-80gb-hbm`
   - `memory-prerequisites`: `OPT_FBIO_DISABLE`, `OPT_FBPA_DISABLE`,
     `OPT_ROP_L2_DISABLE`.
   - `memory-activation`: `OPT_FBP_DISABLE`.
   - The historical name does not force 80 GiB; the target is the specimen's
     calculated 64/80/96-GiB defect ceiling.

2. `specimen-more-sm`
   - `rop-l2-dependency`: `OPT_ROP_L2_DISABLE`.
   - `compute-prerequisites`: all eight `OPT_TPC_GPCn_DISABLE` fields and
     `OPT_PES_DISABLE`.
   - `compute-activation`: `OPT_GPC_DISABLE` last.

3. `xray-common-permanent-topology`
   - `memory-and-shared-prerequisites`.
   - `compute-prerequisites`.
   - `memory-activation`.
   - `compute-activation`.
   - This is the combined memory/compute segment; it deliberately stops before
     PCIe, media, identity or ROM migration.

4. `specimen-pcie-gen4-isolated`
   - `pcie-isolated-gates`: the four isolated PCIe bits in the table above.

5. `specimen-a100-20b5-identity`
   - `identity-last`: historical A=`0x20b5`, B=`0x20b5` pair. This is retained
     for legacy artifact compatibility and does not establish a native A100
     identity pair. The A-only and reported native-table pair are separately
     represented as zero-operation review profiles.

6. `specimen-sys-pipe-to-defect-experimental`
   - `sys-pipe-experimental`: `OPT_SYS_PIPE_DISABLE` only.

7. `specimen-media-mig-to-defect-experimental`
   - `mig-system-pipe-to-defect`: `OPT_SYS_PIPE_DISABLE`.
   - `nvdec-to-defect`: `OPT_NVDEC_DISABLE`.
   - `nvjpg-ofa-inseparable-pair`: both candidate pair bits as one logical
     intent, emitted sequentially with every asymmetric prefix audited.
   - This models reported prerequisites; it does not prove MIG/media
     sufficiency.

### Offline candidates categorically excluded from manifests

- `specimen-nvlink-global` / `nvlink-global-group`: builds an offline
  three-global-group comparison, but the compiler and runtime reject the
  profile and field. It is not per-link NVLink support.
- `specimen-pcie-gen4-a100-exact`: `pcie-isolated-gates`, then
  `pcie-a100-exact-block47`, then `pcie-a100-exact-block46`. Excluded because
  the whole-word steps are empirical and include unmapped bits.
- `public-corrected-cmpglitch-intent`: `memory-prerequisites`,
  `memory-activation`, `compute-prerequisites`, `compute-activation`,
  `pcie-isolated-gates`, `pcie-a100-exact-block47`,
  `pcie-a100-exact-block46`, then `identity-last`.
  It preserves and corrects public intent for review; it is not a manifest.
- `public-corrected-dstoro-intent`: memory/compute and isolated PCIe,
  then `pcie-a100-exact-block46-dstoro-order` and
  `pcie-a100-exact-block47-dstoro-order`. It preserves source order for
  comparison and omits identity.
- `xray-best-evidence-a100-conversion`: memory/compute and isolated
  PCIe, `pcie-a100-exact-block47`, `pcie-a100-exact-block46`, and
  `identity-last`. It is a research composition, not an executable superset.
  Global IOCTRL/NVLink is deliberately absent from every broad composite and
  exists only as the explicit `specimen-nvlink-global` offline comparison.

The alias `specimen-hbm-to-defect-ceiling` resolves to `specimen-80gb-hbm`.

### Fourteen zero-operation review-only profiles

- `review-a100-identity-a-only`: A=`0x20b5`, retain this card's exact current
  B value. ffcalc exposes an A-only option, but there is no retained same-die
  cold conversion package proving ROM/InfoROM compatibility. No physical row
  operation is generated.
- `review-a100-identity-native-table-pair`: A=`0x20b5`, B=`0x20f5`, as reported
  in JRex's comparative native-A100 PCIe 80-GB BAR0 table and selected by
  current ffcalc/CiMP code. The underlying native-card raw capture and a
  same-die conversion transcript are not retained here. No physical row
  operation is generated.

- `review-ss0-iff`: IFF target `FEATURE_OVERRIDE_SM_SPEED_SELECT` at
  `0x0082381c`; reported words `0x082381fd, 0x88888888`, reported rows 484/485.
  The words and demonstrated conditioned placement are roughly 95%; universal
  placement authority is 0%. SS0 covers IMLA0-3/FMLA/FFMA/DP override policy.
- `review-ss1-iff`: IFF target `FEATURE_OVERRIDE_SM_SPEED_SELECT_1` at
  `0x00823820`; reported words `0x0823823d, 0x00000008`, reported rows 486/487.
  The words and demonstrated conditioned placement are roughly 95%; universal
  placement authority is 0%. Row 487 is usable only under the exact blank-row,
  live-start, complete-suffix and collision/replay conditions; it remains
  quarantined as a generic FF endpoint. SS1 is IMLA4, not FP64.
- `review-dp-conventional`: conventional primary/redundant rows 6/7,
  `OPT_SM_SPEED_SELECT_DP` bit 26 (99%) and proposed
  `OPT_SM_SPEED_SELECT_DP_CONTROL` undo/control bit 27 (65%). No isolated cold
  proof or complete RIR/sense rule exists.
- `review-ecc-conventional`: conventional primary/redundant rows 6/7,
  `OPT_ECC_EN` bit 28 and `OPT_ECC_EN_CONTROL` bit 29. Coordinate certainty is
  99%; complete-enable sufficiency is 45%. Datapath, firmware, RIR and error
  injection remain unresolved.
- `review-nvenc-unsupported`: direct option/CP/control/defect/status width is
  two bits and the PTOP instance-count field is five bits, but the count is
  inventory only; physical-coordinate certainty and supported permanent target are 0%.
  Production A100 absence is 99% and the retained four-card unusable-engine
  inference is 97%; there is no populated-engine evidence to justify a plan.
- `review-nvlink-per-link-unsupported`: the direct
  `OPT_PERLINK_DISABLE` width is twelve bits, but physical-coordinate certainty
  is 0%. The console's C1 bits 380–391 are shown separately as a 35%-confidence
  source candidate; missing C1/B24 stays unknown, and the top-level field
  remains unlocated. The review profile emits no operation. Global bits
  368–370 must not be substituted.
- `review-reconfig-last-sm-ff`: reported Chain-1/block-26 word `0x00000681`
  cleared a specimen-specific GPC RECONFIG pair and reportedly exposed four
  SMs. Reported-coordinate certainty is 80%; portable-target certainty is 0%
  because the affected GPC pair differs by card and no allocator exists. The
  December 7 ffcalc map is also represented here as **review-only** Chain-1
  bytes: GPC0=(24,8), GPC1=(25,0), GPC2=(25,8), GPC3=(26,0),
  GPC4=(26,8), GPC5=(27,0), GPC6=(27,8), GPC7=(28,0), where each pair is
  (block, shift). GPC3/4/5/7 have source-reported correlations (70% coordinate
  confidence without independent raw captures); GPC0/1/2/6 are stride
  extrapolations (35%). No byte is eligible for a target or writer.
- `review-speed-select-ff`: reported Chain-2/block-78 word `0x00001382` and
  block-79 word `0x2e0013c2` are inventoried at 75% coordinate and 50%
  semantic confidence. Portable-target certainty is 0%; nonzero specimen words
  are not a field encoder or cold validation.
- `review-row-remapper-conventional`: proposed primary/redundant rows 48/49
  bit 5 (`OPT_ROW_REMAPPER_EN`) are 60% coordinate / 20% sufficiency evidence.
  Polarity, RIR, remap payload and isolated cold behavior are unresolved. CiMP
  reports one converted die where a remapper action with ECC control set broke
  runtime ECC/GSP boot; that adverse interaction is represented in the
  review-only profile, without treating it as a universal law or an OTP target.
- `review-vgx-conventional`: proposed rows 22/23 bit 19 (`OPT_VGX_EN`) are 60%
  coordinate / 10% sufficiency evidence. Signed software, licensing and
  firmware policy remain separate dependencies.
- `review-opengl-conventional`: proposed rows 6/7 bit 18 (`OPT_OPENGL_EN`) are
  60% coordinate / 10% sufficiency evidence. Polarity, RIR and the remaining
  graphics/display policy are unresolved.
- `review-ttu-conventional`: proposed rows 2/3 bit 21 are 55% coordinate / 10%
  sufficiency evidence for a TTU/poison readout. Field identity, polarity,
  safety consequences and redundant-sense behavior are unresolved.

These twelve entries always have `operation_count=0`, no stages, and explicit
`compiler_eligible=false` / `runtime_eligible=false` metadata.

## Compiler/runtime safety boundary

The compiler and runtime independently pin exactly the same seven profile IDs,
stage tuples, field sets and field components. The documentation test compares
them for exact equality. The runtime also reconstructs the sealed manifest with
the pinned compiler bytes and canonical-compares the result.

For every accepted manifest:

1. Candidate source, native capture, cold MAIN and cold RIR are hash-bound.
2. Full-domain BDF/identity, exact current 512-row MAIN image and eight-word RIR
   vector must match.
3. Every selected target must equal the independently approved coordinates and
   current direct defect evidence.
4. Every target row must be physically blank and below the measured boundary.
5. Every prefix must pass replay and preserve active IFF and RIR.
6. Undeclared and co-resident logical bits must remain unchanged.
7. The manifest is sealed with a canonical content hash and source hashes.
8. Runtime policy, live state, authorization receipt, journal and immediate
   readback remain separate gates.

Default eligible profiles permit a one-operation minimum commit group and an
optional pause after the first row. Identity and the paired media profile both
require a minimum two-operation commit group, forbid test-row-only mode, and
forbid a continuation pause after the first member because the intermediate
identity/pair state is explicitly unqualified. A crash can still leave a
physical prefix; “group” is not atomic OTP.

## Feature coverage and remaining gaps

| Target | First-class representation | Physical-plan status | Manifest status | Required follow-up |
|---|---|---|---|---|
| HBM 64/80/96 GiB | `specimen-80gb-hbm` | defect-preserving FF candidate | eligible | cold training, full-address memory test, ECC/thermal telemetry |
| SMs up to 128 | `specimen-more-sm` | defect-preserving FF candidate | eligible | cold GSP/VBIOS enumeration, per-class stress, possible EFI/driver floorsweep |
| PCIe Gen4 | `specimen-pcie-gen4-isolated` | four isolated gates | eligible | cold endpoint/root-port training and stability; no lane-width claim |
| PCIe exact A100 words | `specimen-pcie-gen4-a100-exact` | empirical offline comparison | rejected | per-card volatile differential and mapped co-resident bits |
| Device ID `20b5` | legacy `specimen-a100-20b5-identity` plus two zero-operation review alternatives | legacy `20b5/20b5` candidate is not the reported native `20b5/20f5` pair | structurally eligible only for legacy artifact compatibility; no physical route qualified | exact route-specific A/B values, signed compatible ROM, InfoROM, SPI recovery, post-ID read and driver validation |
| Global IOCTRL groups | `specimen-nvlink-global` | offline comparison only | **rejected** | do not call it per-link NVLink |
| Per-link NVLink | `review-nvlink-per-link-unsupported` | unknown coordinate | rejected | physical map, bridge/board routing, ROM/GSP policy, training and traffic |
| MIG prerequisite | media/MIG and SYS_PIPE profiles | experimental SYS_PIPE FF candidate | eligible experimentally | SW_SMC, GPC/memory ownership, reset/channel, firmware/profile validation |
| NVDEC | media/MIG profile | five-bit defect-gated candidate | eligible experimentally | HS/power/PTOP/ucode/API validation |
| NVJPG/OFA | media/MIG profile | unordered inseparable `{146,371}` pair | eligible experimentally | individual attribution remains unknown; both defects must be zero |
| NVENC | `review-nvenc-unsupported` | no coordinate or population evidence | rejected | no supported unlock target |
| SS0 | `review-ss0-iff` | IFF review only | rejected | portable IFF allocator/value and cold compute proof |
| SS1/IMLA4 | `review-ss1-iff` | IFF review only | rejected | portable IFF allocator/value and cold IMLA4 proof |
| FP64/DP | `review-dp-conventional` | conventional review only | rejected | bit-27 semantics, primary/redundant/RIR proof, cold benchmark |
| ECC | `review-ecc-conventional` | conventional review only | rejected | sense/control semantics, all ECC domains, cold injection and counters |
| OC/frequencies | frontend inventory only | no portable target | rejected | reliability-qualified voltage/bin/clock model |
| Persistent DSOV=0 | frontend research goal | no evidenced cold-persistent mechanism | rejected | prove immutable early consumer and fundamental-reset persistence |

## Sequencing models

XRAY separates permanent segments so that a cold validation can occur after
each irreversible domain. A defensible high-level review sequence is:

1. Exact-current native MAIN/RIR/register capture and specimen ceiling.
2. Memory/compute topology segment; cold boot and validate HBM/SM topology.
3. Optional isolated PCIe segment; cold train and validate.
4. Optional experimental media/SYS_PIPE segment; cold enumerate and validate.
5. Identity last, only with signed-ROM compatibility and external SPI recovery
   already rehearsed.

Two post-topology branches remain intentionally distinct:

- Keep CMP identity/VBIOS: exposed SM topology may work with CMP policy, while
  PCIe Gen4 can still need software/driver treatment.
- Migrate to A100 identity/VBIOS: PCIe policy may improve, but SM enumeration
  can still need EFI/driver floorsweep within the defect ceiling.

For the 80-GiB branch, the reviewed external artifact is
`A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom`, 1,048,576 bytes, SHA-256
`4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`.
The planner and route exporters bind all three values, but do not redistribute
the ROM. This artifact is not selectable for a calculated 64- or 96-GiB target;
those routes stop until a separately matched signed image is evidenced. Hash
equality proves bytes, not VBIOS compatibility, authorization or flash safety.

The combined public/best-evidence profiles exist to compare those intentions,
not to bypass the segmented cold-validation sequence. SS0, SS1, DP, ECC,
per-link NVLink, NVENC and a complete MIG/media solution are not silently
inserted into either branch.

### December 20 public-plan sequencing comparison

CiMP `d7a2332` can place Green, Yellow, Red, columns and A100 identity into
one same-plan campaign. Its executable writer orders non-Red FF records,
factory columns, pure-Red FF records, then DEVIDA last. XRAY can represent a
synthetic 21-FF/six-column CiMP plan as a physical image but does **not**
adopt that one-shot sequence as its route. The current XRAY candidate planner,
seven-profile compiler/runtime allowlist and cold rebase points above are
unchanged. A current-CiMP column preflight diagnostic in the format importer
is neither a changed fuse target nor an electrical qualification. In
particular, row-remapper and ECC columns remain zero-operation reviews, and
the ffcalc/CiMP disagreement on remapper-only generation remains open.
See the [dated source audit](R&D/research-evidence/upstream-refresh-2026-12-20.md).

## Mechanical synchronization

`tests/test_unlock_plan_doc.py` imports the live frontend, candidate planner,
compiler and backend and hashes a normalized contract containing:

- tool/backend versions;
- all goal IDs and planning models;
- every row and plan input/output format;
- every candidate profile, stage, field and PCIe bit;
- compiler and runtime profile/field allowlists; and
- non-executable IFF/conventional/unknown catalog entries.

The test also requires every ID and stage token to occur in this document,
asserts the 24/12/7 candidate/review/execution counts, checks compiler/runtime
parity, and proves the global NVLink candidate remains outside both execution
allowlists. `tests/test_candidate_bundle.py` separately proves format
round-trips, strict duplicate-key and one-record JSONL handling, text markers,
private create-only files, symlink refusal and CLI input-format misuse.

If this digest fails, update code and prose from the same reviewed change. Do
not refresh the digest merely to silence the test.

## Canonical code-contract appendix

The JSON below is generated directly from the same frontend, candidate,
compiler and independent runtime objects used by the test. The test parses it
back and requires exact object equality, including profile/stage/field
associations—not just token presence or a matching digest. Regenerate it with
`python3 tools/update_unlock_plan_contract.py`; `--check` is the non-mutating
release/PR gate.

<!-- XRAY-PLAN-CONTRACT-JSON:BEGIN -->

```json
{
  "a100_vbios_capacity_bindings": {
    "64": {
      "calculated_target_hbm_gib": 64,
      "compatibility_proven_here": false,
      "execution_authorized": false,
      "known_public_reference_class": "A100 PCIe 80-GB",
      "match_proven_here": false,
      "reviewed_80gb_reference": {
        "board_sku": "P1001/SKU230",
        "canonical_filename": "A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom",
        "hash_proves_bytes_not_compatibility_or_authorization": true,
        "known_source_filename": "A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03_full_spi.rom",
        "redistributed_by_xray": false,
        "sha256": "4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c",
        "size_bytes": 1048576,
        "target_device_id": "10de:20b5",
        "target_hbm_gib": 80,
        "target_subsystem_id": "10de:1533",
        "vbios_version": "92.00.A0.00.03"
      },
      "reviewed_reference_selected": false,
      "route_status": "stopped-capacity-mismatch-requires-independently-matched-signed-image",
      "rule": "never substitute the reviewed 80-GiB image for a calculated 64- or 96-GiB topology"
    },
    "80": {
      "calculated_target_hbm_gib": 80,
      "compatibility_proven_here": false,
      "execution_authorized": false,
      "known_public_reference_class": "A100 PCIe 80-GB",
      "match_proven_here": false,
      "reviewed_80gb_reference": {
        "board_sku": "P1001/SKU230",
        "canonical_filename": "A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom",
        "hash_proves_bytes_not_compatibility_or_authorization": true,
        "known_source_filename": "A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03_full_spi.rom",
        "redistributed_by_xray": false,
        "sha256": "4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c",
        "size_bytes": 1048576,
        "target_device_id": "10de:20b5",
        "target_hbm_gib": 80,
        "target_subsystem_id": "10de:1533",
        "vbios_version": "92.00.A0.00.03"
      },
      "reviewed_reference_selected": true,
      "route_status": "byte-identity-bound-compatibility-still-unproven",
      "rule": "never substitute the reviewed 80-GiB image for a calculated 64- or 96-GiB topology"
    },
    "96": {
      "calculated_target_hbm_gib": 96,
      "compatibility_proven_here": false,
      "execution_authorized": false,
      "known_public_reference_class": "A100 PCIe 80-GB",
      "match_proven_here": false,
      "reviewed_80gb_reference": {
        "board_sku": "P1001/SKU230",
        "canonical_filename": "A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom",
        "hash_proves_bytes_not_compatibility_or_authorization": true,
        "known_source_filename": "A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03_full_spi.rom",
        "redistributed_by_xray": false,
        "sha256": "4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c",
        "size_bytes": 1048576,
        "target_device_id": "10de:20b5",
        "target_hbm_gib": 80,
        "target_subsystem_id": "10de:1533",
        "vbios_version": "92.00.A0.00.03"
      },
      "reviewed_reference_selected": false,
      "route_status": "stopped-capacity-mismatch-requires-independently-matched-signed-image",
      "rule": "never substitute the reviewed 80-GiB image for a calculated 64- or 96-GiB topology"
    }
  },
  "a100_vbios_identity": {
    "board_sku": "P1001/SKU230",
    "canonical_filename": "A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom",
    "hash_proves_bytes_not_compatibility_or_authorization": true,
    "known_source_filename": "A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03_full_spi.rom",
    "redistributed_by_xray": false,
    "sha256": "4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c",
    "size_bytes": 1048576,
    "target_device_id": "10de:20b5",
    "target_hbm_gib": 80,
    "target_subsystem_id": "10de:1533",
    "vbios_version": "92.00.A0.00.03"
  },
  "auxiliary_cimp_tengb": {
    "column_coordinates": {
      "ecc": [
        [
          6,
          7
        ],
        28,
        "OPT_ECC_EN"
      ],
      "fp64": [
        [
          6,
          7
        ],
        27,
        "OPT_SM_SPEED_SELECT_DP_CONTROL"
      ],
      "row_remap": [
        [
          48,
          49
        ],
        5,
        "OPT_ROW_REMAPPER_EN"
      ]
    },
    "execution_eligible": false,
    "field_coordinates": {
      "devida": [
        2,
        593,
        16
      ],
      "devidb": [
        2,
        609,
        16
      ],
      "disable_gen2_speed": [
        2,
        625,
        1
      ],
      "disable_gen3_speed": [
        2,
        633,
        1
      ],
      "fbio_disable": [
        1,
        83,
        24
      ],
      "fbp_disable": [
        1,
        307,
        12
      ],
      "fbpa_disable": [
        1,
        107,
        24
      ],
      "gpc_disable": [
        1,
        131,
        8
      ],
      "nvdec_disable": [
        1,
        139,
        5
      ],
      "nvjpg_ofa_bit146": [
        1,
        146,
        1
      ],
      "nvjpg_ofa_bit371": [
        1,
        371,
        1
      ],
      "nvlink_disable": [
        1,
        368,
        3
      ],
      "pcie_boot_gen23_dis": [
        2,
        790,
        1
      ],
      "pcie_boot_gen3_dis": [
        2,
        791,
        1
      ],
      "pcie_magic_gen4_b19": [
        2,
        749,
        1
      ],
      "pcie_magic_gen4_b22": [
        2,
        752,
        1
      ],
      "pcie_magic_gen4_b26": [
        2,
        756,
        1
      ],
      "pcie_magic_gen4_b28": [
        2,
        758,
        1
      ],
      "pcie_magic_gen4_dis": [
        2,
        755,
        1
      ],
      "pes_disable": [
        1,
        251,
        24
      ],
      "rop_l2_disable": [
        1,
        319,
        24
      ],
      "sm_speed": [
        2,
        1248,
        24
      ],
      "sys_pipe_disable": [
        1,
        372,
        8
      ],
      "tpc_gpc0_disable": [
        1,
        187,
        8
      ],
      "tpc_gpc0_reconfig": [
        1,
        392,
        8
      ],
      "tpc_gpc1_disable": [
        1,
        195,
        8
      ],
      "tpc_gpc1_reconfig": [
        1,
        400,
        8
      ],
      "tpc_gpc2_disable": [
        1,
        203,
        8
      ],
      "tpc_gpc2_reconfig": [
        1,
        408,
        8
      ],
      "tpc_gpc3_disable": [
        1,
        211,
        8
      ],
      "tpc_gpc3_reconfig": [
        1,
        416,
        8
      ],
      "tpc_gpc4_disable": [
        1,
        219,
        8
      ],
      "tpc_gpc4_reconfig": [
        1,
        424,
        8
      ],
      "tpc_gpc5_disable": [
        1,
        227,
        8
      ],
      "tpc_gpc5_reconfig": [
        1,
        432,
        8
      ],
      "tpc_gpc6_disable": [
        1,
        235,
        8
      ],
      "tpc_gpc6_reconfig": [
        1,
        440,
        8
      ],
      "tpc_gpc7_disable": [
        1,
        243,
        8
      ],
      "tpc_gpc7_reconfig": [
        1,
        448,
        8
      ]
    },
    "implementation_sha256": "9807077376f5799612a38d5fe6aba20dc4110b051c0ff7b1a3b9ee46f0dda62a",
    "source_revision": "00ae163296bfd2f23e58e493fc73ee523fb99a0b"
  },
  "candidate_field_specs": {
    "NVJPG_OFA_DISABLE_CANDIDATE_BIT146": {
      "bit": 146,
      "chain": 1,
      "class": "paired_disable_candidate",
      "comparison_registers": [
        "OPT_NVJPG_DISABLE",
        "OPT_OFA_DISABLE"
      ],
      "defects": [
        "OPT_NVJPG_DEFECTIVE",
        "OPT_OFA_DEFECTIVE"
      ],
      "domain": "media_pair",
      "live_register": null,
      "must_change_with": "NVJPG_OFA_DISABLE_CANDIDATE_BIT371",
      "width": 1
    },
    "NVJPG_OFA_DISABLE_CANDIDATE_BIT371": {
      "bit": 371,
      "chain": 1,
      "class": "paired_disable_candidate",
      "comparison_registers": [
        "OPT_NVJPG_DISABLE",
        "OPT_OFA_DISABLE"
      ],
      "defects": [
        "OPT_NVJPG_DEFECTIVE",
        "OPT_OFA_DEFECTIVE"
      ],
      "domain": "media_pair",
      "live_register": null,
      "must_change_with": "NVJPG_OFA_DISABLE_CANDIDATE_BIT146",
      "width": 1
    },
    "OPT_FBIO_DISABLE": {
      "bit": 83,
      "chain": 1,
      "class": "disable_mask",
      "defect": "FBIO_DEFECTIVE",
      "domain": "memory",
      "width": 24
    },
    "OPT_FBPA_DISABLE": {
      "bit": 107,
      "chain": 1,
      "class": "disable_mask",
      "defect": "FBPA_DEFECTIVE",
      "domain": "memory",
      "width": 24
    },
    "OPT_FBP_DISABLE": {
      "bit": 307,
      "chain": 1,
      "class": "disable_mask",
      "defect": "FBP_DEFECTIVE",
      "domain": "memory",
      "width": 12
    },
    "OPT_GPC_DISABLE": {
      "bit": 131,
      "chain": 1,
      "class": "disable_mask",
      "defect": "GPC_DEFECTIVE",
      "domain": "compute",
      "width": 8
    },
    "OPT_NVDEC_DISABLE": {
      "bit": 139,
      "chain": 1,
      "class": "disable_mask",
      "defect": "OPT_NVDEC_DEFECTIVE",
      "domain": "media_decode",
      "width": 5
    },
    "OPT_NVLINK_DISABLE": {
      "bit": 368,
      "chain": 1,
      "class": "disable_mask",
      "defect": "NVLINK_DEFECTIVE",
      "domain": "nvlink_global_group",
      "width": 3
    },
    "OPT_PCIE_DEVIDA": {
      "bit": 593,
      "chain": 2,
      "class": "identity",
      "domain": "identity",
      "width": 16
    },
    "OPT_PCIE_DEVIDB": {
      "bit": 609,
      "chain": 2,
      "class": "identity",
      "domain": "identity",
      "width": 16
    },
    "OPT_PES_DISABLE": {
      "bit": 251,
      "chain": 1,
      "class": "disable_mask",
      "defect": "PES_DEFECTIVE",
      "domain": "compute",
      "width": 24
    },
    "OPT_ROP_L2_DISABLE": {
      "bit": 319,
      "chain": 1,
      "class": "disable_mask",
      "defect": "ROP_L2_DEFECTIVE",
      "domain": "memory_compute_dependency",
      "width": 24
    },
    "OPT_SYS_PIPE_DISABLE": {
      "bit": 372,
      "chain": 1,
      "class": "disable_mask",
      "defect": "SYS_PIPE_DEFECTIVE",
      "domain": "system_topology",
      "width": 8
    },
    "OPT_TPC_GPC0_DISABLE": {
      "bit": 187,
      "chain": 1,
      "class": "disable_mask",
      "defect": "TPC_GPC0_DEFECTIVE",
      "domain": "compute",
      "width": 8
    },
    "OPT_TPC_GPC1_DISABLE": {
      "bit": 195,
      "chain": 1,
      "class": "disable_mask",
      "defect": "TPC_GPC1_DEFECTIVE",
      "domain": "compute",
      "width": 8
    },
    "OPT_TPC_GPC2_DISABLE": {
      "bit": 203,
      "chain": 1,
      "class": "disable_mask",
      "defect": "TPC_GPC2_DEFECTIVE",
      "domain": "compute",
      "width": 8
    },
    "OPT_TPC_GPC3_DISABLE": {
      "bit": 211,
      "chain": 1,
      "class": "disable_mask",
      "defect": "TPC_GPC3_DEFECTIVE",
      "domain": "compute",
      "width": 8
    },
    "OPT_TPC_GPC4_DISABLE": {
      "bit": 219,
      "chain": 1,
      "class": "disable_mask",
      "defect": "TPC_GPC4_DEFECTIVE",
      "domain": "compute",
      "width": 8
    },
    "OPT_TPC_GPC5_DISABLE": {
      "bit": 227,
      "chain": 1,
      "class": "disable_mask",
      "defect": "TPC_GPC5_DEFECTIVE",
      "domain": "compute",
      "width": 8
    },
    "OPT_TPC_GPC6_DISABLE": {
      "bit": 235,
      "chain": 1,
      "class": "disable_mask",
      "defect": "TPC_GPC6_DEFECTIVE",
      "domain": "compute",
      "width": 8
    },
    "OPT_TPC_GPC7_DISABLE": {
      "bit": 243,
      "chain": 1,
      "class": "disable_mask",
      "defect": "TPC_GPC7_DEFECTIVE",
      "domain": "compute",
      "width": 8
    }
  },
  "candidate_live_input_formats": [
    "auto",
    "xray-level2-json"
  ],
  "candidate_output_formats": [
    "json",
    "jsonl",
    "text",
    "canonical-json-bin"
  ],
  "candidate_pcie_bit_specs": {
    "OPT_DISABLE_GEN3_SPEED": {
      "bit_in_block": 9,
      "block": 39,
      "certainty_percent": 99,
      "chain": 2,
      "live_bit": 0,
      "live_register": "OPT_DISABLE_GEN3_SPEED",
      "reason": "2026-11-19 isolated cold-boot experiment: clearing block-39 bit 1 alone left the option set; a later record restored bit 1 and cleared bit 9, after which the option read zero"
    },
    "OPT_PCIE_BOOT_GEN23_DISABLE": {
      "bit_in_block": 6,
      "block": 49,
      "certainty_percent": 96,
      "chain": 2,
      "live_bit": 0,
      "live_register": "OPT_PCIE_BOOT_GEN23_DISABLE",
      "reason": "differential map and direct option field agree"
    },
    "OPT_PCIE_BOOT_GEN3_DISABLE": {
      "bit_in_block": 7,
      "block": 49,
      "certainty_percent": 96,
      "chain": 2,
      "live_bit": 0,
      "live_register": "OPT_PCIE_BOOT_GEN3_DISABLE",
      "reason": "differential map and direct option field agree"
    },
    "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE": {
      "bit_in_block": 3,
      "block": 47,
      "certainty_percent": 97,
      "chain": 2,
      "live_bit": 25,
      "live_register": "OPT_PCIE_MAGIC_BITS_D",
      "reason": "differential map and direct GA100 MAGIC_D field agree"
    }
  },
  "candidate_physical_input_formats": [
    "auto",
    "xray-native-level3-json"
  ],
  "compiler_field_models": {
    "NVJPG_OFA_DISABLE_CANDIDATE_BIT146": [
      [
        [
          1,
          9,
          2,
          1
        ]
      ],
      null,
      null,
      null,
      "paired_disable_candidate"
    ],
    "NVJPG_OFA_DISABLE_CANDIDATE_BIT371": [
      [
        [
          1,
          23,
          3,
          1
        ]
      ],
      null,
      null,
      null,
      "paired_disable_candidate"
    ],
    "OPT_DISABLE_GEN3_SPEED": [
      [
        [
          2,
          39,
          9,
          1
        ]
      ],
      "OPT_DISABLE_GEN3_SPEED",
      0,
      null,
      "disable_bit"
    ],
    "OPT_FBIO_DISABLE": [
      [
        [
          1,
          5,
          3,
          13
        ],
        [
          1,
          6,
          0,
          11
        ]
      ],
      "OPT_FBIO_DISABLE",
      null,
      "FBIO_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_FBPA_DISABLE": [
      [
        [
          1,
          6,
          11,
          5
        ],
        [
          1,
          7,
          0,
          16
        ],
        [
          1,
          8,
          0,
          3
        ]
      ],
      "OPT_FBPA_DISABLE",
      null,
      "FBPA_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_FBP_DISABLE": [
      [
        [
          1,
          19,
          3,
          12
        ]
      ],
      "OPT_FBP_DISABLE",
      null,
      "FBP_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_GPC_DISABLE": [
      [
        [
          1,
          8,
          3,
          8
        ]
      ],
      "OPT_GPC_DISABLE",
      null,
      "GPC_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_NVDEC_DISABLE": [
      [
        [
          1,
          8,
          11,
          5
        ]
      ],
      "OPT_NVDEC_DISABLE",
      null,
      "OPT_NVDEC_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_PCIE_BOOT_GEN23_DISABLE": [
      [
        [
          2,
          49,
          6,
          1
        ]
      ],
      "OPT_PCIE_BOOT_GEN23_DISABLE",
      0,
      null,
      "disable_bit"
    ],
    "OPT_PCIE_BOOT_GEN3_DISABLE": [
      [
        [
          2,
          49,
          7,
          1
        ]
      ],
      "OPT_PCIE_BOOT_GEN3_DISABLE",
      0,
      null,
      "disable_bit"
    ],
    "OPT_PCIE_DEVIDA": [
      [
        [
          2,
          37,
          1,
          15
        ],
        [
          2,
          38,
          0,
          1
        ]
      ],
      "OPT_PCIE_DEVIDA",
      null,
      null,
      "identity"
    ],
    "OPT_PCIE_DEVIDB": [
      [
        [
          2,
          38,
          1,
          15
        ],
        [
          2,
          39,
          0,
          1
        ]
      ],
      "OPT_PCIE_DEVIDB",
      null,
      null,
      "identity"
    ],
    "OPT_PES_DISABLE": [
      [
        [
          1,
          15,
          11,
          5
        ],
        [
          1,
          16,
          0,
          16
        ],
        [
          1,
          17,
          0,
          3
        ]
      ],
      "OPT_PES_DISABLE",
      null,
      "PES_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_ROP_L2_DISABLE": [
      [
        [
          1,
          19,
          15,
          1
        ],
        [
          1,
          20,
          0,
          16
        ],
        [
          1,
          21,
          0,
          7
        ]
      ],
      "OPT_ROP_L2_DISABLE",
      null,
      "ROP_L2_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_SYS_PIPE_DISABLE": [
      [
        [
          1,
          23,
          4,
          8
        ]
      ],
      "OPT_SYS_PIPE_DISABLE",
      null,
      "SYS_PIPE_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_TPC_GPC0_DISABLE": [
      [
        [
          1,
          11,
          11,
          5
        ],
        [
          1,
          12,
          0,
          3
        ]
      ],
      "OPT_TPC_GPC0_DISABLE",
      null,
      "TPC_GPC0_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_TPC_GPC1_DISABLE": [
      [
        [
          1,
          12,
          3,
          8
        ]
      ],
      "OPT_TPC_GPC1_DISABLE",
      null,
      "TPC_GPC1_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_TPC_GPC2_DISABLE": [
      [
        [
          1,
          12,
          11,
          5
        ],
        [
          1,
          13,
          0,
          3
        ]
      ],
      "OPT_TPC_GPC2_DISABLE",
      null,
      "TPC_GPC2_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_TPC_GPC3_DISABLE": [
      [
        [
          1,
          13,
          3,
          8
        ]
      ],
      "OPT_TPC_GPC3_DISABLE",
      null,
      "TPC_GPC3_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_TPC_GPC4_DISABLE": [
      [
        [
          1,
          13,
          11,
          5
        ],
        [
          1,
          14,
          0,
          3
        ]
      ],
      "OPT_TPC_GPC4_DISABLE",
      null,
      "TPC_GPC4_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_TPC_GPC5_DISABLE": [
      [
        [
          1,
          14,
          3,
          8
        ]
      ],
      "OPT_TPC_GPC5_DISABLE",
      null,
      "TPC_GPC5_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_TPC_GPC6_DISABLE": [
      [
        [
          1,
          14,
          11,
          5
        ],
        [
          1,
          15,
          0,
          3
        ]
      ],
      "OPT_TPC_GPC6_DISABLE",
      null,
      "TPC_GPC6_DEFECTIVE",
      "disable_mask"
    ],
    "OPT_TPC_GPC7_DISABLE": [
      [
        [
          1,
          15,
          3,
          8
        ]
      ],
      "OPT_TPC_GPC7_DISABLE",
      null,
      "TPC_GPC7_DEFECTIVE",
      "disable_mask"
    ],
    "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE": [
      [
        [
          2,
          47,
          3,
          1
        ]
      ],
      "OPT_PCIE_MAGIC_BITS_D",
      25,
      null,
      "disable_bit"
    ]
  },
  "compiler_profiles": {
    "specimen-80gb-hbm": {
      "fields": [
        "OPT_FBIO_DISABLE",
        "OPT_FBPA_DISABLE",
        "OPT_FBP_DISABLE",
        "OPT_ROP_L2_DISABLE"
      ],
      "stages": [
        "memory-prerequisites",
        "memory-activation"
      ]
    },
    "specimen-a100-20b5-identity": {
      "fields": [
        "OPT_PCIE_DEVIDA",
        "OPT_PCIE_DEVIDB"
      ],
      "stages": [
        "identity-last"
      ]
    },
    "specimen-media-mig-to-defect-experimental": {
      "fields": [
        "NVJPG_OFA_DISABLE_CANDIDATE_BIT146",
        "NVJPG_OFA_DISABLE_CANDIDATE_BIT371",
        "OPT_NVDEC_DISABLE",
        "OPT_SYS_PIPE_DISABLE"
      ],
      "stages": [
        "mig-system-pipe-to-defect",
        "nvdec-to-defect",
        "nvjpg-ofa-inseparable-pair"
      ]
    },
    "specimen-more-sm": {
      "fields": [
        "OPT_GPC_DISABLE",
        "OPT_PES_DISABLE",
        "OPT_ROP_L2_DISABLE",
        "OPT_TPC_GPC0_DISABLE",
        "OPT_TPC_GPC1_DISABLE",
        "OPT_TPC_GPC2_DISABLE",
        "OPT_TPC_GPC3_DISABLE",
        "OPT_TPC_GPC4_DISABLE",
        "OPT_TPC_GPC5_DISABLE",
        "OPT_TPC_GPC6_DISABLE",
        "OPT_TPC_GPC7_DISABLE"
      ],
      "stages": [
        "rop-l2-dependency",
        "compute-prerequisites",
        "compute-activation"
      ]
    },
    "specimen-pcie-gen4-isolated": {
      "fields": [
        "OPT_DISABLE_GEN3_SPEED",
        "OPT_PCIE_BOOT_GEN23_DISABLE",
        "OPT_PCIE_BOOT_GEN3_DISABLE",
        "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE"
      ],
      "stages": [
        "pcie-isolated-gates"
      ]
    },
    "specimen-sys-pipe-to-defect-experimental": {
      "fields": [
        "OPT_SYS_PIPE_DISABLE"
      ],
      "stages": [
        "sys-pipe-experimental"
      ]
    },
    "xray-common-permanent-topology": {
      "fields": [
        "OPT_FBIO_DISABLE",
        "OPT_FBPA_DISABLE",
        "OPT_FBP_DISABLE",
        "OPT_GPC_DISABLE",
        "OPT_PES_DISABLE",
        "OPT_ROP_L2_DISABLE",
        "OPT_TPC_GPC0_DISABLE",
        "OPT_TPC_GPC1_DISABLE",
        "OPT_TPC_GPC2_DISABLE",
        "OPT_TPC_GPC3_DISABLE",
        "OPT_TPC_GPC4_DISABLE",
        "OPT_TPC_GPC5_DISABLE",
        "OPT_TPC_GPC6_DISABLE",
        "OPT_TPC_GPC7_DISABLE"
      ],
      "stages": [
        "memory-and-shared-prerequisites",
        "compute-prerequisites",
        "memory-activation",
        "compute-activation"
      ]
    }
  },
  "dump_input_formats": [
    "auto",
    "json",
    "jsonl",
    "indexed-text",
    "raw-u32le",
    "ga100dmp"
  ],
  "dump_output_formats": [
    "xray-json",
    "xray-jsonl",
    "indexed-text",
    "raw-u32le",
    "ffcalc-json",
    "xpatrik-json",
    "ga100-fuse-re-json",
    "dstoro-projection-json",
    "dstoro-jsonl"
  ],
  "goal_ids": [
    "80gb_hbm",
    "a100_identity_vbios",
    "ecc",
    "fuse_write_eligibility",
    "mig",
    "more_sms",
    "nvdec_nvjpg",
    "nvlink",
    "oc_frequencies",
    "pcie_gen4_x16",
    "persistent_dsov0"
  ],
  "non_executable_catalog": [
    {
      "catalog_planning_authority": false,
      "certainty": 95,
      "certainty_percent": 95,
      "certainty_reason": "The target register identity is strong and one tested campaign reports the exact IFF WRITE_DW pair/value; physical rows 484/485 are recipe-specific placement, not a universal allocation.",
      "execution_supported": false,
      "name": "FEATURE_OVERRIDE_SM_SPEED_SELECT",
      "placement_boundary": "roughly 95% for the words and demonstrated conditioned placement; rows are not a universal allocation (0% universal allocation authority)",
      "plane": "IFF-candidate",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "reported_rows": [
        484,
        485
      ],
      "reported_value": 2290649224,
      "reported_words": [
        136544765,
        2290649224
      ],
      "target_address": 8534044
    },
    {
      "catalog_planning_authority": false,
      "certainty": 95,
      "certainty_percent": 95,
      "certainty_reason": "The IMLA4 target register identity is strong and one tested campaign reports the exact IFF WRITE_DW pair/value; physical rows 486/487 are recipe-specific placement, not a universal allocation.",
      "execution_supported": false,
      "name": "FEATURE_OVERRIDE_SM_SPEED_SELECT_1",
      "placement_boundary": "roughly 95% for the words and demonstrated conditioned placement; rows are not a universal allocation (0% universal allocation authority)",
      "plane": "IFF-candidate",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "reported_rows": [
        486,
        487
      ],
      "reported_value": 8,
      "reported_words": [
        136544829,
        8
      ],
      "target_address": 8534048
    },
    {
      "catalog_planning_authority": false,
      "certainty": 0,
      "certainty_percent": 0,
      "certainty_reason": "Twelve-bit register identity is direct. Chain-1 bits 380..391 are a 35%-confidence public-source candidate, not a validated physical coordinate; retained same-die observations are zero against zero only.",
      "coordinate": null,
      "execution_supported": false,
      "name": "OPT_PERLINK_DISABLE",
      "plane": "FF",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "source_candidate_certainty_percent": 35,
      "source_candidate_coordinate": {
        "chain": 1,
        "start_bit": 380,
        "width": 12
      },
      "source_candidate_revision": "portz3r0/pico-ga100vfi-console@5575e2d93bf345bb3051f6797f1a42cdd97b3e6c",
      "source_candidate_role": "read-only replay guard; no nonzero same-die FF/register validation",
      "width": 12
    },
    {
      "bit": 28,
      "catalog_planning_authority": false,
      "certainty": 99,
      "certainty_percent": 99,
      "certainty_reason": "Rows 6/7 bit 28 are literal aliases. Native 20b0 reads data/control 1/0 with option 1, while two CMP images read 0/0; functional ECC remains unproved. FEATURE_READOUT ECC domain bits also read one on four CMP captures with ECC option zero.",
      "name": "OPT_ECC_EN",
      "plane": "conventional",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "primary_row": 6,
      "redundant_row": 7,
      "width": 1
    },
    {
      "bit": 29,
      "catalog_planning_authority": false,
      "certainty": 99,
      "certainty_percent": 99,
      "certainty_reason": "Rows 6/7 bit 29 are literal aliases; all compared cards read control zero, so sense semantics remain incomplete.",
      "functional_sufficiency_certainty_percent": 5,
      "name": "OPT_ECC_EN_CONTROL",
      "plane": "conventional",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "primary_row": 6,
      "redundant_row": 7,
      "sense_semantics_certainty_percent": 35,
      "width": 1
    },
    {
      "bit": 26,
      "catalog_planning_authority": false,
      "certainty": 99,
      "certainty_percent": 99,
      "certainty_reason": "The one-bit DP selector is direct at 0x820224 and aliases row 6/7 bit 26; native 20b0 reads zero and two CMP images read one, with a matching common IFF suffix. Functional throughput is separate.",
      "name": "OPT_SM_SPEED_SELECT_DP",
      "plane": "conventional",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "primary_row": 6,
      "redundant_row": 7,
      "width": 1
    },
    {
      "bit": 27,
      "candidate_role": "DP control/undo",
      "catalog_planning_authority": false,
      "certainty": 65,
      "certainty_percent": 65,
      "certainty_reason": "Rows 6/7 bit 27 are directly named as DP_CONTROL, but all compared cards read zero and the proposed undo behavior has no isolated cold functional proof.",
      "coordinate_certainty_percent": 99,
      "mechanism_confirmed": false,
      "name": "OPT_SM_SPEED_SELECT_DP_CONTROL",
      "plane": "conventional",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "primary_row": 6,
      "redundant_row": 7,
      "sense_semantics_certainty_percent": 35,
      "width": 1
    },
    {
      "bit": 11,
      "catalog_planning_authority": false,
      "certainty": 99,
      "certainty_percent": 99,
      "certainty_reason": "Rows 14/15 bit 11 are literal aliases; MIG sufficiency is unproved.",
      "name": "OPT_SW_SMC_DISABLE",
      "plane": "conventional",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "primary_row": 14,
      "redundant_row": 15,
      "width": 1
    },
    {
      "candidate_coordinate_set": [
        146,
        371
      ],
      "catalog_planning_authority": false,
      "certainty": 0,
      "certainty_percent": 0,
      "certainty_reason": "The set {bit146, bit371} maps to {NVJPG,OFA} in one functional campaign, but neither individual attribution is known; direct defect/status words are required.",
      "coordinate": null,
      "defect_register": "OPT_NVJPG_DEFECTIVE",
      "name": "OPT_NVJPG_DISABLE",
      "paired_with": "OPT_OFA_DISABLE",
      "plane": "FF",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "set_mapping_certainty_percent": 88,
      "width": 1
    },
    {
      "catalog_planning_authority": false,
      "certainty": 0,
      "certainty_percent": 0,
      "certainty_reason": "Two-bit option exists, but no physical FF coordinate is recovered.",
      "coordinate": null,
      "name": "OPT_NVENC_DISABLE",
      "plane": "FF",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "width": 2
    },
    {
      "candidate_coordinate_set": [
        146,
        371
      ],
      "catalog_planning_authority": false,
      "certainty": 0,
      "certainty_percent": 0,
      "certainty_reason": "The set {bit146, bit371} maps to {NVJPG,OFA} in one functional campaign, but neither individual attribution is known; direct defect/status words are required.",
      "coordinate": null,
      "defect_register": "OPT_OFA_DEFECTIVE",
      "name": "OPT_OFA_DISABLE",
      "paired_with": "OPT_NVJPG_DISABLE",
      "plane": "FF",
      "planning_allowed": false,
      "planning_allowed_semantics": "deprecated compatibility alias for catalog authority; not the specimen-scoped structural plannable evidence stage",
      "set_mapping_certainty_percent": 88,
      "width": 1
    }
  ],
  "planning_models": [
    "evidence-only",
    "public-model",
    "cross-checked-theory",
    "compare"
  ],
  "profile_aliases": {
    "specimen-hbm-to-defect-ceiling": "specimen-80gb-hbm"
  },
  "research_profiles": [
    {
      "id": "specimen-80gb-hbm",
      "intent": "Reduce HBM/FB disable masks to this die's observed defect masks; the computed target can be 64, 80 or 96 GiB.",
      "model_type": "specimen-derived",
      "stages": [
        {
          "fields": [
            "OPT_FBIO_DISABLE",
            "OPT_FBPA_DISABLE",
            "OPT_ROP_L2_DISABLE"
          ],
          "name": "memory-prerequisites",
          "pcie_bits": [],
          "purpose": "Prepare FBIO/FBPA/ROP-L2 before exposing more FBPs.",
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_FBP_DISABLE"
          ],
          "name": "memory-activation",
          "pcie_bits": [],
          "purpose": "Activate only non-defective FBPs after prerequisites.",
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "specimen-more-sm",
      "intent": "Reduce compute disable masks to this die's defect masks.",
      "model_type": "specimen-derived",
      "stages": [
        {
          "fields": [
            "OPT_ROP_L2_DISABLE"
          ],
          "name": "rop-l2-dependency",
          "pcie_bits": [],
          "purpose": "Address the public GSP-failure dependency before SM activation.",
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_TPC_GPC0_DISABLE",
            "OPT_TPC_GPC1_DISABLE",
            "OPT_TPC_GPC2_DISABLE",
            "OPT_TPC_GPC3_DISABLE",
            "OPT_TPC_GPC4_DISABLE",
            "OPT_TPC_GPC5_DISABLE",
            "OPT_TPC_GPC6_DISABLE",
            "OPT_TPC_GPC7_DISABLE",
            "OPT_PES_DISABLE"
          ],
          "name": "compute-prerequisites",
          "pcie_bits": [],
          "purpose": "Prepare TPC and PES topology before changing GPC activation.",
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_GPC_DISABLE"
          ],
          "name": "compute-activation",
          "pcie_bits": [],
          "purpose": "GPC is the final compute activation boundary.",
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "xray-common-permanent-topology",
      "intent": "One exact-current permanent-topology segment: reduce HBM and compute disable masks only to the normalized per-die defect closure, then stop for a cold validation before PCIe or identity work.",
      "model_type": "xray-best-evidence-segment",
      "stages": [
        {
          "fields": [
            "OPT_FBIO_DISABLE",
            "OPT_FBPA_DISABLE",
            "OPT_ROP_L2_DISABLE"
          ],
          "name": "memory-and-shared-prerequisites",
          "pcie_bits": [],
          "purpose": "Program FBIO, FBPA and the shared ROP/L2 dependency before either FBP or GPC becomes less disabled.",
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_TPC_GPC0_DISABLE",
            "OPT_TPC_GPC1_DISABLE",
            "OPT_TPC_GPC2_DISABLE",
            "OPT_TPC_GPC3_DISABLE",
            "OPT_TPC_GPC4_DISABLE",
            "OPT_TPC_GPC5_DISABLE",
            "OPT_TPC_GPC6_DISABLE",
            "OPT_TPC_GPC7_DISABLE",
            "OPT_PES_DISABLE"
          ],
          "name": "compute-prerequisites",
          "pcie_bits": [],
          "purpose": "Program normalized TPC and 3/3/2 PES closure while the parent GPC activation mask is unchanged.",
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_FBP_DISABLE"
          ],
          "name": "memory-activation",
          "pcie_bits": [],
          "purpose": "Reduce FBP disable only after every memory companion plane.",
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_GPC_DISABLE"
          ],
          "name": "compute-activation",
          "pcie_bits": [],
          "purpose": "Reduce GPC disable last, after TPC/PES and shared ROP/L2.",
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "specimen-nvlink-global",
      "intent": "Reduce the three-bit global NVLink group mask to the defect mask.",
      "model_type": "specimen-derived",
      "stages": [
        {
          "fields": [
            "OPT_NVLINK_DISABLE"
          ],
          "name": "nvlink-global-group",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "specimen-pcie-gen4-isolated",
      "intent": "Clear only the mapped/candidate PCIe generation gates.",
      "model_type": "specimen-derived",
      "stages": [
        {
          "fields": [],
          "name": "pcie-isolated-gates",
          "pcie_bits": [
            "OPT_DISABLE_GEN3_SPEED",
            "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE",
            "OPT_PCIE_BOOT_GEN23_DISABLE",
            "OPT_PCIE_BOOT_GEN3_DISABLE"
          ],
          "purpose": null,
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "specimen-pcie-gen4-a100-exact",
      "intent": "Isolated gates plus the reported whole-word A100 MAGIC_D projection.",
      "model_type": "specimen-derived",
      "stages": [
        {
          "fields": [],
          "name": "pcie-isolated-gates",
          "pcie_bits": [
            "OPT_DISABLE_GEN3_SPEED",
            "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE",
            "OPT_PCIE_BOOT_GEN23_DISABLE",
            "OPT_PCIE_BOOT_GEN3_DISABLE"
          ],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [],
          "name": "pcie-a100-exact-block47",
          "pcie_bits": [],
          "purpose": "Reported functional sequence first clears the remaining block-47 MAGIC_D projection.",
          "raw_blocks": [
            {
              "block": 47,
              "chain": 2,
              "expected": 81,
              "target": 0
            }
          ]
        },
        {
          "fields": [],
          "name": "pcie-a100-exact-block46",
          "pcie_bits": [],
          "purpose": "Reported functional sequence then clears the block-46 empirical bit.",
          "raw_blocks": [
            {
              "block": 46,
              "chain": 2,
              "expected": 40960,
              "target": 32768
            }
          ]
        }
      ]
    },
    {
      "id": "specimen-a100-20b5-identity",
      "intent": "Retain the historical paired-0x20b5 conversion hypothesis for artifact compatibility; numeric equality is not native A100 identity equivalence. Identity remains the last candidate stage.",
      "model_type": "specimen-derived",
      "stages": [
        {
          "fields": [
            "OPT_PCIE_DEVIDA",
            "OPT_PCIE_DEVIDB"
          ],
          "name": "identity-last",
          "pcie_bits": [],
          "purpose": "Model the legacy A=0x20b5/B=0x20b5 pair only; the comparative native A100 table reports A=0x20b5/B=0x20f5.",
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "review-a100-identity-a-only",
      "intent": "Compare an A-only 0x20b5 identity route while preserving this card's DEVIDB; no physical row operation is generated.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "no same-die cold-persisted A-only conversion package, VBIOS/InfoROM compatibility proof or electrically qualified OTP transaction",
            "evidence_limit": "a source option shows the route is representable, not that it cold-boots or works with the selected ROM/InfoROM",
            "feature": "A100 PCI identity, A-only hypothesis",
            "plane": "FF-logical-review-only",
            "source_revision": "sayhellotojungle/cmp170hx-ffcalc@2a438ba:--skip pcie_devidb",
            "target_devida": "0x20b5",
            "target_devidb": "preserve-exact-current-value"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-a100-identity-native-table-pair",
      "intent": "Compare the reported native A100 PCIe 80-GB A=0x20b5/B=0x20f5 pair; no physical row operation is generated.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "native-pair attribution and route sufficiency need same-die pre/post/cold captures, selected ROM/InfoROM validation and electrically qualified OTP execution",
            "evidence_limit": "the comparative table is retained, but its underlying native-card raw capture and a same-die conversion transcript are not",
            "feature": "A100 PCI identity, comparative native-table pair",
            "plane": "FF-logical-review-only",
            "source_revision": "JRex286 comparative GA100 BAR0 table; ffcalc@2a438ba and CiMP@6cd5807 target this pair",
            "target_devida": "0x20b5",
            "target_devidb": "0x20f5"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "specimen-sys-pipe-to-defect-experimental",
      "intent": "Reduce SYS_PIPE to its observed defect mask as a separately reviewable experiment.",
      "model_type": "specimen-derived",
      "stages": [
        {
          "fields": [
            "OPT_SYS_PIPE_DISABLE"
          ],
          "name": "sys-pipe-experimental",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "specimen-media-mig-to-defect-experimental",
      "intent": "Reduce SYS_PIPE and NVDEC disable masks to direct per-die defect masks, then clear the inseparable NVJPG/OFA candidate pair only when both direct defect words are zero. NVENC is not included.",
      "model_type": "specimen-derived-experimental",
      "stages": [
        {
          "fields": [
            "OPT_SYS_PIPE_DISABLE"
          ],
          "name": "mig-system-pipe-to-defect",
          "pcie_bits": [],
          "purpose": "Prepare only non-defective system-pipe instances; this is the reported FF prerequisite for eight-way MIG enumeration.",
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_NVDEC_DISABLE"
          ],
          "name": "nvdec-to-defect",
          "pcie_bits": [],
          "purpose": "Enable only decoder instances not marked defective by the direct GA100 defect word.",
          "raw_blocks": []
        },
        {
          "fields": [
            "NVJPG_OFA_DISABLE_CANDIDATE_BIT146",
            "NVJPG_OFA_DISABLE_CANDIDATE_BIT371"
          ],
          "name": "nvjpg-ofa-inseparable-pair",
          "pcie_bits": [],
          "purpose": "Treat both candidate bits as one inseparable logical intent; hardware still receives sequential append operations with an unavoidable asymmetric prefix, and individual NVJPG-versus-OFA attribution remains unknown.",
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "public-corrected-cmpglitch-intent",
      "intent": "Rebuild the reported conversion intent per specimen with corrected dependencies and rows.",
      "model_type": "public-corrected",
      "public_source": "cmpglitch-reported-card",
      "stages": [
        {
          "fields": [
            "OPT_FBIO_DISABLE",
            "OPT_FBPA_DISABLE",
            "OPT_ROP_L2_DISABLE"
          ],
          "name": "memory-prerequisites",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_FBP_DISABLE"
          ],
          "name": "memory-activation",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_TPC_GPC0_DISABLE",
            "OPT_TPC_GPC1_DISABLE",
            "OPT_TPC_GPC2_DISABLE",
            "OPT_TPC_GPC3_DISABLE",
            "OPT_TPC_GPC4_DISABLE",
            "OPT_TPC_GPC5_DISABLE",
            "OPT_TPC_GPC6_DISABLE",
            "OPT_TPC_GPC7_DISABLE",
            "OPT_PES_DISABLE"
          ],
          "name": "compute-prerequisites",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_GPC_DISABLE"
          ],
          "name": "compute-activation",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [],
          "name": "pcie-isolated-gates",
          "pcie_bits": [
            "OPT_DISABLE_GEN3_SPEED",
            "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE",
            "OPT_PCIE_BOOT_GEN23_DISABLE",
            "OPT_PCIE_BOOT_GEN3_DISABLE"
          ],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [],
          "name": "pcie-a100-exact-block47",
          "pcie_bits": [],
          "purpose": "Reported functional sequence first clears the remaining block-47 MAGIC_D projection.",
          "raw_blocks": [
            {
              "block": 47,
              "chain": 2,
              "expected": 81,
              "target": 0
            }
          ]
        },
        {
          "fields": [],
          "name": "pcie-a100-exact-block46",
          "pcie_bits": [],
          "purpose": "Reported functional sequence then clears the block-46 empirical bit.",
          "raw_blocks": [
            {
              "block": 46,
              "chain": 2,
              "expected": 40960,
              "target": 32768
            }
          ]
        },
        {
          "fields": [
            "OPT_PCIE_DEVIDA",
            "OPT_PCIE_DEVIDB"
          ],
          "name": "identity-last",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "public-corrected-dstoro-intent",
      "intent": "Rebuild the public no-identity topology/PCIe intent per specimen with dependency ordering.",
      "model_type": "public-corrected",
      "public_source": "dstoro-plan-2026-11-17",
      "stages": [
        {
          "fields": [
            "OPT_FBIO_DISABLE",
            "OPT_FBPA_DISABLE",
            "OPT_ROP_L2_DISABLE"
          ],
          "name": "memory-prerequisites",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_FBP_DISABLE"
          ],
          "name": "memory-activation",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_TPC_GPC0_DISABLE",
            "OPT_TPC_GPC1_DISABLE",
            "OPT_TPC_GPC2_DISABLE",
            "OPT_TPC_GPC3_DISABLE",
            "OPT_TPC_GPC4_DISABLE",
            "OPT_TPC_GPC5_DISABLE",
            "OPT_TPC_GPC6_DISABLE",
            "OPT_TPC_GPC7_DISABLE",
            "OPT_PES_DISABLE"
          ],
          "name": "compute-prerequisites",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_GPC_DISABLE"
          ],
          "name": "compute-activation",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [],
          "name": "pcie-isolated-gates",
          "pcie_bits": [
            "OPT_DISABLE_GEN3_SPEED",
            "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE",
            "OPT_PCIE_BOOT_GEN23_DISABLE",
            "OPT_PCIE_BOOT_GEN3_DISABLE"
          ],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [],
          "name": "pcie-a100-exact-block46-dstoro-order",
          "pcie_bits": [],
          "purpose": "Danylo source order: block 46 before block 47.",
          "raw_blocks": [
            {
              "block": 46,
              "chain": 2,
              "expected": 40960,
              "target": 32768
            }
          ]
        },
        {
          "fields": [],
          "name": "pcie-a100-exact-block47-dstoro-order",
          "pcie_bits": [],
          "purpose": "Danylo source order: block 47 after block 46.",
          "raw_blocks": [
            {
              "block": 47,
              "chain": 2,
              "expected": 81,
              "target": 0
            }
          ]
        }
      ]
    },
    {
      "id": "xray-best-evidence-a100-conversion",
      "intent": "Full strongest-evidence conversion candidate, with uncertain features kept separate.",
      "model_type": "xray-best-evidence",
      "stages": [
        {
          "fields": [
            "OPT_FBIO_DISABLE",
            "OPT_FBPA_DISABLE",
            "OPT_ROP_L2_DISABLE"
          ],
          "name": "memory-prerequisites",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_FBP_DISABLE"
          ],
          "name": "memory-activation",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_TPC_GPC0_DISABLE",
            "OPT_TPC_GPC1_DISABLE",
            "OPT_TPC_GPC2_DISABLE",
            "OPT_TPC_GPC3_DISABLE",
            "OPT_TPC_GPC4_DISABLE",
            "OPT_TPC_GPC5_DISABLE",
            "OPT_TPC_GPC6_DISABLE",
            "OPT_TPC_GPC7_DISABLE",
            "OPT_PES_DISABLE"
          ],
          "name": "compute-prerequisites",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [
            "OPT_GPC_DISABLE"
          ],
          "name": "compute-activation",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [],
          "name": "pcie-isolated-gates",
          "pcie_bits": [
            "OPT_DISABLE_GEN3_SPEED",
            "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE",
            "OPT_PCIE_BOOT_GEN23_DISABLE",
            "OPT_PCIE_BOOT_GEN3_DISABLE"
          ],
          "purpose": null,
          "raw_blocks": []
        },
        {
          "fields": [],
          "name": "pcie-a100-exact-block47",
          "pcie_bits": [],
          "purpose": "Reported functional sequence first clears the remaining block-47 MAGIC_D projection.",
          "raw_blocks": [
            {
              "block": 47,
              "chain": 2,
              "expected": 81,
              "target": 0
            }
          ]
        },
        {
          "fields": [],
          "name": "pcie-a100-exact-block46",
          "pcie_bits": [],
          "purpose": "Reported functional sequence then clears the block-46 empirical bit.",
          "raw_blocks": [
            {
              "block": 46,
              "chain": 2,
              "expected": 40960,
              "target": 32768
            }
          ]
        },
        {
          "fields": [
            "OPT_PCIE_DEVIDA",
            "OPT_PCIE_DEVIDB"
          ],
          "name": "identity-last",
          "pcie_bits": [],
          "purpose": null,
          "raw_blocks": []
        }
      ]
    },
    {
      "id": "review-ss0-iff",
      "intent": "Inventory the reported SS0 feature-override IFF record without treating its values or rows as portable.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "conditioned use requires blank rows 484-487, live IFF start 488, a valid complete suffix and exact collision/replay checks; universal placement remains 0% and execution is unqualified",
            "coordinate_certainty_percent": 95,
            "feature": "SS0",
            "meaning": "IMLA0-3/FMLA/FFMA/DP throttle override",
            "plane": "IFF",
            "portable_placement_certainty_percent": 0,
            "reported_rows": [
              484,
              485
            ],
            "reported_words": [
              "0x082381fd",
              "0x88888888"
            ],
            "target_mmio": "0x0082381c",
            "target_register": "FEATURE_OVERRIDE_SM_SPEED_SELECT"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-ss1-iff",
      "intent": "Inventory the reported SS1 feature-override IFF record without conflating IMLA4 with FP64.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "row 487 is usable only under the same exact blank-row/live-start/suffix/collision conditions; universal placement remains 0% and execution is unqualified",
            "coordinate_certainty_percent": 95,
            "feature": "SS1",
            "meaning": "IMLA4 throttle override; not the FP64 selector",
            "plane": "IFF",
            "portable_placement_certainty_percent": 0,
            "reported_rows": [
              486,
              487
            ],
            "reported_words": [
              "0x0823823d",
              "0x00000008"
            ],
            "target_mmio": "0x00823820",
            "target_register": "FEATURE_OVERRIDE_SM_SPEED_SELECT_1"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-dp-conventional",
      "intent": "Inventory the FP64 speed selector and proposed adjacent control/undo fuse as conventional-fuse research only.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "primary/redundant sense, RIR interaction and isolated cold proof of bit 27 are unresolved",
            "control_name": "OPT_SM_SPEED_SELECT_DP_CONTROL",
            "control_or_undo_bit": 27,
            "control_semantics_certainty_percent": 65,
            "feature": "FP64/DP",
            "plane": "conventional-primary-redundant",
            "rows": [
              6,
              7
            ],
            "selector_bit": 26,
            "selector_coordinate_certainty_percent": 99,
            "selector_name": "OPT_SM_SPEED_SELECT_DP"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-ecc-conventional",
      "intent": "Inventory the ECC enable and adjacent control fuse without claiming a complete ECC recipe.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "sense/control polarity, RIR, memory-domain gates, firmware policy and error-injection validation are unresolved",
            "control_bit": 29,
            "control_name": "OPT_ECC_EN_CONTROL",
            "coordinate_certainty_percent": 99,
            "enable_bit": 28,
            "enable_name": "OPT_ECC_EN",
            "feature": "ECC",
            "feature_sufficiency_certainty_percent": 45,
            "plane": "conventional-primary-redundant",
            "rows": [
              6,
              7
            ]
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-nvenc-unsupported",
      "intent": "Make NVENC's absence from the physical plan explicit rather than silently omitting it.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "no defensible GA100 physical coordinate or populated-engine evidence exists",
            "direct_registers": [
              "OPT_NVENC_DISABLE",
              "OPT_NVENC_DISABLE_CP",
              "OPT_NVENC_DEFECTIVE",
              "CTRL_OPT_NVENC",
              "STATUS_OPT_NVENC",
              "PTOP_SCAL_NUM_NVENCS"
            ],
            "feature": "NVENC",
            "instance_count_register_width_bits": 5,
            "option_control_defect_status_width_bits": 2,
            "physical_coordinate_certainty_percent": 0,
            "plane": "unknown",
            "populated_engine_evidence": "none",
            "production_a100_absence_certainty_percent": 99,
            "ptop_instance_count_is_inventory_only": true,
            "retained_four_card_unusable_engine_inference_percent": 97,
            "supported_permanent_unlock_target_percent": 0
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-nvlink-per-link-unsupported",
      "intent": "Separate the unvalidated twelve-link disable candidate from the three global IOCTRL group bits.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "physical coordinate, board routing, ROM/GSP policy and link training are unresolved",
            "direct_register": "OPT_PERLINK_DISABLE",
            "direct_width_bits": 12,
            "feature": "per-link NVLink",
            "global_group_candidate": "Chain-1 bits 368..370 are not this field",
            "physical_coordinate_certainty_percent": 0,
            "plane": "unknown",
            "source_candidate_certainty_percent": 35,
            "source_candidate_coordinate": {
              "chain": 1,
              "start_bit": 380,
              "width": 12
            },
            "source_candidate_revision": "portz3r0/pico-ga100vfi-console@5575e2d93bf345bb3051f6797f1a42cdd97b3e6c",
            "source_candidate_role": "read-only replay guard, without a nonzero same-die FF/register match"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-reconfig-last-sm-ff",
      "intent": "Inventory the reported per-specimen RECONFIG FF record for the last SMs without treating its GPC pair or word as portable.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "the affected GPC pair differs by card; complete defect, status, override, FF replay and cold evidence are absent; no specimen-derived RECONFIG allocator exists",
            "feature": "TPC RECONFIG / last SMs",
            "newer_map_bytes": [
              {
                "block": 24,
                "chain": 1,
                "coordinate_certainty_percent": 35,
                "evidence": "stride extrapolation",
                "gpc": 0,
                "shift": 8,
                "width": 8
              },
              {
                "block": 25,
                "chain": 1,
                "coordinate_certainty_percent": 35,
                "evidence": "stride extrapolation",
                "gpc": 1,
                "shift": 0,
                "width": 8
              },
              {
                "block": 25,
                "chain": 1,
                "coordinate_certainty_percent": 35,
                "evidence": "stride extrapolation",
                "gpc": 2,
                "shift": 8,
                "width": 8
              },
              {
                "block": 26,
                "chain": 1,
                "coordinate_certainty_percent": 70,
                "evidence": "reported specimen correlation",
                "gpc": 3,
                "shift": 0,
                "width": 8
              },
              {
                "block": 26,
                "chain": 1,
                "coordinate_certainty_percent": 70,
                "evidence": "reported specimen correlation",
                "gpc": 4,
                "shift": 8,
                "width": 8
              },
              {
                "block": 27,
                "chain": 1,
                "coordinate_certainty_percent": 70,
                "evidence": "reported specimen correlation",
                "gpc": 5,
                "shift": 0,
                "width": 8
              },
              {
                "block": 27,
                "chain": 1,
                "coordinate_certainty_percent": 35,
                "evidence": "stride extrapolation",
                "gpc": 6,
                "shift": 8,
                "width": 8
              },
              {
                "block": 28,
                "chain": 1,
                "coordinate_certainty_percent": 70,
                "evidence": "reported specimen correlation",
                "gpc": 7,
                "shift": 0,
                "width": 8
              }
            ],
            "newer_map_certainty_reason": "GPC3/4/5/7 have source-reported FF/register correlations without independent retained raw captures; GPC0/1/2/6 are only contiguous-byte extrapolations",
            "newer_map_source_revision": "sayhellotojungle-cmp170hx-ffcalc@30f46ff663fe6d631a70b42d0399926aab06b943:ffcalc/optionmap.py:29-71",
            "newer_map_status_equation_claim": "STATUS = DISABLE | DEFECTIVE | CTRL_OPT | (RECONFIG & ~RECONFIG_OVR); independently unverified",
            "plane": "FF",
            "portable_target_certainty_percent": 0,
            "reported_block": 26,
            "reported_chain": 1,
            "reported_coordinate_certainty_percent": 80,
            "reported_effect": "one Allspark specimen cleared its GPC3/GPC4 RECONFIG pair and gained four SMs",
            "reported_word": "0x00000681",
            "source_revision": "darkmaniac7-cmp170hx-8gb-vfi-tools@f422f80:docs/FUSES.md:150-153,280"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-speed-select-ff",
      "intent": "Inventory the reported FF speed-select records without turning specimen words into a portable throttle-unlock recipe.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "blocker": "the values are community specimen records, include nonzero data, and lack an independently qualified field-to-FF encoder and cold-boot proof",
            "feature": "scalar FP/integer speed selectors",
            "plane": "FF",
            "portable_target_certainty_percent": 0,
            "reported_coordinate_certainty_percent": 75,
            "reported_records": [
              {
                "block": 78,
                "chain": 2,
                "word": "0x00001382"
              },
              {
                "block": 79,
                "chain": 2,
                "word": "0x2e0013c2"
              }
            ],
            "reported_semantics_certainty_percent": 50,
            "source_revision": "darkmaniac7-cmp170hx-8gb-vfi-tools@f422f80:docs/FUSES.md:281-282"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-row-remapper-conventional",
      "intent": "Inventory the proposed conventional row-remapper enable pair without claiming an ECC or repair recipe.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "bit": 5,
            "blocker": "primary/redundant sense, RIR interaction, polarity, remap data, ECC enable/control dependencies and isolated cold validation are unresolved",
            "coordinate_certainty_percent": 60,
            "feature": "row remapper",
            "feature_sufficiency_certainty_percent": 20,
            "interaction_source_revision": "darkmaniac7-cmp170hx-8gb-vfi-tools@6c58aca70456092f92300653a72050bb2a1f7f43:docs/FUSES.md:364-377",
            "plane": "conventional-primary-redundant",
            "reported_adverse_interaction": "CiMP 2026-12-08 reports one converted die where a remapper action with ECC control set broke runtime ECC/GSP boot; raw same-die evidence is not retained here",
            "reported_name": "OPT_ROW_REMAPPER_EN",
            "rows": [
              48,
              49
            ],
            "source_revision": "darkmaniac7-cmp170hx-8gb-vfi-tools@f422f80:docs/FUSES.md:324"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-vgx-conventional",
      "intent": "Inventory the proposed conventional VGX/vGPU enable pair without claiming license or firmware enablement.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "bit": 19,
            "blocker": "coordinate provenance is community-only and vGPU also depends on signed software, licensing and firmware policy",
            "coordinate_certainty_percent": 60,
            "feature": "VGX/vGPU",
            "feature_sufficiency_certainty_percent": 10,
            "plane": "conventional-primary-redundant",
            "reported_name": "OPT_VGX_EN",
            "rows": [
              22,
              23
            ],
            "source_revision": "darkmaniac7-cmp170hx-8gb-vfi-tools@f422f80:docs/FUSES.md:325"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-opengl-conventional",
      "intent": "Inventory the proposed conventional OpenGL enable pair without claiming a complete graphics enablement path.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "bit": 18,
            "blocker": "polarity, sense/control behavior, RIR and the remaining display/graphics policy dependencies are unresolved",
            "coordinate_certainty_percent": 60,
            "feature": "OpenGL enable",
            "feature_sufficiency_certainty_percent": 10,
            "plane": "conventional-primary-redundant",
            "reported_name": "OPT_OPENGL_EN",
            "rows": [
              6,
              7
            ],
            "source_revision": "darkmaniac7-cmp170hx-8gb-vfi-tools@f422f80:docs/FUSES.md:326"
          }
        ]
      },
      "stages": []
    },
    {
      "id": "review-ttu-conventional",
      "intent": "Inventory the proposed TTU/poison conventional pair without equating one fuse with a safe poison-policy change.",
      "model_type": "review-only-unsupported",
      "review_only": {
        "compiler_eligible": false,
        "operation_count_required": 0,
        "runtime_eligible": false,
        "subjects": [
          {
            "bit": 21,
            "blocker": "field identity, polarity, safety consequences, primary/redundant sense and isolated validation are unresolved",
            "coordinate_certainty_percent": 55,
            "feature": "TTU / poison feature readout",
            "feature_sufficiency_certainty_percent": 10,
            "plane": "conventional-primary-redundant",
            "reported_effect": "FEATURE_READOUT bit 9 clear",
            "rows": [
              2,
              3
            ],
            "source_revision": "darkmaniac7-cmp170hx-8gb-vfi-tools@f422f80:docs/FUSES.md:328"
          }
        ]
      },
      "stages": []
    }
  ],
  "runtime_field_policy": {
    "NVJPG_OFA_DISABLE_CANDIDATE_BIT146": [
      [
        [
          1,
          9,
          2,
          1
        ]
      ],
      "paired_disable_candidate",
      false
    ],
    "NVJPG_OFA_DISABLE_CANDIDATE_BIT371": [
      [
        [
          1,
          23,
          3,
          1
        ]
      ],
      "paired_disable_candidate",
      false
    ],
    "OPT_DISABLE_GEN3_SPEED": [
      [
        [
          2,
          39,
          9,
          1
        ]
      ],
      "disable_bit",
      false
    ],
    "OPT_FBIO_DISABLE": [
      [
        [
          1,
          5,
          3,
          13
        ],
        [
          1,
          6,
          0,
          11
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_FBPA_DISABLE": [
      [
        [
          1,
          6,
          11,
          5
        ],
        [
          1,
          7,
          0,
          16
        ],
        [
          1,
          8,
          0,
          3
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_FBP_DISABLE": [
      [
        [
          1,
          19,
          3,
          12
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_GPC_DISABLE": [
      [
        [
          1,
          8,
          3,
          8
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_NVDEC_DISABLE": [
      [
        [
          1,
          8,
          11,
          5
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_PCIE_BOOT_GEN23_DISABLE": [
      [
        [
          2,
          49,
          6,
          1
        ]
      ],
      "disable_bit",
      false
    ],
    "OPT_PCIE_BOOT_GEN3_DISABLE": [
      [
        [
          2,
          49,
          7,
          1
        ]
      ],
      "disable_bit",
      false
    ],
    "OPT_PCIE_DEVIDA": [
      [
        [
          2,
          37,
          1,
          15
        ],
        [
          2,
          38,
          0,
          1
        ]
      ],
      "identity",
      false
    ],
    "OPT_PCIE_DEVIDB": [
      [
        [
          2,
          38,
          1,
          15
        ],
        [
          2,
          39,
          0,
          1
        ]
      ],
      "identity",
      false
    ],
    "OPT_PES_DISABLE": [
      [
        [
          1,
          15,
          11,
          5
        ],
        [
          1,
          16,
          0,
          16
        ],
        [
          1,
          17,
          0,
          3
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_ROP_L2_DISABLE": [
      [
        [
          1,
          19,
          15,
          1
        ],
        [
          1,
          20,
          0,
          16
        ],
        [
          1,
          21,
          0,
          7
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_SYS_PIPE_DISABLE": [
      [
        [
          1,
          23,
          4,
          8
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_TPC_GPC0_DISABLE": [
      [
        [
          1,
          11,
          11,
          5
        ],
        [
          1,
          12,
          0,
          3
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_TPC_GPC1_DISABLE": [
      [
        [
          1,
          12,
          3,
          8
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_TPC_GPC2_DISABLE": [
      [
        [
          1,
          12,
          11,
          5
        ],
        [
          1,
          13,
          0,
          3
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_TPC_GPC3_DISABLE": [
      [
        [
          1,
          13,
          3,
          8
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_TPC_GPC4_DISABLE": [
      [
        [
          1,
          13,
          11,
          5
        ],
        [
          1,
          14,
          0,
          3
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_TPC_GPC5_DISABLE": [
      [
        [
          1,
          14,
          3,
          8
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_TPC_GPC6_DISABLE": [
      [
        [
          1,
          14,
          11,
          5
        ],
        [
          1,
          15,
          0,
          3
        ]
      ],
      "disable_mask",
      true
    ],
    "OPT_TPC_GPC7_DISABLE": [
      [
        [
          1,
          15,
          3,
          8
        ]
      ],
      "disable_mask",
      true
    ],
    "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE": [
      [
        [
          2,
          47,
          3,
          1
        ]
      ],
      "disable_bit",
      false
    ]
  },
  "runtime_profiles": {
    "specimen-80gb-hbm": [
      [
        "OPT_FBIO_DISABLE",
        "OPT_FBPA_DISABLE",
        "OPT_FBP_DISABLE",
        "OPT_ROP_L2_DISABLE"
      ],
      [
        "memory-prerequisites",
        "memory-activation"
      ]
    ],
    "specimen-a100-20b5-identity": [
      [
        "OPT_PCIE_DEVIDA",
        "OPT_PCIE_DEVIDB"
      ],
      [
        "identity-last"
      ]
    ],
    "specimen-media-mig-to-defect-experimental": [
      [
        "NVJPG_OFA_DISABLE_CANDIDATE_BIT146",
        "NVJPG_OFA_DISABLE_CANDIDATE_BIT371",
        "OPT_NVDEC_DISABLE",
        "OPT_SYS_PIPE_DISABLE"
      ],
      [
        "mig-system-pipe-to-defect",
        "nvdec-to-defect",
        "nvjpg-ofa-inseparable-pair"
      ]
    ],
    "specimen-more-sm": [
      [
        "OPT_GPC_DISABLE",
        "OPT_PES_DISABLE",
        "OPT_ROP_L2_DISABLE",
        "OPT_TPC_GPC0_DISABLE",
        "OPT_TPC_GPC1_DISABLE",
        "OPT_TPC_GPC2_DISABLE",
        "OPT_TPC_GPC3_DISABLE",
        "OPT_TPC_GPC4_DISABLE",
        "OPT_TPC_GPC5_DISABLE",
        "OPT_TPC_GPC6_DISABLE",
        "OPT_TPC_GPC7_DISABLE"
      ],
      [
        "rop-l2-dependency",
        "compute-prerequisites",
        "compute-activation"
      ]
    ],
    "specimen-pcie-gen4-isolated": [
      [
        "OPT_DISABLE_GEN3_SPEED",
        "OPT_PCIE_BOOT_GEN23_DISABLE",
        "OPT_PCIE_BOOT_GEN3_DISABLE",
        "PCIE_MAGIC_BITS_D_GEN4_SPEED_DISABLE"
      ],
      [
        "pcie-isolated-gates"
      ]
    ],
    "specimen-sys-pipe-to-defect-experimental": [
      [
        "OPT_SYS_PIPE_DISABLE"
      ],
      [
        "sys-pipe-experimental"
      ]
    ],
    "xray-common-permanent-topology": [
      [
        "OPT_FBIO_DISABLE",
        "OPT_FBPA_DISABLE",
        "OPT_FBP_DISABLE",
        "OPT_GPC_DISABLE",
        "OPT_PES_DISABLE",
        "OPT_ROP_L2_DISABLE",
        "OPT_TPC_GPC0_DISABLE",
        "OPT_TPC_GPC1_DISABLE",
        "OPT_TPC_GPC2_DISABLE",
        "OPT_TPC_GPC3_DISABLE",
        "OPT_TPC_GPC4_DISABLE",
        "OPT_TPC_GPC5_DISABLE",
        "OPT_TPC_GPC6_DISABLE",
        "OPT_TPC_GPC7_DISABLE"
      ],
      [
        "memory-and-shared-prerequisites",
        "compute-prerequisites",
        "memory-activation",
        "compute-activation"
      ]
    ]
  },
  "schema": "170hx-xray-unlock-plan-doc-contract-v1",
  "versions": {
    "backend": "1.1.2",
    "backend_id": "ga100-vfi-ff-append-v1",
    "candidate": "0.6.3",
    "compiler": "0.6.1",
    "frontend": "4.10.0"
  }
}
```

<!-- XRAY-PLAN-CONTRACT-JSON:END -->
