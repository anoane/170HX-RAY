<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Native A100 primary captures found in the Discord export (12 December 2026)

These are two **different cards and SKUs**. Their message dates and attached bytes are primary evidence for the values below. The captures do not establish a portable CMP 170HX fuse recipe or that a feature works after a burn. The downloaded attachments were checked locally by SHA-256; a Discord message does not cryptographically attest the card identity.

| Capture | Primary post and attachment | Retained attachment SHA-256 | Scope |
|---|---|---|---|
| A100 SXM4 40 GB, `20b0`, BDF `0000:02:00.0` | [scottcpynn, 15 September 2026 06:58 UTC](https://discord.com/channels/1518634379604136178/1518695328008638516/1549313424104755200), `ga100_fusedump_test.json` | `bde29f45031fd113e05343a32eb172506b2fb61304048270f56002c515a8e7b3` | One 512-word MAIN controller-read image; sampled `0x820000–0x826000` fuse/shadow aperture and three other apertures; 26 named values; 14/14 internal comparisons passed. No separate eight-row RIR image, second MAIN pass, or cold repeat. Some aperture cells are access-denied sentinels. |
| A100 PCIe 80 GB, `20b5`, BDF `0000:31:00.0` | [kimjang_, 20 July 2026 03:30 UTC](https://discord.com/channels/1518634379604136178/1518695328008638516/1528604978661556344), `a100.json` | `5d21d726d7108048383ac8d06c6902580d252d365d11eb3d90c315197ed371a0` | 1,089 sampled `fuse_ctrl` aperture dwords through `0x821100`, plus FEAT, PTOP, PCIe and XP windows. No MAIN rows, RIR rows or raw IFF words. |

The September attachment is later and materially richer for physical-row comparisons, but it is a **40-GB SXM4** specimen. The July attachment is the desired **80-GB PCIe** SKU for shadow comparisons, but cannot supply that SKU's physical row image. They must not be merged into a synthetic “complete native A100” specimen. The separate July 16-MiB BAR0 attachment in the export is from another message and likewise cannot be bound to either die.

## Direct comparisons

| Field | `20b0` SXM4 40 GB | `20b5` PCIe 80 GB | Evidence limit |
|---|---:|---:|---|
| `DEVIDA` / `DEVIDB` (`0x8204d8` / `0x82056c`) | `0x20b0` / `0x20f0` | `0x20b5` / `0x20f5` | Shadow identity pair; does not prove a B-only feature effect. |
| `EN_SW` / `DSOV` (`0x820040` / `0x820084`) | `0` / `1` | `0` / `1` | No persistent bypass shown. |
| `IFF_RECORD` (`0x820050`) | `0x01fb01ea` → start 490, last 507 | `0x01fb01e8` → start 488, last 507 | The active interval differs. The PCIe card's underlying words were not captured. |
| DP selector / ECC enable (`0x820224` / `0x820228`) | `0` / `1` | `0` / `1` | Readback is not FP64 throughput or ECC correction/injection proof. |
| `FEATURE_READOUT` (`0x823814`), ECC_LTC/DRAM bits 15/16 | `0xef8ff100`, both `1` | `0xef8ff100`, both `1` | Domain flags are separate from the ECC option and from functional correction. |
| `MAGIC_D` (`0x820520`) | `0x00200000` | `0x00200000` | Bit 21 is set and named Gen4-disable bit 25 is clear; no causal isolation of bit 21. |
| Per-link NVLink disable (`0x8207f0`) | `0` | `0` | Does not map individual physical links or establish traffic. |

The `20b0` MAIN image has rows 6 and 7 both `0x92540003`: DP data/control bits 26/27 are `0/0`, and ECC data/control bits 28/29 are `1/0`. Its live shadow DP/ECC values are `0/1`. This gives a native **40-GB SXM4 exemplar** for those conventional-column values, including the distinction between ECC data and its adjacent control. Without a separate RIR capture or an uncorrected-array view, the MAIN controller read cannot be asserted to be the pre-repair OTP bit image.

Four retained `20c2` CMP live captures (capture JSON SHA-256
`83c968c1a5875664c7653c34cb712d9b4359ea7c72b439d9bb43da00815fdf7b`)
read `FEATURE_READOUT=0xec8ff233`,
also with ECC_LTC/DRAM bits 15/16 both `1`, although their `OPT_ECC_EN`
reads `0`. The native `20b0` and `20b5` shadows both read `0xef8ff100`.
Consequently, neither these domain bits nor `OPT_ECC_EN` alone
discriminates a working ECC implementation. Their interactions, driver
initialization, correction, counters and injection require separate tests.

Both [retained CMP GPU2/GPU3 images](https://github.com/ahnguyen17/ga100-fuse-re/blob/74dfb16/artifacts/ga100-fuse-dump-2026-10-02.json)
read rows 6/7 as `0x86500003`, with DP data/control `1/0` and ECC
data/control `0/0`. The native `20b0` reads `0/0` and `1/0`, respectively,
and its logical DP/ECC shadows read `0/1`. Since the IFF suffix common to
all three cards is identical, the conventional columns are a stronger
candidate explanation of these specimen differences than an IFF command in
that shared suffix. This is cross-specimen correlation, not an isolated
bit test or a universal sense rule; RIR, board/SKU and firmware effects
remain unseparated.

Rows 48 and 49 read `0x000fdfb6` and `0x120fdfb6`; the named row-remapper bit 5 is `1` in each. This is a row-value observation, not an isolated remapper-function test.

Under the currently tested FF word grammar (chain bits `[4:0]`, block `[15:6]`, data `[31:16]`) and the **assumed** GA100 FF start at row 222, the `20b0` row 287 word `0x00201442` decodes to chain 2, block 81, data `0x0020`. This is a raw native exemplar of the record. It does **not** identify block 81's logical field, prove that the record is consumed, or establish that a `20b5` PCIe 80-GB card carries the same value.

The same native image has row 286 `0x2ab01342`, chain 2/block 77/data
`0x2ab0`. Two [retained CMP MAIN images](https://github.com/ahnguyen17/ga100-fuse-re/blob/74dfb16/artifacts/ga100-fuse-dump-2026-10-02.json)
independently show block 77/data `0x2ab0` at rows 289/292 and block 81/data
`0x0040` at rows 291/294. This is a directly reproducible one-native-A100
versus two-CMP differential, with an adjacent alignment check, **not** a
field identification. [Pinned ffcalc's map](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/optionmap.py#L385-L405)
also reports `0x0040` on three CMP dies, but its three raw snapshots are
absent from that checkout and may overlap the retained two. Its nearby P2P
speculation does not assign block 81 to P2P. The form factor, capacity, die
and missing native RIR may confound the comparison. Neither block 81 nor
its difference belongs in an automatic fuse plan.

[ffcalc's separate DP note](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/columnfuses.py#L57-L67)
mentions block-81 data bits 10:8 as a *different* rate word. Those bits are
zero in both `0x0020` and `0x0040`; the observed difference is data bit 5
versus bit 6. It cannot be used to assign the differential to FP64 or to
substitute block 81 for the conventional DP selector.

## Raw `20b0` IFF interval

The September attachment includes all 18 words from rows 490–507:

```text
490  0x008c2c3c    491  0xff7fdffb    492  0x00802004
493  0x0088ff7d    494  0xffffff8f
495  0x0122437d    496  0x009a4000
497  0x01226b7d    498  0x0003c000
499  0x01224b7d    500  0xfc001fff
501  0x0122637d    502  0x00000008
503  0x000020fc    504  0xdffffff3    505  0x2000000c
506  0x008d173d    507  0xa0802007
```

An offline XRAY decode of that exact interval yields eight structurally valid active commands:

| MAIN rows | Decoded operation and address |
|---|---|
| 490–492 | MODIFY `0x0008c2c0` |
| 493–494 | WRITE `0x00088ff4` |
| 495–496 | WRITE `0x00122434` |
| 497–498 | WRITE `0x001226b4` |
| 499–500 | WRITE `0x001224b4` |
| 501–502 | WRITE `0x00122634` |
| 503–505 | MODIFY `0x0000020c` |
| 506–507 | WRITE `0x0008d170` |

None directly targets DP `0x820224` or ECC `0x820228`. This does not exclude indirect initialization, a different A100 SKU's IFF records, or firmware writes. Rows 508–511 read `0xffffffff`; rows 480–489 read zero. The decoder's classification of row 287 as FF and the live IFF interval should be kept separate from any unverified universal physical descriptor (`S=222, E=511` remains a hypothesis).

There is a stronger cross-specimen observation than matching command *types*:
all 18 native `20b0` words at rows 490–507 match retained CMP GPU2
(`20c2`) and GPU3 (`2082`) **word for word**, and all three read
`0xffffffff` at 508–511. Both CMP images have one additional two-word WRITE
at rows 488–489,
`0x000d56bd 0x0000ef8f`, decoded as address `0x0000d568` and data
`0x0000ef8f`; native rows 488–489 are zero. Both CMP images are
retained in [ga100-fuse-re at revision `74dfb16`](https://github.com/ahnguyen17/ga100-fuse-re/blob/74dfb16/artifacts/ga100-fuse-dump-2026-10-02.json),
source SHA-256 `39c5ff9541ed2575dbcfd898a18e85d3a9459a89ceb868d76dab908985e03216`;
its decoded analysis has SHA-256
`be0cb0dd5076d38a28343b45c20a8c83959eae1718ab1b5a6af116b91c1b4dff`.
The GA100 register definition names `0x0000d568` as
`NV_PMGR_GPIO_OUT_26_PRIV_LEVEL_MASK`. This supports a GPIO privilege-mask
interpretation for the extra CMP command, not an ECC/DP IFF function. The
two dies still differ in SKU and provenance; identical IFF words do not
prove the same execution or feature behavior, and neither image isolates
ECC/DP column sense rules.

## Remaining decisive capture

A same-die native `20b5` PCIe 80-GB capture with two matching complete MAIN passes, separate RIR words, IFF interval and raw words, full relevant shadow registers, exact VBIOS and card identity, and a cold repeat would close the present **baseline** gap. It would still not isolate the causal role of block 81, `DEVIDB`, ECC/DP controls, `MAGIC_D` bit 21, or per-link NVLink without controlled comparisons and functional tests.
