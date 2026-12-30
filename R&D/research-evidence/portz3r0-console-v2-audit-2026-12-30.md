<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# pico-ga100vfi-console 2.0 audit (2026-12-30)

## Scope and provenance

- Upstream: https://github.com/portz3r0/pico-ga100vfi-console
- Audited commit: 160ae9a518e1b96299ed14c429a21f5ecf0de369, authored and committed 2026-12-31 01:16:42 +11:00 (2026-12-30 14:16:42 UTC). The local detached worktree is research-sources/portz3r0-pico-ga100vfi-console-2026-12-30. The original, divergent local clone was left intact.
- Public reference baseline: 5575e2d. The six subsequent commits are release e3e4f28, install-doc fix 100e669, BAR guide dc586bf, advanced guide 12b9e59, 8 GB / Gen1 caution c7dc07a, and explicit absence of 10 GB detection 160ae9a. The aggregate diff is 72 files, 20,221 insertions and 4,270 deletions.
- This is a **source audit**, not a reproduction of physical effects. The public HEAD tracks no test files, signed GA100PLN files, evidence directory, raw pre/post/cold fuse images, journals, or waveform captures. Its source repeatedly cites private evidence/ and task/ numbers which are unavailable in the public tree. The README reports one 8 GB card converted from 70 to 122 SM, 8 to 10 memory groups, and 1512 to 1809 MHz with ECC, but those native artifacts cannot be independently checked from this checkout (README lines 65-77).
- Upstream itself warns that the tool is for the 8 GB version and **does not detect** a 10 GB card (README lines 11-12). The console exposes an unauthenticated HTTP server (README lines 56-63); deployment isolation is necessary.

## Executive disposition

| Area | Material delta at v2 | Compared with XRAY | Disposition |
|---|---|---|---|
| SS0/SS1 | Exact IFF pair at 484-487, replay checks, conditional boundary gate | Exact tuple and conditioned placement already documented and review-only in XRAY | Retain review-only; do not promote public claims to physical validation |
| Native columns | Granular refusals and ECC/remapper dependency | XRAY already inventories coordinates; field-level diagnostics can improve | Port independent read-only diagnostic with fixtures |
| FF order | Child-first chain-1 order, identity last | XRAY already models multi-epoch ordering | Compare per-block target ordering, preserve epoch separation |
| FF allocation | Two different policies: planner uses global suffix; queue allows per-(chain,block) holes | XRAY is stricter and reserve-aware | Do not copy queue eligibility; surface policy conflict |
| P2P IFF | Exact trap-13 pair, opt-in and RCHK check | XRAY has review candidate | Reconcile only from actual specimens |
| HBM capacity | CFG1 strap table replaces silent 8 GiB/FBP fallback in service | XRAY has topology and density provenance | Add strap as independent corroboration, not sole ceiling |
| Bound dump | Allows locked IFF-tail disagreement | XRAY keeps row trust per capture | Fix trust propagation before any import |
| InfoROM | Backup, ID patch at flat offsets 136/140, ECC patch, readback | XRAY already backs up InfoROM | Treat offsets as one-format hypothesis; no blind patching |
| BAR resize | Resizable BAR1 fallback and startup service | XRAY has read-only inventory | Optional separate maintenance workflow, with global ownership |
| Overclock/memory clock | VBIOS-specific ROM override, PLL MMIO, DKMS memory-unlock | XRAY has OC inventory, ArchBench | Separate experimental work; do not mix with fuse plan |
| Benchmark | Quick OpenCL FP16/32/64, INT32, memory and PCIe | ArchBench covers more types and sampled envelope | Optional fast smoke tier; not a replacement |
| UI | Simple/advanced workflow, master plan, report and guides | XRAY has API and full report | Reuse UX concepts, not implementation claims |
| Execution | Direct+FF+IFF queue; fail-stop on ABORT | XRAY execution remains sealed-kernel roadmap | Do not transplant userspace generic MMIO writer |

## Changes and exact source evidence

### Fuse map, IFF, plan and queue

