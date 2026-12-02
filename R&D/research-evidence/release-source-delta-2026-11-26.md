# 2026-11-26 release-source delta and adversarial reconciliation

This note records the evidence incorporated after the 2026-11-23 XRAY seal.
It is deliberately narrower than the main runbook: its job is to pin the new
inputs, state what they do and do not establish, and prevent a recent public
claim from silently outranking stronger contradictory evidence.

## Pinned inputs

| Input | Revision or SHA-256 | Source time | Role |
|---|---|---|---|
| `repeaterdroid/cmp170hx-mig-nvdec-nvjpg-ofa-unlock` | `e3826fee39583f1e8f03ef97c1914f3631f1c005` | commit authored 2026-11-22 | One-card irreversible burn report, register delta and functional report |
| `sayhellotojungle/cmp170hx-ffcalc` | `3d157f254991904674fb0f47d5e236ac4f9b5ce7` | commit authored 2026-11-25 | New `--mig` planner implementation to audit, not programming authority |
| `portz3r0/pico-ga100vfi-console` | `aba33dc63466f6ca013bc7860cee24cdec6d5c4d` | commit authored 2026-11-26 | Current glitch-console, campaign and per-die planning comparison source; includes inter-shot cooldown and VRM-unlock refusal safeguards |
| `kprinssu/ga100-ff-tools` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` | commit authored 2026-11-20 | Public tool capability/omission comparison source |
| JRex286 fuse gist | `0db3baa71954009c4e2269544b6b74a67f1fa08e` | commit authored 2026-05-31 | Register-name and feature-override comparison source |
| repeaterdroid `README.md` | `78b2e09fa1336953a2b30f74a066cc4504ddedbe93a1e68bbe67059c1e24e7de` | repository pin above | Exact prose report under review |
| ffcalc `optionmap.py` | `26f887d39dfb46251b1e30d149a28ac4560e088ba4eae8a301fe36e4dca6133f` | repository pin above | Exact field map under review |
| `Double_Precision__SS1.txt` | `f1dce77f6a911deeca779f820409ccdbb05e5c2ce6349027e880ff50dc0d9327` | local mtime 2026-11-26 09:18:46 +0100 | Supplied DP/control-bit reconciliation |
| `allspark.md` | `8fded81fc28a994441c5a776bcad70009e30b57da0dd849f4a7d97ad037cf671` | local mtime 2026-11-26 04:27:49 +0100 | Secondary synthesis; each claim still needs primary support |
| `darkmaniac7/cmp170hx-8gb-vfi-tools` | `1e59fd5acedd22df0ea7fef2108156d9f7f0778b` | commit authored 2026-11-25 | Current hosted Allspark, 80-GiB per-card driver geometry patch and CMP-retained Gen4 path |
| Hosted `docs/ALLSPARK.md` | `bf65af76dec00a590f85bee0d5960bd51d8c867a8171a77463d897f1e5c18df7` | repository pin above | Byte-identical supplied Allspark body plus a five-line author/host preamble |
| Hosted `docs/GUIDE.md` | `c06f6c3b0040ec604c75391c88239d698d937130391dd848089cdd91e8e899a0` | repository pin above | Seven-card November field report and operating guide; not a universal descriptor or electrical qualification |
| Hosted `driver/fb-geometry-80g.patch` | `55a6bedd120545ab5c1e3b41aae402c889a3e161c74d85a7940e1b04df12b675` | repository pin above | Defect-preserving 10-active-FBP/80-GiB driver policy for one named driver stack |
| `ga100-ff-tools` release audit | [`ga100-ff-tools-release-coverage-2026-11-26.md`](ga100-ff-tools-release-coverage-2026-11-26.md) | generated 2026-11-26 | Capability matrix, direct contradictions and corrected XRAY behavior |
| Exact-current semantic set | [`170hx-xray-ai-ws-current-semantic-v4.2.0-2026-11-26/`](170hx-xray-ai-ws-current-semantic-v4.2.0-2026-11-26/) | captured 2026-11-26 09:58–10:01 UTC | Four per-card Level-3 MAIN/RIR observations and same-capture candidate product |
| Live ABI-5 thermal set | [`170hx-xray-ai-ws-thermal-abi5-live-2026-11-26/`](170hx-xray-ai-ws-thermal-abi5-live-2026-11-26/) | captured 2026-11-26 10:03 UTC | Four-card helper-1.5.1/ABI-5 pure and acknowledged semantic/HBM observations |

The date ordering is evidence metadata, not a correctness oracle. A later
planner remains wrong when it contradicts a direct descriptor or makes a
logically invalid inference.

All 41 Git working copies under `research-sources/` and
`cmp170hx-research-sources/` were fetched on 2026-11-26. Clean, strictly-behind
copies were fast-forwarded. The only fetch failure was the already-local
`ggualerz/cmp170hx10g-to-80g` mirror because its remote now returns “repository
not found.” The two `ga100vfi` source copies were deliberately not merged:
local `b71e399` retains the source import while current upstream `39b7bfe`
replaces it with a README, so they are a one-commit/one-commit research fork,
not a safe fast-forward. The dirty `envytools` worktree was preserved.

The supplied `allspark.md` and hosted `docs/ALLSPARK.md` are not independent
corroboration: after the hosted copy's five-line author/hosting insertion, the
remaining byte sequence is identical. Claims appearing in both retain
one-source weight.

## Latest console campaign-safety delta

The 2026-11-26 `portz3r0` head adds four bounded implementation facts:

| Commit | Directly established behavior | Boundary |
|---|---|---|
| `7a3c7a345ada125473b6b0a0b77c68ca057839d3` | The classifier's `EN_SW_OVERRIDE` write is opt-in; default classification reads it and leaves that check out of the verdict. | 100% control-flow fact. Opting in persists within the boot and contaminates later physical-row/persistence experiments; read-only default does not make the whole external tool an XRAY acquisition backend. |
| `aba33dc63466f6ca013bc7860cee24cdec6d5c4d` | CLI and GUI campaigns default to a 10-second stop-aware inter-shot delay, clamped to 0–120 seconds; link-lost shots also rest because their pulse fired. | 100% code fact. The motivating 100-shots-in-about-two-minutes fatigue/noise event is an author report; 10 seconds is not a universal electrically qualified value. |
| `b403679c1f67d622151d2e017000cec1348fcdff` | The one-shot CLI attempt now invokes VRM unlock first; earlier shots could silently do nothing against a locked VRM. | 100% control-flow fact; successful unlock still does not prove the commanded rail waveform. |
| `58094bb130351386d191760acd32722bb49416ad` | Adds the missing `--fast` and `--hold-ms` arguments that previously crashed `attempt`. | 100% parser/command fact, no hardware conclusion. |
| `c5261fa7f6cd3573a843fbf325d884143e35b4aa` | Retains an exhausted lab firmware campaign and rollback to the dalzyu build. | 100% repository-evidence fact; its own record says A/B comparison is pending. |

The historical `d89f072` classifier citations remain valid for the exact older
source bytes they identify; they are not relabeled as current-head analysis.
The new safeguards should be retained by any external glitch campaign, but they
do not qualify rail depth, pulse timing, write voltage, fuse programming, or
recovery on another board.

## Media and MIG field reconciliation

| Field or relation | Current result | Certainty | Reason |
|---|---|---:|---|
| `OPT_NVDEC_DISABLE` direct register `0x00820378`, width 5 | Confirmed | 100% | Direct GA100 register descriptor and four-card reads agree. |
| `OPT_NVDEC_DEFECTIVE` direct register `0x008205e0`, width 5 | Confirmed | 100% | Direct descriptor exposes the distinct defect word; all four current cards read zero. |
| `STATUS_OPT_NVDEC` direct register `0x00820c24`, width 5 | Confirmed | 100% | Direct descriptor and four-card reads agree. |
| NVDEC disable at Chain 1 bits 139..143 (`block 8[15:11]`) | Strong single-campaign result | 90% | One report gives exact append record, before/after option/status delta, PTOP appearance and working decoder APIs; the public write-up does not include an independently sealed raw campaign bundle. |
| `OPT_NVJPG_DISABLE` / `OPT_NVJPG_DEFECTIVE` / `STATUS_OPT_NVJPG` at `0x820370` / `0x8205bc` / `0x820c0c` | Confirmed register identities | 100% | Direct descriptor plus four-card reads. |
| `OPT_OFA_DISABLE` / `OPT_OFA_DEFECTIVE` / `STATUS_OPT_OFA` at `0x8202d8` / `0x8202f0` / `0x820e34` | Confirmed register identities | 100% | Direct descriptor plus four-card reads. |
| Set `{Chain 1 bit 146, Chain 1 bit 371}` maps to set `{NVJPG disable, OFA disable}` | Strong paired result | 88% | Both records followed by one reset changed exactly both direct/status pairs and exposed both engines functionally. |
| Bit 146 individually means NVJPG or OFA | Unresolved | 0% | The campaign did not reset between the two appends. |
| Bit 371 individually means the other member | Unresolved | 0% | Same ambiguity; never label either individual bit with one engine. |
| `OPT_SYS_PIPE_DISABLE` at Chain 1 bits 372..379 | Strong functional result | 94% | Earlier differential map plus the new exact block-23 append, direct/status delta, PTOP GR exposure and 8-profile MIG report agree. |
| `OPT_SYS_PIPE_DEFECTIVE` direct register `0x008203ac`, width 8 | Confirmed | 100% | Direct descriptor. Crucially, one XRAY specimen reads `0x80`; this must gate an 8-pipe plan. |
| `STATUS_OPT_SYS_PIPE = disable OR defective` | Strong behavioral model, but not a defect substitute | 95% | Descriptor separates all three words and captured values are compatible. Direct defect must still be read. |
| NVENC permanent unlock | Not yet supported | 0% physical coordinate | GA100 exposes option/control/defect/status names, but the new successful campaign identifies no NVENC Chain-1 field or live PTOP/NVENC function. Register existence is not an engine-population proof. |

## Material public-tool bug: false zero-defect proof

The 2026-11-25 ffcalc update says NVDEC, NVJPG and OFA have no
`*_DEFECTIVE` register and therefore requires `STATUS_OPT_* == OPT_DISABLE`
as proof that every engine is physically good. Both premises/conclusions are
wrong for GA100:

1. The GA100 descriptor explicitly defines `OPT_NVDEC_DEFECTIVE` at
   `0x008205e0`, `OPT_NVJPG_DEFECTIVE` at `0x008205bc`, and
   `OPT_OFA_DEFECTIVE` at `0x008202f0`. It also defines
   `OPT_SYS_PIPE_DEFECTIVE` at `0x008203ac`.
2. On a stock CMP card each media disable word is all ones (`0x1f`, `1`, `1`).
   If status is `disable OR defective`, every possible defect mask is already
   hidden by the all-one disable mask. Equality is therefore tautological and
   proves nothing about defects.
3. This is demonstrated by XRAY's first card: SYS_PIPE disable is `0xfe`,
   defect is `0x80`, and status is still `0xfe`. Equality did not imply a zero
   defect word.

Correct XRAY behavior is fail-closed:

- read the separate defect word;
- require a valid, coherent same-specimen observation;
- compute the attainable engine/pipe count from direct defect bits;
- preserve every defective bit in a proposed effective topology;
- do not use `STATUS == DISABLE` as a replacement for that read;
- for NVJPG/OFA, plan the two ambiguous physical bits only as an inseparable
  pair until an intermediate reset separates their attribution.

This flaw affects ffcalc's new `proof_keys` gating and its statement that a
matching status proves zero defects. It does not invalidate the independent
single-card burn/function report, whose after-state direct values and working
APIs are separate evidence.

## `ga100-ff-tools` release audit incorporation

The dedicated
[`ga100-ff-tools` coverage audit](ga100-ff-tools-release-coverage-2026-11-26.md)
reviews pinned commit `594e83ddd336469aea303d466d0c1d2a1edb2d05` source by
source. XRAY retains the defensible concepts—explicit semantic reads, record
replay, defect-derived planning, journaling and confirmation—without copying
the implementation. The current release conclusion is:

| Finding | Certainty | Source/reason and corrected behavior |
|---|---:|---|
| The documented idle/CRC refusal is warning-only in code | 100% | `planner/ff_dump.py:16-17,183-192`; XRAY refuses before the first controller transaction. |
| The tool hard-codes ordinary rows `222..487` and cannot model a different FF/IFF frontier or structured IFF/RIR state | 100% implementation limit; 95% need for per-card measurement | `planner/ff_dump.py:42-43`, `planner/ffcard.py:30,95-98`, `burn/ff_burn.py:48`; XRAY binds the complete 512-row MAIN/RIR image and measured frontier. |
| Its fingerprint is a truncated digest of only the occupied textual prefix | 100% | `planner/ffcard.py:101-103,218-223`; XRAY binds raw u32le MAIN/RIR, card/controller context, sources and a canonical self-digest. |
| Its proposed no-op canary consumes a row without a feature benefit | 100% logical/consumption fact; electrical consequence unconfirmed | `planner/ffcard.py:180-182`; XRAY forbids no-op OTP records. |
| Its direct write/readback is not a sealed end-to-end preparation, prefix, resense, cleanup, cold and recovery transaction | 100% for missing software gates; electrical sufficiency unconfirmed | `burn/ff_burn.py:168-187`; the XRAY manifest models those gates but remains unauthorized. |
| It omits structured IFF/RIR and SS0/SS1/DP/ECC/identity/media/MIG/two-route semantics | 100% coverage fact | Direct source census in the linked audit; absence means a successful FF replay cannot prove those functions. |
| Its benchmark lacks packed INT4/UINT4, full integer widths, P2P/GDS, NVJPEG/OFA work, MIG isolation, ECC injection and complete per-family power envelopes | 100% | `bench/bench.cu` and `bench/sm_stress.py`; capability probes are not functional media benchmarks. |

No upstream arm, glitch, reset, flash or burn path was run. The benchmark is
GPL-2.0-only, but no repository-wide license was found; the audit is a behavior
comparison, not code provenance or permission to copy.

## SS0, SS1, FP64 and ECC

| Item | Current interpretation | Certainty | Boundary |
|---|---|---:|---|
| `FEATURE_OVERRIDE_SM_SPEED_SELECT` (`0x0082381c`) | SS0-style override for IMLA0-3, FMLA, FFMA and DP speed-select fields; external recipe pair `0x082381fd,0x88888888` writes value `0x88888888` at reported rows 484/485 | 95% identity; 85% exact recipe | XRAY exposes an exact non-executable IFF candidate. The rows are one recipe's placement, not a portable allocation, and scalar-versus-Tensor effects still require measurement. |
| `FEATURE_OVERRIDE_SM_SPEED_SELECT_1` (`0x00823820`) | SS1-style override for IMLA4; external recipe pair `0x0823823d,0x00000008` writes value `0x8` at reported rows 486/487 | 95% identity; 85% exact recipe | Same non-executable boundary. This corrects the older claim that SS1 itself is FP64; IMLA4's exact instruction mapping remains inferred. |
| `OPT_SM_SPEED_SELECT_DP` (`0x00820224`) | One-bit FP64 throttle selector; conventional primary/redundant row 6/7 bit 26 | 99% coordinate | Direct alias plus CMP/A100 differential. |
| Adjacent row 6/7 bit 27 `OPT_SM_SPEED_SELECT_DP_CONTROL` | Plausible control/undo bit | 65% mechanism | Direct naming/adjacency and current Lab reports support it, but supplied cross-card static samples leave it invariant zero. No isolated functional/cold proof is present locally. |
| `OPT_ECC_EN` and `OPT_ECC_EN_CONTROL` | Conventional primary/redundant row 6/7 bits 28 and 29 | 99% coordinate | Direct aliases. The complete domain-enable sequence and functional sufficiency remain unproved. |
| “SS1 unlocks FP64” | Rejected | 98% | SS1 register identity points to IMLA4; FP64 has its own DP selector/control path and is also included among SS0 fields. |

Tensor throughput must not be inferred from these scalar speed-select names.
Benchmark evidence must separately exercise scalar, tensor and integer
instruction families.

The two exact IFF pairs are catalog/public-model evidence only. They create no
XRAY `physical_operations`, are not emitted by the specimen FF candidate
planner, cannot enter the FF-only v2 append executor, and do not promote the DP
or ECC conventional fuses into an executable plan. Their reported rows sit in
the shared FF/IFF address space, so placement must be re-derived from a complete
same-specimen image rather than copied.

## Planning consequences

The new media/MIG evidence upgrades several fields from “unknown coordinate”
to non-authoritative candidate coordinates. It does **not** turn a generated
plan into burn authority. A plan must still bind:

- exact current 512-row physical MAIN captures and repeated RIR captures;
- last-wins FF replay and shared FF/IFF frontier/reserve;
- direct disable, defect, status and control observations from the same die;
- candidate record old/new block values, every preserved neighboring field,
  row allocation, monotonicity and prefix replay;
- post-prefix reset/resense behavior and cold verification;
- a functional matrix: MIG profile/isolation, five NVDEC sessions/codecs,
  NVJPG hardware decode, OFA API/work, and explicit NVENC absence/presence.

For the current four cards, a generic “8-way MIG” promise is already invalid:
one card has `OPT_SYS_PIPE_DEFECTIVE = 0x80`. XRAY must report the theoretical
attainable count per specimen and must never clear or hide that defect bit.

## Hosted GUIDE and 80-GiB driver-patch audit

The current `darkmaniac7/cmp170hx-8gb-vfi-tools` guide is valuable field
evidence, but it mixes measured outcomes with a lab workflow. The claims below
remain scoped to what the pinned files actually establish.

| Claim | Certainty | Source/reason and boundary |
|---|---:|---|
| Seven completed lab cards reached 80 GiB with reported SM ceilings from 110 through 128; six held Gen4 x16 in the tested server slots | 75% for the reported specimens; 0% universal | `docs/GUIDE.md:21-32,66-72,615-622`. This is a detailed multi-card report, not a sealed raw bundle or a promise for another die/slot. |
| Four defective FBPs imply a 64-GiB ceiling; two defective FBPs permit a 10-FBP/80-GiB target on the retained 8-GiB-per-FBP population | 90% for that population | `docs/GUIDE.md:66-78` agrees with direct defect arithmetic and the retained four-card population. Device ID alone does not prove density. |
| The patch selects 80 GiB only when exactly 10 of 12 FBPs are active and FBP/FBPA/FBIO/ROP-L2/status/count planes agree | 99% implementation fact; 75% functional portability | `driver/fb-geometry-80g.patch:29-77,115-186` directly implements the gate, dry-run switch, readback and fallback. It targets open-gpu-kernel-modules 615.71.09 plus a named unlock patch set. |
| The workflow is a multi-card atomic migration | Rejected, 99% | `docs/GUIDE.md:634` requires testing one card at a time; the patch evaluates one `pGpu` instance at a time and supplies no cross-GPU transaction or rollback. |
| The same patch handles 64, 80 and 96 GiB generally | Rejected, 99% | It deliberately falls back unless the pre-state is the 10-partition case and has no 12-FBP/96-GiB branch. XRAY's capacity arithmetic is broader; this patch is not. |
| The guide supplies an authoritative physical FF/IFF boundary | Rejected, 95% | It compares rows `0..487` and treats `488..507` as the observed IFF window (`GUIDE.md:492-494`). Allspark describes approximate/card-specific factory ends. These are useful specimen priors, not an official universal `S/B/E`; tooling that fixes ordinary FF to `222..486/487` still needs a measured whole-image boundary. |
| The `222..486` xPatrik-compatible projection interval is an authoritative GA100 allocation descriptor | Rejected, 100% as a tool contract; 95% as a general-boundary claim | `170HX-XRAY.py:13479-13528` uses `222..486` only in an explicitly unsafe compatibility-projection self-test and requires caller-supplied bounds elsewhere. It must never override a same-specimen 512-row/RIR frontier. Public `ga100-ff-tools` instead hard-codes `222..487`; neither interval is official. |
| Its burn ordering is electrically safe on every board | Unconfirmed, 10% | Reported lab success does not supply universal program-source/pulse qualification, interruption testing or recovery proof. It cannot replace exact-current gates. |

The guide also supports the two-path model. A permanently less-disabled CMP die
can expose more SMs while retaining `20c2`, whereas its 80-GiB geometry and
Gen4 policy still require boot-time software. Conversely, an A100
identity/VBIOS path can provide native A100 memory/PCIe policy but may still
require a pre-GSP/EFI or patched-driver SM policy. Neither path may activate a
defect-marked unit.

## Current XRAY planning/report implementation status at the 4.2 freeze

> **Superseded planner-count note (later 2026-11-26):** the post-4.2 source now
> has 18 candidate profiles, including six zero-operation review-only profiles,
> and seven independently compiler/runtime-admitted FF classes. Global NVLink
> remains an offline comparison and is no longer execution-admitted. The
> controlling correction is
> [`xray-followup-planner-nvlink-nvenc-report-2026-11-26.md`](./xray-followup-planner-nvlink-nvenc-report-2026-11-26.md).

The frozen implementation described by this section contained **12 research
profiles** per accepted specimen.
The twelfth is `specimen-media-mig-to-defect-experimental`: SYS_PIPE is staged
before NVDEC, and bits 146/371 remain an inseparable NVJPG/OFA pair. The strict
v2 compiler admitted **8** non-public execution-profile classes, or 32 manifests
for four cards. These are implementation/static-test counts. The immutable
2026-11-23 artifact remains an eleven-profile/seven-class/28-manifest
historical object and must not be relabelled after the fact.

The current v2 blank-FF append transport is a narrow, guarded experimental
backend; legacy-v1 `full-write` still refuses with `EOPNOTSUPP`. The v2 path is
software-tested but has not been electrically executed or qualified on the
owner cards, accepts neither arbitrary rows nor RIR/conventional/IFF writes,
and remains unauthorized. There is no volatile-write executor. Historical
blanket “OTP backend absent” statements therefore remain chronology for their
frozen release only, not the current v2 implementation description.

The retained four-card exact-current arithmetic remains:

| BDF | HBM ceiling | SM ceiling | SYS_PIPE nondefective-bit ceiling | Certainty and reason |
|---|---:|---:|---:|---|
| `0000:01:00.0` | 80 GiB | 112 | 7 | 96% HBM/SM arithmetic from coherent defect companions; 65% SYS_PIPE semantic count because exact dependencies remain incomplete. |
| `0000:41:00.0` | 80 GiB | 124 | 8 | Same boundary. |
| `0000:82:00.0` | 80 GiB | 124 | 8 | Same boundary. |
| `0000:c1:00.0` | 80 GiB | 126 | 8 | Same boundary. |

The general formulas accept only exact 64/80/96-GiB classes for the retained
8-GiB-per-FBP population: four, two or zero coherently defective FBPs yield
eight, ten or twelve active FBPs and 64, 80 or 96 GiB respectively. Other
popcounts are reported, never rounded to one of those classes. Compute closes
the GPC/PES/TPC defect hierarchy to a fixed point (three PES groups per GPC,
covering TPCs 3/3/2), then counts two SMs per remaining TPC, up to 128. These
rules are 96%-confidence defect-preserving *ceilings*, not
silicon-health or boot-policy proof. Each candidate carries both ordered
routes: (A) fuse common topology, fuse `20b5` identity last, migrate to a
matching signed A100 VBIOS, then apply any required software SM policy; or (B)
retain `20c2`/CMP VBIOS, then apply CMP memory-geometry/Gen4 policy and any
needed software floorsweep. Post-identity/VBIOS counts are deliberately not
predicted from the current boot.

The ordering is an 85%-confidence fail-closed engineering strategy from the
pinned multi-card guide, current software-unlock behavior and irreversible
dependency/prefix analysis; it is 0%-confidence owner-card cold functional
proof until executed and sealed. Route A's expectation that an authentic A100
stack supplies memory/Gen4 policy but may still need pre-GSP/EFI or patched
driver SM policy is 75% from current reports, not a universal guarantee. Route
B's CMP-retained software geometry/Gen4 follow-up is 80% for the pinned driver
and reported stack, but only for the named revisions and exact defect geometry.

The full-report orchestrator is statically implemented and records requested
read/dump/plan/benchmark components as `completed`, `failed`, `skipped`,
`not-yet-supported`, or `not-requested`. No final four-card report has yet been accepted as release
evidence. Thermal helper module 1.5.1/ABI 5, temperature schema v8, collector
1.7.0 and diagnostics 2.0.0 have passed the local normal/sanitized static and
strict-validator suites. Historical ABI-2 live captures remain valid history,
and at this initial synchronization point no new exact-current four-card ABI-5
live capture had yet been sealed. That time-bounded statement is superseded by
the exact-current addendum below. Static implementation success by itself is
not live temperature, MIG/media, conversion or OTP proof.

Diagnostics 2.0.0 adds the outer-schema-v1
`170hx-xray-ga100-feature-census-v1` inventory and a query-only
`170hx-xray-ofa-api-probe-v1` maximum-API-version sub-probe. Normal and
sanitized focused diagnostics suites each pass 54/54. The sealed four-card
query-only capture is
[`feature-census.json`](170hx-xray-ai-ws-feature-census-v2.0.0-2026-11-26/feature-census.json)
(SHA-256 `e410a4813078cb33da08155eb4dc1196912345a5adc16924138cb81f5e21a13d`):
top-level and feature status are `completed`, all four cards are present,
validation errors and component failures are empty, 39 query commands are
retained, and safety records zero OTP plus no reset/MIG configuration/ECC
injection. The host OFA maximum API version is 80, but the query creates no OFA
session and is neither device-bound nor functional evidence. Certainty is 100%
for those exact captured facts and 0% for inferring working OFA/MIG/media from
them. On every card the NVENC/NVDEC session query is retained as
`unsupported-or-query-failed`, NVJPEG is explicitly not exposed by
`nvidia-smi`, MIG is observed disabled without configuration, and ECC is
observed enabled without injection. Those are inventory outcomes, not engine
absence/presence or functional tests. This capture is not a full report or an
ABI-5 thermal-helper capture.

The separate exact-current bound-driver
[`Level-1/2 bundle`](170hx-xray-ai-ws-current-passive-bar-v4.2.0-2026-11-26/bundle/index.json)
completed both requested observations on four cards. Passive made zero direct
MMIO reads/writes; BAR-read made 13,080 allowlisted reads with zero
direct/helper/config/runtime-PM writes, controller commands and OTP. Its outer
207-entry `SHA256SUMS` (digest
`3ab5ee57ea5e2b6270e3ceab33966c1d540562c00cedd22a62786c69e2ef5c70`)
replays and the retained kernel log has no Xid. The bundle remains `PARTIAL`
because physical MAIN/RIR images were not available, so their derived formats
and authoritative plans cannot exist. That is a correct fail-closed boundary,
not evidence that either completed observation failed. Certainty is 100% for
the indexed captures/counters and 0% for a physical-row or OTP inference.

## Exact-current Level-3 and ABI-5 thermal addendum

This is the controlling live-evidence delta. It supersedes only the earlier
same-file, time-bounded absence statement; historical products and their stated
limits remain unchanged.

The exact-current semantic folder contains one XRAY 4.2.0 artifact per card:

| BDF | Artifact SHA-256 | Equal MAIN-pass hash | Equal RIR-pass hash | Ceiling | Certainty and boundary |
|---|---|---|---|---:|---|
| `0000:01:00.0` | `41f107c421e3b9f8a0aaeeab4363edb9b66b990a67c7d424eca08f6ad6dd0050` | `742e092933db82c9d55ee4fa4012feb31c99dc098c5cb3c593ffa7427c6b28d3` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | 80 GiB / 112 SM | 100% captured identity/equality; 96% retained-population defect arithmetic; no cold functional proof. |
| `0000:41:00.0` | `dda42b879454891c07062ff8b5ded1eab50c56e135c549bd35cff936965b1d7b` | `e09528d4b848bc3b0300ed6862a117c8b9ce35a5afab0a9a0d9475ccad452c37` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | 80 GiB / 124 SM | Same boundary. |
| `0000:82:00.0` | `b67f692586a7cd6db216d9318d6220bf7bd1190894f975427a5bbdf109040c39` | `d85433334f4bfe7997ebb90424275b3c4ed11cc6e65b6e21df53151652819a8b` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | 80 GiB / 124 SM | Same boundary. |
| `0000:c1:00.0` | `b0ccf365f99fe0117228009c090ecaaf8424e5782026be687b02af6c8047d572` | `feb8d4bc9fa78c1ddf0a096af12264237afe1ab6e9c28f14b672142938f549c9` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | 80 GiB / 126 SM | Same boundary. |

Each semantic artifact reports two coherent MAIN and RIR passes, 1,040
controller reads, 2,084 operational helper writes and zero OTP commands.
Certainty is 100% for those serialized transaction facts and pass hashes; the
reads are not operationally zero-write. The same-capture
[`candidate-plans-all-profiles.json`](170hx-xray-ai-ws-current-semantic-v4.2.0-2026-11-26/candidate-plans-all-profiles.json)
has SHA-256
`88ab64248bb5ee695371ab5b0d8b187cf5a31ebd497ffcdd3814d79aa0e2f888`
and 12 profiles/card, but records `executable=false` and
`execution_authorized=false`. Those facts are 100%-certain from the artifact;
its electrical/OTP authority is 0%.

The thermal seal uses retained helper module 1.5.1/ABI 5 (module SHA-256
`d3948eaf024c625f6ca3331b3028d119e47cc34ba470b7a1b8e9e5679ce49f5a`),
temperature schema v8 and collector 1.7.0:

| Artifact | Four-card result | Certainty and boundary |
|---|---|---|
| [`temperature-abi5-pure-all.json`](170hx-xray-ai-ws-thermal-abi5-live-2026-11-26/temperature-abi5-pure-all.json), SHA-256 `46c884f51b34a59d453e3d88e1f4b77c6ae94c1158a937bdf6b328c30fe994a2` | Top-level and every card pass; 255 reads, zero writes and `error=null` per card. | 100% for exact capture; selector/HBM behavior is deliberately absent. |
| [`temperature-abi5-semantic-hbm-all.json`](170hx-xray-ai-ws-thermal-abi5-live-2026-11-26/temperature-abi5-semantic-hbm-all.json), SHA-256 `6b6fa634e69f2e0e4b67c0e27954a3b1692a27283c95acbba6a3b4c5b28ce081` | Top-level and every card pass; 410 reads and 26 operational writes/card (24 selector programs, one trigger, one restore), HBM mask `0x00ffffff`, 15 observed valid endpoints matching population masks, and `error=null`. | 100% for exact acknowledged transactions and matches; unconfirmed as a universal sensor count/map or functional-unlock result. |

The evidence status therefore moves exact-current four-card Level-3 and live
ABI-5 thermal acquisition to **GO for the recorded cards, host and modes**.
It does not move a final accepted full report, generalized sensor semantics,
held-glitch/converted specimens, electrical OTP qualification, cold recovery,
VBIOS migration or post-unlock stability to GO.

## Remaining evidence gaps

- No independently sealed raw before/after row images, PTOP aperture, API logs
  and power/reset chronology accompany the repeaterdroid prose repository.
- The individual NVJPG/OFA attribution of bits 146 and 371 is unresolved.
- No NVENC Chain-1 coordinate or functional GA100 NVENC proof is supplied.
- Bit 27 as the isolated FP64 undo mechanism lacks a local controlled result.
- ECC enablement still lacks a complete domain sequence and cold functional
  proof.
- Volatile `EN_SW_OVERRIDE`/DSOV behavior remains a separate experiment; it is
  not established as a substitute for these permanent Chain-1 edits.
