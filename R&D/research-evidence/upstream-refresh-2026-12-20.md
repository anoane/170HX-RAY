<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Public upstream source refresh, 20 December 2026

This is a read-only source audit. The [broad exact-ref result](../../evidence/public/upstream-tip-check-2026-12-20-before-refresh.json) queried all 45 public Git refs carried by the December 10 watch: 39 still matched, six advanced, and zero queries failed. The [priority check](../../evidence/public/upstream-priority-check-2026-12-20-before-refresh.json) found one change among nine refs. A source change or passing synthetic test is not a physical feature proof or fuse-write authorization. One historical checkout remains local-only and was not remotely checked.

The December 20 watch pins the **observed remote tips**. Its 57 checkout aliases preserve their original December 10 `ledger_remote_commit` values. In the broad manifest each ref has both `baseline_commit` and current `commit`; the former is not presented as the content of a freshly updated local checkout. The previous [source ledger](repository-refresh-ledger-2026-12-10.md) and dated check results retain the older baseline.

A second [45-ref check](../../evidence/public/upstream-tip-check-2026-12-20-after-refresh.json) and [nine-ref check](../../evidence/public/upstream-priority-check-2026-12-20-after-refresh.json) against the refreshed pins both returned `NO_CHANGE` with zero remote errors. This verifies the tip inventory at that observation, not future ref stability.

## Relevant changes and disposition

