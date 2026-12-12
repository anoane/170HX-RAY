<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Native A100/CMP shadow-register comparison: evidence boundary

**Audit date:** 2026-12-12. **Original post:** 2026-07-27 17:44:35 UTC.

Samuel Hayden attached `reg-ref-a100-vs-170hx.csv` to [this Discord message](https://discord.com/channels/1518634379604136178/1518695289278566450/1531356644498346024). The retained 1,857-byte attachment has SHA-256 `201b861c0c823c74a542fcb95886b523d64cffdb98e4b9960c172aea8363c1e9`. The [CMP Wiki fuse-map page](https://cmp.wiki/wiki/Fuses_and_floorsweep_maps) mentions it but says its author had not read the CSV. This audit reads the attachment directly.

The exact CSV header is:

```text
group,offset,name,a100_20b2,a100_20b2_rerun,a100_20b2_prior_session,cmp170hx_20c2,cmp170hx_20c2_rerun,differs,note
```

There are **11 data rows**. The first three A100 columns and two CMP columns are labeled as initial, rerun and prior-session readings. They are repeat reads, **not evidence of three independent A100 dies or two independent CMP dies**. The attachment contains no immutable die ID or full physical MAIN/RIR capture. NVIDIA's [supported GPU list](https://download.nvidia.com/XFree86/Linux-x86_64/470.239.06/README/supportedchips.html) identifies PCI ID `20B2` as **A100-SXM4-80GB**; it lists `20B5` separately as A100 80GB PCIe. The CSV's `20B2` specimen therefore cannot stand in for a native `20B5` specimen.

| Register | A100 readings | CMP readings | Supported observation |
| --- | --- | --- | --- |
| `DEVIDA` (`0x08204d8`) | `0x20b2` in all three | `0x20c2` in both | Shadow IDs differ. |
| `DEVIDB` (`0x082056c`) | `0x20f2` in all three | `0x20c2` in both | A100 `DEVIDB` exceeds its `DEVIDA` by `0x40` in this specimen. No fuse coordinate or causal role is established. |
| `GEN23_DIS`, `GEN3_DIS` | `0`, `0` in all three | `1`, `1` in both | Shadow PCIe-generation disable status differs. |
| `DEVID_SW_OVR_DIS`, `EN_SW_OVERRIDE`, `DIS_SW_OVR`, `FEAT_OVR_DIS` | `1`, `0`, `1`, `0` | Same | No difference in these sampled status values. |
| `FBPA_CFG1` (`0x09a0204`) | `0x02779000` in two runs | Same in two runs | The CSV explicitly says a memory-unlock patch **writes the CMP value** and no stock CMP CFG1 capture exists. Exclude from native comparison. |
| `FBPA_CSTATUS` (`0x09a020c`) | `0x00000fff` in two runs | `0x00001000` in two runs | Reported clean register difference; no per-FBPA physical inventory. |
| `FBPA_?` (`0x09a0210`) | Changes `0x80006363` → `0x80006767` | Changes `0x80001212` → `0x80004848` | Explicitly volatile within the same part; exclude as an identity difference. |

The poster said he [had not changed his CMP VBIOS](https://discord.com/channels/1518634379604136178/1518695289278566450/1531361168889872496) and [confirmed it was a native 8 GB card](https://discord.com/channels/1518634379604136178/1518695289278566450/1531365094863278242). He also said the FBPA set was incomplete. These are provenance statements, not independent attestation. The attachment corroborates a `20B2/20F2` shadow-ID pair and several sampled status differences; it cannot prove physical column/FF/IFF coordinates, `Magic_D`, native chain-2 block 81, `20B5` behavior, or a feature-unlock recipe.

## Later SW-IFF report: separate and secondary

The CMP Wiki's [2026-12-06 account](https://cmp.wiki/wiki/Fuses_and_floorsweep_maps) attributes to [@chui3705](https://discord.com/channels/1518634379604136178/1518695289278566450/1579184355190906972) a volatile SW-IFF test on an 8 GB `20C2` card: a defective-marked fifth HBM stack reportedly mapped at 80 GiB and passed 40 passes of a 77 GiB CUDA memory test, with no OTP burn. The cited Discord message is absent from the retained local export, and no same-die native before/after artifact was available to this audit. Treat this as a **reported, secondary account** that challenges a blanket assumption that every defective-marked stack is unusable; it does not prove a persistent or universally safe fuse route.
