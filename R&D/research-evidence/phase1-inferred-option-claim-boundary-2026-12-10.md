<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: public FF dump inferred-option claims, 2026-12-10

**Scope:** offline compatibility with the pinned CMPGlitch and
ga100-ff-tools `ff_dump.py` copies. This checks what a producer's JSON
*claims* its FF option words are; it does not prove a GA100 physical field
map, a live register effect, or permission to write.

## False decoded-state acceptance

Both retained `ff_dump.py` copies are byte-identical (SHA-256
`4d6e703500349171a7b4d582df4a1b51ba40edfd71a6f7d0f5c5a5b2b79e0791`).
Their `FF_OPTIONS` arrays contain 18 named chain/bit ranges. Each producer
serializes `inferred_ff_options` using `build_chains()` and `extract()` after
capturing raw rows. The [pinned ga100-ff-tools copy](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ff_dump.py)
is one independently inspectable source; the retained CMPGlitch copy has
the same file hash. Importing both exact bytes produced the same 18-entry
map as XRAY's new compatibility table.

Before this correction, XRAY checked raw `record` and `chains` claims but
ignored `inferred_ff_options` when deciding `B3`. A complete synthetic image
with chain 1/block 7=`0x1234` actually implies
`OPT_FBPA_DISABLE=0x24680` by the pinned producer's extractor. Changing only
its serialized inferred claim to `0x24681` still returned
`('B1', 'B2', 'B3')` and `producer_decoded_state_verified=true` for **both**
producer variants. The pre-fix module was loaded from public HEAD `0beaabf`;
its SHA-256 was
`f607fb5ea282bf2d618111444b83441849267572c122268f9da98efa312e6740`.

XRAY now independently replays the known FF rows and checks every *present,
recognized* inferred option claim when the full default interval and native
occupancy/decoded-row prerequisites otherwise permit `B3`. A claimed value
for a missing chain is inconsistent with the producer's `null` rule; a
missing block in a present chain follows the producer's zero-fill reporting
rule. A contradictory recognized claim is rejected. An unknown inferred
option name is preserved in the source container and physical row image but
withholds `B3` and reports a projection loss until its mapping is pinned.
When rows are incomplete or the native occupancy rule already withholds
`B3`, the importer retains the `B2` raw image without pretending that an
inferred claim can be checked against complete replay. None of these
producer-format rules establishes that the inferred field exists at the
proposed physical GA100 coordinate.

An independent review found a separate scope limit: `B3` means the decoded
claims **present** in the container match replay. The importer can accept a
hand-transcribed raw/chain container with an absent or partial inferred map;
that does not reproduce the pinned producers' complete 18-field JSON shape.
XRAY now reports `native_inferred_option_shape_complete` separately and names
the projection loss when the map is partial. A positive synthetic full-map
case and a partial-map case both retain correctly scoped `B3` replay credit.

The existing synthetic `cmp_dump()` fixture itself claimed
`OPT_GPC_DISABLE=1` even though its only chain-1 record implied zero. The
fixture was corrected to zero. A separate PCIe plan fixture that replaces
the chain-1 row with chain-2 rows now drops that obsolete inferred claim;
its test remains about native plan row ordering, not option inference.

## Verification and limits

The [new regression](../../tests/test_phase1_inferred_option_claim.py) checks
correct extraction, contradictory present-chain and absent-chain claims,
unknown-name `B2`/no-`B3` handling, partial/full map shape separation, and an exact-hash, source-native
18-field mapping comparison marked for the zero-skip provenance gate. The
focused set of new and adjacent tests passed **44/44** on Python 3.15.
Ruff E/F/I and formatting passed for the new parser/test files; Pylint
errors-only, Bandit high-severity and `git diff --check` passed. The one
pre-existing test fixture file still has unrelated legacy Ruff long-line
warnings outside these edits.

**Confidence:** 100% that the two pinned source copies define the 18-field
map and that the pre-fix synthetic contradiction earned `B3`; 99% that the
new finite tests enforce this map on the covered variants; 0% that this
proves a physical bit location, functional unlock, or executable fuse plan.
The source-native parity test requires the external pinned trees and is
expected to skip in a bare public clone; its skip must fail the separate
provenance gate rather than masquerade as source verification.
