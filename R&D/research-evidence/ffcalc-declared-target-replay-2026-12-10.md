<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Pinned ffcalc declared-target replay: 2026-12-10

Source pin: `sayhellotojungle/cmp170hx-ffcalc` commit
`30f46ff663fe6d631a70b42d0399926aab06b943`. The retained native source
defines its 36 `OptionField` positions in `ffcalc/optionmap.py:129`, derives
record `fields` from changed bits in `ffcalc/generate.py:453`, and distinguishes
changed wrong targets from unchanged pending targets in
`ffcalc/simulate.py:175-183`. Its non-opt-in collateral gate is at
`ffcalc/simulate.py:187-204`; the four-word FBP shape rule is implemented by
`ffcalc/hardrows.py:329-378` and applied later in `simulate.py`. These are
**producer-format rules**, not an
official GA100 physical descriptor.

`xray_format_ir.py` now carries a pinned 36-field table and independently
extracts each declared target from its replayed complete FF image. It checks
that each named record field overlaps a bit the record actually changes.
Unknown target names, pending target values, and unbound field names remain
explicit projection losses. A target that the plan changes to a value other
than its declaration, or that remains wrong after its named record, is
refused as a native simulation contradiction. The importer also reproduces
the pinned simulator's rejection of non-opt-in collateral changes and a new
inconsistency among the four FBP-disable words. The complete physical post
image remains a separate `B4` comparison; a declaration match does not
prove the runtime feature effect, silicon health or write eligibility.

An independent review found a concrete earlier false native-parity claim:
one otherwise valid FF record changed `nvlink_disable` while `fields=[]` and
`targets={}`. The complete physical post image matched, but native
`simulate()` rejected the collateral change. Another one-record example
changed `fbp_disable` while the three 24-bit FB fabric words remained zero;
native simulation rejected the resulting FB geometry. Both are now
regression-tested and refused by XRAY before `B4` is awarded. This is a
producer compatibility gate, not evidence that the underlying feature
coordinate is physically safe.

`tests/test_ffcalc_declared_fields.py` checks the self-contained physical
post and declaration outcomes. When the exact pinned checkout is present,
it compares all 36 field coordinates and decoded values against the native
`optionmap` implementation and runs native `simulate` for three cases:

| Case | Native simulator | XRAY |
|---|---|---|
| Matching NVLink target | no errors, no pending | declared match |
| Changed NVLink value contradicts target | error | refuses |
| Unchanged FBP target absent from records | pending | explicit pending loss |
| Non-opt-in NVLink bit changed without a declaration | collateral error | refuses |
| One FBP-disable word changed without its three counterparts | FB geometry error | refuses |

The focused ffcalc/IR suite passed 51 tests locally with the retained source
checkout. In an isolated public clone, the native-checkout comparisons skip;
the self-contained validation still runs. This bounded differential does not
cover all producer option interactions, RECONFIG eligibility, chip-specific
effects or any physical burn. No GPU was accessed and all authorization flags
remain false.

A seeded 240-case one-record differential and a separate 300-case two-record
differential over the pinned field blocks
compared native simulator acceptance with XRAY `B4` admission. It included
declared, omitted and deliberately contradicted targets and found no
acceptance disagreement. The random seed is fixed in the test. Its scope is
one- and two-record synthetic FF plans on a blank image; it does not qualify
longer plans, actual per-die readouts or physical programming.

The record-field check proves only that every **listed** attribution overlaps
a changed bit. A plan changing both NVLink and SYS_PIPE while listing only
NVLink is accepted by native `simulate()` but is not a byte-faithful native
`generate()` product. XRAY reports
`emitter_field_list_complete_verified=false` even when the overlap flag is
true; exact generator-list parity remains open.
