<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Upstream refresh and XRAY ports, 26 December 2026

45 tracked exact refs were queried: four advanced, 41 matched and none failed.
Only CiMP advanced among the nine priority sources. The before/after JSON
reports in `evidence/public/` retain the actual observations. The broad pin
manifest preserves the December 10 baseline checkout commits separately.

## What is actually new

CiMP HEAD is [`5ae5a44484dd4b721f9660a2c71a3113aabe2a2a`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/commit/5ae5a44484dd4b721f9660a2c71a3113aabe2a2a).
Its 11 commits after December 16 add approximately 66,000 lines, chiefly a
10 GB workflow, diagnostics, TUI/setup/recovery facilities, non-ECC VBIOS and
InfoROM safeguards, and hunter refinements. The 8 GB `tools/burn/`,
`tools/fuseplan/`, `docs/FUSES.md`, `docs/ALLSPARK.md` and firmware patches
are byte-unchanged. This update supplies no newly established 8 GB physical
fuse map, programming waveform or MP2888B vendor-bitfield map.

The other changed sources are givisok's driver/fuse tree
[`b9e6cab94356f7f52717a43ae21f82fe5ed3031c`](https://github.com/givisok/cmp-170hx-driver-fuse/commit/b9e6cab94356f7f52717a43ae21f82fe5ed3031c),
IDmedia's driver tree
[`459063e3416b2bbf32387e0b882228bdb8570e38`](https://github.com/IDmedia/cmp170hx-unlock-driver/commit/459063e3416b2bbf32387e0b882228bdb8570e38),
and Anemone
[`3790476a340b559de921315be6abbaa222224166`](https://github.com/anoane/anemone/commit/3790476a340b559de921315be6abbaa222224166).
Anemone's changes concern inference serving. The extra CMP-Pogo tip
`f065b7499b29d243b4b9d609a5c8f4ab08e4e12e` changes purchasing links only.

## Mapping and confidence

Percentages below describe confidence in the stated interpretation of the
retained source, not a population success probability or permission to write.
No physical GPU was accessed during this audit.

| Field / coordinate | Interpretation | Confidence and basis |
|---|---|---|
| MP2888B `BA/B9/30/31/32/45`, I2C `0x25` | Six card-specific transient-profile words, retained and restored by firmware | 100% source role; **0% decoded authority for their undocumented vendor bitfields**. Firmware is unchanged; tables are historical examples, not portable stock values. |
| MP2888B `E1=0xC2EA/0xC2FA` | Existing GPU PWM-VID / PMBus handback modes | 95%, several unchanged host/firmware paths agree; no new electrical verification. |
| VID command step | 6.25 mV quantization | 95%, existing integer conversion paths agree; command labels are not measured die voltage. |
| BAR0 `0x88724` | CYA BAR1 size: low five bits log2 MiB, bit 5 write enable | 90%, exact new community patch and consistent arithmetic; no new local readback. |
| BAR0 `0x88DCC` | BAR1 configuration size low nibble; bit 31 overwrite | 90%, same patch; 128 GiB tuple `0x8000000B`. |
| BAR0 `0x88BBC/0x88BC0` | Source-specific BAR1 REBAR capability/control placement | 90%, exact source layout; 128 GiB capability bit 21 and control size 17. Not a universal PCI capability offset. |
| Supported flat IFR EEN v1.0, 112 bytes | First nonzero u32le from object +8; odd parity requests ECC ON | 85%, exact native parser/patcher agreement; request metadata does not prove correction. |
| Supported flat IFR IMG v1.0, 64 bytes | u16le device/vendor at object +24/+26 | 90%, source parser and patcher agree. Relative object offsets, not universal SPI offsets. |
| 10 GB RIR row-0 word `0x00950015` | Source's two encoded DSOV repair records | Source representation only; no new XRAY execution eligibility. Restricted by upstream to blank row 0 on stock `2082`; unsafe to generalize to `20c2`. |

Detailed source lines, contradictions, dates and test results are in the
[broad audit](all-upstream-delta-2026-12-26.md),
[glitch/VRM audit](glitch-vrm-delta-2026-12-26.md), and
[CiMP fuse/10 GB audit](cimp-fuse-delta-2026-12-26.md).

## Implemented XRAY behavior

| Capability | Port and verification boundary |
|---|---|
| CiMP trough/turbo/fast3d/slow/overlap planning | Exact pure numerical planners retained under MIT with upstream and bundled hashes; deterministic bounded offline replay, profile bindings, finite integer inputs, terminal-stop behavior and source-policy catalogue. No live serial, MMIO, reset or firmware installer. |
| New hunter policy | Distinct timing/cliff history; first-shot exclusion; no-cliff fallback; lost/hot separation; 24/36 overlap budgets; short/mid fallback bands; trace/temperature/parameter validation. Exact source differential and adverse tests are retained. |
| Stalled hold interpretation | Stalled DSOV0 remains partial even if telemetry calls it Goldilocks; raw CRC/PLM values are required. No hold label grants burn authority. |
| Native CiMP 10 GB formats | Complete MAIN/RIR intake and FF/column/combined plan imports; independent delta replay, identity/container consistency, variable IFF boundary, field labels, ECC source-policy diagnostics and complete expected-POST comparison. Original bytes can be re-emitted. |
| 10 GB route/feature review | Keep-CMP and A100-40GB routes, conservative 4 GiB-per-FBP capacity and 2 SM-per-TPC bounds, retained defects/exclusions, explicit feature coordinates and source-derived stage dependencies. This is target review, not a new qualified row allocator/executor. |
| InfoROM | Exact-version EEN/IMG inspection and physical row6/7 ECC prerequisite review; unknown versions/exhausted journals stay unknown. Per-card NVFlash backups and full reports include the review when IFR bytes exist. No IFR patching/flashing. |
| BAR1/P2P | Offline 32/64/128 GiB tuple decoding, aperture/WPR undercoverage checks, power/mapping context, and capability-vs-full-data-copy evidence. No automatic PCI quirk or forced-capability writer. |

The new commands are documented in `USAGE.md`. Existing live read target
IDs/helper ABI and the seven sealed execution classes are unchanged. Offline
10 GB format support does not imply live `2082`/`20f1` helper qualification.
Live CiMP UI/setup, driver installation, power/WoL/DHCP control, temporary
stack experiments, full diagnostic workloads, RIR burning, and automatic
VBIOS/InfoROM migration remain distinct unported or unqualified capabilities.
They are not represented as completed by the numerical and format ports.

## Defects and open evidence retained

1. CiMP's hunter marks stalled holds partial while its telemetry can count
   them as Goldilocks. XRAY uses the conservative class.
2. CiMP fast3d's native delay proposal can reach 420 while its bench bound is
   400. XRAY refuses that proposal; it never silently widens or clamps bounds.
3. givisok's 3×128 GiB resource total is 384 GiB before alignment/headroom,
   despite a 768G statement in its result narrative. Its stale trial-plan and
   64G comments conflict with the later 128G report.
4. The early BAR1 quirk changes vendor registers before its capability check
   and does not restore all changes on failure. The load hook trusts a kernel
   name, which does not establish an aperture readback.
5. Forced P2P capability alone produced an author-reported silent mismatch.
   The later six-pair MATCH narrative lacks raw immutable artifacts and does
   not establish power envelopes or every host/card's routing behavior.
6. IDmedia's helper logs certain write-readback mismatches without refusing
   immediately and does not gate every step on root-port/AER changes.
7. EEN ON, ECC columns, VBIOS expectations and actual correction are separate
   evidence layers. Source preflight is not universal electrical proof.
8. No new isolated A/B evidence closes Magic_D attribution, chain2/block81,
   native DEVIDB sequencing, NVLink routing, ECC/row-remapper population safety,
   permanent DSOV bypass or electrically qualified fuse execution.

## Ordered work record

1. Completed: exact-ref refresh, all 11 CiMP commits reviewed, frozen 8 GB
   map/firmware comparison, changed non-CiMP sources audited.
2. Completed: numerical strategy and mapping catalogue, source-native format
   replay, route targets, InfoROM and BAR1/P2P review surfaces.
3. Completed before publication: focused/adverse tests, native differentials,
   full Python suite, static checks, documentation/manifest synchronization,
   and fresh public-clone release admission. Exact results are recorded in
   `RELEASE_HASHES.md`; skipped source checkouts are explicit.
4. Open: live controller/10 GB integration and physical experiments. No
   software-only test is counted as a real pulse, ECC correction, cold recovery
   or independently reproduced fuse burn.

## Exact priority pins

| URL | Ref | Commit |
|---|---|---|
| `https://github.com/sayhellotojungle/cmp170hx-ffcalc.git` | `HEAD` | `30f46ff663fe6d631a70b42d0399926aab06b943` |
| `https://github.com/dalzyu/pico-ga100vfi.git` | `HEAD` | `f342d996c02b63a09430febb7a725c271ef13591` |
| `https://github.com/portz3r0/pico-ga100vfi-console.git` | `HEAD` | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` |
| `https://gist.github.com/0480d2b2b35ad594e57b6543952be307.git` | `HEAD` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` |
| `https://github.com/scrameta/cmpunlocker_fused.git` | `HEAD` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` |
| `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` | `HEAD` | `5ae5a44484dd4b721f9660a2c71a3113aabe2a2a` |
| `https://github.com/kprinssu/ga100-ff-tools.git` | `HEAD` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| `https://github.com/matstatman/gpcprobe.git` | `HEAD` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` |
| `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` |

## Final independent review corrections

The new 10 GB importer was independently reviewed and hardened before release. Missing IFF_RECORD now withholds B3/B4. Asymmetric FP64 undo needs separately verified recovery evidence. Forbidden Gen2-bit mutation, phase inversion, parent-before-child changes and mixed directions produce explicit source-policy refusals. Actual record order is retained separately from canonical source order. Zero active FBPs adds a blocker. The 29 focused parser tests and both valid native differentials pass; no execution eligibility follows.

The new review readers reject special files and enforce byte/race bounds. IFR reports explicitly mark partial decoding or inventory-only coverage, and supplied physical ECC rows are not independently bound to an IFR/card. The report producer is 0.8.2; reviewed 0.8.1 reports remain importable with their original limits.

The newly examined cmpctl source is 1991c3b7c1f23ac04840da69c3de640150a34a29 (December 15). It has no newer commits. Its broader column defaults and alternate high-half/alias RIR strategy are documented in the broad audit as conflicting source policies, not ported as physical authority.
