<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Public Console source refresh — 2 January 2027

**Scope:** [`portz3r0/pico-ga100vfi-console`](https://github.com/portz3r0/pico-ga100vfi-console) only. A read-only `git ls-remote ... HEAD` at **2027-01-02 10:35:54 UTC** returned `6afdf81594f35ce2d0d6761694eb0aa8ee5c449b`; the independent web commit view and fetched local `origin/main` agreed. The prior reviewed pin was `f0b199bdb0c44999f9668da016d5604b67c6fa0f`. The nine-source priority manifest and 45-ref broad manifest advance **only the Console entry**. Other refs retain their earlier observation dates and are not represented as newly fetched. The broad manifest's December 10 baseline checkout commits also remain unchanged.

The nine-ref priority watch retains these exact pins. Only the Console row was newly observed on 2 January; the others were carried forward without a fresh remote query.

| URL | Ref | Observed commit |
|---|---|---|
| `https://github.com/sayhellotojungle/cmp170hx-ffcalc.git` | `HEAD` | `30f46ff663fe6d631a70b42d0399926aab06b943` |
| `https://github.com/dalzyu/pico-ga100vfi.git` | `HEAD` | `f342d996c02b63a09430febb7a725c271ef13591` |
| `https://github.com/portz3r0/pico-ga100vfi-console.git` | `HEAD` | `6afdf81594f35ce2d0d6761694eb0aa8ee5c449b` |
| `https://gist.github.com/0480d2b2b35ad594e57b6543952be307.git` | `HEAD` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` |
| `https://github.com/scrameta/cmpunlocker_fused.git` | `HEAD` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` |
| `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` | `HEAD` | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` |
| `https://github.com/kprinssu/ga100-ff-tools.git` | `HEAD` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| `https://github.com/matstatman/gpcprobe.git` | `HEAD` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` |
| `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` |

| Commit | Authored time (+11:00) | Reviewed change |
|---|---|---|
| [`d85a3fa`](https://github.com/portz3r0/pico-ga100vfi-console/commit/d85a3fa92188ac22574c2dece28993acdbb68292) | 2027-01-02 12:03:12 | Version 2.1.2 release: grouped burn receipt, row explanation file, improved saved/live warning and legacy journal handling, flash/ECC progress, blacklist startup-image handling, P-state and memory-clock lowering, updater/docs/UI work. |
| [`21eda32`](https://github.com/portz3r0/pico-ga100vfi-console/commit/21eda32c4c0023b47b7d216d9e2d1b733fc91961) | 2027-01-02 13:45:53 | Hunt's ancestor bridge mask set widens, upstream-port link check precedes BAR0 access, and crash/pstore/bridge support evidence is added. |
| [`6afdf81`](https://github.com/portz3r0/pico-ga100vfi-console/commit/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b) | 2027-01-02 15:53:35 | Version/build/update state becomes visible in the page header and Simple mode. |

`git diff f0b199bd..6afdf815` reports 20 changed files, 891 insertions and 198 deletions. The only `ga100_ff.py` change improves FF/live mismatch wording. A new `rowinfo.py` formats the **existing** `FIELDS`, `COLUMN_ALLOWLIST`, SS0/SS1/P2P constants and already known Gen3 bit. No fuse-coordinate catalog, Pico firmware, low-level OTP waveform, native A100 dump or cold-persisted conversion artifact was added.

## Auditable source points

All line numbers below refer to the public `6afdf815` source.

| Source | Lines | Direct observation and limit |
|---|---:|---|
| [`console/rowinfo.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/console/rowinfo.py#L1-L229) | 1–30, 56–165, 192–229 | Prose classifier and 512-line table use already defined fields. Rows absent from historical scans are marked `not read`; 512 output lines do not prove 512 captured words or working features. Its table overlays burn-log words on later physical reads and keys FF supersession with payload bits, which can hide contradictions. |
| [`console/service.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/console/service.py#L1664-L1704) | 1664–1704 | Legacy unstamped command doubt can be cleared by a next verified event matching BDF, row and word. This is not immutable die identity when a slot is reused. A malformed intervening line can also have its poison cleared by the later keyless verification; this was reproduced from source. |
| [`console/service.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/console/service.py#L12998-L13041) | 12998–13041, 13340–13362 | Burned-row grouping and `fuse-rows.txt` enter full report/support output; words are interpreted, not newly measured by this formatter. |
| [`bar0.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/bar0.py#L58-L82) | 58–82, 84–137, 237–278 | Link check rejects reported down before some endpoint reads; lack of DLL reporting or bridge read failure returns “up/unknown.” A 100 ms delay follows a known down-to-up transition. |
| [`bar0.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/bar0.py#L169-L232) | 169–232 | Broader shared-bridge error suppression retains the incorrect Command `0x0400` as “SERR#” (the correct SERR bit is `0x0100`). It also clears Bridge Control, Device Control and Root Control bits and sets broad AER masks. |
| [`console/service.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/console/service.py#L7575-L7581) | 7575–7581 | Hunt calls bridge masking before each shot, logs changed settings, but does not stop when the returned per-bridge list contains a failure. |
| [`overclock.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/overclock.py#L424-L447) | 424–447, 605–624 | Startup-image sync follows blacklist changes; a lower memory clock is set directly without the increase-path test. No reboot byte closure or long-duration memory-health proof follows from this diff. |
| [`console/service.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/console/service.py#L9203-L9258) | 9203–9258 | Blacklist writes/removes a host modprobe file before syncing the startup image. An image-sync failure can leave disk and initramfs state divergent. |
| [`support.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/support.py#L92-L109), `console/service.py` | 92–109, 11905–11933 | Support bundle adds pstore/raw crash text, selected hardware-error messages and bridge `lspci`; known-pattern masking does not prove private text has been removed. |
| [`console/gui.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/6afdf81594f35ce2d0d6761694eb0aa8ee5c449b/host/ga100vfi/console/gui.py), `console/service.py` | GUI update/header code; 11025–11037 | Version/build display and update notification use the source's release/git identity. A visible build ID is not a signed build or hardware qualification. |

## XRAY reconciliation and limits

The [dated feature review](../project-docs/UPSTREAM_RECONCILIATION_2027-01-02.md) separates source behavior from XRAY implementation. XRAY checks upstream links before endpoint PCI/BAR reads and captures ancestor config read-only, without importing Console's wide host bridge mutation. Its private support ZIP records bounded saved-crash metadata/hashes instead of raw pstore text by default. The offline row classifier is a derived view that leaves raw captures, missing-row markers, card provenance and evidence confidence distinct.

Existing signed OTP intents retain their earlier source pins. A watch-pin update, UI receipt, FF/live wording change, or row label cannot authorize a burn. This range provides no same-die pre/post/cold MAIN/RIR pair, measured programming waveform, independently proven InfoROM recovery, ECC injection/correction result, NVLink traffic or long-duration power qualification.
