<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Public Console source refresh — 1 January 2027

**Scope:** [`portz3r0/pico-ga100vfi-console`](https://github.com/portz3r0/pico-ga100vfi-console) only. Its `main` branch was checked through the GitHub repository API at 2027-01-01 12:45 UTC: `f0b199bdb0c44999f9668da016d5604b67c6fa0f`. The prior local pin was `18d36920e896ccbff45aea7e720834c9bfede17f`. The nine-source priority manifest and 45-source broad manifest advance **only this one entry**; other entries preserve their earlier observation dates and must not be described as freshly fetched.

The nine-ref priority watch retains the following exact pins. Only the Console row was newly observed on 1 January; the others were carried forward without a fresh remote query.

| URL | Ref | Observed commit |
|---|---|---|
| `https://github.com/sayhellotojungle/cmp170hx-ffcalc.git` | `HEAD` | `30f46ff663fe6d631a70b42d0399926aab06b943` |
| `https://github.com/dalzyu/pico-ga100vfi.git` | `HEAD` | `f342d996c02b63a09430febb7a725c271ef13591` |
| `https://github.com/portz3r0/pico-ga100vfi-console.git` | `HEAD` | `f0b199bdb0c44999f9668da016d5604b67c6fa0f` |
| `https://gist.github.com/0480d2b2b35ad594e57b6543952be307.git` | `HEAD` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` |
| `https://github.com/scrameta/cmpunlocker_fused.git` | `HEAD` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` |
| `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` | `HEAD` | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` |
| `https://github.com/kprinssu/ga100-ff-tools.git` | `HEAD` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| `https://github.com/matstatman/gpcprobe.git` | `HEAD` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` |
| `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` |

| Commit | Authored time (+11:00) | Diff purpose |
|---|---|---|
| `1fc9e6b` | 2027-01-01 07:47 | Release 2.1.1 |
| `b4e1d3b` | 2027-01-01 08:20 | Controller access-mask opener and row-address latch test |
| `472dba2` | 2027-01-01 11:27 | P2P fuse display and tail capture |
| `33c0a73` | 2027-01-01 12:06 | Startup-row count in saved dumps |
| `f940c04` | 2027-01-01 12:17 | Console Update button tolerates noncolliding untracked files |
| `49721de` | 2027-01-01 12:41 | PCIe bridge error-reporting workaround during Hunt |
| `f0b199b` | 2027-01-01 14:27 | Driver 615 override gate and feature guide |

`git diff 18d36920..f0b199bd` reports 17 files, 1,140 insertions, 261 deletions. The changed code is `host/ga100vfi/{bar0.py,cli.py,memunlock.py,overclock.py,console/{ga100_ff.py,gui.py,hbm_probe.py,service.py}}`, plus package version/lock and docs. No fuse-coordinate catalog, Pico firmware, low-level OTP algorithm or InfoROM patcher file changed. No new physical GA100 descriptor or native A100 dump was attached.

## Auditable source points

All line numbers below refer to public `f0b199b` source, not a local generated artifact.

| Source | Relevant lines | Evidence and conflict |
|---|---:|---|
| `console/ga100_ff.py` | 1386–1437 | Mask write if bit 4 is present; partial readback leads to an address-latch test, not a fuse command. `LinuxBar.write32` at 1693–1700 uses a native aligned store. |
| `console/service.py` | 288–305 | Refuses physical rows 0/1, FF bit 5, and IFF WRITE_DW targets `0x823824` and `0x823808`. This is a categorical floor, not a complete allowlist. |
| `console/service.py` | 1379–1423 | Reads tail rows 488–511 by temporarily setting `EN_SW_OVERRIDE=0`; this is an operational write and is not passive capture. |
| `bar0.py` | 123–175 | Host ancestor bridge edits; line 163 clears `0x0400` as SERR#, while PCI Command SERR# is `0x0100`. The source's proposed host mutation is not copied. |
| `console/hbm_probe.py` | 251–291 | Adds per-stack temperature and SM telemetry; the FBPA DATA latch needs stateful-maintenance provenance. |
| `overclock.py` | 69, 220–232, 383–387 | Scans 24 HBM PLL partitions; driver gate treats unknown/unparseable version as not old. XRAY's gate refuses unknown. |
| `memunlock.py` | 92–114 | The C helper scans 24 partition coefficients because partition 0 may be off. |
| `console/service.py` | 10713–10806 | ECC InfoROM reset proposes remove EEN/ECC, flash, then blank ECC flash. A driver-hold creation failure is swallowed in the source; no physical counter or recovery proof accompanies the diff. |

## What XRAY did with this evidence

The dated [reconciliation](../project-docs/UPSTREAM_RECONCILIATION_2027-01-01.md) maps every delta to code or a deliberate boundary. Main/RIR captures remain two-pass 512/8-row; optional typed controller access is a separate, disabled-by-default volatile operation. P2P/startup/SM views decode existing captures. The 24-partition PLL, bridge changes and two-stage InfoROM reset have offline review routes. The driver 615 gate fails closed. A narrower BAR store and categorical never-write rules cover XRAY's userspace append and typed import paths.

Software tests can show parser consistency and control-flow refusals. They do **not** show Goldilocks, successful physical OTP, corrected ECC, NVLink traffic, card conversion, electrical waveform, or a recoverable InfoROM flash.
