<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# ga100-ff-tools mode and raw-row compatibility — 2026-12-10

## Pinned producer and scope

The comparison uses [`kprinssu/ga100-ff-tools` commit
`594e83ddd336469aea303d466d0c1d2a1edb2d05`](https://github.com/kprinssu/ga100-ff-tools/tree/594e83ddd336469aea303d466d0c1d2a1edb2d05).
It concerns the producer's JSON grammar and physical-row replay only; neither
feature effects nor fuse safety follow from it.

## Five reproduced mismatches

1. [`planner/ffcard.py` lines 57 and 180–219](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L180-L219)
   fix the four emitted mode/order pairs: `noop/0`, `sm_hbm/1`,
   `pcie_gen3_gen4/2`, and `nvlink/3`. The loop drops empty plans and assigns
   consecutive rows within each emitted plan; `noop` is one unchanged chain-1
   block-7 record. Before this correction, XRAY accepted a synthetic plan
   labeled `mode="bogus", order=777` and reported `('B1', 'B3', 'B4')` when
   supplied its matching complete physical post image. It also accepted gaps
   and a changing `noop`. Those labels and row shapes cannot be emitted by
   this pinned planner. The codec now rejects them before any `B4` claim.

2. [`planner/ffcard.py` lines 67–82](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L67-L82)
   load rows from their `row` and `raw` members without requiring a per-row
   `record` member. The native loader accepts a complete hand-transcribed
   raw-only dump; the former XRAY shared decoder rejected its first nonzero
   row. XRAY now accepts this subset only for `ga100-ff-tools`, preserving
   the original container and raw rows. Without decoded `record` or `chains`
   claims it reports `B2`, not `B3`. If `chains` is supplied, XRAY verifies
   the entire claimed chain map against independent replay before reporting
   `B3`. An explicit null `record` on a nonzero row is still rejected.
   A separate native `load_rows()` path accepts a sparse hand-transcribed
   list of used rows and fills omitted zero rows from `blank_rows`. XRAY
   intentionally does not treat an asserted blank as a physically captured
   zero, so this native subset does not enter typed physical `B2` without
   complete raw coverage. A pinned-native differential accepts such a sparse
   266-row loader image while XRAY refuses the missing physical row words.

3. The native [`FORBIDDEN` set and `record()` gate](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L30-L31) reject chain-2 blocks 37 and 38 (device-ID A/B). The prior XRAY parser nevertheless accepted a synthetic `sm_hbm/1` plan that appended a chain-2/block-37 row and, given a matching complete caller-supplied post image, could assign `B4`. XRAY now checks the native forbidden set and each mode's shape: SM/HBM chain-1 ranges and changed-bit masks ([lines 33–40](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L33-L40)), NVLink bits 368–370 ([line 41](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L41)), the exact ordered four PCIe old/new tuples ([lines 44–49](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L44-L49)), and ascending unique blocks for field-plan modes ([lines 123–146](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L123-L146)). Pinned-source differential tests compare those constants and demonstrate that native `record()` rejects both device-ID blocks. The physical `B4` replay check remains separate from, and weaker than, proving native defect-target derivation or actual feature effects. The cross-producer image fixture was enlarged to seven records so the ga100-ff-tools PCIe member uses the real pinned four-tuple grammar.

4. Native [`occupancy()`](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L86-L98) refuses any occupied bit-5 word in its 222–487 pool, including `0xffffffff`. Before the correction, a complete raw-only dump with row 222 `0x20` and a claimed empty `chains={}` could receive `B3`: XRAY's generic IFF-stop replay also yielded an empty map. That is not producer-native decoded-state equivalence. XRAY now preserves raw rows at `B2`, marks native occupancy false, and withholds `B3` even if a generic chain claim matches. A pinned-native subprocess differential rejects `0x20` and `0xffffffff` with the same bit-5 reason.

5. A final audit found that the native [`derive()` noop path](https://github.com/kprinssu/ga100-ff-tools/blob/594e83ddd336469aea303d466d0c1d2a1edb2d05/planner/ffcard.py#L180-L182) reads `chains[1][7]`, whereas the prior XRAY shape check accepted a synthetic absent block 7 as if it were a present zero-valued block. A complete baseline with only chain-1 block 5 and a synthetic zero-to-zero block-7 noop could receive `B4` with a matching expected image. XRAY now requires block 7 to exist in baseline replay. The regression invokes native `derive()` with the same dump and observes its `KeyError: 7`; XRAY rejects the plan before `B4`.

The tests cover a valid complete `B4` physical plan, arbitrary/mismatched
mode and order, unhashable mode, empty/gapped records, false-noop, forbidden
device-ID coordinates, mode-specific masks, exact PCIe tuple sequence, bit-5
occupancy refusal, and a raw-only dump accepted by the exact pinned native
`load_rows()` through optional subprocess differentials. The focused command
`python3 -B -m unittest tests.test_format_ir tests.test_multitarget_cross_producer tests.test_console_compat -q`
passed 52 tests on 2026-12-10. The producer's own older test harness cannot
run unmodified under the local Python 3.15 because it calls the removed
`SourceFileLoader.load_module()` API; the direct `load_rows()` differential
above did run successfully.

The full XRAY Python suite passed on 2026-12-10: `851` tests, `5` skipped.
`ruff check --select E4,E7,E9,F` on the changed Python files and
`git diff --check` passed. The native `derive()` differential uses a synthetic complete
defect register set solely to test the missing block-7 refusal. No hardware
transaction or native `derive()` run with real defect registers was performed.

This does not validate GA100DMP/GA100PLN original-author binaries, actual
card effects, execution eligibility, or irreversible programming.
