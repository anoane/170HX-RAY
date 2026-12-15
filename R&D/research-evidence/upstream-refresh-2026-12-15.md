<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Fuse and glitch source refresh, 15 December 2026

This is a read-only source audit. The [machine-readable ref check](../../evidence/public/upstream-tip-check-2026-12-15.json) queried all 45 checkable Git references in the 10 December source watch: 40 still match their pinned commits, five have advanced, and none failed to resolve. Three non-CiMP source advances were reviewed in the [12 December audit](upstream-refresh-2026-12-12.md); CiMP was reviewed there through `b0af266` and has advanced once more. The fifth drift is our own Anemone runtime, outside this fuse/glitch scope. The old pins remain historical baselines; an advanced HEAD is not an approval to import coordinates or run an irreversible operation. One historical local-only repository has no reachable public ref.

## Newly advanced default branch

| Source | Last audited HEAD | Current HEAD | Finding |
|---|---|---|---|
| [CiMP](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/commit/0bb83ce38f86039ba4d0a7a1c3584a3e131bd445) | `b0af266c849d65e129e933f3aedfa16c54a12316` | `0bb83ce38f86039ba4d0a7a1c3584a3e131bd445` | One commit changes `docs/CIMP.md`, two media/UI files and their tests. It adds ECC readback checks, older-driver remapped-row CSV support, media-test timing, opt-in hash-checked ffmpeg retrieval, and Stage-2 selection behavior. Its fuse planner, burn writer, firmware, fuse coordinates and burn sequence did not change. |

CiMP now combines `FEATURE_READOUT` at `0x00823814` with per-FBPA unicast ECC-control reads at `0x00900470 + n*0x4000`. The latter offset is independently consistent with the local hbmmon probe and the gpcprobe broadcast address `0x009a0470`. XRAY currently has `FEATURE_READOUT` and the broadcast control read, but lacks these per-FBPA unicast diagnostics. They are a useful **candidate read-only coverage addition**, subject to per-card address and safety review. The two-signal gate does not establish correction, error injection, or safe row-remapper fusing. Native and CMP captures already show why `FEATURE_READOUT` ECC bits alone cannot prove functional ECC: the bits can read one on CMP specimens whose ECC option is zero. See [native A100 comparison](native-a100-primary-dumps-2026-12-12.md).

The new CiMP Stage-2 snapshot loader first deselects groups already at target. If all groups are deselected, it can repopulate changed `PROVEN_GROUPS`; an intentionally empty operator selection therefore needs explicit review after loading. This is UI behavior, not a new burn method.

## Other checked planning, burn and glitch sources

| Area | Exact current HEADs and result |
|---|---|
| Planning and calculation | [ffcalc `30f46ff`](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943), [ga100-ff-tools `594e83d`](https://github.com/kprinssu/ga100-ff-tools/tree/594e83ddd336469aea303d466d0c1d2a1edb2d05), [ga100-fuse-re `74dfb16`](https://github.com/ahnguyen17/ga100-fuse-re/tree/74dfb1666e35d87c9460c99c8d209330700a5aee), [ga100-fuse-db `8e604e8`](https://github.com/honzapatCZ/ga100-fuse-db/tree/8e604e8f1961e61865d1f0ccbd4e4e072988c612), and [JRex gist `0db3baa`](https://gist.github.com/JRex286/0480d2b2b35ad594e57b6543952be307) are unchanged from their last reviewed revisions. No newly published GA100 fuse map or plan semantics were found in this set. |
| Burn and reversible fuse tools | [Pico console `5575e2d`](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c), [scrameta burn tool main `28e49d3`](https://github.com/scrameta/cmp170hx-burn-tool/tree/28e49d3cbae878ab4b15075a6d914bf600408dd0), [iff_apply `41f21d4`](https://github.com/scrameta/iff_apply/tree/41f21d4857c1331923cb58070db970510c865ca0), [Evan Rodgers RIR tool `1c81da2`](https://github.com/evanrodgers/cmp-170hx-rir-burn-util/tree/1c81da28a4b5cb60df420512257887646a126060), and [lixiangwuxian RIR tool `6e58e40`](https://github.com/lixiangwuxian/170hx-rir-tool/tree/6e58e40c4c0fd6ef298c6fb709e3b868bc82e400) have no new default-branch burner logic since the last audit. The lixiangwuxian change is a previously reviewed 10G route documentation clarification. |
| Glitch firmware and control | [Kate `39b7bfe`](https://github.com/kate-land/ga100vfi/tree/39b7bfe), [dalzyu Pico `f342d996`](https://github.com/dalzyu/pico-ga100vfi/tree/f342d996), [Pico console `5575e2d`](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c), and the other pinned Pico/ESP32 controller refs are unchanged. No new waveform setting, sweep strategy or measured Goldilocks distribution was published in these commits. |

The [scrameta Web/TUI branch `d165601`](https://github.com/scrameta/cmp170hx-burn-tool/tree/d1656012f21d3349e99beaf9e971d5fed12b8dc0) is unmerged and divergent. It adds group workflow and cold-verification interface code, but predates a main-branch post-SENSE shadow/gate-summary fix. It is a prototype, not a newer validated burn recipe.

Outside the 45-ref watch, [CMP-Pogo `9924e23`](https://github.com/Sacha-FALL/CMP-Pogo/commit/9924e23fdc899ccd96b241e804029a544d84b989) updates its README with assembly photo/video links and connection guidance, not firmware or timing results. Its linked media have a separate license and were not copied. The checked [everyun translation](https://github.com/everyun/cmp170hx-cn/tree/879454d6cc221e06331708fba9540300c76b1d63) is unchanged. [duggasco/CMP100-210](https://github.com/duggasco/CMP100-210/tree/0e5447b11373e5e16fe0fd6533633194a4559331) concerns GV100 and explicitly does not establish a GA100 `10de:20c2` fuse route. The historical `dstoro/ga100-unlock-tools` and `ggualerz/cmp170hx10g-to-80g` remotes still return repository-not-found; retained local copies remain historical evidence.

## Reconciliation

This refresh yields no new execution-authorized fuse bit, physical burn sequence or validated Goldilocks setting. The only XRAY coverage delta worth implementing now is evidence-graded per-FBPA ECC readback; it must not be used as proof of correction or as permission to burn ECC/remapper bits. Existing unresolved native-field, ordering, SW-IFF and physical-validation questions remain open.
