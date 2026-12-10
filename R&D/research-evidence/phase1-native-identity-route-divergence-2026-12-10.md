<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: native A100 identity plan intersection and divergence

**Scope:** synthetic 512-word MAIN-image format compatibility and decoded
identity targets. This is not a converted card, a qualified boot route, a
physical FF allocation, an electrical fuse procedure, or authorization to
execute a plan. The test makes no claim that any of these identity variants
works with a particular VBIOS, board, driver, or SR-IOV configuration.

## Exact producer revisions and policy

The focused regression archives and runs **committed bytes** from the pinned
[ffcalc revision](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943)
`30f46ff663fe6d631a70b42d0399926aab06b943` and the pinned
[console revision](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c)
`5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`. It calls their own
`ffcalc.generate.plan`/`ffcalc.simulate.simulate` and
`ga100vfi.console.ga100_ff.make_plan`, respectively.

- [ffcalc's `--a100` target table](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/optionmap.py#L283-L298)
  has DEVIDA `20b5`, DEVIDB `20f5` by default; its
  [generator](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/generate.py#L329-L347)
  permits an explicit DEVIDB override or an A-only selection.
- The [console's native `devid` feature](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L643-L647)
  asks for DEVIDA **and** DEVIDB `20b5`. That is a different target policy
  from ffcalc's default, even though ffcalc can represent it by override.
- The [CiMP `origin/main` revision](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/tools/fuseplan/src/core.js#L1468-L1491)
  statically requests `20b5/20f5` when `includeDevidb` is true, or
  `20b5/<current B>` when false. Its source also refuses the `20b5` route
  unless speed-select and RECONFIG conditions are met or selected. **No CiMP
  native plan was generated in this experiment**; its agreement with ffcalc's
  target policy is source-level only. CiMP's conditions cannot be inferred
  from these synthetic ffcalc/console outputs.
- The pinned [ga100-ff-tools revision](https://github.com/kprinssu/ga100-ff-tools/tree/594e83ddd336469aea303d466d0c1d2a1edb2d05)
  has no native identity target in its `planner/` source, so no same-target
  identity intersection was attributed to it.

## Native result on the same complete synthetic baseline

The baseline has all 512 MAIN words, synthetic `20c2/20c2` replay from
`C2/O37` and `C2/O38`, and a console snapshot with eight explicit zero RIR
words. Rows 222 and 223 contain the original identity FF records; row 241 is
blank. The generator outputs are:

| Route | Producer and selection | New MAIN records | Decoded A/B |
|---|---|---|---|
| **Legacy paired** | Console `devid`; ffcalc `--a100` both fields with B override `20b5` | row 241 `0x416A0942`; row 242 `0x416A0982` | `20b5/20b5` |
| **Reported/native-table pair** | ffcalc default `--a100` both fields | row 241 `0x416A0942`; row 242 `0x41EA0982` | `20b5/20f5` |
| **A-only** | ffcalc `--a100` with `only=['pcie_devida']` | row 241 `0x416A0942`; row 242 stays blank | `20b5/20c2` |

The legacy paired plans from **both native generators** emit identical FF
record coordinates and encoded words. This is one exact same-target
intersection. The default ffcalc and console plans disagree at row 242, and
the A-only plan omits that row. XRAY independently replays all 512 words for
each proper target (`B4`) and rejects every crossed plan/post-image pairing at
row 242. The three resulting images are unequal. All three ffcalc simulations
reported no errors and no incomplete fields, but four unrelated PCIe
requests remained pending: `disable_gen3_speed_bit1`,
`pcie_magic_gen4_dis`, `pcie_boot_gen23_dis`, and `pcie_boot_gen3_dis`.
Consequently, a syntactically complete identity record is **not** a complete
A100 conversion plan. Neither producer-native plan is execution-eligible in
XRAY.

For reproducibility, SHA-256 over 512 little-endian 32-bit MAIN words is:

| Image | SHA-256 |
|---|---|
| Baseline | `d232f15682cdfdd1fa12a9879530ce04c833287b803d0f75e39e2dba1d90c487` |
| Legacy paired post | `8f6d43d7d65c616f05d5caaa411727d6349bd6cb1c9611f19e84fc68f3fdb98b` |
| Reported/native-table pair post | `76970624220784288cbc38e04dfddaa7130fca4fedfa69b1b76a07df85c6137c` |
| A-only post | `b7f3b5f06af1f3d537b1f7432c75fca010c2ddc3c434d966f726c24a9ce1956c` |

The compact, public-safe native output fixture is
`tests/fixtures/native_identity_routes.json` (SHA-256
`7577dc7d7278460d7f914006c9768efd5ca0512105f791713796c5ad04c1b4c0`).
It preserves the generated plans and full console snapshot, while replacing
only ffcalc's transient absolute dump-file path with
`synthetic-ffcalc-dump`. The always-on fixture test works without external
checkouts. The exact-pin test regenerates both plans, checks the unnormalized
input path against the exact temporary dump path, then compares every
normalized output field to the fixture.
The fixture does not independently authenticate upstream provenance; the
exact-pin generator test supplies that link when those checkouts are present.

Run:

```sh
python3 -B -m unittest -v tests.test_native_identity_routes
```

The native generator comparison skips when an exact pinned checkout is absent
or Python is below 3.10, because this console revision calls
`int.bit_count()`. The fixture import/replay test remains available on Python
3.9. No hardware was touched.
