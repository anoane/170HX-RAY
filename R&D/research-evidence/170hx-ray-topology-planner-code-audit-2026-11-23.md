# 170HX-RAY topology and candidate-planner code audit

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Date: 2026-11-23  
Scope: HBM and GPC/TPC/PES/RECONFIG arithmetic, current candidate-plan semantics,
normal/sanitized parity, and retained public-tool comparisons.  This is an
offline/read-only audit.  It is not an OTP authorization or a claim that a clear
defect bit proves functional silicon.

## Executive verdict

The normal-tree implementation now gets two important pieces right: it counts
GA100 as 8 GPC x 8 TPC/GPC x 2 SM/TPC = 128 architectural SM slots, and it gates
TPCs by their parent GPC instead of double-counting a defective GPC.  Its exact
four-card outputs are therefore much better than the older public calculators.
Its four retained `20c2` specimens independently reduce to:

| BDF | current HBM | defect-preserving HBM target | current effective SM | raw GPC/TPC defect ceiling | RECONFIG-active, override-cleared layer |
|---|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 64 GiB | 80 GiB | 74 | 112 | 108 |
| `0000:41:00.0` | 64 GiB | 80 GiB | 74 | 124 | 120 |
| `0000:82:00.0` | 64 GiB | 80 GiB | 74 | 124 | 120 |
| `0000:c1:00.0` | 64 GiB | 80 GiB | 74 | 126 | 122 |

Those values are correct for the captured masks, subject to the policy-layer and
health qualifications below.  They do **not** mean that these cards can safely
reach 128 SM or 96 GiB: all four have the same two defective FBP groups, and all
four have compute defects.  A defect-free Hynix `20c2` specimen could have a
96-GiB / 128-SM topology ceiling; that is a candidate ceiling, not a validated
operating point.

The audit nevertheless finds release-blocking semantic gaps:

1. **PES is absent from SM ceiling and target-normalization math.**  A synthetic
   active-GPC `PES0_DEFECTIVE=1` is currently reported as 128 SM, although the
   direct `[3,3,2]` PES-to-TPC dependency closes TPC0-2 and therefore yields 122
   SM.  This is an exact counterexample, not a naming disagreement.
2. **The sanitized tree is stale and materially wrong.**  It omits even parent
   GPC gating and has no layered HBM analyzer.  A one-GPC-defective synthetic
   specimen returns 128 instead of 112 SM.
3. **The memory density is hard-coded as 4 GiB/FBPA.**  That is correct for the
   retained Hynix `20c2` cohort, but is not a generic GA100 architectural fact.
   The same topology is 2 GiB/FBPA on the retained 10-GB/Samsung class.
4. **`HALF_FBPA` is captured but ignored.**  All four retained values are zero,
   so their 64/80 result is unaffected; a generic nonzero specimen would be
   overstated or, at minimum, falsely labeled exact.
5. **The planner writes raw per-field defect masks rather than a normalized
   topology closure.**  This is correct only when the raw defect planes are
   already dependency-closed.  PES-only and asymmetric memory-plane specimens
   are counterexamples.
6. **The card-wide projection is not a profile outcome.**  A memory-only profile
   still carries the card's full compute ceiling, and a compute-only profile
   still carries the card's HBM ceiling.  `final_capacity` is FF-row capacity,
   not final HBM/SM topology.
7. **Current tests partially share the implementation oracle.**  They prove
   replay and selected fixtures, but not an independent topology model.  The
   committed planner artifacts also fail their own current source-hash binding.

Until items 1, 2, 4, 5 and the independent tests are fixed, RAY output is an
excellent observation report for these four exact cards, but not an authoritative
generic permanent-unlock planner.

## Evidence and version binding

The audited normal files had these SHA-256 values at the end of inspection:

| File | SHA-256 |
|---|---|
| `170HX-RAY/170HX-RAY.py` | `5fa350c48660e55b3437a995325ff07fec8d6da6de1b1bec807f875153e96873` |
| `tools/170hx_candidate_plan.py` | `8ea8dae798b6eb32e1577fbf954bd7e0149d774f280cb8961af706021124fb36` |
| `170HX-RAY/tests/test_decoders.py` | `6101ea5e5f0afb40865cf7d153ec410be3a0a2019a0bf75ef2f582a8c001bd6b` |

The sanitized counterparts were different:

| File | SHA-256 |
|---|---|
| `170HX-RAY-SANITIZED/170HX-RAY.py` | `2a0423dbc0f44333f4386610977690bd01fbb6da107660c800a81f9cbc3e0b87` |
| `170HX-RAY-SANITIZED/tools/170hx_candidate_plan.py` | `1c8f2fbf66bb057cbc07cb8808b539ff7f35ea8aaa684f24f8a2dfae8ccf1ce5` |
| `170HX-RAY-SANITIZED/tests/test_decoders.py` | `f5dad7128ef80fec6b7d3c41e744ffc8a9a3c2d1c4a7de032cceefbb165f4cdf` |

