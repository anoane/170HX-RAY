<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Broad upstream refresh, 2026-12-26

45 exact refs checked: 41 current, four advanced, zero remote errors. The nine-priority check found only CiMP advanced. This is a remote ref observation, not physical validation or execution authorization. The pre-refresh machine reports are `upstream-tip-check-2026-12-26-before-refresh.json` and `upstream-priority-check-2026-12-26-before-refresh.json`.

## Changed non-CiMP sources

| Repository | Dec 20 pin | Dec 26 observed HEAD | Latest commit date |
|---|---|---|---|
| [anoane/anemone](https://github.com/anoane/anemone) | `56d8166da31a260435632e25e61cf420bd99e060` | `3790476a340b559de921315be6abbaa222224166` | 2026-12-24 |
| [givisok/cmp-170hx-driver-fuse](https://github.com/givisok/cmp-170hx-driver-fuse) | `e907011fb4d5197ae69ead759f8c5a20ad0b953d` | `b9e6cab94356f7f52717a43ae21f82fe5ed3031c` | 2026-12-24 |
| [IDmedia/cmp170hx-unlock-driver](https://github.com/IDmedia/cmp170hx-unlock-driver) | `870d9619831ec0260a9b18d97ef70a29a27f5e67` | `459063e3416b2bbf32387e0b882228bdb8570e38` | 2026-12-21 |

Each changed non-CiMP source was cloned into a separate dated directory under `research-sources/`, preserving the old checkouts. CiMP and glitch details are audited separately.

## givisok: new BAR1 source mapping and P2P report

Four commits since the pin: `60b7f82` (Dec 20, failed static-BAR1 trial), `177ccff` (Dec 20, early 128-GiB BAR1 quirk), `16c0155` (Dec 24, records successful Dec 20 three-card trial and adds scripts), `b9e6cab` (Dec 24, README follows current rig). No new OTP coordinates, VRM mapping or InfoROM format was added in this delta. The module parameter `cmp_p2p` forces PCIe read/write capability statuses for 20c2/2082 only; it is not a fuse edit.

The new patch is [kernel/9902-pci-quirk-cmp170hx-rebar-early-128g.patch](https://github.com/givisok/cmp-170hx-driver-fuse/blob/b9e6cab94356f7f52717a43ae21f82fe5ed3031c/kernel/9902-pci-quirk-cmp170hx-rebar-early-128g.patch), lines 20–25 and 49–63:

| Source name | BAR0 address | Source interpretation | 128-GiB tuple | Confidence |
|---|---|---|---|---|
| CYA_RESIZE_BAR1 | `0x88724` | bits 4:0 log2 MiB size, bit 5 write enable | `0x31` | 90%, exact community patch and consistent arithmetic; no new local readback |
| BAR1_CONFIG | `0x88dcc` | bits 3:0 size code, CYA size minus 6, bit 31 overwrite | `0x8000000b` | 90%, same limitation |
| REBAR capability BAR1 | `0x88bbc` | capability bit N+4 for size 2^N MiB | bit 21 advertises 128 GiB | 90%, exact source; capability placement remains device layout specific |
| REBAR control BAR1 | `0x88bc0` | bits 13:8 size code | 17 | 90%, exact source and arithmetic |

These are new-to-this-refresh PCIe configuration mappings, not discoveries of fuse bits or VRM fields. The 32/64/128-GiB triples are CYA `0x2f/0x30/0x31`, CFG `0x80000009/0x8000000a/0x8000000b`, REBAR size `15/16/17`.

[p2p-trial/RESULT.md](https://github.com/givisok/cmp-170hx-driver-fuse/blob/b9e6cab94356f7f52717a43ae21f82fe5ed3031c/p2p-trial/RESULT.md) lines 44–57 report capability=true but a failed peer-copy comparison when caps were forced without static BAR1. Lines 78–90 report a three-card cold-boot Gen3 x16 setup with 128-GiB BAR1 and 256-MiB copies over all six ordered pairs, 30 iterations, every copy MATCH, 10.2–13.2 GB/s. This is an author report with scripts and narrative; no raw output bundle, exact capture hashes, peer route trace or independently reproduced machine evidence is retained in this revision. Source report confidence 60%; exact code presence 95%; transfer correctness on arbitrary boards remains unqualified.

`p2p-bw.py:25–44` compares all elements after the timed copy loop, stronger than spot checks. It does not sample the power envelope, prove every timed iteration separately, distinguish direct P2P from every possible runtime fallback, or stress all VRAM address ranges. It ignores failed enable return codes when building the pair list (`:18–19`). There is no new NVLink fuse evidence.

Contradictions/defects to retain:

- `RESULT.md:68` says 3×128G≈768G; the sum is 384 GiB before bridge alignment/headroom. The patch header correctly says at least 384 GiB.
- `kernel/KERNEL-128G-PLAN.md:58–61` still says trial not started, conflicting with the later outcome report.
- `0016-p2p-caps-force.patch` comments still say 64G static BAR1, despite the 80-GiB firmware endpoint and reported 128-GiB trial.
- `host/nvidia-load-hook:17–20` gates on a kernel name substring, not actual aperture readback or a driver hash. A name match cannot prove BAR1 coverage.
- The early quirk writes vendor CYA/CFG before checking advertised capability (`:111–126`); on failed check it restores PCI command but not those vendor registers. “Leaving stock” is incomplete.
- The early quirk checks capability error sentinel, but does not check the initial REBAR control read for all-ones (`:130–134`) or make final size readback failure refuse. No such write behavior was copied.

The original XRAY module `xray_pcie_p2p_review.py` ports offline size decoding, supplied aperture/firmware coverage, supplied PCI power/mapping context, and capability-vs-data evidence distinctions. It never writes registers or changes drivers. Ten synthetic tests cover 32/64/128-GiB arithmetic, absent/error values, incoherent readouts, undercoverage, capability-only data, partial sampling, and malformed input.

## IDmedia: distribution of existing CiMP geometry and PCIe code

The delta adds the CiMP-d7 `fb-geometry-80g.patch`, a C `cmp-pcie-tool`, plugin settings for card-slot PCIe/geometry modes, persistent crash markers, Gen4 watch, and stable/testing build channels. `ci/patches/fb-geometry-80g.patch:62–77,115–160` uses existing FBP/FBPA/FBIO/ROP_L2/LMR/CFG1 readouts. It requires exactly 10 of 12 FBPs active, consistent masks/status/count, and no active marked-defective partition before 80 GiB. This policy supports only the qualified 10-FBP layout; it does not calculate 96 GiB or prove memory health. Source-code confidence 95%; universal hardware behavior unproven.

[ci/tools/cmp-pcie-tool.c](https://github.com/IDmedia/cmp170hx-unlock-driver/blob/459063e3416b2bbf32387e0b882228bdb8570e38/ci/tools/cmp-pcie-tool.c) lines 173–180 port seven existing CiMP E1 PHY RMWs. These are not new fuse definitions. Lines 211–219 refuse GEN23 nonzero and require DSOV bit 0 set before writes; lines 227–237 set autonomous speed disable and check the root port after the final write.

Important incomplete checks: the helper logs DID NOT STICK at line 243 but does not stop solely on a mismatching write readback. The normal-step condition at line 245 checks endpoint speed/width, root readability and Xid count, but does not compare root speed/width or AER deltas at each step. `setpci_w:98–102` ignores command failure; HASD readback is logged but not required. Vendor ID is not verified by `open_card`, although the message says 10de:20c2. These behaviors were not imported.

The plugin's persistent `inflight-<slot>` / disabled markers (`include/cmp.sh:305–330`) are useful operational design, but slot identity is not stable card identity. The 5-minute Gen4 watch and crash marker do not qualify a host for live PHY writes. The package boot tests were attempted on macOS, with outcomes recorded below.

## Anemone

Five commits release inference-serving versions 0.0.15-beta through 0.0.19-beta (Dec 20–24). Changed-path inspection finds no fuse, VRM, InfoROM, BAR1 or voltage-glitch map additions. Its model/inference changes are outside the XRAY hardware map. No inference code was copied.

## Extra sources outside the 45-ref manifest

- Repeater HBM timing/remapper stays `b6c2b169a58e6f784fd44aeb2b467e1da6e6a70c`.
- tehroot SM health gists remain `815d9e8ad5de28d8a3297a812d1fb4dc55b7b64d` and `de65553fbcc83de2bb44ee4f613bfe74bf9cefdc`.
- CMP-Pogo advanced to `f065b7499b29d243b4b9d609a5c8f4ab08e4e12e`; handed to the glitch/VRM audit.

## Validation

XRAY's ten new PCIe/P2P review tests passed on synthetic inputs. Ruff E9/F and Mypy passed for the new module/tests. The IDmedia C helper built on macOS with `-Wall -Wextra -Werror` and all 31 fake-BAR0 checks passed; no physical GPU was touched. Linux Docker testing was unavailable because the Docker daemon was not running. The package publish test attempted under macOS Bash 3.2 reported ten failures; its script requires unavailable `mapfile`. The full plugin boot-test attempt reported 12 failures, including BSD `sed -i` incompatibilities and Gen4-specific assertions. These are not tested Linux failures or clean portability passes. No upstream source was changed to force the tests to pass.

## Additional source: mattbelli/cmpctl

The CiMP 10-GB engine credits [mattbelli/cmpctl](https://github.com/mattbelli/cmpctl). Its latest HEAD is `1991c3b7c1f23ac04840da69c3de640150a34a29`, a single initial-public-release v2.0.0 commit dated **2026-12-15 18:42:08 -05:00**. It was cloned to `research-sources/mattbelli-cmpctl-2026-12-26`. It is older than the audited CiMP adaptation and contains no subsequent upstream fix to import. Its MIT license and Matthew Belliveau credit are material if code is adapted.

The engines have material policy differences:

- [cmpctl `src/cmpctl/constants.py:397–476`](https://github.com/mattbelli/cmpctl/blob/1991c3b7c1f23ac04840da69c3de640150a34a29/src/cmpctl/constants.py#L397) defines ECC rows 6/7 bit 28, remapper rows 48/49 bit 5, DP-control rows 6/7 bit 27, plus default `poison` rows 2/3 bit 21, optional VGX rows 22/23 bit 19, and optional OpenGL rows 6/7 bit 18. The adjacent-control name `OPT_SM_TTU_EN_CONTROL` supports identifying a control column; the label “post-ECO poison containment” is **not an independently proven causal interpretation**. Its default column list includes this TTU-control target. CiMP's adaptation removes TTU-control, VGX and OpenGL targets and allows only ECC/remapper/DP coordinates (`tools/ten_gb/constants.py:433–480`). Do not treat the broader older list as additional write authority.
- [cmpctl `rir.py:329–358,411–455`](https://github.com/mattbelli/cmpctl/blob/1991c3b7c1f23ac04840da69c3de640150a34a29/src/cmpctl/rir.py#L329) plans DSOV records `0x0015` and `0x0095` in the **high halves of two distinct RIR rows**, via FUSEADDR aliases with the same mod-8 index. It prefers a main FF row already all-ones or otherwise a high blank row with a claimed harmless chain-0 payload if routing fails. CiMP instead restricts the route to a **combined `0x00950015` direct row-0 write**, checks main row 0 before/after, and refuses other placement (`tools/ten_gb/rir.py:15–22,538+`). These are conflicting operational strategies, not equivalent physical qualification. Simulated RIR success cannot settle route-failure behavior, FUSEADDR alias semantics, or brownout safety.
- [cmpctl `inforom.py:42–51,85–115`](https://github.com/mattbelli/cmpctl/blob/1991c3b7c1f23ac04840da69c3de640150a34a29/src/cmpctl/inforom.py#L42) provides fixed EEN/ECC object templates, EEN odd-popcount enable semantics, and IMG PCI-ID tuples at offset 24. CiMP adds parity-state inspection, ECC disable handling, post-toggle checks, retained-CMP-subsystem identity transitions and runtime ECC checks. The older source is no stronger evidence for universal templates or safe whole-ROM replacement.
- [cmpctl `inforom.py:364–414`](https://github.com/mattbelli/cmpctl/blob/1991c3b7c1f23ac04840da69c3de640150a34a29/src/cmpctl/inforom.py#L364) calls its routine a blackbox decoder, but it finds tag substrings in a zlib container and counts matching journal-slot headers; it does not validate whole object chains or decode complete BBX/DEM/OMS payload semantics. The zlib decompression has no output limit. Such results are marker inventory, not authoritative object mappings; do not copy this as a verified decoder.
- [cmpctl `ff_plan.py:268–285`](https://github.com/mattbelli/cmpctl/blob/1991c3b7c1f23ac04840da69c3de640150a34a29/src/cmpctl/ff_plan.py#L268) automatically includes DEVIDB for A100-40G based on a claimed strap override in one ROM and requires zero `sm_speed`. This source's claim is not independent physical proof for arbitrary VBIOS or conversion sequence. It must remain distinct from CiMP's recipe and XRAY's evidence-bound route decisions.

`PYTHONPATH=src python3 -B -m unittest tests.test_ff_plan tests.test_rir tests.test_inforom_and_a100 -q` passed **19 offline/simulated tests**. No live RIR, FF, flash, driver or hardware operation occurred. Code comparison gives 95% confidence that the policy differences above exist at these revisions; physical safety or universal semantics cannot be assigned that confidence from these source tests.

## Exact-ref inventory

| ID | Ref | Current SHA | State |
|---|---|---|---|
| [git-001](https://gist.github.com/0480d2b2b35ad594e57b6543952be307) | `refs/heads/main` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` | current |
| [git-002](https://github.com/0xSojalSec/gpu-unlock) | `refs/heads/main` | `af28cbbfd3d922a659227ecfb7369adfd924cf03` | current |
| [git-003](https://github.com/abobasixseven/unlock-cmp-170hx) | `refs/heads/main` | `b013a187eff60296aaa3fd0dc60a2b3db1227f3d` | current |
| [git-004](https://github.com/ahnguyen17/ga100-fuse-re) | `refs/heads/main` | `74dfb1666e35d87c9460c99c8d209330700a5aee` | current |
| [git-005](https://github.com/allover326/deepseek-v4-cmp170hx) | `refs/heads/main` | `3dd2d8817e7deae00d998edde0d227e7254ea71e` | current |
| [git-006](https://github.com/amoghmunikote/cmpunlocker) | `refs/heads/master` | `2c7e2ecd7944e791fec040d2680036beb4a9327b` | current |
| [git-007](https://github.com/anoane/anemone) | `refs/heads/main` | `3790476a340b559de921315be6abbaa222224166` | changed |
| [git-008](https://github.com/anoane/cmp-thermal) | `refs/heads/main` | `3c2165d5d84b868ef5f26f5ad8b31bf3b7fc8778` | current |
| [git-009](https://github.com/cachenetics/170tune) | `refs/heads/main` | `5eb4775063b6cc055607ee5affecd210b13f0156` | current |
| [git-010](https://github.com/clee/pico-ga100vfi) | `refs/heads/main` | `edf09627812b1f1063cdd295a104c49a842efb16` | current |
| [git-011](https://github.com/clee/pico-ga100vfi) | `refs/heads/port/rp2040-kb2040` | `1fe92d290150ef545ee2a93762759ff7091a0a42` | current |
| [git-012](https://github.com/Consensus-Protocol/cmp170hx) | `refs/heads/main` | `d923a25fb2ecb6ee3d62654983f453194b66485f` | current |
| [git-013](https://github.com/Consensus-Protocol/cmp170hx.wiki) | `refs/heads/master` | `2b7e527ab047704d09d8e43be89e42a662a515fe` | current |
| [git-014](https://github.com/d3dx9/cmpunlocker) | `refs/heads/master` | `9ed7d31c2f56ddc17078477ed282fce70883f5c0` | current |
| [git-015](https://github.com/dalzyu/pico-ga100vfi) | `refs/heads/main` | `f342d996c02b63a09430febb7a725c271ef13591` | current |
| [git-016](https://github.com/darkmaniac7/cmp170hx-10gb-pcie-gen4) | `refs/heads/main` | `33d7341cfc03d5845deb8058f8a6499b84d438b1` | current |
| [git-017](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools) | `refs/heads/main` | `5ae5a44484dd4b721f9660a2c71a3113aabe2a2a` | changed |
| [git-018](https://github.com/dev-boz/cmp170hx-testsuite) | `refs/heads/main` | `c86cf87352e6f820cadb35338525e492da58863a` | current |
| [git-019](https://github.com/envytools/envytools) | `refs/heads/master` | `f102b82381f3f11cee113d16374c87091db039d9` | current |
| [git-020](https://github.com/EthanZhangCN/cmp170hx-final-crack) | `refs/heads/main` | `feb61e250b357cae5acd424a6685b2f27c1e806a` | current |
| [git-021](https://github.com/evanrodgers/cmp-170hx-rir-burn-util) | `refs/heads/main` | `1c81da28a4b5cb60df420512257887646a126060` | current |
| [git-022](https://github.com/givisok/cmp-170hx-driver-fuse) | `refs/heads/main` | `b9e6cab94356f7f52717a43ae21f82fe5ed3031c` | changed |
| [git-023](https://github.com/honzapatCZ/ga100-fuse-db) | `refs/heads/master` | `8e604e8f1961e61865d1f0ccbd4e4e072988c612` | current |
| [git-024](https://github.com/IDmedia/cmp170hx-unlock-driver) | `refs/heads/main` | `459063e3416b2bbf32387e0b882228bdb8570e38` | changed |
| [git-025](https://github.com/JosiahWhite/rp2040-glitch-tool) | `refs/heads/master` | `09f26ef2021dcc65792ff0bc074b07f55e3f378e` | current |
| [git-026](https://github.com/kate-land/ga100vfi) | `refs/heads/main` | `39b7bfe5a148731d90a052b13cad6d69188c59bf` | current |
| [git-027](https://github.com/kprinssu/ga100-ff-tools) | `refs/heads/main` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` | current |
| [git-028](https://github.com/lixiangwuxian/170hx-rir-tool) | `refs/heads/main` | `6e58e40c4c0fd6ef298c6fb709e3b868bc82e400` | current |
| [git-029](https://github.com/lixiangwuxian/170hx_tips) | `refs/heads/main` | `0d30567c012d0b03b0bb1e003a5b64dc68f0d740` | current |
| [git-030](https://github.com/mamutou/dsv41-170hx-strata) | `refs/heads/main` | `e1726abc495385533256ac5df7d1068bcbb57749` | current |
| [git-031](https://github.com/matstatman/gpcprobe) | `refs/heads/master` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` | current |
| [git-032](https://github.com/matstatman/hbmmon) | `refs/heads/master` | `59735878cd99f80be185f3449856bdb09bb56f63` | current |
| [git-033](https://github.com/PixelML/club-170hx) | `refs/heads/main` | `2ba2dacf07392b5dfce799f2a0b8ae08f91e762d` | current |
| [git-034](https://github.com/portz3r0/pico-ga100vfi-console) | `refs/heads/main` | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` | current |
| [git-035](https://github.com/repeaterdroid/cmp170hx-mig-nvdec-nvjpg-ofa-unlock) | `refs/heads/main` | `e3826fee39583f1e8f03ef97c1914f3631f1c005` | current |
| [git-036](https://github.com/sayhellotojungle/a100-unlock-lite) | `refs/heads/main` | `8ba9301b4943b3a30178e84bb289bbd93ef23941` | current |
| [git-037](https://github.com/sayhellotojungle/cmp170hx-ffcalc) | `refs/heads/master` | `30f46ff663fe6d631a70b42d0399926aab06b943` | current |
| [git-038](https://github.com/sayhellotojungle/cmpunlocker) | `refs/heads/master` | `65762126633a679d14e98244feda363fc95afe8f` | current |
| [git-039](https://github.com/sayhellotojungle/esp32-ga100vfi) | `refs/heads/master` | `b318485cba9e33905cc966814621c565f88f3f53` | current |
| [git-040](https://github.com/scrameta/cmp170hx-burn-tool) | `refs/heads/main` | `28e49d3cbae878ab4b15075a6d914bf600408dd0` | current |
| [git-041](https://github.com/scrameta/cmpunlocker_fused) | `refs/heads/master` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` | current |
| [git-042](https://github.com/snailbrainx/inkling-2-mini-sm80) | `refs/heads/main` | `bb08511e819f8767543646f05233174948e3f96e` | current |
| [git-043](https://github.com/vektorprime/working_ds4_speed) | `refs/heads/master` | `c8a6858990e003463e530c27e109f69ed1435e7d` | current |
| [git-044](https://github.com/Zagitta/gpu-unlock) | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` | current |
| [git-045](https://github.com/Zagitta/gpu-unlock) | `refs/heads/main` | `7eb51bccae0a0b7e599e084d971170e9a1e82d0c` | current |
