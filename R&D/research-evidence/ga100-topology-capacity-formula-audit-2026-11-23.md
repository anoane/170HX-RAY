# GA100 / CMP 170HX topology and capacity formula audit

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-23 (Europe/Rome)  
Scope: Stage 1 only — reconstruct and test the HBM-capacity and SM-count
formulae. This report does not authorize or describe an OTP execution.

## Executive verdict

The retained four-card evidence supports the following layered model:

| specimen | current / effective HBM | disable-layer HBM | defect-preserving HBM arithmetic | current SM | disable-layer SM | defect-mask SM ceiling |
|---|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 64 GiB | 64 GiB | 80 GiB | 74 | 74 | 112 |
| `0000:41:00.0` | 64 GiB | 64 GiB | 80 GiB | 74 | 74 | 124 |
| `0000:82:00.0` | 64 GiB | 64 GiB | 80 GiB | 74 | 74 | 124 |
| `0000:c1:00.0` | 64 GiB | 64 GiB | 80 GiB | 74 | 74 | 126 |

These numbers describe three different layers. They must not be collapsed into
one “unlockable” number:

1. **effective/status** is what this boot exposes;
2. **disable/option** is the programmed floorsweep;
3. **defect ceiling** is arithmetic after retaining every factory defect bit and
   removing only additional SKU-disable bits.

The defect ceiling is not a health certificate. The confidence that a clear
defect bit is sufficient proof that the corresponding unit is functional is
**0%**. Every newly exposed unit still needs boot, routing, memory-training and
stress validation.

For the common Hynix-density 8-GB CMP layout, the exact whole-FBP formula is

```text
HBM GiB = (12 - popcount(FBP_mask[11:0])) * 8
```

but only when the aligned FBPA, FBIO and ROP/L2 masks describe the same two
subpartitions per FBP and the 4-GiB-per-FBPA geometry is established. Thus:

```text
4 disabled FBP ->  8 enabled -> 64 GiB
2 disabled FBP -> 10 enabled -> 80 GiB
0 disabled FBP -> 12 enabled -> 96 GiB
```

For compute, the exact layer formula is

```text
SM(G, T[0..7]) = 2 * sum over g where G[g] == 0:
                       (8 - popcount(T[g] & 0xff))
```

where `G` and `T` must come from the same layer: defect, disable, or effective
status. A disabled/defective GPC contributes zero; its TPC bits must not be
subtracted again. PES is a routing dependency and is not an additional SM loss.

## Evidence order and date policy

Conflicts were resolved in this order:

1. the exact-current 2026-11-23 captures of all four owner cards;
2. direct GA100 register headers, topology source and NVIDIA's official GA100
   architecture description;
3. newer public implementations and successful reports dated 2026-11-17 through
   2026-11-23;
4. older Discord/tool interpretations;
5. guesses based on other architectures.

The principal raw capture is
[`capture.json`](170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/bundle/observations/observation-003/capture.json).
Its four stable-register blocks begin at lines 35,933, 84,367, 132,815 and
181,264. The independent exact-current input used by the decoder regression is
[`final-bound-all-safe-root.json`](170hx-ray-ai-ws-live-2026-11-23/final-bound-all-safe-root.json).

## Architectural constants