The four-card input is
`research-evidence/170hx-ray-ai-ws-live-3.4.0-2026-11-23/level2-all-safe-exact.json`.
Card sections begin at lines 191, 38459, 76782 and 115105.  The first card's
representative defect evidence is at lines 1325-1334 (`GPC_DEFECTIVE=1`),
1680-1689 (`PES_DEFECTIVE=7`) and 1900-1909 (`TPC_GPC0_DEFECTIVE=ff`).  The
same artifact contains final/repeated stable values; representative last
occurrences for the four cards start around lines 28885/38114,
67197/76437, 105520/114760, and 143843/153083.

The most important direct topology evidence is:

- `private recovered source (location withheld)`: GA100 has 8 GPC, 64
  TPC, 12 FBP, 24 FBIO/ROP units and `MAX_PES=[3,3,2]`.
- `private recovered source (location withheld)`: the global PES word is
  split into three PES bits per GPC, while TPC masks are per GPC.
- `private recovered source (location withheld)`: PES0, PES1 and PES2
  map to contiguous TPC groups of 3, 3 and 2.
- `private recovered source (location withheld)`: disabling a PES
  disables its associated TPCs; a fully disabled TPC group disables its PES;
  a disabled GPC, all PES, or all TPC closes the whole GPC.
- `private recovered source (location withheld)`: FBP/FBIO/ROP-L2
  parent-child closure is explicit; raw plane equality is not stated as a
  universal architectural invariant.
- `private recovered source (location withheld)`: global
  `PES_DISABLE`, its CP shadow, and `PES_DEFECTIVE` are 24-bit fields.
- The same header at lines 4636-4644 and 4815-4823 defines per-GPC PES control
  and status arrays; lines 2066-2069, 4711-4718 and 4890-4897 define the
  option/control/status `HALF_FBPA` planes.
- `private recovered source (location withheld)`
  independently exercises the `[3,3,2]` dependency: PES0 closes TPC mask
  `0x07`, PES2 closes `0xc0`, and a complete TPC group closes its PES.

These sources establish topology and dependency closure.  They do not establish
that every unit without a defect bit is healthy.  That latter certainty remains
0% until destructive/performance/memory validation on the individual unit.

## Correct topology model

### Separate the layers

No single `sm_count` or `fb_gib` value is sufficient.  A correct report needs at
least these independent layers:

1. `architecture_slots`: 12 FBP / 24 FBPA-class subpartitions and 8 x 8 x 2 =
   128 SM slots.
2. `physical_defect_ceiling`: the dependency closure of all defect masks.
3. `programmed_disable_layer`: the dependency closure of the current `OPT_*`
   disable masks.
4. `effective_runtime_layer`: current status/control/RECONFIG/override state.
5. `post_target_current_policy`: the proposed defect-preserving target evaluated
   with the currently captured RECONFIG/override policy.
6. `post_target_reconfig_active_no_override`: the target with RECONFIG retained
   and its override cleared, useful as a conservative firmware-policy scenario.
7. `software_override_ceiling`: the defect-preserving topology after an
   authorized software override, still never enabling a known defect.
8. `enumerated_and_tested`: CUDA/NVML enumeration plus functional tests; this
   is the only layer that should be described as actually usable.

Defect masks are the source for a physical ceiling and permanent target.
Current disable masks are the source for the current programmed layer.  Status
is the source for the current effective layer.  Substituting any one for another
produces a category error.

### Compute closure and count

Let `Dg[g]`, `Dp[g]` and `Dt[g]` be the selected layer's GPC bit, three PES bits,
and eight TPC bits for GPC `g`.  For the defect layer, start with raw defect
masks.  For a programmed layer, start with disable masks.  Normalize to a fixed
point using:

```text
PES_TO_TPC = [0x07, 0x38, 0xc0]

if Dg[g]:
    Dp[g] = 0x7
    Dt[g] = 0xff

for p in 0..2:
    if Dp[g] bit p:
        Dt[g] |= PES_TO_TPC[p]
    if (Dt[g] & PES_TO_TPC[p]) == PES_TO_TPC[p]:
        Dp[g] |= 1 << p

if Dp[g] == 0x7 or Dt[g] == 0xff:
    Dg[g] = 1
    Dp[g] = 0x7
    Dt[g] = 0xff
```

Then:

```text
physical_defect_tpcs = sum(0 if Dg[g] else 8-popcount(Dt[g]))
physical_defect_sms  = 2 * physical_defect_tpcs
```

PES popcount must **not** be multiplied by two.  A PES bit represents a group of
three, three or two TPCs, hence six, six or four SM slots.  GPC and TPC defects
must be unioned/closed before counting; subtracting both independently double
counts card `01`, where GPC0 and its eight TPC bits are both marked.

