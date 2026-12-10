<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: native ECC and row-remapper policy intersection, 2026-12-10

**Scope:** pinned source-native generator behavior on four synthetic complete
512-word MAIN baselines. This checks parser and plan-policy behavior only. It
does **not** establish ECC correction, row remapping, a safe fuse sequence,
fuse eligibility, or a portable physical result. No GPU or fuse controller was
accessed.

## Pinned sources and retained artifact

| Producer | Exact revision | Relevant native call |
|---|---|---|
| [ffcalc](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943) | `30f46ff663fe6d631a70b42d0399926aab06b943` | `plan(..., only=['nvlink_disable'], overrides={'nvlink_disable': 7}, column='ecc,row-remap')` and `simulate()`; separate `column='row-remap'` probe |
| [Pico console](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c) | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` | `make_plan(..., ('ecc',))` with source-native snapshot validation |
| [CiMP](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/tree/ac5d30e912cceeda93278911acbbc1ca9b7b99c1) | `ac5d30e912cceeda93278911acbbc1ca9b7b99c1` | Policy comparison only; not a fixture producer |

The ffcalc `nvlink_disable=7` input matches the synthetic baseline, so the
selected conventional FF group makes no delta. This isolates the column
policy. The console's ECC feature requests ECC enable and row remapper
together; ffcalc permits them as separate opt-ins. The source-native ffcalc
dump has no RIR image, while the console snapshot has eight explicit zero RIR
words. Thus this test does not claim complete cross-format physical B2 replay.

The **22,660-byte** retained
[`native_ecc_policy_producer_outputs.json`](../../tests/fixtures/native_ecc_policy_producer_outputs.json)
has SHA-256
`4c5665ec185349e8510ee2ed21369ffcfaf41ffde33fda7ea0e45421a163b2b0`.
It stores all four complete synthetic baselines and native generator outputs.
The only normalized field is ffcalc's random input path, replaced by
`synthetic-pinned-dump` after its exact generated value is checked. The
always-on fixture test independently replays the accepted complete post
images; the optional exact-pin test extracts committed source bytes with
`git archive`, reruns both generators, and compares all normalized outputs.
Fixture replay alone does not establish upstream provenance if the exact-pin
rerun skips.

## Native policy matrix

The two entries in each grade are bit 28 (`OPT_ECC_EN`) and adjacent bit 29
(`OPT_ECC_EN_CONTROL`) of both redundant rows 6 and 7. A mixed case changes
only row 6, leaving row 7 at `(0,0)`.

| Synthetic grade | ffcalc ECC + remapper | Console `ecc` | ffcalc remapper alone |
|---|---|---|---|
| `(0,0)` on both copies | Accepts rows 6/7 bit 28 and 48/49 bit 5 | Same four coordinates | Not probed |
| `(1,1)` on both copies | Refuses because adjacent bit 29 is set | Refuses because ECC undo is set | **Accepts rows 48/49 bit 5** |
| Mixed bit 29, row 6 only | Refuses because bit 29 is set | Refuses primary/redundant mismatch | Not probed |
| Mixed bit 28, row 6 only | Refuses half-burnt pair | Refuses primary/redundant mismatch | Not probed |

On `(0,0)`, both accepted native plans contain exactly four one-bit column
deltas and no FF or IFF append. Their complete 512-word expected post images
match XRAY's independent B4 replay. ffcalc's simulator returned zero errors
and no incomplete selected fields; four unrelated PCIe target declarations
remained pending. The imported plans remain `execution_eligible=false`. The
positive result is **syntactic generator behavior**, never evidence that this
column set should be programmed, or that ECC will initialize afterward.

The `(1,1)` remapper-alone acceptance is a real policy difference: ffcalc's
[target table](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/columnfuses.py#L132-L142)
guards ECC bit 28 with bit 29, but its remapper target has no corresponding
ECC-grade guard. The console's
[ECC feature](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L340-L385)
couples the two target fields and refuses when ECC's undo is set. Current
[CiMP documentation](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/docs/FUSES.md#L364-L377)
reports a `(1,1)` remapper-only failure and explicitly prohibits that path.
That report is **not independently reproduced here**. The defensible
interpretation is that ffcalc's accepted remapper-only plan lacks this
conservative grade constraint; it is **not** a counterexample to CiMP's
reported hardware failure and must not be promoted to execution eligibility.

The exact underlying coordinates and refusal logic appear in ffcalc's
[column fuse module](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/columnfuses.py#L132-L142)
and the console's
[column field and planner definitions](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L84-L89).

## Confidence and action boundary

- **99%** for the *pinned synthetic output matrix*: exact committed revisions,
  complete retained inputs/outputs, two source-native reruns and complete
  post-image replay support this narrow result.
- **90%** that a conservative planner should refuse `(1,1)` remapper-only
  plans pending independent evidence: two producer policies differ, and
  CiMP gives a concrete reported failure. The number is a judgment about
  conservative software policy, not physical causality or population risk.
- **0% authorization** for any physical burn based on this fixture. Actual
  card identity, cold state, electrical qualification, post-boot ECC
  correction, InfoROM state and recovery remain outside the test.

Run the portable replay and optional pinned-generator test with:

```sh
python3 -B -m unittest -v tests.test_native_ecc_policy_intersection
```

Python 3.15 passed both tests. Python 3.9 can run the retained fixture replay,
but the pinned console generator rerun is skipped because it uses
`int.bit_count()` from Python 3.10. All irreversible stages remain **NO-GO**.
