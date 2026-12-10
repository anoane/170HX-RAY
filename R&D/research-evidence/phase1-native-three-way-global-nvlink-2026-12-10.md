<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: three native global NVLink plans converge on one synthetic FF image

**Scope:** format and decoded-state compatibility only. This experiment is not a
physical NVLink enablement result, a per-link fuse map, a live `2080`/`20b5`
capture, a qualified programming sequence, or execution authorization.

## Pinned producer bytes

The regression test archives committed bytes from these exact local Git revisions
and runs each producer's own plan generator in that archive:

| Producer | Revision | Generator |
|---|---|---|
| [cmp170hx-ffcalc](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943) | `30f46ff663fe6d631a70b42d0399926aab06b943` | `ffcalc.generate.plan`, then `ffcalc.simulate.simulate` |
| [pico-ga100vfi-console](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c) | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` | `ga100vfi.console.ga100_ff.make_plan` after native snapshot/decode |
| [ga100-ff-tools](https://github.com/kprinssu/ga100-ff-tools/tree/594e83ddd336469aea303d466d0c1d2a1edb2d05) | `594e83ddd336469aea303d466d0c1d2a1edb2d05` | `planner.ffcard.derive` with `plans=['nvlink']` |

The synthetic 512-word baseline reuses the post-ECO fixture in
`tests/test_native_ffcalc_console_bundle.py`. Rows 222–236 are repeated
`C2/B0/data=0` records to satisfy ga100-ff-tools' fixed occupied-prefix rule.
They are format filler, not evidence that these rows are safely available on a
real die. Row 237 holds `0x002F05C1`, a C1/B23 value with the global three-bit
`OPT_NVLINK_DISABLE` subfield at `7` and adjacent `SYS_PIPE_DISABLE` at `2`.
The intended append is row 241 `0x002805C1`, leaving the adjacent field at `2`
while moving the global three-bit subfield to `0`. The complete 512-word MAIN
images, serialized as little-endian 32-bit words, have SHA-256 digests:

| Image | SHA-256 |
|---|---|
| Baseline | `a6990f92e24f04216584e334ab2bab3590a641b7617b13a67092f09fdc907ea2` |
| Intended post | `5ae662110ea709ca1c37500463dda03ed0f60e0f9dd00b8cc325daf8edf3c730` |

All three native generators produced exactly one C1/B23 append with old data
`0x002F`, new data `0x0028`, and encoded word `0x002805C1` at row 241. No
column, IFF or per-link operation was emitted. ffcalc's own simulation returned
no errors; its unrelated PCIe target requests remained pending. The console
plan serialized a zeroed eight-word synthetic RIR snapshot. The ffcalc and
ga100-ff-tools input formats used here do not serialize RIR, so equality of
MAIN replay is **not** equality of full physical state or RIR collision proof.

XRAY independently parsed each producer-native output and replayed every one
of the 512 MAIN words against the expected post image: `B4` for all three.
The ffcalc and ga100-ff-tools plans do not claim `B2` physical snapshot
preservation; console reaches `B2` through its full rows and explicit synthetic
RIR snapshot. Each parsed plan remains `execution_eligible=false`. XRAY also
checks ga100-ff-tools' native declared field, unchanged siblings, and encoded
record spelling, while retaining its explicit loss that native defect targets
and feature effects are not independently validated.

The synthetic producer-output objects from this pinned run are retained
in `tests/fixtures/native_global_nvlink_three_way.json` (SHA-256
`5707c0929d87cda4fa91b37f4793d47d8136e24dacac8df65f6f4dbe6c349523`).
The fixture contains complete 512-word baseline/post MAIN images, both
source-shaped dumps and all three source-native plan containers. The only
normalization replaces ffcalc's ephemeral absolute input-file path with
`synthetic-ffcalc-dump-path`; the exact-pin test checks the original full path
and compares every other generated value to the fixture. The
always-on `tests.test_native_nvlink_fixture_replay` reruns XRAY import and
complete-image replay in a **fresh public clone**, including Python 3.9.
It cannot regenerate the third-party outputs or authenticate their origin;
the separate exact-pin native test is still needed for that comparison.

## What this intersection does not establish

- The common coordinate is the **global** FF C1 bits 368–370. The separate
  12-bit `OPT_PERLINK_DISABLE` has no established physical FF coordinate in
  this corpus. No native plan here maps or verifies it.
- Synthetic all-zero defect input for ga100-ff-tools is a fixture, not a defect
  read from a card. Actual global/per-link option, status and defect values
  must be captured per die.
- A zero global disable value is not proof of a trained NVLink. The [CiMP lab
  account](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/6cd58076c8e44c5baa9253470d5d86ab6814ac7d/docs/FUSES.md#L312-L317)
  reports a volatile test on a 10-GB card where global `NVLINK_DISABLE=0`
  still left the driver reporting no NVLink; board clock/bridge path is a
  separate constraint. The CiMP plan UI also marks NVLink locked in
  [its table](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/6cd58076c8e44c5baa9253470d5d86ab6814ac7d/docs/CIMP.md#L255-L258),
  although a later section describes a red opt-in entry. That internal
  documentation conflict is not evidence that either operation works.
- The ff-tools fixed `222..487` occupied-prefix assumption is a native
  generator constraint used for this intersection, not a portable GA100
  allocation rule. The test deliberately constructs a matching fixture.

Run the focused regression with:

```sh
python3 -B -m unittest -q tests.test_native_three_way_nvlink
python3 -B -m unittest -q tests.test_native_nvlink_fixture_replay
```

The test skips if a pinned external checkout is absent or at another revision.
It also skips the native-generator run under Python 3.9 because the pinned
console source uses `int.bit_count()`, which requires Python 3.10 or later.
XRAY's separate importers and parsers retain their own Python 3.9 tests.
The passing native result therefore depends on the exact producer archives
above and a Python runtime accepted by those producers.