ROP/L2 is a boot/topology-readiness dependency, not a direct SM multiplier.
The failed-then-completed public experiment proves that omitting PES/ROP-L2 can
prevent GSP boot (`CMPGlitch/cmp_burn.md:125-151`), but does not justify
subtracting ROP popcount from SM count.

For an assessable current policy (`CTRL_TPC=0`, `DISABLE_EXTEND=0`), retained
four-card evidence supports:

```text
effective_tpc_mask = disable | (reconfig & ~reconfig_override)
```

This exact placement of parentheses matters.  `gpcprobe.py:333-364` documents
`(disable|reconfig)&~override`, but that would let an override clear fused
disable bits and contradicts all four captures.  The RAY formula at
`170HX-RAY/170HX-RAY.py:3033-3047` matches the retained values.  Certainty is
95% for the restricted captured state, and unconfirmed when control or
disable-extend is nonzero.

For a proposed target under another boot policy, count the **union** of the
closed defect TPC mask and effective RECONFIG mask.  Do not blindly subtract
four SM: overlap between the firmware-selected RECONFIG TPCs and physical
defects changes the result.

### HBM capacity and closure

For the retained Hynix `20c2` cards:

```text
1 FBP  = 2 FBPA/FBIO/ROP-L2 subpartition bits
1 FBPA = 4 GiB
1 FBP  = 8 GiB
```

Therefore:

```text
0x852: 8 enabled FBP / 16 FBPA = 64 GiB current
0x840: 10 enabled FBP / 20 FBPA = 80 GiB defect-preserving target
0x000: 12 enabled FBP / 24 FBPA = 96 GiB defect-free candidate
```

This resolves the historical `+32/96` error.  The corrected derivation and the
density caveat are explicit in `ga100-fuse-re/artifacts/vram-sweep.md:7-27` and
`FINDINGS.md:103-123`: clearing disable-only FBP1 and FBP4 adds 16 GiB, while
96 GiB would also require the defect-marked FBP6/11 on that specimen.

Density must be an input with provenance:

```text
capacity_gib = enabled_fbpa * gib_per_fbpa
```

For this Hynix cohort `gib_per_fbpa=4`.  For the retained Samsung/10-GB class it
is 2.  `cmp170hx-ffcalc/ffcalc/optionmap.py:6-10` and
`CMPGlitch/host_scripts/check.py:355-380` preserve this SKU distinction.  Fuse
topology alone does not prove die density; `vram-sweep.md:13-15` explicitly
warns that dividing reported memory by active partitions is circular.

The planner should calculate a normalized dependency closure, not merely demand
that four raw planes are byte-for-byte identical.  Exact-equality is a valuable
high-confidence fast path for this cohort, but it is a policy admission rule,
not the general architecture definition.  A safe general implementation should:

1. preserve every defect bit in FBP, FBPA, FBIO and ROP/L2;
2. expand every disabled/defective FBP into its two child bits;
3. close a parent when both child resources required by that parent are closed;
4. report raw-plane capacity and normalized capacity separately;
5. refuse automatic planning if planes disagree in a way the closure model
   cannot explain; and
6. account for `HALF_FBPA`, or mark capacity non-exact whenever it is nonzero.

The exact operational meaning of every `HALF_FBPA` bit is not proven here.
Consequently the safe immediate behavior is fail-closed (`capacity_exact=null`)
for nonzero option/control/status values, not invented half-capacity arithmetic.

## Independent four-card vectors

The following inputs and expected outputs were recomputed without calling the
RAY analyzer.  Values come from the exact retained capture.

### Shared HBM vector

| Plane | defect | programmed/current status |
|---|---:|---:|
| FBP | `0x840` | `0x852` |
| FBPA | `0xc03000` | `0xc0330c` |
| FBIO | `0xc03000` | `0xc0330c` |
| ROP/L2 | `0xc03000` | `0xc0330c` |
| HALF_FBPA status | `n/a` | `0x00000000` |

`expand_pairs(0x840)=0xc03000` and
`expand_pairs(0x852)=0xc0330c`.  With 4 GiB/FBPA, current=64 and
defect-preserving target=80.  Clearing all defect bits to claim 96 would violate
the defect-preservation rule on all four cards.

### Compute vectors

| BDF | GPC defect / disable/status | TPC defects | RECONFIG marks | override | expected defect ceiling | expected current | target with RECONFIG active/no override |
|---|---|---|---|---|---:|---:|---:|
| `01` | `01 / 23 / 23` | GPC0=`ff` | GPC3=`01`, GPC4=`01` | all `ff` | 112 | 74 | 108 |
| `41` | `00 / 49 / 49` | GPC3=`08`, GPC6=`04` | GPC4=`01`, GPC5=`01` | all `ff` | 124 | 74 | 120 |
| `82` | `00 / 15 / 15` | GPC2=`40`, GPC4=`20` | GPC5=`01`, GPC7=`01` | all `ff` | 124 | 74 | 120 |
| `c1` | `00 / 85 / 85` | GPC7=`02` | GPC4=`01`, GPC5=`01` | all `ff` | 126 | 74 | 122 |

