<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CiMP fuse/planner/10 GB audit, 2026-12-26

Scope: source analysis and offline tests only. No GPU, driver, flasher, fuse controller, PLM opener, glitcher or irreversible operation was run. The independent Python format implementation below does not import upstream runtime code and opens no device.

## Exact source and dates

Checkout: `research-sources/cimp-2026-12-26`, remote `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools`.

Baseline: `d7a2332a3aed758a2ead17917e49835702b8bd93` (December 16).

Observed HEAD: `5ae5a44484dd4b721f9660a2c71a3113aabe2a2a` (December 26 02:05:48 −06). Eleven commits, 113 changed paths, 66,065 insertions and 1,008 deletions. The final HEAD change adds funding metadata; last substantive implementation `e9ad0fbfd80bfd9e2de9008447f792f67d855720` (December 25).

| Commit | Date | Relevant changes |
|---|---|---|
| `b0f5056e2219408225a3d5c35c8881edb65c13a0` | Dec 21 | Unified 8/10 GB TUI, new `tools/ten_gb` software RIR/FF/column workflow, post-unlock diagnostics |
| `a6427829393905101682f4eb7c9479c7d4201817` | Dec 21 | Hunter and telemetry, unified media workflow |
| `6d6f13833b4adc3acd6682240a61ebc9583270e3` | Dec 22 | Non-ECC 8 GB A100 VBIOS/InfoROM support |
| `3def42d165c8368f9b23659da4888aa903cd6a94` | Dec 23 | 10 GB two-pass flow, InfoROM ordering, qualification allowances for ECC-locked cards |
| `c0cff110b4782bcff6f4cd67973f23b86b4098f9` | Dec 23 | Hunter fallback and partial-hold classification |
| `50a5501740f0f73d90277c335b8c5ad118e67089` | Dec 25 | Setup/demo, Windows/WSL, power-cycle recovery |
| `0ad7d8d222ea1a38b800f1e3bd35c2fcbb5d56cf` | Dec 25 | Read-only doctor and diagnostic TUI |
| `59d5443b6699257544b69356cec820d0a0632312` | Dec 25 | Windows/single-machine/second-bench docs |
| `655cbfbc7b87d6b13a55c0eca4f893e392b34e08` | Dec 25 | Non-root controller updater fix |
| `e9ad0fbfd80bfd9e2de9008447f792f67d855720` | Dec 25 | Temp-driver blacklist handling and direct-row permanent 10 GB RIR fix |
| `5ae5a44484dd4b721f9660a2c71a3113aabe2a2a` | Dec 26 | Ko-fi metadata only |

## No new 8 GB fuse map or burn core in this delta

`git diff d7a2332..HEAD -- docs/FUSES.md docs/ALLSPARK.md tools/burn tools/fuseplan` is empty. The frozen 8 GB maps, frozen burner and offline JS fuseplan are byte-unchanged. Consequently the changed checkout does not itself constitute a newly discovered 8 GB register/fuse map or a newly qualified 8 GB programming sequence. Much of the apparent growth is new tests (over 10,000 lines in the 10 GB test file), UI and a software engine adapted from `mattbelli/cmpctl`.

No new retained raw physical pre/post/cold fuse captures or electrical waveform artifacts occur in the changed-path list. Assertions such as “silicon verified” and “every prefix bootable” are producer claims, not independently supplied proof in this delta.

## 10 GB map and planner

`tools/ten_gb/constants.py:133–207` lists FUSECTRL/FUSEADDR/FUSERDATA/FUSEWDATA, DSOV, EN_SW_OVERRIDE, IFF_RECORD and the existing RIR geometry. `:278–289` declares the DP/ECC/SM-speed shadow addresses. The FF start remains hard-coded row 222 and default IFF start 488; these are source-specific assumptions, not universal physical allocation authority.

The native option table `:345–385` declares these same field coordinates:

| Family | Chain / absolute bits | Source target semantics |
|---|---|---|
| FBIO / FBPA | C1 83:106 / 107:130 | expanded 2-bit child masks per FBP |
| GPC | C1 131:138 | defective/manual-disabled GPCs retained |
| NVDEC | C1 139:143 | optional functional keep-off mask |
| NVJPG/OFA | C1 b146 and b371 | coupled optional source targets |
| TPC GPC0..7 | C1 187+8g : 194+8g | defect/manual-disabled TPCs retained |
| PES | C1 251:274 | defective PES retained |
| FBP / ROP_L2 | C1 307:318 / 319:342 | FBP parent/expanded child masks |
| NVLink | C1 368:370 | three source disable bits; board routing and link mapping still separate |
| SYS_PIPE | C1 372:379 | target defective mask, refuses disabling SYS_PIPE0 |
| RECONFIG GPC0..7 | C1 392+8g : 399+8g | zero for usable GPCs; still architecture/boot interpretation sensitive |
| DEVIDA / DEVIDB | C2 593:608 / 609:624 | both 0x20f1 in A100-40GB source route |
| PCIe disable Gen2 / Gen3 | C2 b625 / b633 | Gen2 adjacent bit preserved; Gen3 target zero |
| Magic_D | C2 b749,b752,b755,b756,b758 | minimal b25-related clear vs opt-in five-bit A100-shaped target |
| PCIe boot blockers | C2 b790,b791 | zero |
| SM speed | C2 1248:1271 | zero; DP is a separate column undo mechanism |

`FFField` declarations are evidence that the source models these fields, not independent electrical qualification of every coordinate. Native `get_field()` at `ff_plan.py:116` still synthesizes absent blocks as zero. `build_ff_plan():531` adds existing-block/foreign-bit checks for actual mutations but source missing-field assumptions must not be copied as physical read truth. XRAY's new importer explicitly reports absent target blocks as unknown.

`constants.py:306` has six atomic FBP pairs `{0,3},{1,4},{2,5},{6,11},{7,8},{9,10}`; `:322` has physical-stack pairs `{0,2},{3,5},{7,9},{8,10},{1,4},{6,11}`. These are different concepts. Physical population is not proved by an active/disabled mask alone.

`ff_plan.py:143` adds raw FBP_DEFECTIVE extraction from rows 26/27 [27:16] as a guard against volatile shadow clearing. All child defects must also be retained. At `:170` targets preserve defect masks; at `:468` enable versus disable ordering is selected; at `:531` mixed GPC/FBP enable/disable directions are refused, existing foreign bits retained, append allocation follows highest used row and preserves 12 reserve rows below the provided IFF boundary.

Default PCIe is only the existing minimal clear set; `full_gen4_magic_d` adds the other four source bits. A full value matching native A100 does not establish semantic necessity for all five bits.

## Current 10 GB sequence, including a source documentation contradiction

Current actual `_validate_burn_policy()` at `tools/ten_gb/burn.py:346–447` requires ALL 10 GB column fuses, including FP64, to run only after A100-40GB conversion, live DEVIDA/PCI identity `0x20f1`, subsystem `0x145f`, GFW `0x3ff`, and a same-card earlier-boot Pass-1 receipt bound to its burn journal. Pass 1 requires zero columns. The `create_combined_plan()` docstring at `:1076` still mentions a standard CMP-only FF+FP64 route; this contradicts the actual guard and must not be treated as allowed execution.

Source route: RIR DSOV opening -> cold capture -> FF/common topology, SM speed and DEVIDA/DEVIDB (`0x20f1`) last with zero columns -> cold verify -> board-specific A100-40GB VBIOS -> cold boot -> IMG synchronization while EEN OFF -> fresh capture -> Pass-2 ECC/remapper/FP64 columns -> cold verify -> EEN ON only with live and physical ECC prerequisites -> cold boot and qualification.

For mixed FF/column artifacts, `burn.py:1699` re-derives phases from raw coordinates rather than trusting JSON `burn_phase`. At `:1804` it executes pre-column FF, columns (ECC before remapper), red SM-speed FF, identity last. This is the source executor sequence, not a new qualified XRAY executor.

## Column guards

