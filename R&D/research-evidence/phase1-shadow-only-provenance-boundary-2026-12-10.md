<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: a shadow-only FF dump cannot certify physical rows

**Date:** 2026-12-10. **Scope:** offline public-format import and provenance;
no GPU, PCI device, kernel module, fuse controller or glitch hardware was
accessed.

## Producer evidence

The [ga100-ff-tools `ff_dump.py` at `594e83d`](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ff_dump.py#L171-L210)
constructs `rows`, `blank_rows`, `read_errors`, `chains` and
`inferred_ff_options` only inside `if not args.shadow_only`. The locally
retained CMPGlitch `tools/ff_dump.py` is byte-identical to that producer
copy: both files hash to SHA-256
`4d6e703500349171a7b4d582df4a1b51ba40edfd71a6f7d0f5c5a5b2b79e0791`.
The [new differential test](../../tests/test_phase1_shadow_only_boundary.py)
imports each pinned source and runs its `main()` against a fake BAR object;
the raw-row reader raises if called. Each native shadow-only output contains
none of those five members. This proves the branch behavior for these
specific source copies without hardware.

## XRAY correction and adversarial cases

The prior [`parse_cmpglitch_dump`](../../xray_format_ir.py) accepted
`shadow_only=true` alongside a complete fabricated row vector and could
award `B3` decoded-state credit. It also awarded `B2` to a genuine
shadow-only artifact with **zero observed physical rows**. The importer now
rejects any of the five raw/decoded row members when `shadow_only=true`;
genuine shadow-only output stays at container `B1`, with an explicit loss
stating that no physical FF row image exists. Byte preservation `B0` remains
available for byte input. This is a provenance boundary, not a judgment about
the numeric shadow-register values.

The regression also checks that a duplicate JSON `shadow_only` flag is
rejected before interpretation; a timed-out row remains unknown and cannot
become a blank append target; and a plan cannot append into an IFF operand
when the physical IFF boundary has shifted to row 486. Those additional
cases already had rejecting code paths; the new test preserves them around
the corrected boundary. A non-shadow capture whose every physical read timed
out retains `B2` for its explicit unknown-row vector, while remaining below
`B3`. The synthetic row 486/487 example is a grammar test, not evidence that
either row is free on a real card.

| Claim | Confidence | Basis and limit |
|---|---:|---|
| Both pinned producers omit physical-row members in shadow-only mode | 99% | SHA-256 equality, source branch, mocked native execution; limited to these exact bytes. |
| Before this change XRAY could falsely grant `B2`/`B3` from a shadow-only artifact | 99% | Direct synthetic counterexample and regression; no claim about any real dump. |
| The corrected importer preserves unknown/failed rows and dynamic FF/IFF boundary | 95% | Focused synthetic negative tests; other formats and live specimens need separate evidence. |
| This affects fuse eligibility or validates a real FF plan | 0% | No physical qualification, target validation, or execution authority was attempted. |

Run with `python3 -B -m unittest -v tests.test_phase1_shadow_only_boundary`.
The same five offline tests passed on Python 3.15 and 3.9 in the source
workspace. The native-source test fails when a local copy changes hash and
skips when the copies are absent; a standalone public clone without those
two checkouts cannot reproduce the producer-side differential assertion.
