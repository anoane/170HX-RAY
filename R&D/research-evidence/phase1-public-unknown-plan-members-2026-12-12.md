<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Public JSON plan extension boundary — 2026-12-12

## Finding

The ffcalc, CMPGlitch and ga100-ff-tools importers preserve unknown JSON
members, but previously a supplied matching complete post image could still
give `B4` after replaying only the operations recognized by XRAY. A future
producer could add a second operation list or a record member that changes the
physical result. The old `B4` then asserted more than the importer had read.

The pinned producer grammars used for this boundary are:

- `sayhellotojungle/cmp170hx-ffcalc` commit
  `30f46ff663fe6d631a70b42d0399926aab06b943`,
  `ffcalc/generate.py` plan return object;
- retained xPatrik `CMPGlitch/tools/ff_derive.py`, `noop` and `unlock` plan
  return objects;
- `kprinssu/ga100-ff-tools` commit
  `594e83ddd336469aea303d466d0c1d2a1edb2d05`,
  `planner/ffcard.py` record and plan emitters.

XRAY now lists unrecognized top-level, operation-entry and known nested
baseline members in `validation.unrecognized_plan_members`, retains them in
the byte-identical or lossless source copy, and withholds decoded-state `B3`
and physical `B4` with an explicit loss. It does not interpret the new member
as an operation or claim that every unknown member actually has physical
effects. The grade is conservative because the pinned grammar cannot establish
that it has none.
Recognized plans still reach `B4` when their complete physical post image
matches. `B4` itself never grants feature-effect or execution authority.
The existing CiMP importer now applies the same `B3` boundary when it sees
unknown members.

An independent review found two more false-grade examples before release:
`analysis.future_plane_writes` and `analysis.hard.future_plane_writes` in an
ffcalc plan, and a non-string `card` object in a ga100-ff-tools plan. The
pinned ffcalc emitter has a fixed 12-member first-level analysis shape. XRAY
now checks those members plus the fixed immediate subobjects of `fb_words`,
`hard`, `media` and `reconfig`; the ga100-ff-tools source labels must keep
their scalar-string shape for `B3/B4`. CMPGlitch `word_changes` entries are
also checked against their pinned five-member form.

The portable regression uses the retained synthetic global-NVLink fixture for
ffcalc and ga100-ff-tools, and a synthetic CMPGlitch no-op row. It tests a
future top-level operation list, extra record and analysis members, a nested
hard-analysis extension, a non-string card label, a word-change extension,
and recognized control plans. It also checks exact `B0` preservation of a
mutated byte input. No real card, new producer revision or fuse effect is
inferred. The 36-test focused suite and 22-test exact-source gate passed on
Python 3.15.3 after the independent review fixes.

## Remaining boundary

This check is a pinned-schema guard. Deeper dynamic analysis maps and nested
list members are not exhaustively schema-closed; they remain producer claims,
not authenticated native emitter provenance. A source refresh must review any
newly added member before it is typed into the physical replay. A plan with a
matching row image and a detected unknown member remains read-only/review-only.