1. host/ga100vfi/console/ga100_ff.py lines 38-126 defines FUSE MMIO aliases, feature registry, SS override register addresses 0x0082381c and 0x00823820, exact IFF words [0x082381fd, 0x88888888, 0x0823823d, 0x00000008], and typed conventional-column fields. The tuple is **new to this public console revision**, but already appears in XRAY's conditioned review model. The comment's five-serial/four-journal claim relies on missing artifacts. The fixed physical rows are valid only when blank and when live IFF begins at 488; they are not a universal allocator.
2. ga100_ff.py lines 114-126 maps: ECC primary/redundant rows 6/7 bit 28 with adjacent bit 29 undo, SM_TTU control rows 2/3 bit 21 adjacent to data bit 20, row remapper rows 48/49 bit 5 with no invented undo, DP control rows 6/7 bit 27 adjacent to bit 26, OpenGL rows 6/7 bit 18 with adjacent bit 19, and VGX rows 22/23 bit 19 with adjacent bit 20. Names and coordinates are useful **observations/hypotheses**, not isolated proof that burning each feature is sufficient or safe.
3. ga100_ff.py lines 148-180 sorts chain-1 blocks 11-17, 24-28, then GPC block 8, memory child blocks 5-7 and 20-21, then FBP block 19; chain-2 DEVID blocks 37/38 last among FF records. This is an explicit child-before-parent policy. The service's queue still places IFF after those DEVID FF records (service.py lines 6260-6290), so “DEVID last fuse record” means last **FF** record, not last OTP write. XRAY's separate topology, PCIe and identity epochs remain more reviewable.
4. ga100_ff.py lines 407-503 treats SS0/SS1 as one four-row tuple, rejects foreign words, half-present tuple and a missing tuple when IFF start differs from 488. The appendix claims burn readback on several bench cards but expressly says A100 compute after cold boot with a live driver is unverified. Keep physical-qualification status open.
5. ga100_ff.py lines 510-643 makes primary/redundant disagreement, preexisting undo and spent burn bit **field-specific refusals** instead of blocking all sibling fields. It blocks row remapper if ECC undo row 6/7 bit 29 is set or ECC is neither active nor being enabled. This is a useful diagnostic response to reports that a remapper burn can impair software-forced ECC. The row-remapper rule should be independently tested on images with each partial state, and execution should remain unauthorized.
6. ga100_ff.py lines 668-755 validates 512 rows and a live IFF boundary, and its free_rows returns only the contiguous blank suffix after the **global** last occupied FF row before the IFF start. make_plan (lines 1085-1198) rebases selected features against current blocks, computes physical defect ceilings, uses suffix rows, and replays the IFF stream. Unlike this planner, service.py ff_policy (lines 4692-4780) accepts a blank row earlier than the global last occupied row if it follows the last row of its own (chain,block). It explicitly treats buffer, SM reserve and revert tail as *display heuristics* in the value-aware path. These two allocators disagree on placement eligibility. The queue's known-value path must not be presented as reserve enforcement.
7. service.py lines 3977-4005 defines the default master plan as sms, vram, nvlink, pcie, devid, mig, nvdec, nvjpg, ofa, ecc, ss_override, with sm_speed/opengl/vgx/p2p opt-in. It also **injects whole-block zero FF records** at chain-1 blocks 9/26/27 whenever a chain-1 unlock family is selected; the claimed signed batch2 comparison is unavailable. A zero whole-block target on a card with unknown bits is not equivalent to a masked field target. These records should be retained only as a reviewable alternate recipe, never silently added to XRAY's executable plan.
8. service.py lines 4215-4532 builds master-plan groups fpf-columns, ff-chain1, ff-chain2, iff-ss, iff-retarget-p2p with current/target words, free row count, source digest, boot ID and field notes. service.py lines 3787-4040 also exports FF and column records separately. This is a useful UI schema for compatibility, but its per-row confidence ladder (lines 4007-4214) uses unshipped local journals. A public installation cannot substantiate the claimed TESTED_BENCH grades.
9. service.py lines 4853-4922 reads live RIR and checks both the burned bit's column and adjacent column (column xor 1) before direct burns. service.py lines 6260-6420 validates direct→FF→IFF order, duplicates, matching P2P retarget pair, exact SS tuple and RCHK. The adjacency check is sound as a *collision check* for the listed paired fields, but a successful RCHK is not a license to burn.
10. ga100_ff.py lines 1736-1877 and service.py lines 7032-7155 still implement userspace MMIO OTP execution. service.py lines 1626-1725 now adds a one-shot SENSE arm, EN_SW_OVERRIDE bracket around PROGRAM_DIS, WDATA_SECURE and SBFE shadow writes, and FUSEWDATA_PLM residue handling. These are one-card empirical observations and not an electrically qualified general protocol. The writer has no sealed kernel ownership across remove/hotplug or durable journal-before-command with power-loss recovery. Do not copy to XRAY's irreversible path.
11. The Discord correction on ABORT is confirmed by current code: service.py _burn_records (around 7048-7155) sets burn_stop on failure and campaign_worker (around 7224 onward) breaks. However burn_campaign_final's prose (around 6969) and one comment near the worker still imply re-glitch/continue. Treat the *code* as stop-on-ABORT and the prose as stale. “No half-write” after an exception cannot be inferred merely from fail-stop code.
12. No GA100PLN binary parser, Ed25519 verification, IDV2 binding or signed-plan authorization was found by source search. References to signed batch2 plans are comments and provenance claims. Do not count this as signed-plan compatibility.