Card `01` also has `PES_DEFECTIVE=0x000007`, exactly matching its defective
GPC0 after closure.  The other three have zero PES defect.  Effective PES status
on each card is `7` precisely for the currently disabled GPCs and zero for
active GPCs.  Thus omission of PES does not change these four numerical
ceilings, but it remains a real generic bug exposed by the synthetic vector.

The delta from current effective status to raw defect ceiling is respectively
`+38`, `+50`, `+50`, and `+52` SM.  Those are arithmetic deltas, not promised
stable unlocks.

### 128-SM qualification

128 is valid only when all of the following are true:

- no GPC defect survives closure;
- no TPC defect survives closure;
- no PES defect closes a TPC group;
- the evaluated policy layer has no unsuppressed RECONFIG TPC; and
- software/firmware actually enumerates and validates all 64 TPCs.

The converted-card evidence also proves why a single fuse-derived number is
insufficient.  `CMPGlitch/cmpunlocker-a100-minimal/COMMANDS.md:175-185` reports
124 SM under native A100 GSP policy and 128 only after a software RECONFIG
override, even though the underlying fuse state enabled all 64 TPCs.  That is a
policy layer, not evidence that GA100 has only 124 or 112 physical SMs.

## Current normal implementation audit

### Correct or materially improved

- Architecture constants at `170HX-RAY.py:79-85` correctly use 8 GPC, 8
  TPC/GPC and 2 SM/TPC.  The 128-SM result is corroborated by direct topology
  sources and the converted-card measurements; the stale gpcprobe README claim
  of a 112-SM full die is wrong.
- `analyze_tpc_layers` at lines 2954-3015 now gates each TPC byte by the matching
  GPC defect/disable/status bit.  This fixes parent/child double counting.
- Lines 3033-3047 use the empirically correct restricted RECONFIG expression
  and refuse to assert it when `control` or `disable_extend` is nonzero.
- `analyze_memory_layers` at lines 2762-2838 separates defect, disable and
  effective status planes instead of conflating them.
- Lines 2840-2887 fail closed on companion-plane mismatch for an automatic exact
  target.  This is conservative and safe for the current cohort.
- The candidate planner calls the shared layered analyzer at
  `tools/170hx_candidate_plan.py:1108-1131`, and fails rather than inventing a
  target when required layers are incomplete.
- Existing physical replay is last-record-wins, and `apply_bits` only returns
  changed blocks (`tools/170hx_candidate_plan.py:477-540`).  Operations are
  emitted only for touched blocks at lines 1354-1434.  Thus an already-burned
  field at target is a no-op; existing logical history is not naively re-burned.
- Each selected disable target is compared with its defect mask at
  `build_profile` lines 1775-1811, and prefix replay/collateral-neighbor checks
  are present.  These are sound foundations.

### P0: PES dependency omitted

`analyze_tpc_layers` reads GPC and TPC layers but never reads `PES_DEFECTIVE`,
`OPT_PES_DISABLE`, a per-GPC PES control, or PES status
(`170HX-RAY.py:2935-3124`).  The registry captures `STATUS_OPT_PES_GPC[0..15]`
through its generated manifest, but no `CTRL_OPT_PES_GPC` entry exists despite
the direct register definition.

Reproduced counterexample:

```text
all GPC/TPC defect masks = 0
PES_DEFECTIVE bit 0 = 1
RAY defect_ceiling_sms = 128
dependency-closed value = 128 - (3 TPC * 2 SM) = 122
```

Certainty: **99%** that the current generic result is wrong; **97%** that the
fixed-point closure above is the correct GA100 planner model.  The residual 3%
is reserved for undocumented interactions outside the direct dependency model.

Precise fix:

- register/capture `CTRL_OPT_PES_GPC[0..7]` at `0x8209bc + 4*g` and expose the
  already captured status entries under consistent canonical names;
- split the 24-bit global option/defect word as `(word >> (3*g)) & 7`;
- close PES bits through `[0x07,0x38,0xc0]` before any SM count;
- add PES raw/normalized masks and closure reasons to every per-GPC output;
- compute defect, programmed, runtime and policy-scenario counts from the
  appropriate normalized layer; and
- make any target builder consume the normalized topology object, not raw field
  values independently.

### P0: raw targets are not topology-normalized

`target_for_field` at `tools/170hx_candidate_plan.py:1242-1250` returns each raw
defect register independently.  `build_operations` at lines 1354-1434 applies
those raw values directly.  That preserves known defect bits but does not prove
the resulting combination is dependency-consistent.

