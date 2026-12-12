<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 6: report-side SM ceiling requires PES parent closure

**Scope:** offline GA100 topology arithmetic. This corrects the legacy
[`analyze_tpc_layers`](../../170HX-XRAY.py) report and does not change the
planner's existing normalized topology oracle or authorize a fuse operation.

The legacy report counted GPC and TPC masks even when `PES_DEFECTIVE` or
`OPT_PES_DISABLE` was absent. Its `state=complete` and numeric specimen SM
ceiling could therefore be optimistic: a PES parent can disable a group of
three, three or two TPCs inside each GPC. The normalized oracle already
required complete GPC/PES/TPC defect and disable layers for a planner target.

An isolated before/after synthetic comparison used complete GPC/TPC readings
with both PES readings omitted. The previous report said `complete` and
`defect_ceiling_sms=128`; the corrected report says `incomplete`, with
`sm_count_if_two_sms_per_tpc=null`. It retains the old 128-SM arithmetic only
under `legacy_gpc_tpc_only_diagnostic`, explicitly marked
`authoritative_capacity=false`. The same rule moves per-GPC numeric capacity
fields into each item's named legacy diagnostic and makes
`gpc_layers.complete_for_capacity_gating=false`; a complete raw GPC trio is
reported separately. When PES bit 0 is supplied as defective, both old and
new normalized paths compute 122 SMs in the synthetic example.

A second gap appeared when one RECONFIG and override reading was absent but
the GPC/PES/TPC defect, disable and effective witnesses were complete. The
previous report discarded all SM totals. The corrected report retains the
122-SM defect ceiling and leaves the unknown RECONFIG count null. This
separates topology arithmetic from current boot-policy observations.
Malformed successful per-GPC readings now become unavailable observations
instead of raising a parsing exception and aborting the report. Nonzero
control or disable-extend is an explicit capacity blocker.

A third synthetic case exposed an invariant gap: a captured physical defect
bit could be clear in the effective-status mask while the normalized topology
still called the report complete. The normalized oracle now checks
`defect ⊆ effective` across GPC, PES and TPC closure whenever both layers
are assessable, in addition to the prior `defect ⊆ disable` check. Any such
contradiction marks both normalized and report state `inconsistent`, withholds
aggregate and per-GPC authoritative SM counts, and names the invariant in
the output. It does not infer a repair mechanism or guess which reading is
wrong; the capture must be repeated and reconciled before planning.

The [regression](../../tests/test_decoders.py) checks missing PES refusal,
PES bit-0 parent closure, missing RECONFIG, malformed raw readings,
inconsistent defect/disable and defect/effective masks, and nonzero control.
The decoder module passed 12 tests and XRAY's offline self-test passed 28
checks. These are
synthetic 0/1-mask cases; the numerical ceiling is not a functional-health
claim. Memory training, VBIOS/GSP policy, thermal stability, per-SM workloads
and real same-die captures remain independent gates.

A read-only replay of four retained 2026-11-23 `registers.json` exports from
the source-workspace bundle `170hx-ray-ai-ws-layout-v3-offline-full-2026-11-23`
found complete PES witnesses on all four. Old and corrected report counts
agreed at **112, 124, 124 and 126 SMs** in specimen order. The raw exports
are outside this public source tree; this is a local regression cross-check,
not an independently reproducible physical qualification or a current-card
measurement.

**Confidence:** 100% in the reproduced before/after software verdicts and
the normalized 3/3/2 parent-mask arithmetic for these fixtures; 0% that a
unit lacking a defect bit has been physically qualified for operation.
