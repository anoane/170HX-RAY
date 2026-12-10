<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: native rate-select and DP-control intersection, 2026-12-10

**Scope:** two pinned source-native generators, one complete synthetic
512-word MAIN baseline, two conventional FF records and two independent
factory-column control-bit deltas. This is format and replay evidence. It
does not establish an individual instruction selector order, FP64 throughput,
physical fuse safety, an available row on any card, or permission to write.
No device was accessed.

## Pinned source and retained output

| Producer | Exact revision | Native call |
|---|---|---|
| [ffcalc](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943) | `30f46ff663fe6d631a70b42d0399926aab06b943` | `ffcalc.generate.plan(..., only=['rate_select'], overrides={'rate_select': 0}, column='fp64')` plus `simulate()` |
| [Pico console](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c) | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` | `ga100vfi.console.ga100_ff.make_plan(..., ('sm_speed',))` after source-native snapshot validation |

The test uses `git archive` of the exact committed revisions. The
**21,594-byte** retained
[`native_speed_dp_producer_outputs.json`](../../tests/fixtures/native_speed_dp_producer_outputs.json)
has SHA-256
`4ce93b37942df09b3e8d92950a8e94311fd2bb3dff3a051566ab89d784883842`.
It stores complete generated ffcalc and console output, a source-shaped
ffcalc dump, and complete baseline/post MAIN images. The only normalized
field is ffcalc's random input pathname, changed to
`synthetic-pinned-dump` **after** the exact original path is checked. An
always-on test replays the retained output in a fresh public clone; a
separate optional test reruns both generators and compares every normalized
field. Fixture replay alone does not establish upstream provenance when the
exact-pin test skips.

## Exact synthetic result

The baseline's FF state contains a 24-bit native rate-select value
`0xb6db6d`: eight 3-bit slots equal five. C2/B78 is `0xdb6d`; C2/B79 is
`0xaab6`, where the upper byte `0xaa` is deliberately unrelated to this
field. Console's eight synthetic live selector readouts are each five and
match this packed word. A post-ECO marker and eight explicit zero RIR words
serve only the console's native input checks; ffcalc's dump has no RIR image.
IFF starts at 488 in this fixture, with an existing unrelated suffix.

| Plane | Row/coordinate | Before → after | Encoded post word |
|---|---|---|---|
| Conventional FF | row 241, C2/B78 | `0xdb6d → 0x0000` | `0x00001382` |
| Conventional FF | row 242, C2/B79 | `0xaab6 → 0xaa00` | `0xaa0013c2` |
| FPF control | row 6 bit 27 | `0x86500003 → 0x8e500003` | one-bit delta `0x08000000` |
| FPF control | row 7 bit 27 | `0x86500003 → 0x8e500003` | one-bit delta `0x08000000` |

Both native generators emitted those exact coordinates and values. The FF
rows preserve C2/B79's unrelated high byte. XRAY independently imports each
plan, checks the complete expected post image and reaches `B4` for both. The
console typed plan carries the DP **data and adjacent control** RCHK
positions on both rows 6 and 7; ffcalc does not serialize RIR and therefore
does not reach physical `B2`. Both imported plans remain
`execution_eligible=false`. ffcalc's native simulator returned zero errors
and no incomplete selected fields; four unrelated PCIe target declarations
remained pending. Its `rate_select` declared target matches replay, but the
whole declared-target set is not verified.

SHA-256 over 512 little-endian 32-bit MAIN words:

| Image | SHA-256 |
|---|---|
| Baseline | `cb0b4de2f4574d9b51c9e082e1ca2d17d1eea99772f1c083cc981a821b6475a7` |
| Post | `595921a737f17a141b771827d9761813f440c7c0f5c342a87c9fb1dfb1ba12e3` |

## Interpretation and boundaries

- **99% confidence** in this pinned synthetic byte-for-byte generator
  intersection and complete-image replay: the fixture is hash-pinned, the
  source revisions are exact, and an independent importer checks all 512
  post words. This percentage applies only to the stated test result.
- The eight 3-bit slots are modeled by both producers, but console explicitly
  says their individual selector order is inferred from saved readouts.
  ffcalc's [field declaration](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/optionmap.py#L252-L271)
  and console's [speed feature](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L649-L680)
  agree on packed values under the fixture, but do not independently prove
  per-operation rates, tensor rates or a portable physical bit order.
- DP is a **separate adjacent column-control bit**, not part of the 24-bit
  conventional FF rate-select word. The fixture checks the row/bit adjacency
  and post bytes, not whether FP64 instruction throughput rises on silicon.
- Historical SS0/SS1 override registers are not the same storage plane as
  these native FF selectors. Console checks for conflicting existing IFF
  writes to its speed addresses but emits **no IFF record** for this
  `sm_speed` plan. ffcalc's selected native plan has no IFF grammar. No
  source-native IFF intersection is claimed here.
- Rows 241/242 are synthetic free positions. Their placement is conditional
  on the fixture's exact live IFF boundary, free interval and RIR state;
  neither source agreement nor the simulator grants OTP eligibility.

Run the portable replay and optional pinned-generator test with:

```sh
python3 -B -m unittest -v tests.test_native_speed_dp_intersection
```

Python 3.15 passed both tests with zero skips. Python 3.9 passed the retained
fixture replay and skipped the optional pinned console rerun because that
revision uses `int.bit_count()` from Python 3.10. Ruff critical and format,
Pylint errors-only and Bandit high-severity checks passed on the new test.
Physical rate/DP effect and every irreversible stage remain **NO-GO**.