Exact failure families:

- PES defect set while the corresponding TPC defect bits are clear;
- all TPCs in a PES group defective while the PES defect bit is clear;
- a parent GPC defect without closed child targets;
- FBP defect with missing child-plane defect bits; and
- both child partitions unavailable in one companion plane while the FBP raw
  defect bit is clear.

The current four cards happen to be coherent enough that their proposed
topology values match the expected 80-GiB / per-card SM ceilings.  That does not
make the generic algorithm correct.

Precise fix: create one pure `normalize_ga100_topology(layer_inputs,
density_provenance)` function.  It must return a fixed-point closed target plus
an audit trail.  `target_for_field` must draw every GPC/TPC/PES and
FBP/FBPA/FBIO/ROP target from that one result.  Refuse if the closure would clear
a raw defect bit, if density is unqualified, or if unexplained cross-plane
asymmetry remains.

### P1: HBM density is mislabeled as architecture

`170HX-RAY.py:82-85` hard-codes 8 GiB/FBP and 4 GiB/subpartition.
`analyze_memory_layers:2752-2760` calls the resulting 96 GiB maximum an
architecture fact, and lines 2895-2917 repeat it as an architecture maximum.
The constants are exact for these Hynix cards, not all GA100s.

Precise fix:

- retain 12 FBP / 24 subpartitions as architecture geometry;
- move GiB density to a specimen-qualified input;
- record provenance such as `observed_hbm_class`, board/SKU evidence and
  consistency with current reported capacity;
- output `topology_max_units=24` and
  `density_qualified_max_gib`, not a universal 96 GiB; and
- for an unknown/ambiguous identity such as base `2080`, leave GiB capacity
  unknown until density is independently supplied.

Certainty: **100%** that the current four-card density is 4 GiB/FBPA for the
capacity calculation; **99%** that a generic GA100 tool must parameterize it;
**0%** that fuse topology alone proves physical memory health.

### P1: `HALF_FBPA` omitted

RAY registers option/control/status `HALF_FBPA` at lines 589 and 781-798, but
`analyze_memory_layers` does not consume it.  All four current status values are
zero, so the retained outputs remain correct.  A nonzero future specimen cannot
be called exact under the current arithmetic.

Precise immediate fix: include all three layers in the memory report and set
`capacity_exact=false`, `target_admissible=false` for a nonzero value until a
directly validated bit-to-capacity rule is implemented.  Certainty: **100%**
that the field is currently omitted; **75%** that nonzero state affects the
capacity/topology interpretation; insufficient evidence for a numeric rule.

### P1: equality admission is narrower than its description

The docstring says the target is the most restrictive plane
(`170HX-RAY.py:2755-2759`).  The function computes a minimum at lines
2863-2869, but exposes an exact target only when every plane exactly equals the
pair-expanded FBP mask and the resulting capacity is one of `(64,80,96)` at
lines 2870-2887.  This is conservative admission, not a general
"most-restrictive" computation.

Precise fix: name both results:

- `raw_plane_conservative_capacity` (diagnostic only);
- `exact_pair_closed_capacity` (only when proven); and
- `capacity_class` (`64`, `80`, `96`, `other`, or `unknown`).

Keep mismatch as an automatic-planning refusal.  Do not imply that 72 or 88 is
impossible solely because it is absent from a whitelist; conversely do not claim
it usable without half-stack/density/training evidence.  Certainty: **100%** on
the code/description mismatch; **70%** on how noncanonical classes should map to
usable capacity pending physical examples.

### P1: missing invariants

The analyzers should explicitly test:

```text
disable & defect == defect
effective_status & defect == defect
normalized_target & every_raw_defect == every_raw_defect
```

for each layer and after dependency closure.  Danylo's validation does this at
`ga100_ff.py:164-173`, and its final replay rechecks every defect at lines
314-316.  RAY currently reports pairing and values but not the full invariant
matrix.  A violated invariant should never be silently interpreted as extra
healthy hardware; it may indicate an override, a bad capture, or a misunderstood
field.

### P1: policy scenarios are missing or ambiguously named

The current output reports physical defect ceiling, programmed layer, current
effective layer, RECONFIG-marked count and currently unsuppressed RECONFIG.  It
does not calculate the final count after applying the proposed target under
captured policy versus an A100-like RECONFIG-active policy.

Danylo's archive `ga100_ff.py:257-270` reports
`sm_with_reconfig_retained`, giving 108/120/120/122 for these cards.  That value
is not simply "wrong"; it is a different policy scenario.  Current RAY overrides
make it too pessimistic for this boot, while converted A100 evidence proves that
firmware may repopulate RECONFIG later.

Add the explicit names listed under "Separate the layers" and calculate all
policy scenarios with union/closure.  Certainty: **99%** that multiple named
layers are required; the exact post-conversion policy for each unconverted card
is **unconfirmed** until captured after conversion.