`constants.py:407–463` and `column_plan.py:35–151` allow only rows 6/7 b28 (ECC), rows 48/49 b5 (row remapper), and rows 6/7 b27 (DP throttle undo). b29 is denied. Either redundant b29 triggers conservative refusal/auto-skip of ECC and remapper. `row_remap` requires ECC already b28 in both rows or co-selected earlier. FP64 undo expects the original b26 throttle in both rows; source controlled recovery has separate resume considerations.

Calling an either-b29 conservative guard “(1,1)” is loose terminology: it is not a two-bit proof that a complete pair equals 1,1. XRAY reports the actual OR guard and preserves per-row data. A source safety guard is not a claim that every b28/b29 combination is fully understood.

`verify_column_fuses_cold()` skips live-OPT checks absent from its supplied `opt_regs` dictionary. The usual driverless capture populates all declared options, but a direct sparse helper call must not be described as complete native readback verification.

## RIR change and uncertainty

`rir.py:351–365` now returns direct `FUSEADDR == rir_row`, replacing high-row modulo-eight aliases; `main_rows`, IFF start and delta arguments no longer influence address choice. Source rationale: if RWL drops, high aliases might append a valid non-no-op FF record. Direct row0 targets factory columns if RWL selection is wrong, so dropping aliases does not prove a universal fail-safe transport.

`rir.py:390–526` restricts the route to stock `0x2082`, stock DEVIDB choices, no active DSOV=1 correction, blank entire RIR row0, and a slot reserve. Combined source row0 word is `0x00950015` (DSOV primary absolute bit5 and redundant absolute bit37 with data0). Partial halves/nonzero row0 are refused. This is an externally claimed 10 GB-specific mechanism; it is not an 8 GB persistent DSOV solution. No RIR writer was ported to XRAY in this work.

The PLM opener is an external delegated prerequisite; no boot authentication or cryptographic bypass research was performed.

## InfoROM/non-ECC A100 changes

`tools/cimp/cimp_a100.py` now supports explicit non-ECC flashing and auto-ECC deriving EEN from physical ECC columns and live `OPT_ECC_EN`, with control-bit refusal and cold-boot guards. `tools/ten_gb/inforom.py:48–104` declares flat NVFlash IFR directory version1.2, 112-byte header, 5-byte entries at offsets14..108, object lengths at object+5, no duplicate/overlap/holes in directory. EEN exact shape is112 bytes; parity of the first nonzero 32-bit journal word after object+8 requests ECC. Exhausted journal is refused. `IMG` exact shape64 bytes, PCI ID tuple at +24/+26/+28/+30. IMG subsystem policy differs by route; bytes must be preserved unless an exact allowed transition was reviewed.

Generic and 10 GB InfoROM paths are separate: generic `cimp_a100` has an explicit `--allow-preboot-img` EEN-OFF escape, while the strict `cimp 10g a100` path refuses same-flash-boot provisioning. Do not infer a single universally mandatory ordering from their differing opt-in modes. Both require EEN ON to have live/OTP ECC prerequisites. None proves ECC correction behavior by byte changes alone.

## Diagnostics and UI additions

`tools/diag` adds 512 MiB chunk VRAM address-salted patterns and checked H2D/D2H copy; driverless PRAMIN sweep; PCIe P2P microbench; bundled gpcprobe; SM health helper adapts advisory SM-ID/TPC mapping; `tools/ten_gb/qualify.py` adds UUID/BDF targeting, caller CUDA visibility, Xid deltas, AER, model-specific idle power/temperature gates, ECC/remap counters and manual TPC exclusion planning. `cimp doctor`, offline demo, setup, Windows/WSL and subnet recovery are operational additions. They do not prove physical features, full bandwidth, time-sampled power envelopes, or universal SM-to-physical-TPC mapping.

## Tests performed

