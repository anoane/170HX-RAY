<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Pinned ffcalc and console native-generator intersection, 2026-12-10

## Exact source and method

The standing hardware-inert regression is
[`tests/test_native_ffcalc_console_bundle.py`](../../tests/test_native_ffcalc_console_bundle.py),
method `test_optional_two_native_generators_replay_same_post_eco_image`.
It requires adjacent checkout HEADs
`cmp170hx-ffcalc-2026-12-10` at
`30f46ff663fe6d631a70b42d0399926aab06b943` and
`portz3r0-pico-ga100vfi-console-2026-12-10` at
`5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`.
It skips explicitly if either checkout is unavailable or not pinned.
Each native invocation runs from a temporary `git archive` of the exact
pinned commit, so local staged, unstaged or untracked checkout files cannot
change the executed producer code. A separate dirty-checkout regression proves
the archived copy retains committed bytes.
The invoked producer implementations are ffcalc `ffcalc/generate.py:288`,
`ffcalc/simulate.py:7` and console
`host/ga100vfi/console/ga100_ff.py:477,800` at those exact commits.

The input is a complete **synthetic** 512-row baseline. Rows 16/17 carry a
synthetic post-ECO subrevision bit; the FF suffix begins physically at row
488, and eight synthetic RIR words are zero. The console's option, defect,
CP and speed readouts are derived algebraically from those same rows so its
native `Snapshot.validate()` can test internal consistency. These are not
measurements from a physical card or proof of its silicon health.

The test calls ffcalc's own `load_dump()`, `plan()` with
`only=['nvlink_disable']`, `overrides={'nvlink_disable': 0}` and
`column='all'`, followed by its `simulate()`. Independently, it calls the
console's own `Snapshot.validate()` and `make_plan()` with selected features
`nvlink`, `sm_speed` and `ecc`. It then imports the two **native-produced**
plans through XRAY's distinct codecs with the same complete expected post
image.

## Observed bounded result

| Check | Result |
|---|---|
| ffcalc native simulator | No errors; four PCIe targets remain pending |
| Console native snapshot validation and planner | Pass; no IFF append or patch |
| Native FF operation | Both emit row 241, Chain 1, block 23, `0x002f → 0x0028` |
| Native direct columns | Both emit ordered pairs: DP control rows 6/7 bit 27; ECC rows 6/7 bit 28; remapper rows 48/49 bit 5, with equal before/after words |
| XRAY import and independent complete-image replay | Both reach `B4` and identical 512-row post images; console zero-RIR collision check passes for this synthetic image |
| Execution eligibility | False in both XRAY import reports |

This closes the earlier *native-generator* gap for this specific synthetic
FF-plus-FPF intersection. It strengthens the prior result, which used a native
ffcalc plan and a separately constructed console typed plan. It does not
establish that ffcalc's `nvlink_disable` and the console's `nvlink` selection
have the same runtime effect, nor that the pending PCIe targets were met.
No live MAIN/RIR readout, actual held `2080` state, electrical column
qualification, cold boot, feature workload or irreversible command was used.
The result confers neither a safe payload nor authorization to burn.

## Reproduction

With both pinned adjacent checkouts present:

```sh
python3 -B -m unittest -q tests.test_native_ffcalc_console_bundle
```

The module passed five tests locally. In a standalone public clone, the
self-contained format and dirty-checkout regression tests run; the three
native-checkout tests skip explicitly.