### Read path and interpretation

13. guarded.py lines 270-299 and 332-363 relax double-pass agreement when DSOV is locked: rows 0-487 must match; rows 488-511 are copied from pass zero and returned as untrusted_rows. The boundary is hard-coded 488 even though the same project supports movable IFF start. Crucially, service.py bound_dump_api lines 1115-1188 drops dsov, untrusted_rows and rows_note when saving dump.json, yet sets read_stable=true from passes_agree. A user can therefore see a “stable” 512-row saved image whose IFF tail was explicitly untrusted. service.py master_plan_dump_api lines 4621-4690 can derive a review plan from saved rows without rejecting read_stable=false or missing per-row trust. **This is a current correctness defect.** Preserve per-row trust and forbid planning from an untrusted IFF region.
14. service.py hbm_capacity lines 1013-1049 reads CFG1 at 0x009a0204, recognizes strap bytes 0x44/0x54→2 GiB per stack, 0x66/0x70→8 GiB, 0x77→16 GiB, and feature bytes 0x00/0x90; it returns unknown instead of guessing when invalid. This improves the service's previous fallback. But standalone fusedump.py still uses a simple eight-GiB-per-FBP estimate, and neither path alone proves addressability or accounts for all FBP/FBPA/FBIO/ROP-L2/half-mode constraints. XRAY should report strap as an independent witness and retain discrepancy flags.
15. service.py full_dump/certify_sweep lines 1261-1399 does repeated reads and records instability; latest_seed near line 14185 avoids unstable images. That is narrower than the saved-dump master-plan path above. The card_lock is an in-process lock; other processes can still read/write the resource concurrently. ga100_ff.py load_offline lines 1877-2030 accepts GA100DMP and sparse fuse_read_v6. The sparse/legacy paths substitute zero or infer values from raw rows for absent readouts and set unknown markers that prevent the writer from using those snapshots. XRAY should keep unknowns typed as unknown rather than convert them to a misleading zero in authoritative reports.
16. The FF physical region remains hard-coded 222-487 in ga100_ff.py line 44 and service.py lines 339, 4692-4780, 5214-5234. The code detects a live IFF boundary, but still assumes every card's FF region begins at 222 and never allocates beyond fixed 487. A variable physical descriptor is not proved.

### New maintenance, performance and user workflow

