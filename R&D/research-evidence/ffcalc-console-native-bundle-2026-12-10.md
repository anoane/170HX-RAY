<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Pinned ffcalc FF-plus-column bundle against console typed replay

Date: 2026-12-10. This is a **synthetic, offline format test**, not a card
observation or physical programming result.

## Source and fixture boundary

- `sayhellotojungle/cmp170hx-ffcalc` commit
  `30f46ff663fe6d631a70b42d0399926aab06b943`: `ffcalc/generate.py`
  produces the ordered FF burn and column array; `ffcalc/columnfuses.py`
  defines `col_fp64`, `col_ecc` and `col_row_remap`; `ffcalc/simulate.py`
  distinguishes errors from targets that remain pending.
- `portz3r0/pico-ga100vfi-console` commit
  `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`:
  `host/ga100vfi/console/ga100_ff.py:73-94` names the corresponding typed
  column fields, redundant row pairs and adjacent data/control bits. XRAY's
  console codec was pinned earlier at `2a07acca721723a2a29f0f014e54d250db41a9ee`;
  the optional current-source test checks these selected coordinates only.
- The permanent public test is
  `tests/test_native_ffcalc_console_bundle.py`. Its fixture has a complete
  512-row baseline, one existing IFF suffix at rows 488–489, no assumed
  missing-to-zero rows and an independently supplied complete post image.

The exact pinned ffcalc generator emits one Chain-1 block-23 FF record at row
241 (`0x002f` to `0x0028`) and six ordered FPF column entries: rows 6/7 bit
27 (DP control), rows 6/7 bit 28 (ECC) and rows 48/49 bit 5 (row remapper).
Native `simulate()` reports `errors=[]`, but **four PCIe targets remain
pending**: `disable_gen3_speed_bit1`, `pcie_magic_gen4_dis`,
`pcie_boot_gen23_dis` and `pcie_boot_gen3_dis`. XRAY reports those targets as
pending losses, keeps `declared_target_values_verified=false`, and keeps
`emitter_field_list_complete_verified=false`. The sole declared NVLink target
is decoded as zero after the FF record.

A source-shaped console typed plan independently replays the same FF record
and six FPF entries against the same baseline. Both codec results match the
complete 512-row post image at physical `B4`. For the selected columns, the
console requires RCHK protection of rows 6/7 bits 26–29 and rows 48/49 bit
5. A second console parse with RIR omitted still reaches physical `B4`, but
sets `rir_collision_gate=false` and names the missing-RIR loss. This proves
the physical comparison does not silently turn an absent RIR image into a
zero image or an execution-eligible column plan.

The console plan was **constructed in the console's typed format**. The test
at this checkpoint did not show that native `make_plan()` would emit this
compound plan. The optional source check only confirmed that the producer's
selected `ColumnField` names, rows and bit relationships match this typed
representation. Nor does agreement on the name `nvlink_disable` establish a
runtime NVLink effect: it confirms a common decoded value and physical row
delta within this fixture.

A later [pinned native-to-native differential](ffcalc-console-two-native-generators-2026-12-10.md)
uses a synthetic post-ECO snapshot with internally derived readouts and does
show both generators emitting the same physical FF-plus-FPF delta. That later
result does not turn either fixture into hardware qualification.

## Reproducible check and disposition

```sh
python3 -B -m unittest -q tests.test_native_ffcalc_console_bundle
```

The current five-test module passes when both retained pinned checkouts are present.
Native producer calls run from temporary `git archive` exports of their exact
pins; a separate regression proves a dirty checkout cannot change the executed
committed bytes. In a clean public clone, the self-contained complete-image
comparison and dirty-checkout regression still run; the three external-source
checks skip when their exact source pins are absent.
No GPU, glitcher, SW-IFF path or fuse controller was accessed. The result
advances a bounded Phase-1 producer-format intersection only. It does not
validate FP64, ECC, row remapping or NVLink behavior, electrical safety,
silicon health or irreversible write authority.