NVIDIA's official GA100 description states 8 GPC, 8 TPC/GPC, 2 SM/TPC,
128 SM in the full die, and 6 HBM stacks with 12 512-bit memory controllers.
The production A100 described there uses 7 GPC, 108 SM, 5 stacks and 10 memory
controllers. See the official
[NVIDIA Ampere architecture description](https://developer.nvidia.com/blog/nvidia-ampere-architecture-in-depth/),
“A100 GPU hardware architecture,” and the
[GA100 whitepaper](https://www.nvidia.com/content/dam/en-zz/Solutions/Data-Center/nvidia-ampere-architecture-whitepaper.pdf),
pp. 19–20.

Direct GA100 definitions independently establish:

- GPC option width 8, FBP width 12, and FBPA/FBIO widths 24:
  `private recovered source (location withheld)`;
- GPC, TPC, FBP, FBPA, FBIO and ROP/L2 defect widths:
  the same header at `2404-2445`;
- PES width 24 at `2630-2641`, and per-GPC TPC-disable width 8 at
  `2828-2863`;
- status FBP/FBPA/FBIO/GPC, per-FBP ROP/L2 and per-GPC TPC registers at
  `4753-4889`;
- TPC RECONFIG override and disable-extend at `4932-4949`.

The internal topology code computes `fbpaStride = maxFbpas / maxFbps` and splits
FBPA and FBIO masks per FBP at
`private recovered source (location withheld)`.
On GA100 this is `24 / 12 = 2`. ROP/L2 is likewise split by the number of L2
slices per FBP at
`private recovered source (location withheld)`,
with effective status read per FBP at `428-443`.

Confidence: **100%** for 8 GPC, 8 TPC/GPC, 2 SM/TPC and 128 physical SM
positions; **99%** for 12 FBP and 24 aligned FBPA/FBIO/ROP-L2 positions.

## Memory formula

### Whole-FBP pair expansion

For a 12-bit FBP mask `M`, define:

```text
expand2(M) = sum((0b11 << (2*i)) for each set bit i in M)
```

Every retained owner card has:

```text
FBP defect   = 0x840     expand2 = 0xc03000
FBP disable  = 0x852     expand2 = 0xc0330c
FBP status   = 0x852     expand2 = 0xc0330c
```

and the corresponding FBPA, FBIO and ROP/L2 defect/option planes match those
expansions exactly. Status FBPA and FBIO also match; ROP/L2 effective status is
an indexed per-FBP array rather than one packed register.

Raw anchors are:

| BDF | active-FBP counter | FBP defect / option / status | FBPA, FBIO and ROP/L2 anchors |
|---|---|---|---|
| `01:00.0` | `capture.json:38656-38667` = 8 | `38680-38689`, `45343-45352`, `46901-46910` | FBPA `38544`, `45319`, `46912`; FBIO `36399`, `45295`, `46890`; ROP/L2 `46712`, `45812` |
| `41:00.0` | `87090` = 8 | `87114`, `93777`, `95335` | FBPA `86978`, `93753`, `95346`; FBIO `84833`, `93729`, `95324`; ROP/L2 `95146`, `94246` |
| `82:00.0` | `135538` = 8 | `135562`, `142225`, `143783` | FBPA `135426`, `142201`, `143794`; FBIO `133281`, `142177`, `143772`; ROP/L2 `143594`, `142694` |
| `c1:00.0` | `183987` = 8 | `184011`, `190674`, `192232` | FBPA `183875`, `190650`, `192243`; FBIO `181730`, `190626`, `192221`; ROP/L2 `192043`, `191143` |

The option/status masks have four set FBP bits, hence 8 enabled FBP and 16
enabled FBPAs. The defect mask has two set FBP bits, hence 10 non-defect-marked
FBP and 20 non-defect-marked FBPAs.

Confidence: **100%** that `expand2` matches every retained defect and option
plane on these four specimens; **96%** that exact pair closure is the correct
generic admission rule for a whole-FBP 64/80/96 projection. The remaining 4%
covers legitimate half-FBPA modes not represented by these cards.

### Density and terminology

The observed Hynix geometry is 4 GiB per enabled FBPA, therefore 8 GiB per FBP.
The corrected public sweep gives the same three measurements:
`research-sources/ga100-fuse-re/artifacts/vram-sweep.md:5-15`.
The newest `cmp170hx-ffcalc` also distinguishes 8-GB and 10-GB variants as 8
versus 4 GiB per FBP at
`research-sources/cmp170hx-ffcalc/ffcalc/optionmap.py:3-10` (commit
`22f117e0f420ef1d4a2be16eac83220006e502fa`, 2026-11-23).

“8 GiB per stack” is wrong. It is **8 GiB per FBP** for this Hynix density. A
physical HBM site contains two FBP and is therefore 16 GiB under this geometry.
GA100's site mapping is non-contiguous:

```text
site 0: FBP 0,2    site 1: FBP 4,1    site 2: FBP 3,5
site 3: FBP 7,9    site 4: FBP 11,6   site 5: FBP 8,10
```

The mapping and channel ordering are explicit at
`private recovered source (location withheld)`.
Consequently, descriptions such as “enable the fifth stack” are shorthand, not
an exact mask description.

Confidence: **97%** for 4 GiB/FBPA and 8 GiB/FBP on the Hynix 8-GB CMP variant;
**100%** that the coefficient is not universal across the Samsung 10-GB variant.

### Current, disable and defect formulae

With exact pair closure and established density:

```text
C_current = 8 * (12 - popcount(FBP_STATUS))
C_disable = 8 * (12 - popcount(FBP_DISABLE))
C_defect  = 8 * (12 - popcount(FBP_DEFECTIVE))
```

`C_defect` is better named **defect-preserving topology ceiling**, not predicted
working memory. A proposed disable target `T` must retain every defect bit,
`(T & D) == D`, and its FBPA, FBIO and ROP/L2 targets must close consistently.
Memory training, CFG1, local-memory-range/GSP size, VBIOS policy, routing and a
full memory test are independent gates. The 2026-11-17 report of 124 SM but only
64 GiB demonstrates the software-geometry gate directly in
`discord-export/1518634379604136178/1518695289278566450/cmpunlocker - General - testing-general [1518695289278566450].json:518912-518926`.

For the four owner cards:

- `popcount(0x852) = 4`, so current and disable-layer capacity are 64 GiB;
- `popcount(0x840) = 2`, so the defect-preserving arithmetic is 80 GiB;
- 96 GiB would require a zero target/defect mask and all 24 companion bits clear.

The old “clear FBP 1 and 4 gives 96 GiB” claim is arithmetically wrong. It adds
two FBP, four FBPA, or 16 GiB: 64 → 80. The source that originally made the
96-GiB claim corrects itself at
`research-sources/ga100-fuse-re/artifacts/fbp-append-80gb-path.md:39-67`.

Actual newer reports corroborate 80 GiB: fallengod's 80-GiB/126-SM message is
at `discord-export/1518634379604136178/1518695289278566450/cmpunlocker - General - testing-general [1518695289278566450].json:534978-534991`
(2026-11-18), and 68x's 80-GiB/126-SM result is at
`discord-export/1518634379604136178/1518692084729511967/cmpunlocker - General - general [1518692084729511967].json:1920914-1920927`
(2026-11-20). No validated 96-GiB 8-GB CMP result was found; the dated census
states this explicitly at
`cmp-wiki/pages/8_GB_compute_and_HBM__limits_and_open_questions/source.wikitext:423-434`
and `cmp-wiki/pages/Voltage-glitch_unlock_(GA100VFI)/source.wikitext:930-945`.

Confidence:

- **99%** for the four cards' 64-GiB effective arithmetic;
- **99%** for their 80-GiB defect-preserving arithmetic;
- **90%** that an appropriately configured typical `0x840` specimen can operate
  at 80 GiB, based on public successes, but not yet tested on these four dies;
- **95%** for 96 GiB as full-die arithmetic under the same density;
- **0%** for a confirmed working 96-GiB 8-GB CMP specimen as of the audit date.

### Partial or inconsistent memory topology

Strict pair consistency is correct for returning an **exact whole-FBP class**.
It must not be generalized into a claim that all valid GA100 layouts are paired:
the architecture also has half-FBPA state, and an unusual specimen may have a
legitimate partial topology.

When planes differ:

1. report every raw plane and its clear-unit count;
2. check that defect bits are contained by the corresponding disable/status
   path where applicable;
3. compute the expanded-FBP mask and show every mismatch;
4. return exact capacity as **unknown**, not 64/80/96;
5. do not coerce a missing or inaccessible read to zero.

Taking the minimum of independent per-plane scalar capacities is not a true
conservative joint-topology capacity. If two planes disable disjoint positions,
each can report the same scalar count while their intersection is smaller. The
current RAY value called `*_conservative_gib` is therefore acceptable only as
“lowest per-plane scalar diagnostic”; the strict consistency gate is what makes
the exact target safe. This distinction is visible in
`170HX-RAY/170HX-RAY.py:2840-2918`.

## Compute formula

### Layered masks

Use the same formula with three different mask sets:

```text
SM_defect  = SM(GPC_DEFECTIVE, TPC_DEFECTIVE[g])
SM_disable = SM(GPC_DISABLE,   TPC_DISABLE[g])
SM_current = SM(GPC_STATUS,    TPC_STATUS[g])
```

Do not subtract PES. For the owner captures PES is exactly a three-bits-per-GPC
expansion:

```text
expand3(G) = sum((0b111 << (3*i)) for each set bit i in G)
```

| BDF | GPC defect → PES defect | GPC disable/status → PES disable |
|---|---|
| `01:00.0` | `0x01 → 0x000007` | `0x23 → 0x03803f` |
| `41:00.0` | `0x00 → 0x000000` | `0x49 → 0x1c0e07` |
| `82:00.0` | `0x00 → 0x000000` | `0x15 → 0x0071c7` |
| `c1:00.0` | `0x00 → 0x000000` | `0x85 → 0xe001c7` |

Raw GPC/PES anchors are respectively `capture.json:38928,45391,46934` and
`46441,45777`; `87362,93825,95368` and `94875,94211`;
`135810,142273,143816` and `143323,142659`; and
`184259,190722,192265` and `191772,191108`.

The topology source sets every TPC and PES position disabled when its parent GPC
is disabled at
`private recovered source (location withheld)`.
The SKU checker independently counts GPC, FBP, FBPA, FBIO and ROP/L2 clear bits
at
`private recovered source (location withheld)`,
then handles TPC disable and RECONFIG separately at `830-949`.

Confidence: **99%** for GPC/TPC layer arithmetic; **98%** that PES is a required
routing closure rather than another quantity to subtract from SM count.

### RECONFIG and effective status

For the retained state, where TPC control and disable-extend are zero, all 32
per-GPC observations match:

```text
TPC_STATUS[g] = TPC_DISABLE[g] |
                (TPC_RECONFIG[g] & ~TPC_RECONFIG_OVERRIDE[g])
```

The parentheses matter. Public `gpcprobe` currently states and implements
`(DISABLE | RECONFIG) & ~OVERRIDE` at
`research-sources/matstatman-gpcprobe/gpc_probe.py:333-364`. That would let an
override erase hard/FF disable bits and is contradicted by the captures. The
same file's later prose correctly treats status as the effective witness at
`374-385`.

The corrected formula is also stated in the later, tested SW-IFF account at
`cmp-wiki/pages/SW-IFF_unlock_on_the_10_GB_card/source.wikitext:117-129`.
The xPatrik report that 128 becomes 124 without cmpunlocker and returns to 128
with it is preserved at
`discord-export/1518634379604136178/1518695289278566450/cmpunlocker - General - testing-general [1518695289278566450].json:489551-489563`.

If control or disable-extend is nonzero, this audit has no complete formula.
Returning “unresolved” is correct. Confidence is **98%** for the restricted
zero-control/zero-extend relation and **0%** for extrapolating it unchanged to
unobserved control modes.

### Four-card defect ceilings

| BDF | defect topology | `SM_current` | target with defects and current RECONFIG but no override | `SM_defect` |
|---|---|---:|---:|---:|
| `01:00.0` | GPC0 defective; no additional live-GPC TPC defects | 74 | 108 | 112 |
| `41:00.0` | TPC GPC3 bit3, GPC6 bit2 defective | 74 | 120 | 124 |
| `82:00.0` | TPC GPC2 bit6, GPC4 bit5 defective | 74 | 120 | 124 |
| `c1:00.0` | TPC GPC7 bit1 defective | 74 | 122 | 126 |

The retained decoder's per-card analyses and totals are at
`capture.json:48184-48538`, `96618-96972`, `145066-145420`, and
`193515-193869`. The “no override” column is a hypothetical union of the defect
target with each card's two current RECONFIG bits; it is not a prediction of a
future VBIOS/GSP policy.

Recent functional reports span the same range: 112 after burn with memory test
and Gen4, and 126/126 under a per-SM stress test are indexed at
`cmp-wiki/pages/Full_SM_unlock/source.wikitext:324-337`; the raw 126/126 stress
message is at
`discord-export/1518634379604136178/1518695289278566450/cmpunlocker - General - testing-general [1518695289278566450].json:527489-527503`.
The tested 10-GB SW-IFF examples reached 122 and 108 after early-boot activation
at
`cmp-wiki/pages/SW-IFF_unlock_on_the_10_GB_card/source.wikitext:14-42`.

Confidence: **99%** for the arithmetic defect ceilings 112/124/124/126;
**0%** that arithmetic alone proves every corresponding unit on these four cards
works; **85%** that the formula predicts the eventual exposed count after the
required early-boot/software policy, based on independent 108–128 reports.

## Test vectors

### HBM vectors for the Hynix 4-GiB/FBPA geometry

| FBP mask | set bits | enabled FBP / FBPA | exact capacity if pair-closed | classification |
|---|---:|---:|---:|---|
| `0x852` | 4 | 8 / 16 | 64 GiB | owner current/disable state |
| any pair-closed 4-bit mask | 4 | 8 / 16 | 64 GiB | exact arithmetic, physical layout still specimen-specific |
| `0x840` | 2 | 10 / 20 | 80 GiB | all four owner defect planes |
| any pair-closed 2-bit mask | 2 | 10 / 20 | 80 GiB | exact arithmetic, not a health promise |
| `0x000` | 0 | 12 / 24 | 96 GiB | full-die arithmetic; no validated 8-GB CMP result found |

Other popcounts arithmetically produce 8-GiB steps, but are outside the
validated 64/80/96 classes here. They must not be rounded to a supported class.

### SM vectors from 112 through 128

With no defective GPC and `k` defective TPC positions distributed among live
GPCs:

| `k` | SM ceiling |
|---:|---:|
| 0 | 128 |
| 1 | 126 |
| 2 | 124 |
| 3 | 122 |
| 4 | 120 |
| 5 | 118 |
| 6 | 116 |
| 7 | 114 |
| 8 | 112 |

One whole defective GPC with no other live-GPC TPC defect also gives 112. These
two 112-SM masks are not topologically equivalent. TPC defects inside a defective
GPC do not reduce the answer below 112 because the parent already contributes
zero.

## Public-tool audit and contradictions

| claim/implementation | finding | corrected interpretation | confidence |
|---|---|---|---:|
| old FBP1+4 append gives 96 GiB | wrong by 16 GiB | two FBP add 16 GiB: 64 → 80; 96 needs all 12 FBP | 100% |
| “8 GiB per HBM stack” / “fifth stack” | imprecise/wrong unit | 8 GiB per FBP, two non-contiguous FBP per 16-GiB site | 99% |
| `gpcprobe`: `(D|R)&~V` | wrong when `V` overlaps real disable | `D | (R & ~V)` for the observed control state | 98% |
| count GPC and all its TPC bits as separate losses | double counts | parent GPC dominates; gate the per-GPC TPC sum | 100% |
| count PES as another SM loss | double counts routing state | require PES closure but do not subtract it | 98% |
| use defect masks as current state | optimistic | current comes from effective status; defects give a ceiling | 100% |
| use disable masks as physical ceiling | pessimistic | disable is SKU/program state; ceiling comes from same-card defects | 99% |
| missing defect key falls back to current | safe only as a no-op | it cannot establish an unlock ceiling | 100% |
| minimum of plane capacities is conservative | false for disjoint mismatches | use it only as a per-plane diagnostic; exact result requires closure | 100% |
| clear defect bit means healthy | unsupported | it only means not marked defective in that plane | 100% |

`cmp170hx-ffcalc` has the correct scalar capacity and gated-GPC SM equations at
`research-sources/cmp170hx-ffcalc/ffcalc/analyze.py:68-98`, and its regression
expects 80 GiB/112 SM at
`research-sources/cmp170hx-ffcalc/tests/test_ffcalc.py:46-57`. However:

- absent defects fall back to current/no-op at `analyze.py:42-49`, so a missing
  defect plane cannot support a ceiling claim;
- its older synthetic fixture has incoherent companion defects — FBIO zero and
  12-bit `0x840` placed in the 24-bit ROP field — at
  `samples/build_sample.py:30-46` and `samples/blog_card_example.json:270-302`;
- the scalar unit test therefore does not validate FBP/FBPA/FBIO/ROP closure.

Danylo Storozhev's 2026-11-21 tool uses the correct 8-GiB-per-FBP and gated-GPC
count at
`research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py:257-270`, but rejects
fewer than two disabled FBP. That is a prudent 80-GiB scope guard, not proof that
the architecture cannot represent 96 GiB.

`ga100-ff-tools` (commit
`594e83ddd336469aea303d466d0c1d2a1edb2d05`, 2026-11-20) correctly plans GPC,
TPC, PES, FBP, FBPA, FBIO and ROP/L2 together and reports successful 80-GiB
cards (`README.md:14-18,94-105,221-234,349-359`). Its “fifth HBM stack” wording
should be read as the two additional FBP partitions, not a literal single-site
mask.

The older statement “eight usable FBPs × 10 GiB” in
`research-evidence/goals_permanent_unlock_planning.md:120-136` is wrong for this
Hynix 8-GB topology. The evidence-supported relation is 8 enabled FBP × 8 GiB =
64 GiB, and 10 enabled FBP × 8 GiB = 80 GiB.

## RAY cross-check

Current RAY separates architecture, defect, disable and effective layers at
`170HX-RAY/170HX-RAY.py:2752-2932` and compute layers at `2935-3124`.
Its strict exact-pair admission and fail-closed handling of nonzero TPC control or
disable-extend are correct for the evidence set. Its regression vectors are at
`170HX-RAY/tests/test_decoders.py:344-469`.

On 2026-11-23 the current decoder was run independently against
`final-bound-all-safe-root.json`. It returned:

```text
01:00.0  HBM current/disable/defect = 64/64/80  SM = 74/74/112
41:00.0  HBM current/disable/defect = 64/64/80  SM = 74/74/124
82:00.0  HBM current/disable/defect = 64/64/80  SM = 74/74/124
c1:00.0  HBM current/disable/defect = 64/64/80  SM = 74/74/126
```

`python3 -m unittest 170HX-RAY/tests/test_decoders.py -q` ran 11 tests and passed.
This establishes formula/fixture behavior; it does not establish functional
health after a topology change.

Recommended naming correction: rename `*_conservative_gib` to
`*_lowest_per_plane_scalar_gib`, or add an explicit warning that it is not a
joint-topology lower bound. Do not relax `target_admissible` merely because that
scalar equals 64, 80 or 96.

## A100 control and evidence gap

No live raw `10de:20b5` A100 or converted specimen is present in the retained
four-card data. All four endpoints are `10de:20c2`; the exact-current identity
record is at
`research-evidence/live-20b5-2080-specimen-prerequisites-2026-11-23.md:38-62`,
and the lack of a genuine reversible 20b5/2080 specimen is stated at `12-31`.

The official A100 control validates the architectural maximum (128 full-die SM),
the production cut (108 SM), 12 controllers/6 sites in the full die and
10 controllers/5 sites in A100. It does **not** validate the owner's raw masks or
a 96-GiB CMP outcome. A post-conversion live capture remains required for that
cross-check.

## Claim-confidence matrix

| claim | certainty | reason |
|---|---:|---|
| GA100 full die is 8 GPC × 8 TPC × 2 SM = 128 SM | 100% | official NVIDIA plus direct constants |
| GA100 has 12 FBP/controllers and 24 aligned FBPA positions | 99% | official controller count, headers, source and four captures |
| owner current HBM is the 8-FBP/16-FBPA 64-GiB topology | 99% | status, active counter and exposed capacity agree |
| owner defect-preserving HBM arithmetic is 10-FBP/20-FBPA = 80 GiB | 99% | every defect plane agrees exactly |
| owner cards will all operate at 80 GiB | 0% locally / 90% population prior | none of these dies has been tested; other cards succeeded |
| 96 GiB follows from 12 FBP/24 FBPA at this density | 95% arithmetic | geometry is coherent; no working 8-GB CMP result found |
| a working 96-GiB 8-GB CMP is demonstrated | 0% | no dated validating specimen |
| owner defect SM ceilings are 112/124/124/126 | 99% arithmetic | raw same-card GPC/TPC masks and formula agree |
| every clear defect position is healthy | 0% | mask absence is not a functional test |
| restricted TPC status formula is `D|(R&~V)` | 98% | matches 32/32 retained GPC observations and later reports |
| same formula applies with nonzero control/extend | 0% | no authoritative semantics/specimen in this audit |
| PES is three routing bits per GPC on these cards | 100% observation / 98% general semantics | exact expand3 match plus topology source |
| minimum per-plane capacity is a joint conservative capacity | 0% | disjoint mismatches are a direct counterexample |
| strict pair closure is required before exact 64/80/96 output | 96% | source topology and four-card agreement; half modes remain possible |

## Final formula oracle

For a complete, coherent same-card capture:

```text
expand2(m) = duplicate each FBP bit into its two subpartition bits

require for an exact whole-FBP HBM class:
    FBPA_layer == expand2(FBP_layer)
    FBIO_layer == expand2(FBP_layer)
    ROP_L2_layer == expand2(FBP_layer)       # defect/option plane

HBM_layer_GiB = 8 * (12 - popcount(FBP_layer))

SM_layer = 2 * sum(
    0 if GPC_layer[g] else 8 - popcount(TPC_layer[g] & 0xff)
    for g in 0..7
)

when control == 0 and disable_extend == 0:
    TPC_status[g] = TPC_disable[g] |
                    (TPC_reconfig[g] & ~TPC_reconfig_override[g])
```

If any required plane is missing, inconsistent, from a different date/card, or
uses an unqualified density, the correct result is **unknown**, accompanied by
the raw per-plane counts—not an inferred unlock target.