17. barwindow.py lines 30-45 and 231-282 adds Resizable BAR1 capability probing, bridge-window repair, PCI remove/rescan and a systemd startup service; it can reduce an oversized BAR1 window when the host cannot place it. It refuses already-bound drivers and uses a filesystem lock among its own invocations. Its PAUSED Event only protects threads in the same process, so XRAY's independent process and kernel helper are not synchronized by it. This belongs in a dedicated maintenance workflow with global device ownership, not fuse-plan eligibility.
18. bar0.py now restores BAR config after a reset and consults barwindow.check_open. ga100_ff.py prepare_pci_memory lines 1515-1531 also skips Linux resource flags 0x100 (I/O port BAR) rather than trying to restore it as memory BAR, relevant to 20b5 boards. These are useful PCI maintenance corrections but inherit the process-local coordination limit.
19. service.py lines 9842-10535 adds InfoROM backup, browse, flash, ECC patch/reset and byte-identical readback. It claims flat IFR device ID at byte offset 136 and subsystem ID at 140, patched to the **actual** PCI subsystem device; its comment says byte 140 is not a checksum. The public code provides one format-specific mapping and a patch recipe, but no independently supplied native IFR corpus. XRAY already stores per-card IFR backups; independently validate object layout, checksum, revision and board identity before supporting a write. host/tools/patch_inforom.py is SPDX GPL-2.0-only and cannot simply be vendored into an AGPL-only XRAY source tree; use a separately installed tool or independently implement from verified format facts.
20. memunlock.py lines 1-492 adds a pinned Zagitta gpu-unlock DKMS/driver workflow for 20b5 and an optional report-time memory-clock hook. This is a separate GPL-2.0 component, not evidence for OTP fields or legal to paste into an AGPL-only file. Treat it as external dependency and identify/recheck its hashes on use.
21. overclock.py lines 1-645 adds A100 VBIOS 92.00.A0.00.03-specific ROM override, NVML core offset/power controls, GA100 PLL MMIO and a simple memory pattern test until device memory allocation fails. It lacks digest/board binding in the visible code and is not a full HBM address/data/ECC test; its memory allocation can disrupt an occupied inference card. XRAY should not conflate an OC smoke pass with stable unlock.
22. benchmark.py lines 1-396 offers a quick OpenCL FP16/FP32/FP64/INT32, card read/write/copy and PCIe transfer test. It samples power and temperature but measure() lines 319-324 reports only **peak** power and temperature. It lacks the required minimum, average and maximum power envelope, and omits INT4/INT8, tensor/GEMM, per-SM, media, MIG, GDS and long HBM coverage. XRAY's ArchBench/full-report benchmark suite remains broader; an optional short smoke preset could be useful.
22a. hbm_probe.py lines 59-120 adds strict whole-string PCI-address parsing, normalizes eight-digit nvidia-smi domains to sysfs BDFs, and falls back to a sysfs GA100 scan only when nvidia-smi fails or returns no valid address. This fixes a concrete old failure where an nvidia-smi error banner could become a device path. On a multi-card host without an explicit BDF, it chooses the first sorted GA100 and emits a note; XRAY should prefer explicit per-card selection for anything beyond inventory.
23. adaptive.py lines 778-898 adds Hunt: up to 12 exact-card known shots, 60 regular 3D-search shots, then alternating 24 short single-pulse and 36 regular shots; a short shot is delay 0, width 82, pulses 1, t_dip -58, v_restore 780, rest 4s and v_dip 312-354 mV. A source comment attributes this to a 2026-12-19 field report. This does **not** implement the separately reported +50 us / ~196 us single-pulse cluster, nor waveform/VRM/board profile binding. The parameters are empirical starting points with no denominator or reliability estimate. XRAY may add these as a versioned candidate campaign profile, not a universal “fast Goldilocks” rule.
24. gui.py and docs/USER-GUIDE.md / ADVANCED-GUIDE.md introduce Simple and Advanced flows, progress/receipts, preflight, report and recovery guidance. Many UI improvements are reusable design ideas; the technical decisions must remain tied to XRAY's own evidence states. The README claims concurrent multi-card use only with simulated cards (line 77).
25. The release removes old screenshots, old gap analysis docs and cached pyc files and adds packaging metadata. No tracked tests are added. Because source comments refer to absent evidence directories, the source is auditable for **behavior**, not for the alleged physical test outcome.