1. New XRAY `xray_cimp_tengb_format.py` independently imports complete native intakes (all512 MAIN and8 RIR), standalone FF/column and combined-v2/v3 plans. Physical full-post B4 replay requires caller-supplied complete expected MAIN. Unknown future operation members suppress B3/B4. Row allocation, IFF, column deltas, phase/foreign/field-label/identity-claim/digest contradictions are checked. Neither signatures nor matching identity labels are authentication or permission.
2. New `review_cimp_10g_capabilities()` conservatively preserves child/raw FBP defects, defective PES/TPCs, manual exclusions, declares unknown registers explicitly, and models both keep-CMP and A100-40GB review routes. It outputs no arbitrary row allocation or executable plan.
3. Twenty-nine focused XRAY tests passed, including three public CLI commands, malformed shape/boundary, foreign-bit/phase/field mutations, complete POST replay, shared-row ECC/FP64, missing-register unknowns and topology/exclusion tests. Ruff E9/F, Mypy and Pylint error checks passed for the two new files.
4. Independent source-native pure-function differential: actual current `ten_gb.ff_plan.plan_from_intake` emitted three PCIe FF records and `column_plan.plan_column_fuses` emitted six ECC/remapper/FP64 deltas. XRAY preserved B0/B1 and reproduced complete512-row POST exactly (B3/B4); execution remained false. Shared-row ECC+FP64 is sequential, not a whole-word overwrite. A second native all-feature Pass-1 differential emitted 38 field targets across 29 FF rows; the retained entirely synthetic fixture reproduced complete POST SHA-256 `a4a810289dfdc25ab75a31a715ab562c973f2ac4541dc8bdc3bf8c5d48f8b186` with every producer target verified and execution false. The fixture is a format/model test, not a real-card plan.
5. Upstream `test_ten_gb.py` ran66 tests in27.720s on macOS: seven failures and nine skips. Failures include `/bin/true` flasher assumptions, absent Linux sysfs/guard behavior and a no-sweep mock path unexpectedly loading `libcuda.so.1`. This is not a clean Linux pass and not a hardware result. Full log: `/tmp/cimp-2026-12-26-tengb-tests.log`.

## Remaining integration and qualification gaps

The new module is offline compatibility and review. It does not import every CiMP UI feature, implement source 10 GB active diagnostic transport, install its driver, flash VBIOS/InfoROM, permanently write RIR, or create a newly electrically qualified OTP executor. Completeness claims must state those gaps. The 8 GB frozen policy-label gap remains separate. Live 2082/20f1 and 2080/20b5 specimens, electrical programming/recovery proof, board route measurements and native engine workloads remain required evidence.

## License/credits

CiMP code/docs/tools: MIT, darkmaniac7, DaLZy, PWMVID/Kate contributors. New 10 GB engine/helpers: adapted from Matthew Belliveau's `mattbelli/cmpctl`, MIT (`tools/ten_gb/LICENSE-cmpctl`, `tools/diag/LICENSE-cmpctl`). Bundled gpcprobe: matstatman, GPL-2.0. XRAY implementation is original code using source-described formats/coordinates and existing XRAY IR; retain source credits, do not mislicense copied GPL helper code under AGPL alone. Images were not imported.

## Independent-review hardening follow-up

Adversarial review found and fixed four parser-policy gaps before release. Missing live `IFF_RECORD` is now an explicit boundary uncertainty and withholds B3/B4 rather than accepting asserted `iff_lo` as observed truth. Either asymmetric FP64 bit27 pair reports source refusal absent separate qualified interrupted-Pass2 recovery evidence; an arbitrary `recovery_ack` object cannot supply that evidence. C2/39 bit1 mutation and mixed GPC/FBP enable/disable directions report explicit source FF policy failures. The importer models source child/parent and phase priorities, and preserves actual physical FF phase order separately from canonical source order, so reversing/renumbering a valid plan cannot display an apparently valid sequence or receive `producer_targets_verified=True`. Value replay equality remains separately visible; complete physical POST matching is not source policy or write authority. All-FBP-defective topology now adds an explicit blocker, even when the arithmetic returns 0 GiB.

The 29 focused tests include field/phase/foreign/owner/Gen2 mutations, both asymmetric FP64 orientations, same-phase parent-before-child ordering, reversed identity-first ordering, mixed GPC direction, and missing-boundary downgrade. The two valid source-native differentials still retain B4 physical equivalence. No live hardware action was added.
