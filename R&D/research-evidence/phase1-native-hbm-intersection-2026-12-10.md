<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Pinned native HBM plans: four-word intersection and an older-source gap

Observed 2026-12-10 19:29 UTC. This is a **synthetic, offline plan-format
comparison**. It is not a GPU capture, a functional 96-GiB result, an
electrical qualification, or permission to program fuses.

## Source identity and method

| Producer | Exact source used | Relevant native code |
|---|---|---|
| ffcalc | [`sayhellotojungle/cmp170hx-ffcalc` `30f46ff663fe6d631a70b42d0399926aab06b943`](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943), committed 2026-12-07 17:41:03 +08:00 | [`ffcalc/generate.py` plan](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/generate.py#L288), `optionmap.py` fields at bits 83, 107, 307 and 319 |
| Console | [`portz3r0/pico-ga100vfi-console` `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c), committed 2026-12-06 14:52:11 +11:00 | [`ga100_ff.py` inventory and plan](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L559) |
| xPatrik/CMPGlitch | Original user-supplied `CMPGlitch.zip`, member `CMPGlitch/tools/ff_derive.py`, SHA-256 `b564a55e00c6ad5662cd87855548886e0415f4323b1f2cbe3770e43b37ef9dc7`, archive member dated 2026-11-13 20:34 | `TARGETS` and `derive` at lines 24–75, `verify` at lines 78–90, first-blank assignment at lines 146–148 |

The [standing regression](../../tests/test_native_ffcalc_console_bundle.py)
exports the two exact Git commits with `git archive` and runs each **native
generator**, then independently imports the products through XRAY's ffcalc
and console codecs. Those pinned source checkouts live outside the public
repository; a fresh public clone skips native-generator tests until the exact
checkouts are supplied. In the owner workspace it also reads the pinned
`ff_derive.py` member from the original archive and runs that native
generator on the same baseline. A public clone lacks the owner-supplied ZIP,
so this xPatrik comparison explicitly skips there; a mismatched archive-member
hash also skips rather than substituting a different source. Wrong Git HEAD
does not silently substitute a newer Git source.

## Complete synthetic HBM baseline

The image has 512 explicitly supplied physical words. It is post-ECO and has
IFF beginning at row 488. One FBP is disabled in all four related FF words,
and the four supplied hard-defect masks are zero. The relevant existing FF
records are:

| Row | Chain/block | Payload | Field effect |
|---:|---|---:|---|
| 222 | 1/5 | `0x0018` | `FBIO_DISABLE=0x3` |
| 223 | 1/6 | `0x1800` | `FBPA_DISABLE=0x3` |
| 224 | 1/19 | `0x8008` | `FBP_DISABLE=0x1`, first part of `ROP_L2_DISABLE=0x3` |
| 225 | 1/20 | `0x0001` | remainder of `ROP_L2_DISABLE=0x3` |

Existing rows 237–240 carry unrelated NVLink and PCIe words. The ffcalc
input explicitly supplies the four current option words and four zero defect
readouts; the console computes its option readouts from the supplied image.
Neither input contains real die identity, real RIR readouts, HBM population
geometry, or a full memory test.

The ffcalc call selects exactly `fbio_disable`, `fbpa_disable`,
`fbp_disable`, and `rop_l2_disable`, each targeted to zero. The console call
selects its `vram` feature. The two native outputs independently agree:

| New row | Chain/block | Before → after | Encoded new row |
|---:|---|---|---|
| 241 | 1/5 | `0x0018` → `0x0000` | `0x00000141` |
| 242 | 1/6 | `0x1800` → `0x0000` | `0x00000181` |
| 243 | 1/19 | `0x8008` → `0x0000` | `0x000004c1` |
| 244 | 1/20 | `0x0001` → `0x0000` | `0x00000501` |

Both XRAY imports reach `B4` against **all 512 expected post words**. The
native ffcalc simulator reports zero errors and no omitted family. XRAY's
ffcalc importer reports `MATCH` for each of the four HBM target values, true
four-word consistency before and after, no non-opt-in collateral field and no
unbound record field. ffcalc also declares four unrelated PCIe targets that
remain **pending** in this narrowed HBM plan: Gen3 bit 1, MAGIC_D Gen4,
boot Gen2/3 and boot Gen3. Therefore XRAY correctly marks its complete set
of declared target values unverified and retains that loss. Both imports
report `execution_eligible=false`; console additionally retains a loss that
feature/target semantics are producer claims rather than independently proven.

The zero-defect synthetic input mathematically gives 12 available FBPs and
ffcalc prints 96 GiB. ffcalc itself warns that production A100 caps at 10 FBPs
or 80 GiB and requires geometry verification before trusting a larger result.
The comparison proves only exact FF record and target-value parity on these
bytes. It cannot establish that an actual CMP 170HX has twelve populated,
healthy HBM partitions, a free RIR correction, bootable firmware, or working
memory above 64/80 GiB.

## Why xPatrik is not a third same-target HBM producer

The older `ff_derive.py` target table contains FBIO, FBPA, GPC, FBP and TPC,
but omits ROP/L2. Given the same synthetic decoded chains and explicit zero
defect readouts, its native tool returns `verified=true` and only three HBM
records: rows 226 and 227 clear blocks 5 and 6, while row 228 changes block
19 from `0x8008` to **`0x8000`**. Block 20 remains `0x0001`. The ROP/L2
disable word stays `0x3`; the resulting four-word HBM state disagrees. Its
`verified` predicate only checks the fields in its own narrower `TARGETS`
table, so that flag does not certify complete HBM geometry.

It also assigns the *first* blank rows, including holes before occupied rows
237–240. The newer ffcalc and console generators use rows 241–244 after the
last occupied FF row in this image. These are different physical plans and
cannot be projected as a common three-producer post image. The older archive
is retained as historical evidence, with its source date considered when
reconciling current behavior.

Verification: `python3 -B -m unittest -q tests.test_native_ffcalc_console_bundle`
and Ruff `E4,E9,F,B` on that test file. No GPU or fuse controller was touched.
