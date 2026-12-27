<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Captured CMP 170HX FF row budgets, 27 December 2026

## Calculation

This is a read-only recalculation of twelve retained captures. The empirical
fuseless interval `S=222, E=511` is not an official GA100 descriptor. `B` is
the observed first active IFF row; `F` is one after the highest nonzero MAIN
row in `[S,B)`. All twelve captures have `B=488` and row 487 physically zero.
For the current sealed append policy, row 487 is quarantined. Thus `B-F` is
the nominal zero gap and `487-F` is the currently available contiguous span
`[F,486]` **before** operation, recovery and sixteen-row hard-reserve costs.

| Capture cohort | Observed `F` values | Observed `B` | Nominal `B-F` | Blank `F..486`, pre-reserve | Evidence |
|---|---|---:|---|---|---|
| Four earlier native captures | 296, 297, 298, 297 | 488 | 192, 191, 190, 191 | 191, 190, 189, 190 | Two-pass locked-controller MAIN and RIR; historical, state-qualified view |
| Four later cards, first batch | 298, 301, 294, 300 | 488 | 190, 187, 194, 188 | 189, 186, 193, 187 | Full MAIN and observed IFF register; RIR absent |
| Four later cards, second batch | 296, 297, 307, 329 | 488 | 192, 191, 181, 159 | 191, 190, 180, 158 | Full MAIN and observed IFF register; RIR absent |

The nominal gaps vary from **159 to 194 rows**. Quarantining row 487 reduces
the current pre-reserve span to **158 to 193 rows**. Counting the whole public
222–487 interval as unused would materially overstate some cards. Earlier
zero holes are not appendable capacity after a later occupied FF record.

The later batches' `IFF_RECORD=0x01fb01e8` reports start 488 and last 507,
but their ffprobe JSON lacks RIR. The earlier native capture has state-qualified
active-IFF certification, not a proof that a future held DSOV/SW-IFF controller
view has an immutable boundary. None of these historical counts is an
exact-current execution budget or establishes electrical programming safety.

## Planning consequence

For each exact-current stage, subtract its actual new FF record count, its
append-only recovery records, and a hard minimum of sixteen further contiguous
stable blank rows. All target and reserve words must be read as zero and must
remain below the observed IFF boundary and inside the execution-stable prefix.
Any occupied, unknown or quarantined row blocks that stage. A later cold epoch
must be recaptured and rebased; the current budget does not guarantee room for
the whole conversion route.

The source-level review found that the prior sealed compiler and runtime
checked for sixteen distinct blank reserve rows but did not independently
prove that those rows formed one usable append tail. The compiler, independent
spec and runtime now require contiguous stable append space and adversarial
offline tests cover the old-hole and suffix cases. Passing source tests does
not turn these historical captures into a burn authorization.

The detailed local audit retains per-card labels and the exact capture paths;
this public note reports only cohort values. No GPU operation ran for this
calculation.
