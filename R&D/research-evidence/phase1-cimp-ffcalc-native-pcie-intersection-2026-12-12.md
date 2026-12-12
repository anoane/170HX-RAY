<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CiMP/ffcalc native PCIe intersection and the fifth-target loss — 2026-12-12

## Scope and pins

This is an **offline, synthetic** cross-producer test. The complete 512-row
baseline is CiMP's retained synthetic `vfi_snap.py --rows` fixture. The
read-only bridge presents those exact rows to ffcalc and selects only four
explicitly observed PCIe fields. No card read, link test or write occurred.

- CiMP: `darkmaniac7/cmp170hx-8gb-vfi-tools` at
  `ea2878da973e41f5e5006a3214693eb108fc13f9`, native
  `tools/burn/fuseplan_export.js` with only `pcie` selected.
- ffcalc: `sayhellotojungle/cmp170hx-ffcalc` at
  `30f46ff663fe6d631a70b42d0399926aab06b943`, native
  `ffcalc.dump.load_dump`, `ffcalc.generate.plan` and
  `ffcalc.simulate.simulate`; selected
  `disable_gen3_speed_bit9`, `pcie_magic_gen4_dis`,
  `pcie_boot_gen23_dis`, `pcie_boot_gen3_dis`, with zero targets.
- CiMP snapshot SHA-256:
  `75ef318895f1b37a1691d45294b35e3976a56637954b7cf44d5c2c0c89255e3f`.
  Derived ffcalc dump:
  `589ac38539c31ef983aa318c94acf29408890a3a609ba2008023c077c520765a`.
  CiMP output:
  `27ca7ef7256d16433146d2708163a97347451dd193913d570c8285ab32b66cb4`.
  ffcalc output:
  `c1d0ac5581eaf41d340dd93a5c2f449d568f9348c3d2857b70a46f76d01723e5`.

The bridge checks all 512 source row values unchanged and derives each of
the four option values from a named CiMP register observation. It does not
fill any other option field with zero. CiMP's `OPT_DISABLE_GEN3_SPEED=1` is
used only for the selected FF bit-9 field; `OPT_PCIE_MAGIC_BITS_D[25]` and
the two boot fields are independently selected. The two native producers
emit the **same ordered records**, including row placement:

| Row | Chain/block | Before → after | Encoded word |
|---:|---|---|---|
| 251 | C2/B39 | `0x0782 → 0x0582` | `0x058209c2` |
| 252 | C2/B47 | `0x0059 → 0x0051` | `0x00510bc2` |
| 253 | C2/B49 | `0x00e4 → 0x0024` | `0x00240c42` |

XRAY independently parses both native plan files, preserves their bytes,
replays all 512 physical post words and reports `B4` for that physical
image. Both producer-native simulations/validators accept the selected
record sequence.

## Explicit non-equivalence

ffcalc additionally declares `disable_gen3_speed_bit1=0` in its output,
despite the caller selecting only the four fields above. It emits no record
for that adjacent bit; native `simulate()` reports it as **pending**.
XRAY's `declared_target_values_verified` is therefore false and its loss
list names `disable_gen3_speed_bit1`. CiMP's `pcie` output does not declare
that bit. Thus the four selected fields and the physical row image match,
but the **complete declared target sets do not**. A prior ffcalc/Console
native comparison exposed the same bit-1 boundary on a different synthetic
baseline; this test adds independent CiMP generator and native-exporter
agreement, not new physical evidence.

The portable regression uses the three retained producer-shaped JSON
fixtures under `tests/fixtures/cimp_ea2878d/`. The exact-pin source test
re-runs both native generators and compares their parsed outputs; the
21-test `tools/170hx_native_provenance.py` gate runs it with **zero skips**
in the retained-source environment. The dedicated three-test module also
refuses a mutated ffcalc `new` value. These tests establish narrow format
agreement and honest loss reporting. They do not prove Gen4 training,
runtime feature meaning, RIR state, row suitability on a real die,
electrical programming safety or execution authorization.
