<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Reference update review — 2026-12-10

This addendum accompanies [repository-refresh-ledger-2026-12-10.md](repository-refresh-ledger-2026-12-10.md). Commit dates are committer dates. A source change or passing offline test is evidence of an implementation, not evidence that an irreversible operation is physically safe or that a feature works.

## Priority findings

1. **CiMP ECC/remapper dependency contradicts current ffcalc's column planner.** CiMP `6c58aca70456092f92300653a72050bb2a1f7f43` (2026-12-08) refuses `col_row_remap` on dies with row 6/7 bit 29 (`OPT_ECC_EN_CONTROL`) set; on bit-29-clear dies it requires bit 28 (`OPT_ECC_EN`) already set on both rows or selected in the same plan. See `darkmaniac7-cmp170hx-8gb-vfi-tools-current` fetched `origin/main`, `tools/burn/ffcheck.py:663-684`. Its `docs/FUSES.md:364-377` cites one converted `(1,1)` die whose remapper burn reportedly made runtime ECC fail with GSP Booter `0x57`. No raw same-die captures are included in this source review, so this is a reported adverse outcome and a prudent planning gate, not a population-wide law. New ffcalc `30f46ff663fe6d631a70b42d0399926aab06b943` (2026-12-07) offers row-remapper writes without that prerequisite (`ffcalc/columnfuses.py:127-143`). No write eligibility should be inferred from ffcalc's `ready` state alone.
2. **ffcalc now derives per-GPC RECONFIG FF bytes.** Between pinned `2a438ba1a09ea310453a2f92233aabcc57a1c7e8` (2026-12-01) and `30f46ff` (2026-12-07), ffcalc added Chain-1 block 24 high byte through block 28 low byte, one byte per GPC (`ffcalc/optionmap.py:28-74,101-125`). `ffcalc/reconfig.py:3-60,117-193,202-265` compares replayed FF byte, `0x820788+4*gpc` readout, status, defect and override terms and preserves unrelated bits in a block. The source itself says GPC0/1/2/6 are stride extrapolations from a few observed GPC positions (`ffcalc/optionmap.py:30-55`), while examples of two converted dies and one local die supply correlation. Code must retain an evidence stage for this theory; no verified OTP claim follows. Its `reconfig.py:110-114,160-162` defaults absent defect words to zero, so a decoder or planner using this approach must require complete defect reads or fail closed.
3. **ffcalc still assumes factory FF/IFF boundary for planning.** It hard-codes FF 222–487 and IFF 488–507 (`ffcalc/optionmap.py:5-12`); `ffcalc/ffrows.py:67-86` calls only that region complete, and `ffcalc/generate.py:442-452` allocates to row 487. Its `ffcalc/ffmacro.py:437-447` decodes the live IFF register but that value does not bound plan allocation. This is incompatible with a specimen whose IFF starts at 484. It also contradicts its own English burning guide: `docs/BURNING_en.md:161,191` still says direct columns are blocked and FP64 only volatile, while `:291-310` and the new code offer executable `--column` paths.
4. **New ffcalc column writes remain experimental.** Commit `1ebb87775a3c9fe444214426b7be4af306648a5b` (2026-12-07) adds row 6/7 bit 27 FP64 control, row 6/7 bit 28 ECC enable, row 48/49 bit 5 remapper (`ffcalc/columnfuses.py:127-143`). It denies bit 29 and defect rows (`:36-45,147-166`) and emits sequential one-bit deltas (`:330-367`). The author says this repo has burned none of these three (`:55-71`). Its writer has re-read/armed/readback checks but no durable journal (`ffcalc/ffmacro.py:336-434`), and the timeout path performs one more `FUSECTRL` read while telling the operator to stop BAR0 reads (`:416-421`). The static row-remapper prerequisite gap in item 1 remains.
5. **CiMP SYS_PIPE bug fix aligns with XRAY's target.** Commit `50adab8d4f1b15a63235be73fe2deabcb1b3cfcb` (2026-12-06) removes GPC_DISABLE from the SYS_PIPE target. `tools/burn/ffcheck.py:1331-1347,1640-1642` now targets only `OPT_SYS_PIPE_DEFECTIVE` and refuses a final nondefective primary SYS_PIPE0 disable; regression `tests/test_syspipe_gpc0.py:1-7,211-222,264-277`. XRAY already targets its live SYS_PIPE defect mask (`tools/170hx_candidate_plan.py:1904,1986,2614-2655`), so no semantic change is needed there.
6. **CiMP adds read-only physical HBM stack topology and memtest workflow.** Commit `50adab8` introduces `tools/mem/hbm_topo.py:22-45,88-124,168-290`: six named sites, two FBPs per site, separate active/defective/harvested states, `PARTIAL_STACK` for mixed pairs, 4/8 GiB per FBP, cross-checks against FBPA/FBIO/ROP_L2, and an overall 64/80/96 GiB mathematical ceiling. The site-to-FBP pairing is a board-map claim to cross-check against independent board evidence. Its `unlock_eligible_80g` flag is defined only for exactly ten healthy FBPs (`:280`); that flag is not a full 96 GiB execution plan. New memory tests are offline-proven in `tests/test_mem_run_topo.py`, not proof of a card's unburned HBM health.
7. **New converted-A100 software paths are relevant to post-conversion planning.** `sayhellotojungle/a100-unlock-lite` HEAD `956e249353ba1e2299c5bbfe033c70c7deada2dd` (2026-12-03) reports two converted 20b5 cards, volatile `SM_RECONFIG_OVR 0x820a40+4*gpc`, 122 SM observed, SS0/SS1/ECC/P2P register readback, and HBM PLL 1728 MHz (`README.md:22-46`; `kernel/a100_unlock/registers.h:200-203,244-246`; `recipes.c:97-100,160-169`). Its `docs/VALIDATION.md:20-41` explicitly leaves FP64 throughput, P2P traffic and ECC correction unverified. `sayhellotojungle/cmpunlocker` HEAD `cec3596d8a12` (2026-12-09; 18 commits since local pinned `8b6c556fedaa`) adds a 20b5 path that keeps CMP-only geometry and PCIe straps separate from shared privilege/SS/ECC/P2P (`docs/A100.md:23-64,66-113,147-187`); its own docs say this integrated path has not run on a card (`:189-235`). Do not combine these two different validation levels.
8. **scrameta burn-tool is a useful offline safety model with a conflicting usage report.** `scrameta/cmp170hx-burn-tool` HEAD `28e49d3cbae878ab4b15075a6d914bf600408dd0` (2026-11-28) states it has never burned real hardware and all tests are synthetic (`README.md:3-12`). The 2026-12-02 Discord statement attributed to its author, “Worked on my 8GB and 10GB,” is linked by the current [CMP Wiki Tools page](https://cmp.wiki/wiki/Tools) to [this Discord message](https://discord.com/channels/1518634379604136178/1518695289278566450/1577742867496173709), but is absent from the local Discord export and inaccessible without Discord login here. The contradiction is unresolved; the sentence may refer to another tool. Its mandatory sacrificial no-op FF row (`README.md:11,18-25`; `vfi_burn/ffrecord.py:825-855`) conflicts with XRAY's no-canary policy. It does read live IFF_RECORD and tightens a conservative row-486 maximum (`vfi_burn/ga100.py:990-1000,1042-1049`), unlike ffcalc's fixed-only allocator. The offline suite passed 236 tests here; this does not promote hardware confidence.
9. **scrameta cmpunlocker_fused added sensor and power-management work, no new fuse coordinates.** Pinned `8d28f2f88abd` (2026-12-02) → `d3dad998c85fe7e253ab15c176bd51a3a86916f4` (2026-12-05): Linux hwmon core/HBM/max channels, 250 ms cache, 30 s idle polling release (`driver/patches/hwmon-temp.patch:40-59,88-145`), runtime HBM governor controls and OGKM lock fix. These are driver observations and operational ideas, not OTP evidence.
10. **New portz3r0 console work is primarily telemetry and UI.** Pinned `2a07acca7217` (2026-12-02) → `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` (2026-12-06): `a3b8882` adds no-dip/sentinel/controller-off/per-boot shot rules, `b2d704a` adds timing telemetry and passive BAR0 snapshot, `5575e2d` documents CiMP gap/port plan. Earlier Dec3 commits correct GA100 chipid to bits 31:24, treat TPC word as remove-only mask, and label one-dead-FBP HBM sites degraded. No newly established fuse coordinate follows from those UI changes.

## CiMP `ac5d30e` follow-up: useful changes and retained conflicts

The December 4 local snapshot `6cd5807` was fast-forwarded to the same
`ac5d30e` that was already pinned by the remote inventory. The eight
intervening commits, dated December 6–9 in the source's `-06:00` zone,
include a SHA-pinned `memtest_vulkan` runner and six-site FBP view (`50adab8`,
`tools/mem/mem_runner.py`, `tools/mem/hbm_topo.py`), Observer v2 and cold-state
guards (`71746ce`, `9c7ffca`, `da8c924`), faster shot/hunt and opt-in
telemetry paths (`5e04759`, `4d4824b`, `ac5d30e`), and the `(1,1)`
ECC/remapper refusal (`6c58aca`). The final trough-hunter commit corrects
timing sweep and pruning logic in `tools/hunter/trough_hunter.py`; no
controlled same-card hit-rate comparison is in the checked tree. CiMP has a
functional optical-flow test path in `tools/cimp/cimp_media.py`; XRAY's
current OFA report remains an API query and must not be called functional
parity. The media test's PCI power/control and COMMAND wake plus HBM sweep
are state-changing diagnostics, not a fully passive read level.

The following implementation/documentation distinctions remain important:

1. `docs/FUSES.md:392–395` instructs skipping all-ones FF words, but
   `tools/burn/ffcheck.py:168–179` stops on any nonzero bit-5 word, including
   `0xffffffff`. XRAY must retain its own producer-specific boundary rules.
2. `docs/FUSES.md:403–409` describes using the live IFF start and power-off
   replanning after a partial stop. The burner check in
   `tools/burn/ffcheck.py:1141–1150` accepts only stock start 488 and a blank
   row 487, and `tools/burn/vfi_burn.py:670–715,849–870` warns that a
   partially taken row must not be cold-booted without an owner decision.
   Neither prose sentence is a portable recovery rule.
3. `docs/HBM_BAD_BLOCKS.md:337` calls one clean five-minute run “cleared for
   production”; `tools/mem/mem_runner.py:1674–1791` checks process success,
   reported capacity, counters and bounded logs. It does not prove complete
   address coverage, long stability or repeated cold boot.
4. `tools/mem/hbm_topo.py:22–30` encodes a six-site board pairing without raw
   per-site mapping artifacts in the checked repo; `:317–326` defaults to
   eight GiB per FBP if DEVIDA is absent or not `0x2082`. An unknown SKU
   can therefore receive a misleading 80/96-GiB topology projection.
5. `tools/cimp/cimp_observer.py:2127–2169` allows snapshot-only “matched”
   labels when plan/reference die IDs are absent. A visual match is neither
   an authenticated journal event nor proof that a burn happened.
6. `tools/cimp/cimp_a100.py:1513–1524` classifies every `20b5` BAR1 below
   100 GiB as recovery mode and at/above 100 GiB as active. Reported reduced
   BAR1 use contradicts that as a universal firmware-state classifier;
   physical BAR assignment and driver/firmware status need separate checks.
7. `tools/burn/vfi_burn.py:717–749` records journal fsync failures but
   continues the session before returning fault, and `:1109–1116` still
   opens userspace `resource0`. These do not provide XRAY's required
   durable journal-before-command or kernel-owned exclusive transaction.

CiMP's README reports eight converted cards and functional media/ECC. This
audit did not find the full raw same-die pre/post/cold images, transaction
journals and injection/workload artifacts needed to independently reproduce
that result. Treat it as the author's report, not a verified population-wide
recipe or a reason to promote XRAY's irreversible gates.

## Additional Wiki-linked source triage

- `honzapatCZ/ga100-fuse-db` HEAD `8e604e8f1961e61865d1f0ccbd4e4e072988c612` (2026-11-30) is a useful evidence catalog, not a newer physical experiment. Its own index pins older ffcalc `8242bfef` and CiMP `f422f80` (`docs/SOURCES.md:7-22`). Data release 0.2.0 contains 311 YAML entities, 48 fields, 125 claims and 50 registers; physical ECC and FP64 control polarity are unresolved, and the remapper coordinate is reported without a functional guarantee (`docs/COVERAGE.md:1-23`; `data/architectures/ga100/claims/ga100.claim.ecc.row7.yaml:1-26`, `ga100.claim.sm_speed_select_dp_control.row6.yaml:1-27`, `ga100.claim.remapper.row48.yaml:1-25`). Its typed report is explicitly `executable:false` and all generated candidates are `manual_review` (`src/domain/planner.ts:4-7`). Its lineage and independent-evidence counting are worth comparing (`src/domain/evidence.ts:4-31`), but old confidence labels should not override newer direct evidence.
- `givisok/cmp-170hx-driver-fuse` HEAD `5a0899fd2fc8f8622f98925f9aa55452db58618b` (2026-12-01) is primarily a host/kernel/driver maintenance fork with BAR sizing and PCIe work. Initial file/commit inventory found no new GA100 fuse coordinate; a full driver audit is outside this focused refresh.
- `IDmedia/cmp170hx-unlock-driver` HEAD `870d7391806e5735dc8fcc24a83cb32c1b107915` (2026-11-08) packages the unlock driver for Unraid and records a boot unlock marker. Initial inventory found no new GA100 fuse coordinate.
- `darkmaniac7/cmp170hx-10gb-pcie-gen4` HEAD `33d7341cfc03d5845deb8058f8a6499b84d438b1` (2026-11-25) focuses on a volatile 10 GB Gen3/Gen4 route (`patches/`, `tools/cmp_gen4_e1.py`) and does not add a new irreversible fuse map.
- Scope: the dated ledger is a mechanical origin-tip discovery inventory for all 57 Git trees visited. This review is a **targeted detailed audit** of material tip changes and newly surfaced fuse sources. It is not a line-by-line validation of every item in the Wiki's wider linked-root universe. Unvisited links need explicit discovery status; they should not be called analyzed or reconciled.

## Audit boundaries

- `JRex286` gist, `kprinssu/ga100-ff-tools`, `matstatman/gpcprobe`, `hbmmon`, `repeaterdroid`, `ga100-fuse-re`, Kate's current `ga100vfi`, dalzyu's `pico-ga100vfi`, and the other unchanged checkouts show no fetched tip movement in the ledger. Absence of new Git commits is not a claim that their older assertions are correct.
- `170hx-rir-tool` local HEAD and origin/main have diverged histories (`03a612a` vs `6e58e40`, origin tip 2026-11-29); its C source has no diff between the trees, only documentation changed. Preserve both snapshots.
- The old `ggualerz/cmp170hx10g-to-80g` remote returned “Repository not found”; the local checkout remains readable as historical evidence.
- Local target tests run: ffcalc `tests.test_columnfuses`, `test_reconfig`, `test_unnamed` = 109 passed, 1 skipped; CiMP `test_syspipe_gpc0` = 4 passed and `test_mem_run_topo` = 49 passed; scrameta burn-tool test discovery = 236 passed. All are offline tests and cannot validate pulse physics, cold persistence or feature performance.