| Source | Reviewed delta | XRAY disposition |
|---|---|---|
| [CiMP `ac5d30e` → `d7a2332`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/compare/ac5d30e912cceeda93278911acbbc1ca9b7b99c1...d7a2332a3aed758a2ead17917e49835702b8bd93) | The December 14 hunter change adds first-shot trap tallying, conditioning, inferred overlap, short-dip candidates, and poisoned-cell pruning. The December 16 burn change adds a same-plan Green+Yellow+Red+A100 option, `BurnAll`, and an ECC/remapper dependency guard. The tip itself edits Allspark prose. | Preserve source-tested counting/format ideas, recheck native-plan import, and record the guard as a conservative policy candidate. Do not copy timing defaults or grant irreversible authority. |
| [CiMP burn order](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/tools/burn/vfi_burn.py#L913-L1026) | Executable path orders non-Red FF, columns, pure-Red FF, with DEVIDA last. [Planner](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/tools/cimp/cimp_plan.py#L9307-L9319) can accept Green prerequisites in the same plan. | Same-plan target inclusion does not establish a cold-boot checkpoint or physical safety. XRAY's multi-epoch cold rebase remains the conservative route. |
| [CiMP ECC/remapper check](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/tools/burn/ffcheck.py#L663-L683) | Refuses row-remapper columns if ECC control bit 29 is set in either redundant row, and requires ECC-enable bit 28 on both rows already or in the same plan. The [source explanation](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/docs/FUSES.md#L350-L377) is a one-die adverse report without retained isolated native captures. | XRAY's ECC/remapper columns stay review-only. A readout or same-plan bit 28 is not a demonstrated correction test, and a combined burn cannot prove ECC before remapper programming. |
| [CiMP hunter](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/tools/hunter/goldilocks_hunt.py#L1061-L1083) | Separates an uncounted first boot shot from later parked shots. Its shallow conditioning shot is a real voltage operation; [overlap inference](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/tools/hunter/adaptive_sampler.py#L230-L278) is software-derived when rail/reset edges are not measured. | XRAY's existing offline first-shot auditor already separates per-boot shots and conditioning; the strict campaign transcript still lacks these fields. Future native adaptation needs explicit measured/inferred labels and separate denominators. No default parameter tuple is imported. |
| [CiMP Allspark prose](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/docs/ALLSPARK.md) | The documentation-only tip adds broader survey, SW-IFF, ECC, Magic_D, SR-IOV and NVLink claims without corresponding new raw cohort/transaction artifacts in that commit. | Keep these as claims or test hypotheses; earlier evidence grading of the alleged 6,071-card survey and one-die volatile behavior stands. |
| [CMP-Pogo `130f8ce`](https://github.com/Sacha-FALL/CMP-Pogo/compare/1e8338539817a1b0c2e3a6d57f28059d9f07a5c6...130f8ce248258e998649dd8c8a1c7d714f94bf4d) | README-only fixture assembly, alignment, contact, ground and optional NVVDD monitor guidance. No changed timing code, rail traces or success-rate data. | Record the fixture and sensing checklist as an instrumentation idea. Do not copy CC BY-NC-ND assets into AGPL XRAY or claim a measured speedup. |
| [IDmedia driver `870d961`](https://github.com/IDmedia/cmp170hx-unlock-driver/commit/870d9619831ec0260a9b18d97ef70a29a27f5e67), [givisok driver `e907011`](https://github.com/givisok/cmp-170hx-driver-fuse/commit/e907011fb4d5197ae69ead759f8c5a20ad0b953d), [Anemone `56d8166`](https://github.com/anoane/anemone/commit/56d8166da31a260435632e25e61cf420bd99e060) | CI/release workflow and inference-runtime changes, not new GA100 fuse or glitch coordinates. | Refresh source pins only. |
| [a100-unlock-lite `8ba9301`](https://github.com/sayhellotojungle/a100-unlock-lite/commit/8ba9301b4943b3a30178e84bb289bbd93ef23941) | Adds native `20c2/2082` volatile memory configurations: 10-GB to 40 GiB, 8-GB to 64 GiB, and burned 8-GB to 80 GiB. Auto-80 depends on observed partition count; an explicit 80 request on eight partitions only warns. PCIe Gen4 ladder is applied after RM initialization. A new P2P microtest checks only three destination words for one direction. | Useful post-burn/volatile route and test ideas. An explicit size request, register readback, or short P2P copy is not memory health, trained-link bandwidth, ECC correction or independent physical validation. Do not infer an 80-GiB fuse ceiling from the override menu. |
| [cmpunlocker `6576212`](https://github.com/sayhellotojungle/cmpunlocker/compare/cec3596d8a124c084f055b5d675329e46dff78cd...65762126633a679d14e98244feda363fc95afe8f) | HBM idle-governor telemetry changes: transition logging defaults off, distinct refusal reasons and slow transitions are counted. No changed fuse, RIR, SW-IFF, plan or PCIe writer. | Pin refresh only; keep runtime power-state telemetry distinct from fuse-state evidence. |

The unchanged checked refs include ffcalc `30f46ff`, portz3r0 console `5575e2d`, Dalzyu Pico `f342d99`, Kate's current GA100VFI `39b7bfe`, ga100-ff-tools `594e83d`, gpcprobe `c68e7fc`, scrameta burn-tool `28e49d3`, scrameta cmpunlocker_fused `d3dad99`, and the JRex gist `0db3baa`. A separate exact-ref check found repeaterdroid's HBM/VRM/InfoROM repository still at `b6c2b16`, ArchBench still at XRAY's locked submodule commit `4bf8a70`, and the two tehroot SM-health gists unchanged. Their absence from the 45-ref legacy inventory is explicit; it does not mean they were not checked.

### Native CiMP differential and limits

An offline synthetic current-CiMP plan combining Green, Yellow, Red, A100 identity and columns produced 21 FF records and six column entries. XRAY imported the bytes at `B0/B1/B3`; supplying a separately reconstructed complete 512-row post image also yielded `B4`. Both tools' offline work can agree on the physical bytes without proving the target effects. XRAY marked the import non-executable. In two mutations, current CiMP refused remapper-only because ECC bit 28 was absent or control bit 29 was set, while XRAY's physical replay accepted the rows. XRAY now reports `cimp_d7a2332_column_policy_compatible=false` and the precise reason without deleting older source bytes or changing `B3/B4` semantics. This is **99% confidence in the source-code policy comparison**, **0% ECC/remapper functional proof**.

Another label mutation is still a known parity gap: replacing a CiMP FF `fields` name with an unrelated string is rejected by [CiMP's checker](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/tools/burn/ffcheck.py#L1557-L1591), but XRAY retains it at physical `B3` with `producer_targets_verified=false` and `native_producer_policy_verified=false`. This is a declared **producer-label validation gap**, not an execution path. Full source-policy parity would require independent per-record field-mask reconstruction; do not describe the current importer as an authoritative CiMP plan validator.

## Priority ref pins used by the nine-ref watch

| URL | Ref | Current exact commit |
|---|---|
| `https://github.com/sayhellotojungle/cmp170hx-ffcalc.git` | `HEAD` | `30f46ff663fe6d631a70b42d0399926aab06b943` |
| `https://github.com/dalzyu/pico-ga100vfi.git` | `HEAD` | `f342d996c02b63a09430febb7a725c271ef13591` |
| `https://github.com/portz3r0/pico-ga100vfi-console.git` | `HEAD` | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` |
| `https://gist.github.com/0480d2b2b35ad594e57b6543952be307.git` | `HEAD` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` |
| `https://github.com/scrameta/cmpunlocker_fused.git` | `HEAD` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` |
| `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` | `HEAD` | `d7a2332a3aed758a2ead17917e49835702b8bd93` |
| `https://github.com/kprinssu/ga100-ff-tools.git` | `HEAD` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| `https://github.com/matstatman/gpcprobe.git` | `HEAD` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` |
| `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` |

## Complete tracked exact-ref inventory

This table is the observed December 20 remote-tip inventory. The source-watch manifest also retains the December 10 baseline for each row and all 57 historical checkout aliases. “Unchanged” compares with that baseline; it does not certify unchanged code semantics on every intervening date.

| ID | URL | Ref | Current commit | Since December 10 baseline |
|---|---|---|---|---|
| `git-001` | `https://gist.github.com/0480d2b2b35ad594e57b6543952be307.git` | `refs/heads/main` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` | unchanged |
| `git-002` | `https://github.com/0xSojalSec/gpu-unlock.git` | `refs/heads/main` | `af28cbbfd3d922a659227ecfb7369adfd924cf03` | unchanged |
| `git-003` | `https://github.com/abobasixseven/unlock-cmp-170hx.git` | `refs/heads/main` | `b013a187eff60296aaa3fd0dc60a2b3db1227f3d` | unchanged |
| `git-004` | `https://github.com/ahnguyen17/ga100-fuse-re.git` | `refs/heads/main` | `74dfb1666e35d87c9460c99c8d209330700a5aee` | unchanged |
| `git-005` | `https://github.com/allover326/deepseek-v4-cmp170hx.git` | `refs/heads/main` | `3dd2d8817e7deae00d998edde0d227e7254ea71e` | unchanged |
| `git-006` | `https://github.com/amoghmunikote/cmpunlocker.git` | `refs/heads/master` | `2c7e2ecd7944e791fec040d2680036beb4a9327b` | unchanged |
| `git-007` | `https://github.com/anoane/anemone.git` | `refs/heads/main` | `56d8166da31a260435632e25e61cf420bd99e060` | advanced |
| `git-008` | `https://github.com/anoane/cmp-thermal.git` | `refs/heads/main` | `3c2165d5d84b868ef5f26f5ad8b31bf3b7fc8778` | unchanged |
| `git-009` | `https://github.com/cachenetics/170tune.git` | `refs/heads/main` | `5eb4775063b6cc055607ee5affecd210b13f0156` | unchanged |
| `git-010` | `https://github.com/clee/pico-ga100vfi.git` | `refs/heads/main` | `edf09627812b1f1063cdd295a104c49a842efb16` | unchanged |
| `git-011` | `https://github.com/clee/pico-ga100vfi.git` | `refs/heads/port/rp2040-kb2040` | `1fe92d290150ef545ee2a93762759ff7091a0a42` | unchanged |
| `git-012` | `https://github.com/Consensus-Protocol/cmp170hx.git` | `refs/heads/main` | `d923a25fb2ecb6ee3d62654983f453194b66485f` | unchanged |
| `git-013` | `https://github.com/Consensus-Protocol/cmp170hx.wiki.git` | `refs/heads/master` | `2b7e527ab047704d09d8e43be89e42a662a515fe` | unchanged |
| `git-014` | `https://github.com/d3dx9/cmpunlocker.git` | `refs/heads/master` | `9ed7d31c2f56ddc17078477ed282fce70883f5c0` | unchanged |
| `git-015` | `https://github.com/dalzyu/pico-ga100vfi.git` | `refs/heads/main` | `f342d996c02b63a09430febb7a725c271ef13591` | unchanged |
| `git-016` | `https://github.com/darkmaniac7/cmp170hx-10gb-pcie-gen4.git` | `refs/heads/main` | `33d7341cfc03d5845deb8058f8a6499b84d438b1` | unchanged |
| `git-017` | `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` | `refs/heads/main` | `d7a2332a3aed758a2ead17917e49835702b8bd93` | advanced |
| `git-018` | `https://github.com/dev-boz/cmp170hx-testsuite.git` | `refs/heads/main` | `c86cf87352e6f820cadb35338525e492da58863a` | unchanged |
| `git-019` | `https://github.com/envytools/envytools.git` | `refs/heads/master` | `f102b82381f3f11cee113d16374c87091db039d9` | unchanged |
| `git-020` | `https://github.com/EthanZhangCN/cmp170hx-final-crack.git` | `refs/heads/main` | `feb61e250b357cae5acd424a6685b2f27c1e806a` | unchanged |
| `git-021` | `https://github.com/evanrodgers/cmp-170hx-rir-burn-util.git` | `refs/heads/main` | `1c81da28a4b5cb60df420512257887646a126060` | unchanged |
| `git-022` | `https://github.com/givisok/cmp-170hx-driver-fuse.git` | `refs/heads/main` | `e907011fb4d5197ae69ead759f8c5a20ad0b953d` | advanced |
| `git-023` | `https://github.com/honzapatCZ/ga100-fuse-db.git` | `refs/heads/master` | `8e604e8f1961e61865d1f0ccbd4e4e072988c612` | unchanged |
| `git-024` | `https://github.com/IDmedia/cmp170hx-unlock-driver.git` | `refs/heads/main` | `870d9619831ec0260a9b18d97ef70a29a27f5e67` | advanced |
| `git-025` | `https://github.com/JosiahWhite/rp2040-glitch-tool.git` | `refs/heads/master` | `09f26ef2021dcc65792ff0bc074b07f55e3f378e` | unchanged |
| `git-026` | `https://github.com/kate-land/ga100vfi.git` | `refs/heads/main` | `39b7bfe5a148731d90a052b13cad6d69188c59bf` | unchanged |
| `git-027` | `https://github.com/kprinssu/ga100-ff-tools.git` | `refs/heads/main` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` | unchanged |
| `git-028` | `https://github.com/lixiangwuxian/170hx-rir-tool.git` | `refs/heads/main` | `6e58e40c4c0fd6ef298c6fb709e3b868bc82e400` | unchanged |
| `git-029` | `https://github.com/lixiangwuxian/170hx_tips.git` | `refs/heads/main` | `0d30567c012d0b03b0bb1e003a5b64dc68f0d740` | unchanged |
| `git-030` | `https://github.com/mamutou/dsv41-170hx-strata.git` | `refs/heads/main` | `e1726abc495385533256ac5df7d1068bcbb57749` | unchanged |
| `git-031` | `https://github.com/matstatman/gpcprobe.git` | `refs/heads/master` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` | unchanged |
| `git-032` | `https://github.com/matstatman/hbmmon.git` | `refs/heads/master` | `59735878cd99f80be185f3449856bdb09bb56f63` | unchanged |
| `git-033` | `https://github.com/PixelML/club-170hx.git` | `refs/heads/main` | `2ba2dacf07392b5dfce799f2a0b8ae08f91e762d` | unchanged |
| `git-034` | `https://github.com/portz3r0/pico-ga100vfi-console.git` | `refs/heads/main` | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` | unchanged |
| `git-035` | `https://github.com/repeaterdroid/cmp170hx-mig-nvdec-nvjpg-ofa-unlock.git` | `refs/heads/main` | `e3826fee39583f1e8f03ef97c1914f3631f1c005` | unchanged |
| `git-036` | `https://github.com/sayhellotojungle/a100-unlock-lite.git` | `refs/heads/main` | `8ba9301b4943b3a30178e84bb289bbd93ef23941` | advanced |
| `git-037` | `https://github.com/sayhellotojungle/cmp170hx-ffcalc.git` | `refs/heads/master` | `30f46ff663fe6d631a70b42d0399926aab06b943` | unchanged |
| `git-038` | `https://github.com/sayhellotojungle/cmpunlocker.git` | `refs/heads/master` | `65762126633a679d14e98244feda363fc95afe8f` | advanced |
| `git-039` | `https://github.com/sayhellotojungle/esp32-ga100vfi.git` | `refs/heads/master` | `b318485cba9e33905cc966814621c565f88f3f53` | unchanged |
| `git-040` | `https://github.com/scrameta/cmp170hx-burn-tool.git` | `refs/heads/main` | `28e49d3cbae878ab4b15075a6d914bf600408dd0` | unchanged |
| `git-041` | `https://github.com/scrameta/cmpunlocker_fused.git` | `refs/heads/master` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` | unchanged |
| `git-042` | `https://github.com/snailbrainx/inkling-2-mini-sm80.git` | `refs/heads/main` | `bb08511e819f8767543646f05233174948e3f96e` | unchanged |
| `git-043` | `https://github.com/vektorprime/working_ds4_speed.git` | `refs/heads/master` | `c8a6858990e003463e530c27e109f69ed1435e7d` | unchanged |
| `git-044` | `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` | unchanged |
| `git-045` | `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/main` | `7eb51bccae0a0b7e599e084d971170e9a1e82d0c` | unchanged |

The exact-ref query result is a Git observation only. It does not assert that the local research checkouts have all been fast-forwarded, that off-branch commits were exhausted, or that a public project's physical claims were independently reproduced.
