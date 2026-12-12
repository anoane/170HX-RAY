<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Upstream and CMP Wiki reconciliation — 2026-12-10

**Later status:** the [12 December source refresh](../R&D/research-evidence/upstream-refresh-2026-12-12.md)
supersedes this document's then-current Git tip counts and places CiMP at
`ea2878d`. The December 10 pins below remain historical test inputs.

This is the dated source review controlling XRAY's December 10 changes. A Git
commit establishes what code said on that date. A wiki edit identifies a
revision, while the dated Discord post inside it identifies when a reported
experiment happened. Neither alone proves an irreversible recipe or a working
feature. The source refresh preserved historical worktrees and fetched remote
tips without resetting them. One old `ggualerz/cmp170hx10g-to-80g` remote was
unavailable; its local historical checkout remains readable.

A read-only 14:06 UTC recheck of nine high-priority remotes found no tip
change since the pins used below. The exact URLs, refs and hashes are in the
[dated repository ledger](../R&D/research-evidence/repository-refresh-ledger-2026-12-10.md).
This observation does not add physical evidence or promote any plan or
execution path.
The first [manual public Actions run](https://github.com/anoane/170HX-RAY/actions/runs/48570107574)
on exact commit `6a38b249903fe6baf2ce19f1e95cbb93353b3d36`
completed at 14:37 UTC with `NO_CHANGE` on all nine refs and no transport
errors. The scheduled trigger and a real drift/error notification remain
unobserved.
A separate [broad source watch](../R&D/research-evidence/all-upstream-tip-watch-2026-12-10.md)
maps all 57 ledger checkout rows to 45 unique checkable Git refs and one
historical local-only source. Its 14:55 UTC local run found no changed or
failed refs. A later
[manual hosted broad run](https://github.com/anoane/170HX-RAY/actions/runs/48575326589)
on exact commit `58c0e5d05ba55019f864a11b883397301ea3b9c6`
also reported 45 current refs and zero changed/failed queries. The scheduled
broad trigger and a real drift/error alert remain unobserved. Neither Git watch
audits the indexed Wiki pages or nongit material.
A 20:22 UTC local repeat checked the same 45 broad and nine priority Git refs:
all still matched their pins with no remote errors or drift. The Wiki revision
and discovery APIs returned HTTP 403, so neither the 138 page revisions nor
the distinct 31-hit discovery baseline was reverified at that time. A 20:29
UTC direct `git ls-remote` check kept CiMP `main`/`HEAD` at `ac5d30e`; no
newer CiMP commit was found at this checkpoint.

The exact [CMP Wiki search](https://cmp.wiki/w/index.php?title=Special:Search&limit=500&offset=0&profile=default&search=Voltage-glitch+unlock)
returned **169 entries and 138 distinct pages**. All 138 latest revisions were
captured with page ID, revision ID, UTC edit time and verified SHA-256. The
[public source index](../R&D/research-evidence/cmp-wiki-voltage-search-index-2026-12-10.md)
lists every page without republishing its text. The local research archive
also retains the duplicate search ranks and original wikitext. Its latest
edit is December 8; many claims on those pages are older. Outbound links were
inventoried separately and are not counted as independent confirmations. The
archive indexes 617 distinct outbound URLs, including 266 normalized GitHub
repo/gist roots. Of 65 selected article/blog/wiki/technical-document URLs,
55 were captured, seven returned HTTP 403 and three returned HTTP 429 to the
archiver. A separate web view could read four of those ten, but six
TechPowerUp URLs remained inaccessible and no raw copies of those ten were
archived. They were **not** silently counted as validated. The 138
search-result pages themselves are complete.

## Code and fuse-model changes

| Source and date | Useful delta | Boundary retained in XRAY |
|---|---|---|
| [ffcalc `30f46ff` (Dec 7)](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943) | Adds candidate column actions for FP64 control (rows 6/7 bit 27), ECC enable (6/7 bit 28), row remapper (48/49 bit 5), plus an unknown-block registry and per-GPC RECONFIG bytes. | Its author says these column bits were not burned by this tool. `optionmap.py` and `generate.py` still allocate within fixed FF 222–487 despite a readable live IFF descriptor; shifted IFF specimens can collide. Some RECONFIG GPC coordinates are stride extrapolations and missing defect reads become zero. Keep columns and RECONFIG review-only. |
| [CiMP `ac5d30e` (Dec 9)](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/tree/ac5d30e912cceeda93278911acbbc1ca9b7b99c1) | Corrects SYS_PIPE target to `OPT_SYS_PIPE_DEFECTIVE` alone; adds six-site HBM/partial-stack inventory and an ECC/remapper prerequisite check. | XRAY already targets SYS_PIPE defect alone. CiMP reports one converted die where a remapper action with ECC control set broke runtime ECC/GSP boot. This is a one-specimen contraindication, not a population law; ffcalc's remapper planner omits that gate. No remapper or ECC column becomes execution-eligible. |
| [console `5575e2d` (Dec 6)](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c) | Adds shot receipt checks, near-miss sentinel, software timing telemetry and a boot ledger; earlier Dec 3 commits fix TPC/chipid interpretation. | A receipt is not a measured rail dip. Timing stamps are not physical-edge measurements. The ledger is host-boot keyed and tolerates persistence failures. The allocator still scans fixed 222–487 and infers a terminator from bit 5 in visible rows, not authoritative live `IFF.start−1`; row-read errors can be skipped and known-value plans bypass reserve checks. No generic writer or continuation after partial/poison is imported. |
| [scrameta burn tool `28e49d3` (Nov 28)](https://github.com/scrameta/cmp170hx-burn-tool/tree/28e49d3cbae878ab4b15075a6d914bf600408dd0) | Tightens a conservative row-486 maximum using a live IFF register and has extensive offline tests. | Its README says it has never burned real hardware, while a Dec 2 Discord statement linked by the wiki says it worked on 8- and 10-GB cards; the attribution is unresolved. It requires a sacrificial no-op FF row, which XRAY rejects. Its stock boundaries are not universal. |
| [cmpunlocker `cec3596` (Dec 9)](https://github.com/sayhellotojungle/cmpunlocker/tree/cec3596d8a124c084f055b5d675329e46dff78cd) and [a100-unlock-lite `956e249` (Dec 3)](https://github.com/sayhellotojungle/a100-unlock-lite/tree/956e249353ba1e2299c5bbfe033c70c7deada2dd) | Add converted-`20b5` volatile paths for SM RECONFIG, SS0/SS1, ECC/P2P register readback, clocks and BAR1 sizing. `a100-unlock-lite` reports two cards and 122 SM. | The integrated cmpunlocker path says it has not yet run on a card. The lite report does not verify FP64 throughput, P2P traffic or ECC correction. Register readback is not a functional test or a fuse-coordinate proof. |
| [scrameta cmpunlocker_fused `d3dad998` (Dec 5)](https://github.com/scrameta/cmpunlocker_fused/tree/d3dad998c85fe7e253ab15c176bd51a3a86916f4) | Adds core/HBM/max hwmon channels and HBM governor work. | Driver and power-state observations only; no new permanent fuse semantics. |
| [Zagitta gpu-unlock beta `9c121fc` (Dec 2)](https://github.com/Zagitta/gpu-unlock/tree/9c121fc27ff3f1df7f624fba2abf4d2bb7048e49) | Makes HBM idle configurable per card and reduces ROM override size for larger fleets. | Volatile software/driver control, not a fuse-map or OTP change. |
| [ga100-fuse-db `8e604e8f` (Nov 30)](https://github.com/honzapatCZ/ga100-fuse-db/tree/8e604e8f1961e61865d1f0ccbd4e4e072988c612) | Records field/claim provenance and contested status in a review-only catalog. | It pins older ffcalc/CiMP sources; ECC r7b28 polarity is explicitly unknown and FP64/remapper controls are reported, not independently proven. It has no general IFF/RIR decoder or execution recipe. |

The CiMP remapper condition is especially important when reading ffcalc's
new `--column` output. [CiMP's `ffcheck.py`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/tools/burn/ffcheck.py#L663-L684)
requires ECC bit 28 on both rows or in the same plan and refuses when control
bit 29 is set. [ffcalc's `columnfuses.py`](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/columnfuses.py#L127-L143)
offers the remapper target without that dependency. The correct conclusion is
**unresolved and review-only**, because a one-die adverse report does not
establish every relevant physical polarity or firmware precondition.

XRAY also records ffcalc's eight proposed RECONFIG byte locations in its
zero-operation review profile. GPC3/4/5/7 are source-reported correlations;
GPC0/1/2/6 are stride extrapolations. The profile emits no target bytes or
write operations, and missing defect/status evidence still blocks an
execution interpretation.

## Glitch-search changes and Goldilocks evidence

[CiMP's December 9 trough hunter](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/tools/hunter/trough_hunter.py)
now cycles a narrow timing neighborhood, prunes cells after reported
reset-overlap stalls, bounds repeated hot partial/sentinel frames and pivots
away from exhausted widths. Its deterministic tests check state-machine
behavior; they do not measure a faster live hit rate. The December 8 fast-shot
path estimates lower per-shot overhead from source timing, not a controlled
A/B trial. An older one-card runner reports that a 100-ms PEX_RST after GFW
ready cleared BADF on 64/64 attempts, while a 1-ms in-shot reset did not. This
is a conditioned recovery observation, not permission for XRAY to continue a
poisoned campaign automatically.

The [console revision](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c)
adds useful telemetry concepts, but its push2/push3 hardware-alarm port is
still documented as unqualified. A [December 6 wiki-indexed report](https://cmp.wiki/wiki/Voltage-glitch_unlock:_practical_tips)
describes one stubborn card that found a hit after reducing requested width
from 137 to 120 microseconds, avoiding PMBus collisions and sweeping shallow
depth. That is a per-card prior, not a default pulse. The
[ESP32 December 5 revision](https://github.com/sayhellotojungle/esp32-ga100vfi/tree/b318485cba9e33905cc966814621c565f88f3f53)
adds PCIe link-rate inspection and a Gen1 retrain suggestion; its own guide
states that the claimed speedup is unmeasured. [Dalzyu's Pico](https://github.com/dalzyu/pico-ga100vfi/tree/f342d996c02b63a09430febb7a725c271ef13591)
has no new implementation change. A Dec 3 observer reports that its Thompson
sampler felt faster than CiMP, without a controlled same-card comparison.
[CMP-Pogo](https://github.com/Sacha-FALL/CMP-Pogo/tree/1e8338539817a1b0c2e3a6d57f28059d9f07a5c6)
provides a repeatable physical-contact fixture but no success-rate data; its
CC BY-NC-ND assets are not copied into XRAY.

XRAY's hardware-inert campaign now classifies a readable CRC other than
`0x55` as **partial**, even when DSOV remains one and the device remains
`20c2`. The old classifier could score reported `0x57`/`0x75` partial-block
reads as ordinary misses. The observation codec also now accepts the console's
December 6 timing build as a separate strict, profile-bound format while
preserving the old two-line parser. It validates ordered, complete software
timing lines and preserves the raw reply digest; the parsed timestamps never
claim measured electrical edges. Its fail-stop rule still differs deliberately from
upstream's tolerant continuation. Before ranking adaptive heuristics for
hardware use, replay each against immutable per-card traces, then compare
bounded A/B trials under identical fixture/VRM/firmware and measured rail,
reset, shot-time and boot-state telemetry. Commanded voltage and software
timestamps cannot substitute for measured NVVDD trough and reset edge.

## December 6–8 wiki reports that change interpretation

| Underlying report date | Reported observation | XRAY interpretation |
|---|---|---|
| Dec 6 | One `20c2` card with fifth HBM stack defect-marked (`FBP_DEFECTIVE=0x852`) reportedly reached 80 GiB after volatile SW-IFF overrode both disable and defective HBM fields, FLR, and a large error-free memory test; zero OTP burned. [Fuses and floorsweep maps](https://cmp.wiki/wiki/Fuses_and_floorsweep_maps). | Strong one-card **volatile** lead; raw same-die capture unavailable here. Keep 64 GiB as that mask's defect-preserving permanent candidate, but do not claim 80 GiB is physically impossible on every such die. A separately restorable SW-IFF experiment needs exact snapshots, memory validation and cold restoration. |
| Dec 6 | Setting `EN_PROGRAM=1` reportedly made later SW-IFF writes stop landing until cold reboot. [Unlock without bricking](https://cmp.wiki/wiki/Unlock_without_bricking). | Sequence live SW-IFF separately from OTP arming, record program/sense state, and treat no-effect as ambiguous until verified. One-member report only. |
| Dec 8 | One crashing card reportedly booted with only FBPs 1 and 4 active; another member warned that its crossbar FBP pairs `(0,3)`, `(2,5)`, `(7,8)`, `(9,10)` should be toggled together after a volatile trial. [Failure reports](https://cmp.wiki/wiki/Voltage-glitch_unlock:_brick_and_failure_reports), [GA100VFI hub](https://cmp.wiki/wiki/Voltage-glitch_unlock_(GA100VFI)). | Crossbar routing is a separate question from XRAY's per-FBP-to-two-subpartition defect expansion. Add a review warning; do not make those incomplete specimen pairs a universal fuse map. |
| Dec 6–7 | An A30 partial SM-only burn reportedly held GFW_BOOT until remaining SM/PES/ROP-L2 records landed; final 124 SM rather than planned 128. [Failure reports](https://cmp.wiki/wiki/Voltage-glitch_unlock:_brick_and_failure_reports). | Reinforces ordered-prefix and cold functional checks; neither a target count nor individual SM activation is proven by FF replay alone. |
| Dec 7–8 | A converted `20b5` card reportedly reappeared in `lspci` after BIOS Gen1 setting; another owner needed 128-GiB BAR1 to POST, while another ran a reduced 32-GiB BAR1 for mining and a 64-MiB GRUB workaround was reported to help on limited boards. [A100 identity route](https://cmp.wiki/wiki/Voltage-glitch_unlock:_the_A100_identity_route). | Host firmware, link training, BAR1/MMIO and external SPI recovery belong in board-specific migration preflight. There is no universal 128-GiB aperture rule or guaranteed Gen1 recovery. |
| Dec 6–8 | Some converted cards reportedly trained NVLink with stock 620; four others with clear fuses, A100 VBIOS and board power parts still showed all links inactive. [NVLink](https://cmp.wiki/wiki/NVLink). | Fuse-clear, physical parts and 3.3 V are not proof of trained links or traffic. Retain per-link routing/clock/firmware and workload gates. |
| Dec 4–8 | One Gen4x16-trained card reportedly transferred at roughly Gen2x16 effective rate; others say downtraining still depends on the Gen3 disable gates. [Finished cards](https://cmp.wiki/wiki/Voltage-glitch_unlock:_results_and_finished_cards). | Keep advertised capability, negotiated link and measured throughput separate. Do not equate LnkSta with usable bandwidth. |
| Dec 6 | One owner reportedly cleared an overclock-retired HBM row through an InfoROM RRL edit while ECC counters remained; a reboot survived. [ECC](https://cmp.wiki/wiki/ECC). | InfoROM repair is a different storage plane from FF/RIR. Require before/after InfoROM, full HBM address/data/ECC and repeated cold tests before interpreting it. |
| Dec 2 | Members report that a fully fused SM topology under an A100 VBIOS may expose the intended count without an EFI/driver SM patch. [A100 identity route](https://cmp.wiki/wiki/Voltage-glitch_unlock:_the_A100_identity_route). | Make the software continuation conditional on measured post-cold policy. The report lacks independent per-SM-ID workload proof. |

## What remains unverified

No tested 96-GiB 8-GB card was found among the 138 wiki pages. Different
reported 80-GiB candidate masks (`0x840`, `0x600`, `0x180`) reinforce the need
for per-die topology rather than one canonical mask. No source in this refresh
provides an independently retained, exact-same-die
pre/held/post-cold MAIN+RIR set, scope-qualified programming waveform,
journaled power-loss recovery, and feature workload suite sufficient to turn
new column, RECONFIG, crossbar, ECC, remapper, NVLink or identity claims into
OTP authority. The repo tests for new ffcalc, CiMP, ESP32 and scrameta paths
exercise parsers, state machines or synthetic controllers. A signed plan or a
newer wiki edit does not close those physical gaps.

The practical next evidence sequence is: preserve exact-current read state;
obtain a held `2080`/DSOV0 specimen with measured waveform; test one typed
volatile SW-IFF hypothesis at a time with complete save/readback/restore;
perform per-card memory, SM, PCIe, media, ECC and NVLink workloads; and only
then review a permanent plan. No new public writer was imported in this
reconciliation.

## Additional December 10 field-note and format checks

Two user-supplied texts are [hashed and assessed separately](../R&D/research-evidence/user-bar1-ecc-field-notes-2026-12-10.md).
The BAR note proposes a 128-GiB BAR1/MMIO explanation for a failed post-A100
flash. Its filename says 128 MB; no raw PCI config or kernel log came with
it. CiMP's `flash-vbios` code runs its 128-GiB-window and Physical ReBAR
preflight, but that cannot reserve a future BAR placement or explain every
`EIO`. Its separate `20b5` UI probe calls BAR1 below 100 GiB “recovery” and
100 GiB or above “active”; reported deliberately reduced BAR1 configurations
make that threshold an unreliable firmware-health classifier. A full-word PCI COMMAND write and InfoROM patch are state-changing
proposals, not passive diagnoses. The ECC note reports one `(1,1)`
ECC-control die and booter `0x57` after twelve simultaneous OTP changes.
That is a strong contraindication for similarly graded remapper plans, but
the runtime-write bisection does not isolate a particular fuse. Neither
note has original message metadata or raw same-die captures; ECC and
remapper remain review-only/NO-GO.

A same-day source recheck found CiMP `main` still at
[`ac5d30e`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/tree/ac5d30e912cceeda93278911acbbc1ca9b7b99c1)
(December 9, 23:34 -06:00). Relative to the local December 4 snapshot
`6cd5807`, eight commits add an HBM topology/test runner, Observer v2,
auto die-ID, media/OFA testing, Pico flashing, bounded hunt heuristics,
opt-in telemetry and the ECC/remapper guard. The final commit changes the
trough-hunter timing/pruning model; its tests are offline and do not measure
a live success-rate gain. The [dated source audit](../R&D/research-evidence/repository-refresh-review-2026-12-10.md)
records concrete code/documentation mismatches and XRAY's missing live
functional parity. These changes do not close kernel ownership, durable
journal-before-command or electrical qualification.

A separate [three-native-generator comparison](../R&D/research-evidence/phase1-native-three-way-global-nvlink-2026-12-10.md)
finds exact synthetic agreement on one **global** NVLink FF append across
ffcalc, console and ga100-ff-tools. It does not map per-link disables or
demonstrate a trained link. These are format and source-reconciliation facts,
not an increase in hardware execution authority.