### P1: projection is card-wide, not profile-final

The card projection is constructed once at
`tools/170hx_candidate_plan.py:2016-2051`.  Each profile returns FF pool
`final_capacity` at lines 1823-1895, but no recomputed final HBM/SM topology.
Consequences:

- `specimen-80gb-hbm` can be read as also attaining the displayed SM ceiling;
- `specimen-more-sm` can be read as attaining the HBM target;
- an already-at-target/no-op profile lacks a topology-specific result; and
- comparisons describe changed logical blocks, not attained functional layers.

Precise fix: replay each profile's final logical fields into the normalized
topology oracle and add `profile_topology_outcome`.  It must name selected,
untouched and unresolved domains.  A memory-only profile should say compute was
not targeted; a compute-only profile should say memory was not targeted.  Never
equate FF free-row capacity with VRAM capacity.

### P2: misleading legacy profile name

`specimen-80gb-hbm` says in its own intent that it can target 64, 80 or 96 GiB
(`tools/170hx_candidate_plan.py:308-321`).  The accepted alias
`specimen-hbm-to-defect-ceiling` at lines 415-420 is the accurate name.  Preserve
the old string as an input compatibility alias, but emit the neutral canonical
model ID in new reports and record the requested alias separately.

## Sanitized-tree parity failure

This is not a cosmetic diff:

- `170HX-RAY-SANITIZED/170HX-RAY.py:2690-2816` counts TPC bytes without reading
  GPC defect/disable/status at all.
- Its planner at `170HX-RAY-SANITIZED/tools/170hx_candidate_plan.py:1098-1160`
  computes HBM from FBP alone and has none of the normal tree's layered memory
  companion checks.
- Its decoder tests at
  `170HX-RAY-SANITIZED/tests/test_decoders.py:239-267` cover only the old
  TPC-local formula.

Reproduced synthetic result:

```text
input: GPC_DEFECTIVE=1, GPC status/disable=1, all local TPC bytes clear
normal RAY:    defect/current = 112/112 SM
sanitized RAY: defect/current = 128/128 SM
```

The sanitized package must not be shared as behaviorally equivalent until a
mechanical resync plus an exclusion-only sanitization pass is followed by
normal-vs-sanitized golden-output tests.  Certainty: **100%**.

## Public-tool comparison

The dates matter.  Newer tools generally improve replay safety and field
coverage, but none is a complete independent topology oracle.

### cmp170hx-ffcalc (`22f117e`, 2026-11-23)

Good:

- preserves 8-GB versus 10-GB density classes
  (`ffcalc/optionmap.py:6-10`);
- targets defect masks when present and warns when a target omits a defect
  (`ffcalc/analyze.py:30-61`);
- gates TPC count by GPC target (`analyze.py:85-97`); and
- includes PES and ROP/L2 in the field map (`optionmap.py:37-56`).

Incomplete/wrong for authoritative topology:

- HBM count uses FBP only (`analyze.py:68-83`), without companion-plane or
  HALF_FBPA checks;
- SM count ignores PES closure and policy/runtime layers (`analyze.py:85-98`);
- the singular `fb_gib` and `sm_count` names conflate a proposed defect target
  with an observed usable state (`analyze.py:104-121`); and
- its principal topology test checks only one `80/112` specimen
  (`tests/test_ffcalc.py:50-57`).

Its missing-defect behavior is a no-op plus warning rather than zero, which is
safer than older fail-open scripts, but still not enough for an authoritative
complete plan.

### Danylo Storozhev archive (2026-11-21)

`ga100-unlock-tools-20261121/ga100_ff.py` has strong replay and validation:

- complete memory/compute/PES/ROP field set at lines 103-109;
- fail-closed backup and defect-subset validation at lines 147-180;
- later-than-existing append allocation and neighbor preservation at lines
  223-256; and
- final defect preservation at lines 275-319.

Its `hbm_geometry_ceiling_gib` is FBP-only and hard-coded to the Hynix density,
but it deliberately refuses fewer than two FBP defects (greater than 80 GiB) at
lines 257-266.  `sm_with_reconfig_retained` unions TPC defect/RECONFIG and gates
GPC; it is a conservative named scenario, not current runtime.  It still omits
PES-to-TPC closure and the other policy layers.

### kprinssu ga100-ff-tools (`594e83d`, 2026-11-20)

The planner's field set includes GPC/TPC/PES and all memory companions
(`planner/ffcard.py:33-43`); defect loading is fail-closed at lines 156-162; its
README explicitly warns that missing PES/ROP-L2 caused GSP failure
(`README.md:190-196`) and that runtime TPC status can still cost SMs
(`README.md:221-234`).  It does not implement a complete HBM/SM capacity oracle,
so it neither confirms nor corrects RAY's arithmetic.

