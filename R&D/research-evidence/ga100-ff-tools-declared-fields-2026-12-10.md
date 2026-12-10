<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# ga100-ff-tools declared-field differential — 2026-12-10

## Source and question

The reference is [`kprinssu/ga100-ff-tools` commit
`594e83ddd336469aea303d466d0c1d2a1edb2d05`](https://github.com/kprinssu/ga100-ff-tools/tree/594e83ddd336469aea303d466d0c1d2a1edb2d05).
Its [`planner/ffcard.py`](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py)
defines 14 SM/HBM fields, one NVLink field, three unchanged fields and four
PCIe expected-register literals. `derive()` writes `expect_fields` from the
separate defect file, `unchanged_fields` from baseline replay, and
`sets_bits` only when a record changes a zero bit to one. The prior XRAY
codec checked row/mode shape but could accept contradictory declarations
without an explicit loss.

## Reproduced behavior and correction

A synthetic complete 512-row baseline with one Chain-1/block-7 record was
passed to the pinned native `derive()` with explicit synthetic defect masks.
It emitted a two-record `sm_hbm` plan and a one-record `nvlink` plan. XRAY's
new independent bit extractor matches the native planned `expect_fields`
for all 14 SM/HBM labels and NVLink, matches all three baseline
`unchanged_fields`, and checks each supplied `sets_bits` against the
old/new record delta. The current PCIe mode's four expected-register
literals are checked against the pinned source constants. A declaration
whose value contradicts the replay, has an unknown name, or has a false
bit-set notice is refused. Missing declarations are reported as explicit
projection losses and false validation flags.

A separate encoding-fidelity flag checks only the pinned declaration
spellings: `0x%X` for expected/unchanged fields and `0x%04X` for nonzero
`sets_bits`. Equivalent integers, lower-case hex digits or extra zero padding
leave the semantic value and `B4` physical replay intact but set
`native_declared_encoding_verified=false` with a named loss. This does not
claim full native JSON emitter shape: record value spellings, notes and source
path fields remain a separate compatibility boundary.

The pinned native `derive()` output was compared with the checked-in
synthetic fixture for the records, field names/values, unchanged values
and bit-set notices. The optional native differential runs only when the
external checkout is present at the exact pinned commit. The same tests
remain useful in a clean public checkout through a static fixture. The
focused command
`python3 -B -m unittest tests.test_ga100_ff_tools_declared_fields tests.test_format_ir tests.test_multitarget_cross_producer -q`
passed **39 tests** on this date. Ruff critical checks and `git diff --check`
passed.

## Authority limit

This verifies **internal producer-declared values against decoded plan
state**. It does not authenticate the separate defect file, the field
mapping on this die, electrical programming, actual PCIe register readback,
HBM capacity, SM count, NVLink traffic or post-cold feature behavior. `B4`
still means only that complete caller-supplied physical row images match
the supported replay. `native_derivation_targets_verified` remains false,
and the plan grants no execution authority.