## Specific contradictions and gates to retain

| Claim or behavior | Current code/evidence | XRAY action |
|---|---|---|
| “The plan reserves recovery and SM tail rows” | service.py ff_policy value-aware branch expressly bypasses global buffer/SM/revert zones; ga100_ff uses strict global suffix | Display both policies and refuse execution on any policy disagreement |
| “A stable full bound dump has 512 trusted rows” | guarded.py marks locked tail untrusted; bound_dump_api drops that label and sets read_stable=true | Preserve row-trust bitmap, require trusted IFF before decoding/planning |
| “Signed batch2 comparison proves recipe” | The public tree has no signed plans, public keys, raw images or journals | Mark as unverified upstream assertion; require artifacts |
| “A100 device identity proves subsequent compute” | ga100_ff itself says live-driver cold-boot compute after SS tuple is unverified | Keep functional validation separate from burn readback |
| “Native ECC/row-remapper is complete” | Public code admits firmware/InfoROM/error containment tests still needed | Keep review-only until isolated cold ECC injection/counters and software-ECC interaction |
| “Current console is a GA100PLN verifier” | No parser/signature verifier in host code | Do not substitute console plan for XRAY's signed native manifest |
| “Quick bench gives full power envelope” | benchmark.py returns peak only | Retain XRAY min/mean/max and watt limit reporting |
| “Newer source means physical proof” | README's one-card claims and internal evidence references have no public attachments | Record claim date and source, not a raised physical confidence |

## Recommended integration order

1. Add source-pinned compatibility fixtures for the new master-plan JSON/group schema, without accepting its eligibility grades. Preserve unknown blocks and row trust when importing.
2. Add independent read-only tests for CFG1 strap interpretation, all six conventional-column masks, ECC/row-remapper dependency, per-field refusal, SS tuple collision states and child-before-parent order. Compare targets against XRAY's candidate planner on identical full 512-row specimens. Report any non-equivalence rather than normalize it away.
3. Add a conditioned Hunt profile and exact-card prior-shot import with waveform/profile provenance, outcome counters, and stop-on-uncertainty. Its empirical constants must be opt-in and board/VRM-specific.
4. Extend XRAY's InfoROM inventory with format-aware offsets 136/140 as **candidate** fields, and a field-level mismatch report; retain raw per-card IFR bytes and hash. No write based on this source alone.
5. Consider BAR resize and quick OpenCL smoke tests only as separately governed maintenance/diagnostic modes. Keep XRAY's full report and ArchBench authoritative for power envelopes and operations.
6. Keep the existing sealed-kernel executor and multi-epoch route goals. Require the missing upstream signed plan, journals, same-die pre/post/cold raw images and electrical evidence before any public “tested” grade is imported.

## Verification performed

- Fetched upstream and inspected full baseline-to-HEAD name/status diff, six new commits and their authored dates.
- Read changed core modules and compared relevant source semantics with XRAY candidate planner, field inventory and docs.
- Confirmed public tracked-tree absence of tests, evidence artifacts and GA100PLN/Ed25519 implementation by tree and source search.
- No live GPU action, fuse command, InfoROM write, BAR resize, firmware flash or benchmark was run in this audit.

## Public XRAY integration status after this audit

The public tree now includes typed `ss_override` compatibility and one-vector
console dump trust rejection, grouped master-plan JSON review bound to a
complete MAIN image and explicit per-row trust, read-only native-column target review with
ECC/remapper dependency, runtime-only CFG1 corroboration, external flat-IFR
provisioning and object-relative identity candidate review, and offline glitch
shot/ledger/history review. Their unit tests check source-format and refusal
behavior; they are not native hardware result artifacts. The separate
[reconciliation](../../docs/UPSTREAM_RECONCILIATION_2026-12-30.md) maps each
implemented boundary. BAR remove/rescan, PLL/OC controls, InfoROM flashing,
live Pico control and userspace OTP execution were not imported. The missing
signed/native evidence and electrically qualified transaction gates remain
open.