### CMPGlitch archive (2026-11-16/17)

The first derivation omitted PES and ROP/L2
(`tools/ff_derive.py:24-33`) and defaults a missing defect name to zero at line
57, a dangerous fail-open target.  The follow-up script hard-codes PES=0 and
ROP/L2=`0xc03000` (`tools/ff_derive_pes.py:20-24`), values valid only for its
reported card.  The experiment itself is valuable: pass 1 failed GSP boot and
the dependency-complete pass booted at 128 SM/80 GB (`cmp_burn.md:125-151`).

`tools/final_check.py:20-31,88-118` hard-codes a defect-free GPC/TPC expectation
and treats `SM>=120` as success.  It is not a per-die validator.

The later host checker is substantially better: it gates GPC/TPC and preserves
SKU density (`host_scripts/check.py:325-384`), with offline 108/122/128 and
40/80/96 vectors (`host_scripts/_offline_test.py:13-59`).  It still derives HBM
from FBPA alone and its `all_defect_flags_zero` omits FBP, FBIO, ROP/L2 and PES.

### ga100-fuse-re (`74dfb16`, 2026-11-13)

This repository is most useful as a documented correction, not an executable
planner.  `FINDINGS.md:61-68` contains the superseded +32/96 conclusion;
`FINDINGS.md:103-123` explicitly corrects it to 80 and identifies the three
companion fields.  `artifacts/vram-sweep.md:7-27` supplies the corrected
4-GiB/FBPA arithmetic and warns that fuse topology does not establish density.
Any citation must use the addendum/newer artifact, not the earlier section.

### gpcprobe (`c68e7fc`, 2026-11-13)

The code's stack mapping is useful (`gpc_probe.py:282-325`), but its per-FBPA
density is obtained by dividing reported capacity by active partitions, so it is
not independent.  Its live SM census correctly gates GPC state and TPC status
(`gpc_probe.py:374-414`).  Two public statements are stale/wrong:

- `gpc_probe.py:333-364` places the override outside the disable/reconfig union;
  retained captures support `disable | (reconfig & ~override)` instead.
- `README.md:295` calls 8 GPC x 7 TPC x 2 SM = 112 a full die.  GA100 has 8 TPC
  slots per GPC and a 128-SM architectural maximum.

### Older fail-open planner family

Any planner using `defects.get(name, 0)` for a missing defect source must be
rejected for permanent planning.  Missing evidence is unknown, not defect-free.
This applies to the original CMPGlitch derivation and the retained Ethan-style
planner family.  The correct behavior is a hard refusal or a no-op with an
explicit incomplete-plan status; never an automatic zero target.

## Required code changes, in order

1. Add one pure, independently testable topology-normalization module shared by
   observation and planning, but tested by a separate oracle.
2. Add global/per-GPC PES option, defect, control and status inputs and implement
   `[3,3,2]` fixed-point closure.
3. Add memory fixed-point closure and explicit raw-versus-normalized invariants.
4. Parameterize HBM density and provenance; keep topology units separate from
   GiB.
5. Consume `HALF_FBPA`; fail closed for nonzero values until semantics are
   validated.
6. Emit the eight named topology/policy layers, including both post-target
   policy scenarios.
7. Build all per-field targets from the one normalized result.  No independent
   raw `target_for_field` calls for coupled domains.
8. Recompute topology from every profile's final replay state and mark domains
   selected/untouched/unresolved.
9. Sync the sanitized tree from the corrected normal tree, then sanitize only
   prohibited provenance text; do not maintain a behaviorally divergent fork.
10. Regenerate all hash-bound planner artifacts after the source settles.

## Required independent tests

These tests must not call `analyze_ga100_topology` to compute their expected
values.

### Compute

- Four retained vectors: current 74 each; defect ceilings
  112/124/124/126; RECONFIG-active 108/120/120/122.
- Parent GPC only: one GPC defect, all local TPC bytes clear => 112, not 128.
- PES0 only => 122; PES1 only => 122; PES2 only => 124; all PES in one GPC =>
  112 and parent closure.
- Fully defective TPC0-2 must close PES0.
- Overlapping TPC defect and RECONFIG must use a union, not subtract twice.
- Override 0 versus `ff` must produce separate policy outcomes.
- Nonzero TPC control or disable-extend must make the restricted runtime formula
  unknown rather than guessed.
- Defect-free/no-RECONFIG => 128 architecture/physical/policy ceiling.
- Any `disable & defect != defect` or `status & defect != defect` must be an
  explicit invariant failure.

### Memory

- Hynix paired masks: `852/c0330c` => 64; `840/c03000` => 80; zero => 96.
- The same topology with 2 GiB/FBPA => 32/40/48, proving density is not an
  architecture constant.
- FBP/FBPA/FBIO/ROP mismatch: diagnostic raw capacities may be shown, but
  automatic planning must fail closed.
