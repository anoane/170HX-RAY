<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Two pinned native PCIe generators: exact narrow intersection

Observed 2026-12-10 18:57 UTC. This is a **synthetic, offline format test**, not
a card capture, hardware feature test, electrical qualification, or burn plan.

## Source identity and method

- ffcalc generator and simulator: `sayhellotojungle/cmp170hx-ffcalc`
  `30f46ff663fe6d631a70b42d0399926aab06b943`,
  committed 2026-12-07 17:41:03 +08:00,
  [`ffcalc/generate.py`](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/generate.py#L288).
- Console typed generator: `portz3r0/pico-ga100vfi-console`
  `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`,
  committed 2026-12-06 14:52:11 +11:00,
  [`ga100_ff.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L800).
- The [standing test](../../tests/test_native_ffcalc_console_bundle.py) runs
  both native generators from temporary `git archive` exports of those exact
  commits, independently imports their output through XRAY's distinct codecs,
  and compares the complete 512-word planned post image. It refuses to run
  against a checkout at another commit. A separate regression proves dirty
  tracked and untracked checkout files cannot affect the archived source.

The synthetic post-ECO baseline has the existing chain-2 block-39 payload
`0x0202` at physical row 238, block-47 `0x0008` at row 239, and block-49
`0x00c0` at row 240. Rows 241–243 are blank. The original IFF suffix starts at
488; the supplied eight RIR words are synthetic zeros. Console readouts are
derived from the synthetic rows by its native decoder, not measured on a die.

The ffcalc call selects only `disable_gen3_speed_bit9`,
`pcie_magic_gen4_dis`, `pcie_boot_gen23_dis` and `pcie_boot_gen3_dis`, with
those four targets set to zero. The console call selects its `pcie` feature.
Both native generators independently emit the same ordered FF deltas:

| New row | Chain/block | Before → after | Encoded new row |
|---:|---|---|---|
| 241 | 2/39 | `0x0202` → `0x0002` | `0x000209c2` |
| 242 | 2/47 | `0x0008` → `0x0000` | `0x00000bc2` |
| 243 | 2/49 | `0x00c0` → `0x0000` | `0x00000c42` |

Both importers reach `B4` against the same full post image. Native ffcalc
simulation reports zero errors and an empty `incomplete` list, but retains
`disable_gen3_speed_bit1` as **pending**. XRAY accordingly reports declared
target values unverified and `execution_eligible=false`; the console importer
also reports `execution_eligible=false`. The common intersection is exact
physical FF replay for these selected bits, not a proven Gen4 link outcome.

## Boundary exposed by the differential

When the same pinned ffcalc generator is also asked to clear its adjacent
`disable_gen3_speed_bit1`, it emits block-39 `0x0202 → 0x0000` at row 241
(`0x000009c2`) and the native simulator has no pending target. The pinned
console `pcie` generator leaves bit 1 set and emits `0x0202 → 0x0002`.
These are **different physical post images**. The wider ffcalc policy must
not be described as console parity or silently imported as the same target.
The test asserts this divergence and verifies that XRAY rejects the broader
ffcalc plan when asked to match the narrow console post image (row 241 differs).

No live PCIe endpoint or root-port training, lane defects, capacitor state,
VBIOS behavior, RIR collision on a real card, cold persistence, or electrical
safety was observed. The manufacturer semantics and which speed bit matters
remain separate evidence questions. This result creates no execution
authorization.

Verification: `python3 -B -m unittest -q tests.test_native_ffcalc_console_bundle`
passed 6 tests; Ruff `E4,E9,F,B` passed for the changed test file.