- One/two child-bit asymmetry and parent closure cases.
- Nonzero HALF_FBPA => exact capacity unknown until a validated rule exists.
- Defect-subset violations at every plane.
- Unknown density/ambiguous identity => topology units present, GiB null.

### Planner/profile

- Memory-only profile must not claim compute attained; compute-only must not
  claim HBM attained.
- Already-at-target profile emits zero operations and reports the same final
  topology.
- Existing earlier records plus later restores remain last-writer-wins and
  allocate only after the verified frontier.
- PES-only and asymmetric memory inputs must be normalized or refused, never
  emitted as an inconsistent raw target.
- Normal and sanitized golden outputs must be byte-equivalent after removing
  only documented provenance fields.
- Public-tool reproductions must retain their distinct policy labels rather
  than being forced to equal one RAY number.
- Artifact source hashes must be current before release.

## Tests actually run in this audit

```text
python3 -m unittest 170HX-RAY/tests/test_decoders.py
11 tests: PASS

python3 -m unittest 170HX-RAY-SANITIZED/tests/test_decoders.py
7 tests: PASS, but coverage is stale and does not detect parity failure

python3 170HX-RAY/170HX-RAY.py self-test
PASS

python3 -m unittest tools/tests/test_candidate_planner_adversarial.py
12 tests: 10 pass, 2 fail
failures: planner source binding; decoder source binding
```

The adversarial failures are stale committed-artifact bindings after source
changes, not evidence that the newly generated report replay is arithmetically
wrong.  They still block a claim that committed artifacts are current.

Two direct synthetic probes were also run:

```text
PES0_DEFECTIVE-only:
  current normal RAY = 128 SM
  dependency-closed expected = 122 SM

GPC0_DEFECTIVE-only:
  current normal RAY = 112 SM
  sanitized RAY = 128 SM
```

## Certainty ledger

| Claim | Certainty | Reason |
|---|---:|---|
| GA100 architecture has 8 GPC, 8 TPC/GPC, 2 SM/TPC, max 128 SM | 100% | direct topology constants, live scale evidence, converted-card enumeration |
| PES grouping per GPC is 3/3/2 and maps to TPC masks 07/38/c0 | 99% | direct class constants, helper implementation and dependency unit tests |
| GPC/PES/TPC fixed-point closure is required for planning | 97% | direct consistency code and tests; small reserve for undocumented later policy |
| Current four-card SM values are 74 | 100% | stable status masks and independent count |
| Four raw defect ceilings are 112/124/124/126 | 99% | independent parent-gated arithmetic; PES closure does not alter these specimens |
| RECONFIG-active/no-override scenarios are 108/120/120/122 | 95% | direct captured masks plus restricted formula; future firmware can choose different masks |
| Current four-card HBM is 64 and defect-preserving target is 80 | 99% | four coherent planes, Hynix density evidence, corrected public result |
| A defect-free Hynix topology arithmetic is 96 GiB | 98% | 24 x 4 GiB; not a functional-health claim |
| A clear defect bit proves a unit works | 0% | no per-unit health proof |
| A generic GA100's GiB capacity can be inferred from topology alone | 0% | density is independent and retained classes differ |
| Current exact-pair rule is safe for automatic admission on these four cards | 99% | all four planes agree and HALF_FBPA=0 |
| Exact raw-plane equality is the universal GA100 capacity rule | 50% | useful cohort invariant, but direct closure permits parent/child cases and partial states |
| Nonzero HALF_FBPA changes capacity interpretation | 75% | named option/control/status topology field; numeric semantics not validated here |
| Normal and sanitized trees are behaviorally equivalent | 0% | hashes, code and synthetic outputs differ |
| Current planner is generic-authoritative for permanent topology plans | 0% | PES/closure/density/profile-outcome gaps remain |

## Final GO / NO-GO for this audit slice

- **GO:** use the normal tree to describe current and raw GPC/TPC defect layers
  for these exact four `20c2` captures, with the stated policy/health caveats.
- **GO:** use 64 current / 80 defect-preserving HBM arithmetic for these exact
  four coherent Hynix specimens.
- **CONDITIONAL:** describe 96 GiB and 128 SM as defect-free architecture/density
  candidates, never as attainable on the four defective specimens.
- **NO-GO:** use current SM ceiling code on a specimen with nonzero PES defects
  outside already-disabled/defective GPC closure.
- **NO-GO:** use current HBM GiB arithmetic on an unqualified density or nonzero
  HALF_FBPA specimen.
- **NO-GO:** treat a profile's card-wide projection as proof that the profile
  itself attains every displayed feature.
- **NO-GO:** share the current sanitized package as equivalent to normal RAY.
- **NO-GO:** call current RAY output an authoritative generic fuse-burn plan
  until topology closure, independent tests and source-bound artifacts are fixed.

